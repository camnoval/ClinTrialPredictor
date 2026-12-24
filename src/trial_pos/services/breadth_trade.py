"""D-207 (2026-12-24): the breadth trade's rules, fixed before any return is read. Pure; audit/breadth_trade.py runs it.

Each month-end t, every universe trial is looked up in the latest AACT slice dated on or before t (a trial
missing from that slice carries its last earlier record). It is ACTIVE when t lies in its window around the
anticipated primary completion that slice shows (from WINDOW[0] months before to WINDOW[1] after), or, once the
slice marks the completion actual, until WINDOW[1] months after that date; never before the trial's first
appearance. Its company must be the slice's lead sponsor at t. Active trials are ranked on the signal each
month (S11's rank weights), weighted by their company's size band (D-180's printed readout jump over its
spread squared) and, in V3, by 1 / the company's active trials; a company's trials net into one position.
Books are normalised; the month's return is long minus short of the next month's abnormal return (against
XBI). A missing month for a held name (delisted or unpriced) is the WORST case: -100% for a long, 0 for a short,
and the position ends. The one test: the mean monthly return, months resampled in blocks; EDGE only if the
one-sided lower bound is above 0 and the mean stays above 0 with the TOP_K largest contributors removed.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

LEVEL = 0.975                       # the primary: one-sided
VARIANTS = ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8")
LEVEL_VARIANT = 1 - (1 - LEVEL) / len(VARIANTS)      # Bonferroni across the eight
WINDOW = (3, 6)                     # months before / after the anticipated (or actual) completion
WINDOWS = {"V4": (1, 3), "V5": (6, 12)}
BLOCK = 6                           # months per bootstrap block
REPS = 10_000
LUCK = 1_000
TOP_K = 3
SEED = 20261224
SLIP_MONTHS = 12
SMALL_CAP = 2e9                     # V6
PHASE_MAX_V7 = 3                    # PHASE1/PHASE2 and PHASE2 (advancement_label.PHASE_RANK)
# D-180 RESULT's bands (printed): readout jump met minus missed, points; spread, points
BANDS = (("under $300 million", 3e8, 19.9, 48.5), ("$300 million to $2 billion", 2e9, 65.4, 70.8),
         ("$2 billion to $10 billion", 1e10, 14.9, 28.0), ("over $10 billion", float("inf"), 0.2, 9.2))
EDGE, NOT_SHOWN = "EDGE (for the forward test to confirm)", "NOT SHOWN"


def band_weight(cap: Optional[float]) -> tuple:
    """(band, weight = jump / spread^2) by market value; unknown: the mean of the under-$10-billion bands."""
    if cap is None or not cap > 0:
        w = float(np.mean([j / s ** 2 for _n, _c, j, s in BANDS[:3]]))
        return "size unknown", w
    for name, ceiling, j, s in BANDS:
        if cap < ceiling:
            return name, j / s ** 2
    return BANDS[-1][0], BANDS[-1][2] / BANDS[-1][3] ** 2


def add_months(d: date, k: int) -> date:
    y, m = divmod(d.month - 1 + k, 12)
    return date(d.year + y, m + 1, min(d.day, 28))


def active(t: date, completion: Optional[date], is_actual: bool, first_seen: date, window=WINDOW) -> bool:
    if completion is None or t < first_seen:
        return False
    if is_actual:
        return completion <= t <= add_months(completion, window[1]) or add_months(completion, -window[0]) <= t <= completion
    return add_months(completion, -window[0]) <= t <= add_months(completion, window[1])


def slips(history: Sequence[tuple], t: date, months: int = SLIP_MONTHS) -> int:
    """history: [(slice date, anticipated completion)] -> how often the anticipated date moved LATER between slices
    dated within `months` before t (and on or before t)."""
    h = [(d, a) for d, a in history if d <= t and d >= add_months(t, -months) and a is not None]
    return sum(1 for (_d1, a1), (_d2, a2) in zip(h, h[1:]) if a2 > a1)


def rank_weights(scores: Sequence[float], keys: Sequence[str]) -> np.ndarray:
    """S11: +|q - 0.5| above the median, -|q - 0.5| below, q the rank fraction (ties broken by key)."""
    n = len(scores)
    order = sorted(range(n), key=lambda i: (scores[i], keys[i]))
    q = np.empty(n)
    for r, i in enumerate(order):
        q[i] = (r + 0.5) / n
    return np.where(q > 0.5, q - 0.5, np.where(q < 0.5, -(0.5 - q), 0.0))


def books(signed: Mapping[str, float]) -> tuple:
    """{company: net signed weight} -> (long {company: share}, short {company: share}), each book summing to 1."""
    lo = {c: w for c, w in signed.items() if w > 0}
    sh = {c: -w for c, w in signed.items() if w < 0}
    sl, ss = sum(lo.values()), sum(sh.values())
    return ({c: w / sl for c, w in lo.items()} if sl else {}), ({c: w / ss for c, w in sh.items()} if ss else {})


def month_return(long: Mapping[str, float], short: Mapping[str, float], ret: Mapping[str, Optional[float]],
                 long_only: bool = False) -> tuple:
    """(return, {company: contribution}): a missing return is -1 for a long and 0 for a short (the worst case)."""
    contrib = {}
    for c, w in long.items():
        r = ret.get(c)
        contrib[c] = w * (-1.0 if r is None else r)
    if not long_only:
        for c, w in short.items():
            r = ret.get(c)
            contrib[c] = contrib.get(c, 0.0) - w * (0.0 if r is None else r)
    return float(sum(contrib.values())), contrib


class Look(NamedTuple):
    months: int
    mean: float
    lower: float
    without_top: float
    luck_share: float
    verdict: str


def block_lower(series: Sequence[float], level: float, reps: int = REPS, block: int = BLOCK, seed: int = SEED) -> float:
    x = np.asarray(series, dtype=float)
    n = len(x)
    if n < 2 * block:
        return float("nan")
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    k = int(math.ceil(n / block))
    means = np.empty(reps)
    for i in range(reps):
        idx = (rng.choice(starts, k)[:, None] + np.arange(block)[None, :]).ravel()[:n]
        means[i] = x[idx].mean()
    return float(np.quantile(means, 1 - level))


def without_top(contribs: Sequence[Mapping[str, float]], k: int = TOP_K) -> float:
    """The mean monthly return with the k companies of largest total |contribution| removed."""
    tot = {}
    for m in contribs:
        for c, v in m.items():
            tot[c] = tot.get(c, 0.0) + abs(v)
    drop = set(sorted(tot, key=lambda c: -tot[c])[:k])
    return float(np.mean([sum(v for c, v in m.items() if c not in drop) for m in contribs])) if contribs else float("nan")


def verdict(series, contribs, luck_means, level) -> Look:
    x = np.asarray(series, dtype=float)
    mean = float(x.mean()) if len(x) else float("nan")
    lo = block_lower(x, level)
    top = without_top(contribs)
    share = float(np.mean(np.asarray(luck_means) >= mean)) if len(luck_means) else float("nan")
    ok = lo == lo and lo > 0 and top > 0
    return Look(len(x), mean, lo, top, share, EDGE if ok else NOT_SHOWN)
