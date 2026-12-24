"""D-199 (2026-12-22): the S11 backtest (services/market_backtest.py)."""
from __future__ import annotations

import numpy as np

from trial_pos.services import market_backtest as B


def _trades(n, edge, seed=3):
    rng = np.random.default_rng(seed)
    out = []
    for era, off in ((B.ERA_RECENT, 0.0), (B.ERA_HISTORY, 5.0)):            # history scores on another scale
        for k in range(n):
            s = rng.normal()
            out.append(B.Trade(era, f"{era[:4]}{k:04d}", s + off, edge * s + rng.normal() * 0.5))
    return out


def test_the_gate_counts_history_at_its_worth():
    assert B.worth_count(400, 100) == 488.0
    assert B.decidable(450, 161) and not B.decidable(450, 160)               # 450 + 140.8 = 590.8 < 591
    assert B.decidable(591, 0) and not B.decidable(590, 0)


def test_books_are_ranked_within_each_era_and_balanced():
    t = _trades(40, 0.0)
    wl, ws = B.era_books(t)
    for era in B.ERAS:
        i = [k for k, x in enumerate(t) if x.era == era]
        assert (wl[i] > 0).sum() == 20 and (ws[i] > 0).sum() == 20       # each era has its own halves
        assert np.isclose(wl[i].sum(), ws[i].sum())
    assert not np.any((wl > 0) & (ws > 0))
    top = max(range(len(t)), key=lambda k: t[k].score)
    assert t[top].era == B.ERA_HISTORY and wl[top] > 0                       # pooled ranking would put all history long


def test_a_real_edge_is_found_and_none_is_not():
    good = _trades(150, 0.4)
    wl, ws = B.era_books(good)
    lo = B.bootstrap_lower(good, wl, ws, reps=500)
    assert B.spread(np.asarray([x.ret for x in good]), wl, ws) > lo > 0 and B.verdict(lo) == B.EDGE
    null = _trades(150, 0.0, seed=8)
    wl0, ws0 = B.era_books(null)
    assert B.verdict(B.bootstrap_lower(null, wl0, ws0, reps=500)) == B.NOT_SHOWN
    assert B.verdict(float("nan")) == B.NOT_SHOWN


def test_the_luck_line_sits_near_zero_and_below_a_real_edge():
    good = _trades(150, 0.4)
    wl, ws = B.era_books(good)
    actual = B.spread(np.asarray([x.ret for x in good]), wl, ws)
    luck = B.luck_line(good, shuffles=200)
    assert abs(float(np.mean(luck))) < 0.05 and np.quantile(luck, 0.95) < actual
    assert np.array_equal(luck, B.luck_line(good, shuffles=200))           # seeded


def test_the_bootstrap_keeps_eras_apart():
    t = [B.Trade(B.ERA_RECENT, f"r{k}", float(k), 1.0 if k >= 5 else -1.0) for k in range(10)] + \
        [B.Trade(B.ERA_HISTORY, "h0", 0.0, 0.0), B.Trade(B.ERA_HISTORY, "h1", 1.0, 0.0)]
    wl, ws = B.era_books(t)
    lo = B.bootstrap_lower(t, wl, ws, reps=300)
    assert lo == lo                                    # never a resample with an era's book empty or missing


def test_each_resample_keeps_every_era_its_size():
    g = [np.arange(0, 7), np.arange(7, 10)]
    rng = np.random.default_rng(1)
    for _ in range(50):
        i = B.stratified_indices(g, rng)
        assert len(i) == 10 and (i < 7).sum() == 7 and (i >= 7).sum() == 3
