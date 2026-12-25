"""D-208 (2026-12-24): the daily event study for registry and filing events. Pure; audit/registry_events.py runs it.
Rules fixed before any return is read.

RETURNS. Entry at the close of the last trading day on or before day 0 (within ENTRY_NEAR_DAYS), or LAG days later for
the delayed-entry look; a window of k trading days returns the stock's change minus XBI's over the same days. If the
stock's series ends inside the window and the series ended before the discovery cutoff, the name VANISHED: the worst
case, -100% for a long and 0 for a short (D-207's rule). A window that would read a price after the cutoff is not read.

THE CONTROL FOR EVERYTHING ELSE. Each event is set against PLACEBOS: the same stock entered on random trading days
within PLACEBO_SPAN_DAYS of day 0, never within GAP_TRADING_DAYS of another event OF THE SAME KIND at that company (avoiding
every kind would make placebos cleaner than random days and flatter any event near another; the audit's isolated subset
tests overlap instead). Same stock, same weeks: size, sector, momentum, the stock's own drift and its readout calendar
are held fixed. An event's NET return is its
trade return minus the mean trade return of its placebos.

A CELL is (kind, subset, window). Its statistics: the mean net return; a 95% interval resampling companies (events of
one company move together); the mean with the TOP_K companies of largest total |net| removed; the raw trade return
after COSTS (a round trip, and borrow on shorts). THE LUCK LINE covers the whole family: each resample swaps every
event's return for one of its own placebos (net against the rest) and takes the largest |t| over ALL cells; a cell's
family p is the share of resamples reaching its |t|. Discovery reports; nothing here is a verdict.
"""
from __future__ import annotations

import bisect
import math
from datetime import date, timedelta
from typing import Dict, List, Mapping, NamedTuple, Optional, Sequence

import numpy as np

WINDOWS = (5, 20, 60, 120)          # trading days; 120 for the slow accrual "lazy prices" found
PRE_WINDOW = 20                     # the 20 trading days up to day 0: does the registry lead or lag the price?
ENTRY_NEAR_DAYS = 5
LAG = 1                             # the delayed-entry look: in at the next day's close
PLACEBOS = 100
PLACEBO_SPAN_DAYS = 60
GAP_TRADING_DAYS = 5
MIN_PLACEBOS = 20
MIN_CELL = 10
TOP_K = 3
REPS = 2000
LUCK_REPS = 500
ROUND_TRIP = 0.01                   # 0.5% a trade each way for small caps (the opener's floor)
BORROW_A_YEAR = 0.20                # shorts: a mid case of D-199's 0% to 30%
SEED = 20261224
VANISHED, BEYOND, OK = "vanished", "beyond", "ok"


class Series(NamedTuple):
    days: List[date]
    close: np.ndarray
    bench: np.ndarray
    ended: bool                     # the series stops before the cutoff: a name that vanished


def make_series(closes: Mapping[date, float], bench: Mapping[date, float], cutoff: date, near: int = ENTRY_NEAR_DAYS) -> Optional[Series]:
    """Daily closes (nothing after `cutoff` kept) with the benchmark's close on or just before each day."""
    days = sorted(d for d, c in closes.items() if c and d <= cutoff)
    if len(days) < 2:
        return None
    bdays = sorted(d for d, c in bench.items() if c and d <= cutoff)
    keep, b = [], []
    for d in days:
        i = bisect.bisect_right(bdays, d) - 1
        if i >= 0 and (d - bdays[i]).days <= near:
            keep.append(d)
            b.append(bench[bdays[i]])
    if len(keep) < 2:
        return None
    return Series(keep, np.array([closes[d] for d in keep], float), np.array(b, float), keep[-1] < cutoff - timedelta(days=10))


def entry_index(s: Series, day0: date, lag: int = 0) -> Optional[int]:
    i = bisect.bisect_right(s.days, day0) - 1
    if i < 0 or (day0 - s.days[i]).days > ENTRY_NEAR_DAYS:
        return None
    i += lag
    return i if i < len(s.days) else None


def window(s: Series, i: int, k: int) -> tuple:
    """(abnormal return or None, status) from index i over k trading days."""
    j = i + k
    if j >= len(s.days):
        return None, (VANISHED if s.ended else BEYOND)
    return float(s.close[j] / s.close[i] - 1 - (s.bench[j] / s.bench[i] - 1)), OK


def pre(s: Series, i: int, k: int = PRE_WINDOW) -> Optional[float]:
    j = i - k
    if j < 0:
        return None
    return float(s.close[i] / s.close[j] - 1 - (s.bench[i] / s.bench[j] - 1))


def trade(value: Optional[float], status: str, direction: int) -> Optional[float]:
    if status == VANISHED:
        return -1.0 if direction > 0 else 0.0
    if status != OK or value is None:
        return None
    return direction * value


def cost(k: int, direction: int) -> float:
    return ROUND_TRIP + (BORROW_A_YEAR * k / 252 if direction < 0 else 0.0)


def placebo_entries(s: Series, day0: date, blocked: Sequence[int], rng: np.random.Generator, n: int = PLACEBOS) -> np.ndarray:
    """Entry indices of n placebo days (with replacement) within PLACEBO_SPAN_DAYS of day0, none within
    GAP_TRADING_DAYS of a blocked index (every event of the company)."""
    lo = bisect.bisect_left(s.days, day0 - timedelta(days=PLACEBO_SPAN_DAYS))
    hi = bisect.bisect_right(s.days, day0 + timedelta(days=PLACEBO_SPAN_DAYS))
    ok = np.ones(max(hi - lo, 0), bool)
    for b in blocked:
        a, z = max(b - GAP_TRADING_DAYS - lo, 0), min(b + GAP_TRADING_DAYS + 1 - lo, hi - lo)
        if a < z:
            ok[a:z] = False
    cand = np.arange(lo, hi)[ok]
    if len(cand) == 0:
        return cand
    return rng.choice(cand, size=n, replace=True)


def event_values(s: Series, i: int, placebo: np.ndarray, k: int, direction: int) -> tuple:
    """(event trade return, its placebos' trade returns as an array, status) for one window."""
    v, st = window(s, i, k)
    t = trade(v, st, direction)
    ps = []
    for p in placebo:
        pv, pst = window(s, int(p), k)
        pt = trade(pv, pst, direction)
        if pt is not None:
            ps.append(pt)
    return t, np.array(ps, float), st


def cluster_interval(values: np.ndarray, groups: Sequence, reps: int = REPS, seed: int = SEED, level: float = 0.95) -> tuple:
    """A percentile interval for the mean, resampling groups (companies) with replacement."""
    values = np.asarray(values, float)
    keys = sorted(set(groups))
    if len(keys) < 2:
        return float("nan"), float("nan")
    idx = {k: np.array([i for i, g in enumerate(groups) if g == k]) for k in keys}
    sums = np.array([values[idx[k]].sum() for k in keys])
    cnts = np.array([len(idx[k]) for k in keys])
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(reps, len(keys)))
    means = sums[pick].sum(1) / cnts[pick].sum(1)
    a = (1 - level) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def without_top(values: np.ndarray, groups: Sequence, k: int = TOP_K) -> float:
    tot: Dict = {}
    for v, g in zip(values, groups):
        tot[g] = tot.get(g, 0.0) + abs(v)
    drop = set(sorted(tot, key=lambda g: (-tot[g], str(g)))[:k])
    kept = [v for v, g in zip(values, groups) if g not in drop]
    return float(np.mean(kept)) if kept else float("nan")


def tstat(values: np.ndarray) -> float:
    v = np.asarray(values, float)
    if len(v) < MIN_CELL:
        return float("nan")
    sd = v.std(ddof=1)
    return float(v.mean() / (sd / math.sqrt(len(v)))) if sd > 0 else float("nan")


class Cell(NamedTuple):
    kind: str
    subset: str
    k: int
    n: int
    companies: int
    mean_net: float
    lo: float
    hi: float
    without_top: float
    raw_after_cost: float
    t: float


def pack(rows: Sequence[Optional[np.ndarray]], width: int = PLACEBOS) -> tuple:
    """Placebo returns per event -> (matrix events x width, valid ones first and NaN after; counts)."""
    m = np.full((len(rows), width), np.nan)
    cnt = np.zeros(len(rows), int)
    for e, ps in enumerate(rows):
        if ps is None or len(ps) == 0:
            continue
        ps = np.asarray(ps, float)[:width]
        m[e, :len(ps)] = ps
        cnt[e] = len(ps)
    return m, cnt


def luck(members: Mapping[int, np.ndarray], actual: Mapping[int, np.ndarray], placebo: Mapping[int, tuple],
         reps: int = LUCK_REPS, seed: int = SEED) -> tuple:
    """The family-wide luck line. members[k]: (events x cells_k) booleans; actual[k]: each event's net return (NaN when
    unread); placebo[k]: pack()'s (matrix, counts) of each event's placebo trade returns. Each resample draws one
    placebo per event and nets it against the others. -> (95th percentile of the largest |t| over every cell,
    {k: array of each cell's family p}, the largest |t| of each resample)."""
    rng = np.random.default_rng(seed)
    tvals = {k: _cell_t(m, actual[k]) for k, m in members.items()}
    maxes = np.zeros(reps)
    for r in range(reps):
        best = 0.0
        for k, m in members.items():
            t = _cell_t(m, null_draw(placebo[k], actual[k], rng))
            if np.isfinite(t).any():
                best = max(best, float(np.nanmax(np.abs(t))))
        maxes[r] = best
    p = {k: family_p(tv, maxes) for k, tv in tvals.items()}
    return float(np.quantile(maxes, 0.95)), p, maxes


def family_p(tvals: np.ndarray, maxes: np.ndarray) -> np.ndarray:
    """Each cell's share of luck resamples whose largest |t| reaches the cell's |t|."""
    return np.array([float(np.mean(maxes >= abs(t))) if np.isfinite(t) else float("nan") for t in tvals])


def null_draw(placebo: tuple, actual: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """One placebo per event, netted against the event's other placebos: an event return under the null."""
    mat, cnt = placebo
    j = np.minimum((rng.random(len(cnt)) * np.maximum(cnt, 1)).astype(int), mat.shape[1] - 1)
    val = mat[np.arange(len(cnt)), j]
    with np.errstate(invalid="ignore", divide="ignore"):
        v = val - (np.nansum(mat, 1) - val) / (cnt - 1)
    v[(cnt < 2) | ~np.isfinite(actual)] = np.nan
    return v


def cell_t(m: np.ndarray, v: np.ndarray) -> np.ndarray:
    return _cell_t(m, v)


def _cell_t(m: np.ndarray, v: np.ndarray) -> np.ndarray:
    ok = np.isfinite(v)
    mm = m & ok[:, None]
    x = np.where(ok, v, 0.0)
    n = mm.sum(0).astype(float)
    s1 = (mm * x[:, None]).sum(0)
    s2 = (mm * (x ** 2)[:, None]).sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = s1 / n
        var = (s2 - n * mean ** 2) / (n - 1)
        t = mean / np.sqrt(var / n)
    t[n < MIN_CELL] = np.nan
    return t


def mde(sd: float, n: int, z_alpha: float, z_power: float = 0.8416) -> float:
    """The smallest mean a one-sided test at z_alpha finds with 80% power: (z_a + z_b) sd / sqrt(n)."""
    return (z_alpha + z_power) * sd / math.sqrt(n) if n > 0 else float("inf")
