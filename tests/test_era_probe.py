"""D-126: the era probe's buckets, rates and coverage."""
from __future__ import annotations

from datetime import date, timedelta

from trial_pos.services import era_probe as E


def test_registration_buckets_follow_the_fdaaa_grace_and_the_one_year_line():
    s = date(2010, 1, 1)
    assert E.registration_bucket(s - timedelta(days=30), s) == E.BUCKET_PROSPECTIVE
    assert E.registration_bucket(s + timedelta(days=21), s) == E.BUCKET_PROSPECTIVE
    assert E.registration_bucket(s + timedelta(days=22), s) == E.BUCKET_DURING
    assert E.registration_bucket(s + timedelta(days=365), s) == E.BUCKET_DURING
    assert E.registration_bucket(s + timedelta(days=366), s) == E.BUCKET_LATE
    assert E.registration_bucket(None, s) == E.registration_bucket(s, None) == E.BUCKET_UNKNOWN


def test_duration_buckets_cover_every_case_once():
    s = date(2010, 1, 1)
    assert E.duration_bucket(s, date(2011, 1, 1)) == "0-2y"
    assert E.duration_bucket(s, date(2013, 1, 1)) == "2-4y"
    assert E.duration_bucket(s, date(2017, 1, 1)) == "6y+"
    assert E.duration_bucket(None, s) == "unknown"
    assert set(E.duration_labels()) == {"0-2y", "2-4y", "4-6y", "6y+", "unknown"}


def test_rates_count_only_labelled_trials():
    got = E.rates(["A", "B", "C"], {"A": 1, "B": 0}, lambda n: "g")
    assert got == {"g": (2, 1)}


def test_coverage_and_swings():
    rows = {"A": {"f": "1", "g": "1"}, "B": {"f": "", "g": "1"}, "C": {"f": "1", "g": "1"}}
    year = {"A": 2005, "B": 2005, "C": 2018}.get
    cov = E.coverage_by_year(rows, ["A", "B", "C", "Z"], year, ["f", "g"])
    assert cov == {"f": {2005: 0.5, 2018: 1.0}, "g": {2005: 1.0, 2018: 1.0}}
    assert [r[0] for r in E.largest_swings(cov, 2)] == ["f", "g"]


def test_year_bins_follow_the_registration_milestones():
    assert E.bin_labels() == ("<=2004", "2005-2007", "2008-2010", "2011-2013", "2014-2016",
                              "2017+")
    assert [E.year_bin(y) for y in (1999, 2004, 2005, 2007, 2008, 2016, 2017, 2021)] == [
        "<=2004", "<=2004", "2005-2007", "2005-2007", "2008-2010", "2014-2016", "2017+",
        "2017+"]
    assert E.year_bin(None) is None


def test_era_dependent_features_follow_the_swing_rule():
    cov = {"arms": {"a": 0.43, "b": 1.0}, "phase": {"a": 0.98, "b": 1.0},
           "edge": {"a": 0.5, "b": 0.8}, "empty": {}}
    assert E.era_dependent(cov) == ["arms", "edge"]          # 0.57 and exactly 0.30


def test_feature_set_adoption_needs_both_looks_and_the_overshoot_rule_is_by_size():
    today = {"valid": 0.23, "early": 0.28}
    assert E.adopt_feature_set(today, {"valid": 0.22, "early": 0.27}) is True
    assert E.adopt_feature_set(today, {"valid": 0.22, "early": 0.29}) is False
    assert E.adopt_feature_set(today, {"valid": 0.22}) is None
    assert E.overshoot_halved(0.16, 0.08) and E.overshoot_halved(0.16, -0.05)
    assert not E.overshoot_halved(0.16, 0.09)
