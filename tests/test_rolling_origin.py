"""D-186 (2026-12-20): step 2's rolling-origin rules (services/rolling_origin.py)."""
from __future__ import annotations

from datetime import date

import numpy as np

from trial_pos.services import rolling_origin as RO


def _set(n=400, edge=0.3, seed=1):
    rng = np.random.default_rng(seed)
    pr = np.full(n, 0.6)
    raw = np.clip(pr + rng.normal(0, 0.15, n), 0.01, 0.99)
    met = (rng.uniform(size=n) < np.clip(pr + edge * (raw - pr) / 0.15 * 0.1, 0, 1)).astype(float)
    return raw, pr, met, [f"N{i:05d}" for i in range(n)]


def test_the_origins_run_2008_to_2017_with_2017_the_reference():
    assert RO.ORIGINS[0] == 2008 and RO.ORIGINS[-1] == 2017 == RO.REFERENCE_ORIGIN
    assert RO.boundary(2012) == date(2012, 1, 1)


def test_an_outcome_known_during_the_year_is_scored_and_never_a_training_trial():
    known = {"A": date(2011, 12, 31), "B": date(2012, 1, 1), "C": date(2012, 12, 31), "D": date(2013, 1, 1),
             "E": None}
    assert RO.known_in_year(known, 2012) == ["B", "C"]
    assert RO.known_in_year(known, 2012, exclude={"C"}) == ["B"]
    assert not RO.in_year(None, 2012)


def test_the_separation_does_not_rest_on_input_order_and_follows_the_signal():
    raw, pr, met, ids = _set()
    s = RO.separation(raw, pr, met, ids)
    k = np.random.default_rng(3).permutation(len(raw))
    assert abs(RO.separation(raw[k], pr[k], met[k], [ids[i] for i in k]) - s) < 1e-12
    flat = RO.separation(raw, pr, np.full(len(raw), 0.6), ids)
    assert abs(flat) < 1e-12                      # no excess anywhere: no separation
    assert RO.separation([], [], [], []) != RO.separation([], [], [], [])   # nan


def test_the_bootstrap_interval_is_fixed_by_its_seed_and_brackets_the_point():
    raw, pr, met, ids = _set(n=300)
    a = RO.separation_interval(raw, pr, met, ids, reps=200)
    assert a == RO.separation_interval(raw, pr, met, ids, reps=200)
    s = RO.separation(raw, pr, met, ids)
    assert a[0] <= s <= a[1]


def test_worth_is_the_squared_ratio_and_the_verdict_follows_the_fixed_rule():
    assert abs(RO.worth(0.5) - 0.25) < 1e-12
    assert RO.verdict(0.8) == RO.FULL and RO.verdict(0.79) == RO.PARTIAL
    assert RO.verdict(0.5) == RO.QUARTER and RO.verdict(0.51) == RO.PARTIAL
    assert RO.verdict(float("nan")) == RO.UNREAD


def test_the_predictions_digest_ignores_row_order_and_sees_a_changed_value():
    rows = [dict(nct_id="N2", origin=2012, raw=0.5, phase_rate=0.6), dict(nct_id="N1", origin=2011, raw=0.4,
                                                                         phase_rate=0.6)]
    d = RO.predictions_digest(rows)
    assert d == RO.predictions_digest(list(reversed(rows)))
    rows[0]["raw"] = 0.5000001
    assert RO.predictions_digest(rows) != d


def test_the_books_rank_the_edge_over_the_phase_rate_not_the_raw_prediction():
    from trial_pos.services import market_size as MS
    from trial_pos.services import market_trading as T
    rng = np.random.default_rng(7)
    n = 400
    pr = np.where(rng.uniform(size=n) < 0.5, 0.45, 0.75)            # two phases, far apart
    raw = np.clip(pr + rng.normal(0, 0.1, n), 0.01, 0.99)
    met = (rng.uniform(size=n) < raw).astype(float)
    ids = [f"N{i:04d}" for i in range(n)]
    sp = next(x for x in T.SPLITS if x.key == RO.SPLIT)
    qq = T.rank_fractions(raw - pr, ids)
    wl, ws = (T.rule_weights(r, qq, raw, raw - pr) for r in (sp.long, sp.short))
    want = MS.split_ceiling_vs_phase(False, wl, ws, met, pr, 1.0)
    assert abs(RO.separation(raw, pr, met, ids) - want) < 1e-12
    q_raw = T.rank_fractions(raw, ids)
    wl2, ws2 = (T.rule_weights(r, q_raw, raw, raw - pr) for r in (sp.long, sp.short))
    assert abs(MS.split_ceiling_vs_phase(False, wl2, ws2, met, pr, 1.0) - want) > 1e-6   # the case tells them apart
