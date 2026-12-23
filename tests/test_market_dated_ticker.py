"""D-197 (2026-12-22): the ticker dated to the readout and the dollar-volume size (services/market_dated_ticker.py)."""
from __future__ import annotations

from collections import namedtuple
from datetime import date, timedelta

from trial_pos.services import market_dated_ticker as DT

Row = namedtuple("Row", "cik filed company")
D0 = date(2012, 6, 1)


def test_the_name_is_the_one_filed_on_or_before_the_day_and_recent():
    rows = [Row(7, date(2011, 1, 5), "Acme  Bio Inc"), Row(7, date(2012, 3, 1), "Acme Biotherapeutics Inc"),
            Row(7, date(2013, 2, 1), "Zeta Pharma Inc"), Row(8, date(2012, 1, 1), "Other Co")]
    n = DT.dated_names(rows, [7])
    assert list(n) == [7] and n[7][0] == (date(2011, 1, 5), "Acme Bio Inc")
    assert DT.name_on(n[7], D0) == "Acme Biotherapeutics Inc"                       # not the later rename
    assert DT.name_on(n[7], date(2012, 3, 1)) == "Acme Biotherapeutics Inc"         # on the day counts
    assert DT.name_on(n[7], date(2010, 1, 1)) is None                               # nothing filed yet
    assert DT.name_on([(date(2010, 1, 1), "Old")], D0) is None                      # too old


def test_candidates_release_first_then_nearest_nearby_then_current_once_each():
    near = [(D0 + timedelta(days=200), "BBB"), (D0 - timedelta(days=30), "CCC"), (D0 - timedelta(days=400), "DDD"),
            (D0 + timedelta(days=30), "AAA")]
    c = DT.candidates(["aaa"], near, "EEE:Nasdaq".split(":")[0], D0)
    assert c == [("AAA", DT.BASIS_RELEASE), ("CCC", DT.BASIS_NEARBY), ("BBB", DT.BASIS_NEARBY), ("EEE", DT.BASIS_CURRENT)]
    assert DT.candidates([], [], "", D0) == []


def test_a_record_must_name_the_company_and_cover_the_window():
    R = DT.Record
    ok = R("yahoo", "Acme Biotherapeutics, Inc.", date(2005, 1, 1), date(2020, 1, 1))
    assert DT.agrees(ok, "ACME BIOTHERAPEUTICS INC", D0) == (True, "")
    assert not DT.agrees(R("yahoo", "Zeta Holdings Corp", date(2005, 1, 1), date(2020, 1, 1)), "Acme Biotherapeutics Inc", D0)[0]
    assert not DT.agrees(R("tiingo", "Acme Biotherapeutics", D0 - timedelta(days=50), date(2020, 1, 1)), "Acme Biotherapeutics", D0)[0]
    assert not DT.agrees(R("tiingo", "Acme Biotherapeutics", date(2005, 1, 1), D0 + timedelta(days=2)), "Acme Biotherapeutics", D0)[0]
    assert not DT.agrees(None, "Acme", D0)[0]


def test_choose_takes_the_first_agreeing_candidate_yahoo_before_tiingo():
    R = DT.Record
    recs = {("OLD", "yahoo"): R("yahoo", "New Owner Corp", date(2001, 1, 1), date(2026, 12, 1)),     # a reused symbol
            ("OLD", "tiingo"): R("tiingo", "Acme Biotherapeutics", date(2004, 1, 1), date(2014, 5, 1)),
            ("NEW", "yahoo"): R("yahoo", "Acme Biotherapeutics", date(2004, 1, 1), date(2026, 12, 1))}
    c = DT.choose([("OLD", DT.BASIS_RELEASE), ("NEW", DT.BASIS_CURRENT)], recs, "Acme Biotherapeutics Inc", D0)
    assert (c.symbol, c.source, c.basis, c.why) == ("OLD", "tiingo", DT.BASIS_RELEASE, "")
    assert DT.choose([("OLD", DT.BASIS_RELEASE)], recs, None, D0).why == DT.NO_NAME
    assert DT.choose([], recs, "Acme", D0).why == DT.NO_CANDIDATE
    assert DT.choose([("ZZZ", DT.BASIS_CURRENT)], recs, "Acme", D0).why.startswith(DT.NO_RECORD)
    both = {("NEW", "tiingo"): R("tiingo", "Acme Biotherapeutics", date(2004, 1, 1), date(2026, 12, 1)), **recs}
    assert DT.choose([("NEW", DT.BASIS_CURRENT)], both, "Acme Biotherapeutics", D0).source == "yahoo"   # Yahoo first


def test_median_dollar_volume_needs_enough_days_inside_the_window():
    days = [date(2012, 1, 1) + timedelta(days=k) for k in range(200)]
    dv = {d: float(k) for k, d in enumerate(days)}
    i0 = 150
    assert DT.median_dollar_volume(dv, days, i0) == float(statistics_median(range(90, 140)))
    assert DT.median_dollar_volume(dv, days, 40) is None                             # window before the calendar
    sparse = {d: v for d, v in dv.items() if days.index(d) % 3 == 0}
    assert DT.median_dollar_volume(sparse, days, i0) is None                         # 17 days with volume


def statistics_median(xs):
    import statistics
    return statistics.median(list(xs))


def test_the_cut_minimises_errors_ties_low_and_out_of_fold_keeps_companies_together():
    pts = [(1.0, False), (2.0, False), (3.0, True), (5.0, False), (8.0, True), (9.0, True)]
    assert DT.fit_cut(pts) == 3.0                     # one error at 3 (the 5); at 8 also one error: the lower wins
    assert DT.fit_cut([(1.0, False), (2.0, False)]) is None
    pts3 = [(float(k), k >= 50, f"co{k // 2}") for k in range(100)]
    err, n = DT.out_of_fold_error(pts3)
    assert n == 100 and err <= 4 and DT.rule_usable(err, n)
    assert not DT.rule_usable(11, 100) and DT.rule_usable(10, 100) and not DT.rule_usable(0, 0)
    assert len({DT.company_fold("co7") for _ in range(3)}) == 1


def test_out_of_fold_never_trains_on_the_fold_it_scores():
    a, b = next((x, y) for x in ("a", "c", "e", "g") for y in ("b", "d", "f", "h") if DT.company_fold(x) != DT.company_fold(y))
    pts = [(1.0, False, a), (2.0, False, a), (9.0, True, b)]
    assert DT.out_of_fold_error(pts) == (0, 0)      # each scored fold would train on one company, one kind only
