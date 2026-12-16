"""Tests for services/late_split.py (D-144, D-147). Temporary files; plain asserts."""
from __future__ import annotations

import csv
import tempfile
from datetime import date
from pathlib import Path

from trial_pos.services import late_split as LS
from trial_pos.services import run_inputs as I
from trial_pos.services import training_design as D
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET

LABEL = "endpoint_met_label"
# (nct, readout, start, label cell). A late-test label cell that is not an integer proves the
# loader never parses it; a late-training one must be parsed.
TRIALS = [("NCT1", "2015-06-01", "2013-01-01", "1"),      # train at both boundaries
          ("NCT2", "2018-06-01", "2017-03-01", "0"),      # served test, late TRAIN
          ("NCT3", "2022-06-01", "2020-05-01", "NOT-A-LABEL"),   # late test
          ("NCT4", "2021-01-01", "2019-01-01", "NOT-A-LABEL"),   # late straddler
          ("NCT5", "2016-01-01", "2014-01-01", "")]       # unlabelled: absent


def _write(path: Path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _files(d: Path):
    targets, fields, features = d / "t.csv", d / "f.csv", d / "x.csv"
    _write(targets, [I.NCT, I.READOUT, LABEL], [(n, r, lab) for n, r, _, lab in TRIALS])
    _write(fields, [I.NCT, I.START_COLUMN, I.START_TYPE_COLUMN],
           [(n, s, "ACTUAL") for n, _, s, _ in TRIALS])
    _write(features, [I.NCT, "phase"], [(n, "3") for n, _, _, _ in TRIALS])
    return targets, fields, features


def test_late_test_labels_are_never_parsed_and_late_training_labels_are():
    with tempfile.TemporaryDirectory() as tmp:
        data = LS.load_presence(*_files(Path(tmp)), LABEL, TARGET_ENDPOINT_MET)
    assert set(data.label) == {"NCT1", "NCT2", "NCT3", "NCT4"}, "an unlabelled trial was kept"
    assert data.label["NCT1"] == 1 and data.label["NCT2"] == 0
    assert data.label["NCT3"] is LS.UNREAD and data.label["NCT4"] is LS.UNREAD


def test_the_boundary_moves_the_sides():
    with tempfile.TemporaryDirectory() as tmp:
        files = _files(Path(tmp))
        late = LS.load_presence(*files, LABEL, TARGET_ENDPOINT_MET)
        served = LS.load_presence(*files, LABEL, TARGET_ENDPOINT_MET, boundary=D.SPLIT_BOUNDARY)
    assert late.label["NCT2"] == 0, "NCT2 read out before 2020: late training side"
    assert served.label["NCT2"] is LS.UNREAD, "NCT2 started in 2017: served TEST side, not read"
    assert served.label["NCT1"] == 1


def test_era_rules_ignore_small_eras_and_catch_a_swing_and_a_ratio():
    flat = {"2008-2010": (100, 10), "2011-2013": (100, 12), "<=2004": (5, 5)}
    sw, ratio = LS.era_rules(flat)
    assert sw is not None and sw < LS.ERA_SWING_MAX, "a 5-trial era must not set the swing"
    assert ratio is not None and ratio <= LS.ERA_RATIO_MAX
    assert LS.coverage_verdict(150, sw, ratio) == []
    steep = {"2008-2010": (100, 5), "2011-2013": (100, 15)}
    why = LS.coverage_verdict(150, *LS.era_rules(steep))
    assert any("times the lowest" in w for w in why), why
    wide = {"2008-2010": (100, 10), "2011-2013": (100, 50)}
    assert any("swings" in w for w in LS.coverage_verdict(150, *LS.era_rules(wide)))


def test_the_size_and_coverage_floors_trigger_and_leave_alone():
    assert LS.size_verdict(LS.MIN_LATE_TEST) == []
    assert LS.size_verdict(LS.MIN_LATE_TEST - 1)
    assert LS.coverage_verdict(LS.MIN_COVERED_TRAINING, None, None) == []
    assert LS.coverage_verdict(LS.MIN_COVERED_TRAINING - 1, None, None)


def test_era_shares_keep_era_probe_order_and_only_eras_with_trials():
    readout = {"a": date(2009, 1, 1), "b": date(2012, 1, 1), "c": date(2012, 5, 1), "d": None}
    out = LS.era_shares(["c", "a", "b", "d"], readout, lambda n: n == "b")
    assert list(out) == ["2008-2010", "2011-2013"]
    assert out["2011-2013"] == (2, 1) and out["2008-2010"] == (1, 0)


# ---- D-148: the shared helpers and 2d's verdict -------------------------------------------------
from trial_pos.services import sponsor_coverage as S  # noqa: E402


def _brier(v1v, v0v, vcv):
    return {(f, v): {lk: b for lk in LS.LOOKS} for f in ("logistic_l2", "shallow_boosting")
            for v, b in ((LS.V1, v1v), (LS.V0, v0v), (LS.VC, vcv))}


def _means(shift):
    return {(f, v, lk): (0.5 + shift if v == LS.V1 else 0.5) for f in ("logistic_l2", "shallow_boosting")
            for v in (LS.V0, LS.V1, LS.VC) for lk in LS.LOOKS}


def test_selection_adopts_only_a_feature_beating_both_v0_and_its_control():
    cov = {lk: 0.05 for lk in LS.LOOKS}
    ok, why = LS.selection_verdict(_brier(0.20, 0.21, 0.205), _means(0.0), cov, ("logistic_l2", "shallow_boosting"))
    assert ok and why == []
    ok, why = LS.selection_verdict(_brier(0.20, 0.21, 0.199), _means(0.0), cov, ("logistic_l2", "shallow_boosting"))
    assert not ok and all("coverage-only control" in w for w in why), "the control gained as much"
    ok, _ = LS.selection_verdict(_brier(0.21, 0.21, 0.22), _means(0.0), cov, ("logistic_l2", "shallow_boosting"))
    assert not ok, "a tie with V0 is not a win"


def test_the_mean_shift_limit_scales_with_coverage():
    assert abs(LS.mean_shift_limit(0.05) - 0.01) < 1e-12
    assert abs(LS.mean_shift_limit(0.25) - 0.05) < 1e-12
    b = _brier(0.20, 0.21, 0.205)
    ok, _ = LS.selection_verdict(b, _means(0.03), {lk: 0.25 for lk in LS.LOOKS}, ("logistic_l2",))
    assert ok, "0.03 is inside the limit at 25% covered"
    ok, why = LS.selection_verdict(b, _means(0.03), {lk: 0.05 for lk in LS.LOOKS}, ("logistic_l2",))
    assert not ok and any("mean prediction" in w for w in why), "and outside it at 5%"


def test_sponsor_public_needs_a_match_and_a_report_before_registration():
    mk = lambda status, cik: S.TrialMatch(status, cik, ("Acme",))  # noqa: E731
    matches = {"a": mk(S.MATCHED, "0000000123"), "b": mk(S.MATCHED, "0000000123"),
               "c": mk(S.UNMATCHED, ""), "d": mk(S.MATCHED, "0000000456")}
    periodic = {123: [date(2010, 1, 5)]}
    reg = {"a": date(2010, 1, 6), "b": date(2010, 1, 5), "c": date(2020, 1, 1), "d": date(2020, 1, 1)}
    v = LS.sponsor_public(["a", "b", "c", "d", "e"], matches, periodic, reg)
    assert v == {"a": "1", "b": "0", "c": "", "d": "0", "e": ""}, v
    assert [LS.control_of(x) for x in ("1", "0", "")] == ["0", "0", ""]


def test_periodic_dates_from_the_indexes_skip_overflowing_and_other_forms():
    import gzip
    head = ["Form Type   Company Name                                                  CIK         "
            "Date Filed  File Name", "-" * 141]
    row = lambda form, cik, d: f"{form:<12}{'ACME':<62}{cik:<12}{d:<12}edgar/data/{cik}/x.txt"  # noqa: E731
    lines = head + [row("10-K", 123, "2011-03-01"), row("8-K", 123, "2009-01-01"),
                    f"{'SCHEDULE 13G/A':<15}{'ACME':<59}{123:<12}{'2008-01-01':<12}edgar/x.txt",
                    row("10-Q", 999, "2005-01-01")]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "2011QTR1_form.gz"
        p.write_bytes(gzip.compress("\n".join(lines).encode()))
        files = [{"group": "sec_index", "label": "2011Q1", "path": p.name}]
        periodic, by_year, audit = LS.periodic_from_indexes(Path(tmp), files, {123})
    assert periodic == {123: [date(2011, 3, 1)]}, periodic
    assert audit["overflow"] == 1 and dict(by_year[2011]) == {"10-K": 1}


def test_one_index_pass_gives_every_group_and_an_empty_dict_for_silent_ciks():
    import gzip
    head = ["Form Type   Company Name                                                  CIK         "
            "Date Filed  File Name", "-" * 141]
    row = lambda form, cik, d: f"{form:<12}{'ACME':<62}{cik:<12}{d:<12}edgar/data/{cik}/x.txt"  # noqa: E731
    lines = head + [row("10-K", 1, "2011-03-01"), row("S-1", 1, "2010-01-04"),
                    row("NT 10-K", 1, "2011-04-01"), row("8-K", 1, "2011-05-01"),
                    row("SC 13G", 1, "2011-05-02"), row("10-Q", 2, "2011-05-01")]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "i.gz").write_bytes(gzip.compress("\n".join(lines).encode()))
        out, counts, _ = LS.filings_from_indexes(Path(tmp), [{"group": "sec_index", "label": "x",
                                                             "path": "i.gz"}], {1, 3})
    assert out[1] == {"periodic": [date(2011, 3, 1)], "financing": [date(2010, 1, 4)],
                      "distress": [date(2011, 4, 1)], "current": [date(2011, 5, 1)]}
    assert out[3] == {} and 2 not in out, "a wanted CIK with no filings is empty; others absent"
    assert counts[(2011, "periodic")] == 1, "the unwanted CIK's 10-Q is not counted"

