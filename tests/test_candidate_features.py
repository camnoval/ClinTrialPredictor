"""Tests for candidate_features (D-81). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from trial_pos.services import candidate_features as C
from trial_pos.services.trial_features import laplace_share

ROOT = Path(__file__).resolve().parent.parent
D1, D2, D3, REG = date(2010, 1, 1), date(2011, 6, 1), date(2012, 3, 1), date(2013, 1, 1)
LAG = timedelta(days=C.STATUS_UPDATE_DAYS)


# ---- A: closures -----------------------------------------------------------------------------
def test_a_stop_counts_from_its_actual_date_plus_the_update_deadline():
    c = C.closure("TERMINATED", D1, "ACTUAL", None, None, D3, "slow enrollment")
    assert c == C.Closure(D1 + LAG, True, C.REASON_ACCRUAL)
    p = C.closure("Completed", None, "ANTICIPATED", D2, "Actual", D3, None)
    assert p == C.Closure(D2 + LAG, False, C.REASON_OTHER)


def test_a_stop_without_an_actual_date_counts_from_the_last_public_update():
    c = C.closure("WITHDRAWN", D1, "ANTICIPATED", None, None, D3, "funding not obtained")
    assert c == C.Closure(D3, True, C.REASON_BUSINESS)
    assert C.closure("WITHDRAWN", None, None, None, None, None, "x") is None


def test_trials_still_running_have_no_closure():
    for s in ("RECRUITING", "ACTIVE_NOT_RECRUITING", "UNKNOWN", "", None):
        assert C.closure(s, D1, "ACTUAL", D1, "ACTUAL", D3, None) is None


def test_stop_reasons_take_the_first_matching_class():
    assert C.stop_reason("Futility at interim analysis") == C.REASON_EFFICACY_SAFETY
    assert C.stop_reason("Sponsor decision (business reasons)") == C.REASON_BUSINESS
    assert C.stop_reason("low accrual") == C.REASON_ACCRUAL
    assert C.stop_reason("") == C.REASON_OTHER


def test_prefix_history_counts_strictly_before_and_removes_the_own_event():
    h = C.PrefixHistory([("s", D1, True), ("s", D2, False), ("s", REG, True), ("t", D1, True)])
    assert h.counts("s", REG) == (2, 1)
    assert h.counts("s", D2) == (1, 1)
    assert h.counts("s", REG, own=(D1, True)) == (1, 0)
    assert h.counts("s", REG, own=(REG, True)) == (2, 1)          # own event not before
    assert h.share("s", REG) == laplace_share(1, 2)
    assert h.share("missing", REG) is None and h.counts("s", D1) == (0, 0)


def test_median_and_largest_share_read_sites_and_name_keys_as_designed():
    h = C.PrefixHistory([("a", D1, True), ("b", D1, False), ("b", D2, False),
                         ("k1", D1, True), ("k2", D1, True), ("k2", D2, False)])
    assert C.median_share(h, ["a", "b", "none"], REG) == (
        laplace_share(1, 1) + laplace_share(0, 2)) / 2
    assert C.largest_share(h, ["k1", "k2"], REG) == laplace_share(1, 2)
    assert C.median_share(h, ["none"], REG) is None and C.largest_share(h, [], REG) is None
    assert C.median_share(h, ["a"], None) is None


# ---- C, G: text -----------------------------------------------------------------------------
def test_title_flags_read_both_titles_and_keep_bioequivalence_apart():
    t = C.title_features("A Bioequivalence Study", "Pharmacokinetics in Healthy Volunteers")
    assert t["title_bioequivalence"] and t["title_pharmacokinetic"]
    assert not t["title_equivalence"]
    n = C.title_features("Non-Inferiority of X in Relapsed Myeloma", None)
    assert n["title_non_inferiority"] and n["title_refractory"] and not n["title_pilot"]
    assert set(C.title_features("", None).values()) == {None}
    assert not C.title_features("A Speaking Trial", "")["title_pharmacokinetic"]


def test_eligibility_detail_splits_inclusion_from_exclusion():
    text = ("Inclusion Criteria:\n- adults\n- ECOG 0-1\n- ALT <= 2.5 x ULN\n"
            "Exclusion Criteria:\n- prior chemotherapy\n- pregnancy\n- creatinine > 1.5 mg/dL")
    e = C.eligibility_detail(text)
    assert (e["n_inclusion_items"], e["n_exclusion_items"]) == (3, 3)
    assert e["performance_status_required"] and e["prior_therapy_condition"]
    assert e["n_lab_thresholds"] == 2
    only = C.eligibility_detail("- adults\n- no pregnancy")
    assert only["n_inclusion_items"] == 2 and only["n_exclusion_items"] is None
    assert set(C.eligibility_detail(None).values()) == {None}


# ---- D, F: registry timing ------------------------------------------------------------------
def test_pace_reads_only_earlier_trials_inside_the_lookback_and_never_its_own():
    tl = C.DrugTimeline([("k", D1, "N1", "sp1", {"C04"}), ("k", D2, "N2", "sp2", {"C04", "C08"}),
                         ("k", REG, "N3", "sp3", {"C01"}), ("j", D3, "N4", "sp4", {"C02"})])
    p = tl.pace(["k"], REG, "N3", lookback_years=3)
    assert p == {"drug_days_since_previous_trial": (REG - D2).days, "drug_prior_sponsors": 2,
                 "drug_prior_disease_categories": 2}
    short = tl.pace(["k"], REG, "N3", lookback_years=1)
    assert short["drug_prior_sponsors"] == 0 and short["drug_days_since_previous_trial"] is None
    assert tl.pace([], REG, "N3", 3)["drug_prior_sponsors"] is None


def test_site_competition_counts_the_window_before_registration_only():
    idx = C.DatedIndex([(("s1", "C04"), date(2012, 2, 1)), (("s1", "C04"), date(2012, 12, 31)),
                        (("s1", "C04"), REG), (("s1", "C04"), date(2011, 6, 1)),
                        (("s2", "C04"), date(2012, 6, 1))])
    assert C.site_competition(idx, ["s1", "s2"], ["C04"], REG) == (2 + 1) / 2
    assert C.site_competition(idx, ["s1"], [], REG) is None


def test_familiarity_is_the_share_of_sites_used_before_by_the_same_sponsor():
    idx = C.DatedIndex([(("sp", "s1"), D2), (("other", "s2"), D2), (("sp", "s3"), REG)])
    assert C.sponsor_familiarity(idx, "sp", ["s1", "s2", "s3"], REG, 3) == 1 / 3
    assert C.sponsor_familiarity(idx, "", ["s1"], REG, 3) is None
    assert C.ratio("2", "8") == 0.25 and C.ratio("", "8") is None and C.ratio("1", "0") is None


# ---- specs and the rule ---------------------------------------------------------------------
def test_every_group_has_specs_with_unique_names():
    names = [s.name for s in C.candidate_specs()]
    assert len(names) == len(set(names))
    assert all(C.specs_of(g) for g in C.CANDIDATE_GROUPS)
    try:
        C.specs_of("not a group")
    except ValueError:
        return
    raise AssertionError("an unknown group was accepted")


def test_the_screen_rule_needs_the_interval_below_zero_and_the_early_slice_agreeing():
    base = 0.95
    assert C.screen_level(1, base) == base
    assert abs(C.screen_level(len(C.CANDIDATE_GROUPS), base)
               - (1 - (1 - base) / len(C.CANDIDATE_GROUPS))) < 1e-12
    assert C.passes_screen((-0.002, -0.0001), -0.001) is True
    assert C.passes_screen((-0.002, 0.0001), -0.001) is False
    assert C.passes_screen((-0.002, -0.0001), 0.0003) is False
    assert C.passes_screen((-0.002, -0.0001), None) is None
    assert C.passes_screen((float("nan"), -0.1), -0.1) is None


_SNIPPET = """
from datetime import date
from trial_pos.services import candidate_features as C
h = C.PrefixHistory([(f"s{i % 7}", date(2000 + i % 20, 1 + i % 12, 1), i % 3 == 0)
                     for i in range(300)])
print([C.median_share(h, {f"s{j}" for j in range(7)}, date(2015, 1, 1))])
tl = C.DrugTimeline([(f"k{i % 5}", date(2000 + i % 20, 1, 1), f"N{i}", f"sp{i % 9}",
                      {f"C{i % 4:02d}"}) for i in range(200)])
print([tl.pace({f"k{j}" for j in range(5)}, date(2012, 1, 1), "N0", 3)])
"""


def test_the_candidates_are_the_same_under_every_hash_seed():
    outs = set()
    for seed in ("0", "1", "99"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
        outs.add(subprocess.run([sys.executable, "-c", _SNIPPET], env=env, check=True,
                                capture_output=True, text=True).stdout)
    assert len(outs) == 1
