"""D-154 (2026-12-16): the market reaction test's step 1 (services/market_reaction.py)."""
from __future__ import annotations

import json
from datetime import date

from trial_pos.services import market_reaction as MR
from trial_pos.services import sponsor_coverage as S

_REG = date(2017, 3, 1)


def _row(**over):
    row = {"is_drug_trial": "True", "start_date": "2017-06-01", "start_date_type": "ACTUAL",
           "primary_completion_date": "2020-06-30", "primary_completion_date_type": "ACTUAL"}
    row.update(over)
    return row


def test_a_pre_readout_trial_is_in_the_population():
    assert MR.population_reason(_row(), _REG, True) == MR.IN_POPULATION


def test_the_population_reads_only_its_declared_columns_and_never_posting():
    # A row holding ONLY the declared columns decides exactly as one carrying every posting
    # and label column, whatever those say: posting comes after the readout (D-154).
    bare = {k: _row()[k] for k in MR.POPULATION_COLUMNS}
    noisy = {**_row(), "results_first_posted_date": "2018-01-01", "endpoint_met_strict": "0",
             "tier_min": "C", "endpoint_type_training_exclusion": "gate_refused",
             "endpoint_met_label": "", "were_results_reported": "False"}
    assert MR.population_reason(bare, _REG, True) == MR.IN_POPULATION
    assert MR.population_reason(noisy, _REG, True) == MR.IN_POPULATION


def test_each_population_rule_catches_its_case():
    cases = (
        (_row(is_drug_trial="False"), _REG, True, MR.NOT_DRUG),
        (_row(is_drug_trial=""), _REG, True, MR.NOT_DRUG),
        (_row(), None, True, MR.NO_REGISTRATION),
        (_row(primary_completion_date="2017-01-31"), _REG, True, MR.REGISTERED_LATE),
        (_row(primary_completion_date=""), _REG, True, MR.TIMING_UNKNOWN),
        (_row(start_date_type="ESTIMATED"), _REG, True, MR.START_NOT_ACTUAL),
        (_row(start_date="2016-12-31"), date(2016, 1, 1), True, MR.START_BEFORE),
        (_row(primary_completion_date="2026-01-31", primary_completion_date_type="ESTIMATED"),
         _REG, True, MR.COMPLETION_NOT_ACTUAL),
        (_row(primary_completion_date="2025-10-01"), _REG, True, MR.COMPLETION_TOO_LATE),
        (_row(), _REG, False, MR.NO_FEATURES),
    )
    for row, reg, has_f, want in cases:
        assert MR.population_reason(row, reg, has_f) == want, (row, reg, has_f, want)


def test_the_boundaries_are_inclusive_where_they_should_be():
    assert MR.population_reason(_row(start_date="2017-01-01"), date(2016, 12, 1), True) == ""
    assert MR.population_reason(_row(primary_completion_date="2025-09-30"), _REG, True) == ""
    assert MR.population_reason(_row(primary_completion_date="2017-03-01"), _REG, True) == ""
    assert MR.LATEST_PRIMARY_COMPLETION == date(2025, 9, 30)
    assert MR.quarter_end(2026, 3) == date(2026, 9, 30)
    assert MR.quarter_end(2026, 4) == date(2026, 12, 31)
    assert MR.quarter_end(2024, 1) == date(2024, 3, 31)


def test_the_window_covers_30_days_before_to_365_after():
    assert MR.search_window(date(2020, 6, 30)) == (date(2020, 5, 31), date(2021, 6, 30))


def _tickers(data, fields=("cik", "name", "ticker", "exchange")):
    return json.dumps({"fields": list(fields), "data": data}).encode("utf-8")


def test_the_ticker_file_parses_and_keeps_every_ticker_of_a_cik():
    got, audit = MR.parse_tickers(_tickers([[320193, "Apple Inc.", "aapl", "Nasdaq"],
                                            [1, "Two Class Co", "TWOB", "NYSE"],
                                            [1, "Two Class Co", "TWOA", "NYSE"]]))
    assert got == {320193: (("AAPL", "Nasdaq"),), 1: (("TWOA", "NYSE"), ("TWOB", "NYSE"))}
    assert audit == {"rows": 3, "malformed": 0, "ciks": 2}


def test_the_ticker_parser_refuses_what_is_not_the_file():
    for body in (b"<html>error</html>", json.dumps([1, 2]).encode(),
                 _tickers([[1, "X", "X", "Nasdaq"]], fields=("cik", "name", "ticker")),
                 _tickers([])):
        try:
            MR.parse_tickers(body)
        except ValueError:
            continue
        raise AssertionError(f"accepted {body[:40]!r}")
    good = [[i, "C", f"T{i}", "Nasdaq"] for i in range(1, 2000)]
    MR.parse_tickers(_tickers(good + [["x", "bad", "B", "Nasdaq"]]))          # 1 in 2000: kept
    try:
        MR.parse_tickers(_tickers(good[:10] + [["x", "bad", "B", "Nasdaq"]]))  # 1 in 11
    except ValueError:
        pass
    else:
        raise AssertionError("over the malformed share was accepted")


def test_size_counts_only_earlier_phase_2_or_later_trials_of_the_same_sponsor():
    reg = date(2020, 1, 15)
    trials = [("NCT_SELF", 7, reg, "PHASE3"),
              ("NCT_SAME_DAY", 7, reg, "PHASE2"),                   # same day: excluded
              ("NCT_LATER", 7, date(2020, 2, 1), "PHASE3"),         # after: excluded
              ("NCT_TOO_OLD", 7, date(2017, 1, 14), "PHASE3"),      # before the 3 years
              ("NCT_EDGE", 7, date(2017, 1, 15), "PHASE2/PHASE3"),  # the first day: counted
              ("NCT_P1", 7, date(2019, 1, 1), "PHASE1"),            # phase 1: never counted
              ("NCT_P4", 7, date(2019, 1, 1), "PHASE4"),            # counted
              ("NCT_OTHER_CIK", 8, date(2019, 1, 1), "PHASE3"),
              ("NCT_UNDATED", 7, None, "PHASE3")]
    dated = MR.sponsor_trials(trials)
    assert MR.other_trials("NCT_SELF", reg, dated[7]) == 2
    # a trial inside its own window (a caller passing a later date) never counts itself
    assert MR.other_trials("NCT_EDGE", reg, dated[7]) == 1
    assert MR.other_trials("NCT_SELF", None, dated[7]) is None


def test_the_small_and_big_line_sits_at_five_other_trials():
    assert MR.size_class(0) == MR.SMALL
    assert MR.size_class(MR.SMALL_MAX_OTHER_TRIALS) == MR.SMALL
    assert MR.size_class(MR.SMALL_MAX_OTHER_TRIALS + 1) == MR.BIG
    assert MR.size_class(None) == MR.SIZE_UNKNOWN


def test_a_29_february_registration_looks_back_three_years():
    assert MR.years_before(date(2020, 2, 29), 3) == date(2017, 2, 28)


_PC = date(2020, 6, 30)
_OK = S.TrialMatch(S.MATCHED, "0000000042", ("Small Bio Inc",))
_FILED = {MR.PERIODIC_GROUP: [date(2020, 3, 1)],
          MR.CURRENT_GROUP: [date(2019, 1, 1), date(2020, 5, 31), date(2020, 9, 1),
                             date(2021, 6, 30), date(2021, 7, 1)]}
_TICK = {42: (("SMBI", "Nasdaq"),)}


def test_a_reachable_trial_counts_its_filings_inside_the_window_only():
    r = MR.reach(_OK, _FILED, _PC, _TICK)
    assert r == MR.Reach(MR.REACHABLE, 42, 3, (("SMBI", "Nasdaq"),))


def test_each_funnel_stage_catches_its_case():
    cases = (
        (S.TrialMatch(S.NO_LEAD, None, ()), _FILED, _TICK, MR.STAGE_INDUSTRY),
        (S.TrialMatch(S.NOT_INDUSTRY, None, ("NIH",)), _FILED, _TICK, MR.STAGE_INDUSTRY),
        (S.TrialMatch(S.UNMATCHED, None, ("X",)), _FILED, _TICK, MR.STAGE_MATCHED),
        (S.TrialMatch(S.AMBIGUOUS, None, ("X",)), _FILED, _TICK, MR.STAGE_MATCHED),
        (S.TrialMatch(S.CONFLICT, None, ("X", "Y")), _FILED, _TICK, MR.STAGE_MATCHED),
        (_OK, {MR.PERIODIC_GROUP: [date(2018, 1, 1)]}, _TICK, MR.STAGE_REPORTING),   # stale
        (_OK, {MR.PERIODIC_GROUP: [date(2020, 7, 1)]}, _TICK, MR.STAGE_REPORTING),   # after
        (_OK, None, _TICK, MR.STAGE_REPORTING),
        (_OK, {MR.PERIODIC_GROUP: [date(2020, 3, 1)], MR.CURRENT_GROUP: [date(2021, 7, 1)]},
         _TICK, MR.STAGE_CURRENT),
        (_OK, _FILED, {}, MR.STAGE_TICKER),
    )
    for m, filed, tick, want in cases:
        assert MR.reach(m, filed, _PC, tick).stage == want, (m, filed, want)


def test_the_funnel_counts_who_is_left_after_each_stage():
    stages = [MR.STAGE_INDUSTRY, MR.STAGE_MATCHED, MR.STAGE_MATCHED, MR.STAGE_TICKER,
              MR.REACHABLE, MR.REACHABLE]
    assert MR.funnel(stages) == [("population", 6), (MR.STAGE_INDUSTRY, 5), (MR.STAGE_MATCHED, 3),
                                 (MR.STAGE_REPORTING, 3), (MR.STAGE_CURRENT, 3),
                                 (MR.STAGE_TICKER, 2)]


def test_passed_ranks_reachable_after_every_stage_and_refuses_unknown_names():
    assert MR.passed(MR.REACHABLE, MR.STAGE_TICKER)
    assert MR.passed(MR.STAGE_TICKER, MR.STAGE_CURRENT)
    assert not MR.passed(MR.STAGE_CURRENT, MR.STAGE_CURRENT)
    assert not MR.passed(MR.STAGE_INDUSTRY, MR.STAGE_TICKER)
    for a, b in ((MR.REACHABLE, MR.REACHABLE), ("population", MR.STAGE_TICKER)):
        try:
            MR.passed(a, b)
        except ValueError:
            continue
        raise AssertionError((a, b))


def test_not_reporting_kinds_separate_old_new_never_and_paused_ciks():
    pc = date(2020, 6, 30)
    assert MR.not_reporting_kind(None, pc) == MR.NEVER
    assert MR.not_reporting_kind([], pc) == MR.NEVER
    assert MR.not_reporting_kind([date(2009, 3, 1), date(2018, 1, 1)], pc) == MR.STOPPED
    assert MR.not_reporting_kind([date(2020, 6, 30), date(2021, 8, 1)], pc) == MR.NOT_YET
    assert MR.not_reporting_kind([date(2015, 1, 1), date(2021, 8, 1)], pc) == MR.GAP_ONLY
    # the stale floor's edge: a report on the first day of the 456 days is not STOPPED
    edge = date(2019, 4, 1)                        # 2020-06-30 minus 456 days
    assert MR.not_reporting_kind([date(2019, 3, 31)], pc) == MR.STOPPED
    assert MR.not_reporting_kind([edge, date(2021, 1, 1)], pc) == MR.GAP_ONLY


def test_no_ticker_kind_reads_the_last_filing_of_any_kind():
    end = date(2021, 6, 30)
    assert MR.no_ticker_kind({MR.PERIODIC_GROUP: [date(2020, 3, 1)],
                              MR.CURRENT_GROUP: [date(2021, 6, 30)]}, end) == \
        (MR.FILING_ENDED, date(2021, 6, 30))
    assert MR.no_ticker_kind({MR.PERIODIC_GROUP: [date(2022, 3, 1)],
                              MR.CURRENT_GROUP: [date(2020, 1, 1)]}, end) == \
        (MR.FILING_AFTER, date(2022, 3, 1))
    assert MR.no_ticker_kind(None, end) == (MR.FILING_ENDED, None)


def test_the_chosen_ticker_prefers_plain_us_listed_symbols():
    assert MR.chosen_ticker([("GLAXF", "OTC"), ("GSK", "NYSE")]) == ("GSK", "NYSE")
    assert MR.chosen_ticker([("BMY", "NYSE"), ("CELG-RI", "NYSE")]) == ("BMY", "NYSE")
    assert MR.chosen_ticker([("ABCD-WT", "Nasdaq"), ("ABCDF", "OTC")]) == ("ABCDF", "OTC")
    assert MR.chosen_ticker([("TWOB", "NYSE"), ("TWOA", "NYSE")]) == ("TWOA", "NYSE")
    assert MR.chosen_ticker([("KPTIQ", "OTC")]) == ("KPTIQ", "OTC")
    assert MR.chosen_ticker([]) is None


def test_sponsor_keys_use_the_cik_when_matched_and_the_names_when_not():
    assert MR.sponsor_key(S.TrialMatch(S.MATCHED, "0000000042", ("Small Bio",))) == ("cik", "42")
    assert MR.sponsor_key(S.TrialMatch(S.UNMATCHED, None, ("A Co", "B Co"))) == \
        ("name", "A Co / B Co")


def test_the_census_takes_ten_or_more_and_the_tail_the_rest():
    counts = {("name", "a"): 10, ("name", "b"): 9, ("cik", "1"): 300, ("name", "c"): 1}
    census, tail = MR.split_census(counts)
    assert census == [("cik", "1"), ("name", "a")]
    assert tail == [("name", "b"), ("name", "c")]


def test_the_sample_is_proportional_to_trials_and_reproducible():
    counts = {("name", "big"): 900, ("name", "small"): 100}
    a = MR.pps_sample(counts, counts, draws=2000)
    assert a == MR.pps_sample(counts, list(reversed(list(counts))), draws=2000)
    share = a.count(("name", "big")) / len(a)
    assert 0.87 < share < 0.93, share
    assert MR.pps_sample(counts, [], draws=5) == []
    assert MR.pps_sample(counts, counts, draws=5, seed=1) != MR.pps_sample(counts, counts, draws=5, seed=2)


def test_the_wilson_interval_matches_known_values():
    p, lo, hi = MR.wilson(50, 100)
    assert abs(p - 0.5) < 1e-12 and abs(lo - 0.4038) < 1e-3 and abs(hi - 0.5962) < 1e-3
    p, lo, hi = MR.wilson(0, 100)
    assert p == 0 and lo == 0 and abs(hi - 0.0370) < 1e-3
    try:
        MR.wilson(1, 0)
    except ValueError:
        pass
    else:
        raise AssertionError("no draw accepted")


def test_the_mapped_funnel_routes_by_the_row_for_the_day():
    from trial_pos.services.market_parents import Row
    us = Row("us", "ticker", "BMY", "BMY", None, None, "")
    otc = Row("otc", "-", "-", "RHHBY", None, None, "")
    unmatched = S.TrialMatch(S.UNMATCHED, None, ("Celgene",))
    parent = {MR.PERIODIC_GROUP: [date(2020, 3, 1)], MR.CURRENT_GROUP: [date(2020, 9, 1)]}
    # no row: the D-154 funnel, unchanged
    assert MR.reach_mapped(unmatched, None, None, None, _PC, _TICK).stage == MR.STAGE_MATCHED
    # an OTC row reaches its ADR without an SEC stage
    assert MR.reach_mapped(unmatched, otc, None, None, _PC, {}) == \
        MR.Reach(MR.REACHABLE, None, 0, (("RHHBY", "OTC"),))
    # a US row: the resolved company's filings decide; the stock is the row's ticker
    got = MR.reach_mapped(unmatched, us, 14272, parent, _PC, {14272: (("BMY", "NYSE"),)})
    assert got == MR.Reach(MR.REACHABLE, 14272, 1, (("BMY", "NYSE"),))
    assert MR.reach_mapped(unmatched, us, None, parent, _PC, {}).stage == MR.STAGE_MATCHED
    stale = {MR.PERIODIC_GROUP: [date(2015, 1, 1)], MR.CURRENT_GROUP: [date(2020, 9, 1)]}
    assert MR.reach_mapped(unmatched, us, 14272, stale, _PC, {}).stage == MR.STAGE_REPORTING
    quiet = {MR.PERIODIC_GROUP: [date(2020, 3, 1)]}
    assert MR.reach_mapped(unmatched, us, 14272, quiet, _PC, {}).stage == MR.STAGE_CURRENT
    # a ticker absent from today's file still prices: the row names the ticker at the readout
    gone = MR.reach_mapped(unmatched, us, 816284, parent, _PC, {})
    assert gone == MR.Reach(MR.REACHABLE, 816284, 1, (("BMY", ""),))
    # an academic trial is never re-routed, even under a key the table holds
    academic = S.TrialMatch(S.NOT_INDUSTRY, None, ("Celgene",))
    assert MR.reach_mapped(academic, otc, None, None, _PC, {}).stage == MR.STAGE_INDUSTRY


def test_a_name_with_several_ciks_takes_the_one_reporting_at_the_date():
    day = date(2020, 6, 30)
    filed = {3: {MR.PERIODIC_GROUP: [date(2009, 3, 1)]}, 7: {MR.PERIODIC_GROUP: [date(2020, 2, 1)]},
             9: {MR.PERIODIC_GROUP: [date(2020, 3, 1)]}}
    assert MR.pick_reporting((5,), {}, day) == 5
    assert MR.pick_reporting((3, 7), filed, day) == 7
    assert MR.pick_reporting((3, 7, 9), filed, day) is None        # two live: refused
    assert MR.pick_reporting((3,), filed, day) == 3                # one candidate: itself
    assert MR.pick_reporting((3, 4), filed, day) is None           # none live
    assert MR.pick_reporting((3, 7), filed, None) is None


def test_labels_are_read_strictly():
    assert [MR.label_group(c) for c in ("1", "0", "", None, " 1 ")] == \
        [MR.MET, MR.NOT_MET, MR.UNLABELLED, MR.UNLABELLED, MR.MET]
    for bad in ("0.7", "yes", "2"):
        try:
            MR.label_group(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_the_label_gap_rule_fails_over_ten_points_and_passes_at_or_under():
    pop = {MR.MET: 100, MR.NOT_MET: 100, MR.UNLABELLED: 50}
    assert abs(MR.label_gap({MR.MET: 30, MR.NOT_MET: 19}, pop) - 0.11) < 1e-12
    assert MR.gap_verdict(MR.label_gap({MR.MET: 30, MR.NOT_MET: 19}, pop)).startswith("NOT GOOD")
    assert MR.gap_verdict(MR.label_gap({MR.MET: 30, MR.NOT_MET: 20}, pop)).startswith("passes")
    assert MR.gap_verdict(MR.label_gap({MR.MET: 19, MR.NOT_MET: 30}, pop)).startswith("NOT GOOD")
    assert MR.label_gap({MR.MET: 1}, {MR.MET: 5}) is None
