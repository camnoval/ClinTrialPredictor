"""D-204: part (1)'s rules (services/population_mismatch.py) and the weighted fit (modeling.fit)."""
from __future__ import annotations

import math
import random
from datetime import date

import numpy as np

from trial_pos.services import modeling as M
from trial_pos.services import population_mismatch as P
from trial_pos.services.trial_features import GROUP_DESIGN, KIND_CATEGORY, KIND_NUMERIC, FeatureSpec

SPECS = (FeatureSpec("x", GROUP_DESIGN, KIND_NUMERIC, (("studies", "phase"),), ""),
         FeatureSpec("c", GROUP_DESIGN, KIND_CATEGORY, (("studies", "phase"),), ""))
L, O = "link", "outcome"


def _rows(n, seed):
    rng = random.Random(seed)
    rows, y = [], []
    for _ in range(n):
        x = rng.gauss(0, 1)
        rows.append({"x": f"{x:.4f}", "c": rng.choice(["a", "b"])})
        y.append(int(rng.random() < 1 / (1 + math.exp(-2 * x))))
    return rows, np.array(y)


def test_a_fit_without_weights_is_unchanged_and_weights_change_it():
    rows, y = _rows(800, 1)
    test_rows, _ = _rows(200, 2)
    for fam in M.FAMILIES:
        base = M.predict(M.fit(fam, SPECS, rows, y), test_rows)
        ones = M.predict(M.fit(fam, SPECS, rows, y, weights=np.ones(len(y))), test_rows)
        assert np.allclose(base, ones, atol=1e-12), fam          # unit weights: the same fit
        w = np.where(np.array([r["c"] == "a" for r in rows]), 5.0, 0.2)
        assert not np.allclose(base, M.predict(M.fit(fam, SPECS, rows, y, weights=w), test_rows)), fam
    for bad in (np.ones(len(y) - 1), np.r_[np.ones(len(y) - 1), 0.0], np.r_[np.ones(len(y) - 1), np.nan]):
        try:
            M.fit(M.FAMILY_LOGISTIC, SPECS, rows, y, weights=bad)
            raise AssertionError("a bad weight vector was accepted")
        except ValueError:
            pass


def test_outcomes_are_met_missed_or_unclear_only():
    assert (P.decided("Met"), P.decided(" missed"), P.decided("unclear")) == (1, 0, None)
    for bad in ("", "positive", "no"):
        try:
            P.decided(bad)
            raise AssertionError(f"{bad!r} accepted")
        except ValueError:
            pass


def _r(n, pos, link, out="", order=1, day="2015-03-01", key=None):
    return {"nct_id": n, "trial_in_order": str(order), "queue_position": str(pos), "row": str(pos),
            L: link, O: out, "release_date": day, "key": key or f"{n}-{pos}"}


def test_the_first_yes_in_queue_order_wins_and_rule_breaks_are_reported():
    rows = [_r("A", 2, "yes", "missed"), _r("A", 1, "no", "unclear"), _r("B", 1, "yes", "met", order=2),
            _r("C", 1, "no", "unclear", order=3), _r("C", 2, "", "", order=3)]
    out, problems = P.first_yes(list(reversed(rows)), L, O)        # input order must not matter
    assert set(out) == {"A", "B"} and out["A"].outcome == "missed" and out["A"].day == date(2015, 3, 1)
    assert problems == []
    bad = rows + [_r("B", 2, "no", "unclear", order=2), _r("D", 1, "", "", order=4), _r("D", 2, "yes", "met", order=4),
                  _r("E", 1, "maybe", "", order=5)]
    _out, problems = P.first_yes(bad, L, O)
    why = sorted(w for _k, w in problems)
    assert len(why) == 3 and any("after the trial's first yes" in w for w in why) and \
        any("blank row" in w for w in why) and any("'maybe'" in w for w in why)


def test_only_decided_outcomes_released_before_2017_train():
    out = {"A": P.Outcome("met", date(2016, 12, 31), "a"), "B": P.Outcome("missed", date(2017, 1, 1), "b"),
           "C": P.Outcome("unclear", date(2014, 1, 1), "c"), "D": P.Outcome("missed", None, "d"),
           "E": P.Outcome("missed", date(2012, 5, 5), "e")}
    assert P.training_outcomes(out) == {"A": 1, "E": 0}


def test_event_weights_are_odds_clipped_and_mean_one():
    p = np.r_[np.full(99, 0.1), 0.999999]
    w = P.event_weights(p)
    assert abs(w.mean() - 1) < 1e-12 and np.all(w > 0)
    assert w[-1] / w[0] < 2                                       # the extreme trial is clipped, not 1e5 times
    w2 = P.event_weights(np.array([0.2, 0.5, 0.8]), clip_q=1.0)
    assert np.allclose(w2 / w2[1], [0.25, 1.0, 4.0])              # unclipped: the odds


def test_company_folds_keep_each_company_whole_balance_and_are_deterministic():
    ids = [f"N{i:03d}" for i in range(200)]
    group = {n: f"co{i % 37}" for i, n in enumerate(ids)}
    group.pop("N000")                                            # no company: its own
    f1 = P.company_folds(ids, group)
    f2 = P.company_folds(list(reversed(ids)), dict(reversed(list(group.items()))))
    assert f1 == f2
    for g in set(group.values()):
        assert len({f1[n] for n in ids if group.get(n) == g}) == 1
    sizes = [sum(1 for n in ids if f1[n] == k) for k in range(P.FOLDS)]
    assert max(sizes) - min(sizes) <= 6 and sum(sizes) == 200
    assert P.company_folds(ids, group, seed="other") != f1


def _events(n=300, seed=5):
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < 0.75).astype(float)
    noise = rng.standard_normal(n)
    weak = 0.4 * y + noise
    strong = 1.5 * y + noise
    ids = [f"E{i}" for i in range(n)]
    groups = [f"co{i % 90}" for i in range(n)]
    return y, weak, strong, ids, groups


def test_the_paired_gain_finds_a_planted_better_model_and_not_a_copy():
    y, weak, strong, ids, groups = _events()
    pr = np.full(len(y), 0.75)
    sig = lambda s: 1 / (1 + np.exp(-s))                         # noqa: E731
    g = P.paired_gain(sig(weak), sig(strong), pr, y, ids, groups, reps=300)
    assert g.gain > 0 and g.lower > 0 and g.auc_gain > 0 and P.verdict(g) == P.ADOPTED
    same = P.paired_gain(sig(weak), sig(weak), pr, y, ids, groups, reps=300)
    assert same.gain == 0 and same.lower == 0 and P.verdict(same) == P.NOT_ADOPTED   # a copy is not a gain
    worse = P.paired_gain(sig(strong), sig(weak), pr, y, ids, groups, reps=300)
    assert worse.lower < 0 and P.verdict(worse) == P.NOT_ADOPTED
    again = P.paired_gain(sig(weak), sig(strong), pr, y, ids, groups, reps=300)
    assert again == g                                            # seed-stable
    assert g.companies == 90 and g.n == len(y)


def test_the_verdict_needs_both_the_lower_bound_and_no_auroc_loss():
    base = P.Gain(100, 50, 0.2, 0.25, 0.05, 0.01, 0.65, 0.66, 0.01, -0.01)
    assert P.verdict(base) == P.ADOPTED
    assert P.verdict(base._replace(lower=0.0)) == P.NOT_ADOPTED
    assert P.verdict(base._replace(auc_gain=-0.001)) == P.NOT_ADOPTED


def test_the_training_side_choice_needs_a_gain_over_the_frozen_recipe():
    cv = {P.C0: (0.20, 0.65), P.C1: (0.22, 0.66), P.C2: (0.21, 0.67)}
    assert P.choose(cv) == P.C1
    assert P.choose({**cv, P.C2: (0.22, 0.70)}) == P.C1          # a tie goes to the first in order
    assert P.choose({**cv, P.C1: (0.19, 0.70), P.C2: (0.18, 0.70)}) is None
    assert P.choose({**cv, P.C1: (0.25, 0.64), P.C2: (0.19, 0.70)}) is None   # the better one loses AUROC
    assert P.choose({**cv, P.C1: (float("nan"), 0.7)}) == P.C2


def test_an_event_on_the_training_side_is_found():
    assert P.overlap(["A", "B", "C"], ["C", "D"]) == ["C"] and P.overlap(["A"], ["D"]) == []
