"""D-199 (2026-12-22): step 5, the backtest: S11 on every verified, priced readout under $10 billion, both eras.
Pure; the script is audit/backtest_s11.py. The rules, fixed before any return of these events is read:

  EVENTS     correct (D-184's labels for 2017 to 2025, the queues' earliest yes for the extension and 2009 to
             2016), priced (D-180; D-197), under $10 billion at day -5 (D-180's share count; D-197's dollar-volume
             cut where it is usable); the readout window days -2 to +1 against XBI present and no split error.
  GATE       before any return is read: 2017 to 2025 events plus HISTORY_WORTH (0.88, D-186 RESULT) times the
             2009 to 2016 events must reach NEEDED (591, D-182 RESULT's best case), else the backtest does not
             run (it could not decide).
  BOOKS      S11 (D-181): each event's score is its prediction minus its phase rate (2017 to 2025: the frozen
             registration-only model; 2009 to 2016: its rolling-origin model, D-186), ranked WITHIN ITS ERA
             (the two models' scores are not on one scale); long the upper half, short the lower half,
             weighted by the distance of the rank from the middle (market_trading.rule_weights); the two eras'
             trades pooled into one long book and one short book.
  PRIMARY    the long book's weighted mean abnormal return minus the short book's (gross: the question is
             whether the market already knows, not what a desk nets). EDGE when its one-sided 95% lower bound,
             from BOOT_REPS resamples of the events within each era (weights kept), is above 0; else NOT SHOWN.
  BESIDE     the luck line (LUCK_SHUFFLES shuffles of the scores within each era: its 95th percentile and the
             share at or above the actual); each era alone; after costs and a 10% borrow (market_trading); the
             included events' label mix. None of these changes the verdict.
"""
from __future__ import annotations

from typing import NamedTuple, Sequence

import numpy as np

from trial_pos.services import market_trading as T

ERA_HISTORY, ERA_RECENT = "2009 to 2016", "2017 to 2025"
ERAS = (ERA_RECENT, ERA_HISTORY)
NEEDED = 591                  # D-182 RESULT: correct events S11 needs at the best case
HISTORY_WORTH = 0.88          # D-186 RESULT: a 2009 to 2016 event counts this much
LEG = (-2, 1)                 # D-181: days -2 to +1 against XBI
LEVEL = 0.95                  # D-181: one-sided
BOOT_REPS = 10_000
LUCK_SHUFFLES = 1_000
SEED = 20261222
EDGE, NOT_SHOWN = "EDGE", "NOT SHOWN"


class Trade(NamedTuple):
    era: str
    key: str            # the NCT number
    score: float        # prediction minus phase rate
    ret: float          # abnormal return, days -2 to +1


def worth_count(n_recent: int, n_history: int, worth: float = HISTORY_WORTH) -> float:
    return n_recent + worth * n_history


def decidable(n_recent: int, n_history: int, needed: float = NEEDED, worth: float = HISTORY_WORTH) -> bool:
    """GATE: True when the events are worth at least the best case's need."""
    return worth_count(n_recent, n_history, worth) >= needed


def era_books(trades: Sequence[Trade], scores: Sequence[float] = None) -> tuple:
    """BOOKS: (long weights, short weights) aligned with trades; ranks within each era. `scores` replaces the
    trades' own (the luck line's shuffles)."""
    n = len(trades)
    s = np.asarray([t.score for t in trades] if scores is None else scores, dtype=float)
    wl, ws = np.zeros(n), np.zeros(n)
    for era in sorted({t.era for t in trades}):
        idx = [i for i, t in enumerate(trades) if t.era == era]
        q = T.rank_fractions([s[i] for i in idx], [trades[i].key for i in idx])
        sub = s[idx]
        wl[idx] = T.rule_weights(T.R_UPPER, q, sub, sub)
        ws[idx] = T.rule_weights(T.R_LOWER, q, sub, sub)
    return wl, ws


def spread(ret: np.ndarray, wl: np.ndarray, ws: np.ndarray) -> float:
    """PRIMARY's statistic: the long book's weighted mean minus the short book's (nan if a book is empty)."""
    return T.weighted_mean(ret, wl) - T.weighted_mean(ret, ws)


def stratified_indices(groups: Sequence[np.ndarray], rng) -> np.ndarray:
    """One resample: each era's events drawn with replacement, as many as it holds."""
    return np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups if len(g)])


def bootstrap_lower(trades: Sequence[Trade], wl: np.ndarray, ws: np.ndarray, reps: int = BOOT_REPS,
                    seed: int = SEED, level: float = LEVEL) -> float:
    """One-sided lower bound: resample events with replacement within each era, weights kept."""
    ret = np.asarray([t.ret for t in trades], dtype=float)
    by = [np.asarray([i for i, t in enumerate(trades) if t.era == e]) for e in sorted({t.era for t in trades})]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(reps):
        i = stratified_indices(by, rng)
        v = spread(ret[i], wl[i], ws[i])
        if v == v:
            draws.append(v)
    return float(np.quantile(draws, 1 - level)) if draws else float("nan")


def luck_line(trades: Sequence[Trade], shuffles: int = LUCK_SHUFFLES, seed: int = SEED) -> np.ndarray:
    """The statistic with the scores shuffled among each era's trades (books rebuilt each time)."""
    ret = np.asarray([t.ret for t in trades], dtype=float)
    s = np.asarray([t.score for t in trades], dtype=float)
    eras = sorted({t.era for t in trades})
    idx = {e: np.asarray([i for i, t in enumerate(trades) if t.era == e]) for e in eras}
    rng = np.random.default_rng(seed + 1)
    out = []
    for _ in range(shuffles):
        sh = s.copy()
        for e in eras:
            sh[idx[e]] = rng.permutation(s[idx[e]])
        wl, ws = era_books(trades, sh)
        out.append(spread(ret, wl, ws))
    return np.asarray(out, dtype=float)


def verdict(lower: float) -> str:
    return EDGE if lower == lower and lower > 0 else NOT_SHOWN
