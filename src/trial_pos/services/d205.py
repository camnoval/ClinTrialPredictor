"""D-205 (2026-12-23): the three levers, one probe. Pure logic; audit/probe_d205.py runs it.

(a) The model a trader would have had: the frozen recipe (family, 86 registration-only features, no
    reselection) refitted at each origin Y = 2018..2025 on the outcomes known before 1 January Y, and the
    same recipe on a small-sponsor slice. Each traded readout is scored by the origin of its release
    year (2017: the frozen fit itself). Two candidates, Bonferroni: ADOPTED only if the paired separation
    gain on the traded outcomes has its one-sided lower bound (at ALPHA_A / 2) above 0, its AUROC gain is
    not negative, and the gain is positive on an INDEPENDENT set no one has looked at (the posted outcomes
    that became known in 2018 to 2025, each scored by its own origin): a model chosen on the 410 after the
    frozen model did badly there would gain by regression to the mean alone; the posted set guards that.
(c) Volatility units: each stock's pre-entry volatility, SD of daily abnormal returns over days -120 to
    -3, scaled to the three-interval announcement window.
(b) The give-back: the announcement return's slope on the run-up (days -60 to -2), within era. Market-only.
The confirmatory look (one): S11's rank-weighted books on the scores, each weight times the inverse
pre-entry variance (capped), on announcement returns with the era's give-back removed; companies
resampled within era, the give-back refitted in each resample; EDGE only if the one-sided lower bound at
LEVEL_B is above 0 AND the spread stays above 0 with the three largest moves dropped (D-199's screen
rested on one trade). Any EDGE is a hypothesis for the forward test, not money.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from trial_pos.services import market_trading as T
from trial_pos.services import modeling as M
from trial_pos.services import rolling_origin as RO

ORIGINS = tuple(range(2018, 2026))       # refits; 2017 is the frozen fit (D-186 showed it identical)
FIRST_ORIGIN = 2017
ALPHA_A = 0.05                           # (a): two candidates share it (each at 0.025 one-sided)
LEVEL_B = 0.975                          # the confirmatory trade look: one-sided (D-203's level for (2))
BOOT_REPS = 10_000
SEED = 20261224
VOL_WINDOW = (-120, -3)                  # trading days before day 0: never inside the announcement window
VOL_MIN_DAYS = 40                        # fewer valid daily returns: no volatility (the event keeps unit weight)
WINDOW_INTERVALS = 3                     # days -2 to +1: three daily intervals
WEIGHT_CAP = 5.0                         # inverse-variance weight at most this many times the era's median
DROP_TOP = 3                             # robustness: the spread with this many largest |returns| removed
SLICE_QUANTILE = 0.90                    # small sponsor: prior trials at most the 90th percentile of event-like trials'
SLICE_MIN_TRAIN = 1000                   # fewer slice training trials at an origin: the slice is not fitted (v39: from 1,500,
                                         # an arbitrary floor; boosting fits a thousand trials well)
BUFFER_YEARS = 1                         # v39: an outcome is dated at its ACTUAL primary completion, months before the public
                                         # learns it (FDAAA: posting within 12 months); a readout released in year Y is scored by
                                         # the origin trained on completions before 1 January (Y - 1)
INDUSTRY = "industry"
SLICE_MIN_PHASE = 2                      # PHASE1/PHASE2 or later (advancement_label.PHASE_RANK)
ADOPTED, NOT_ADOPTED, EDGE, NOT_SHOWN = "ADOPTED", "NOT ADOPTED", "EDGE (for the forward test to confirm)", "NOT SHOWN"


def origin_of(day0: date, buffer: int = BUFFER_YEARS) -> int:
    """The origin that scores a readout released on day0: a year before its release year (every training
    outcome then public by the release), never before the frozen fit's."""
    return max(FIRST_ORIGIN, day0.year - buffer)


def slice_threshold(prior_counts: Sequence[Optional[float]], q: float = SLICE_QUANTILE) -> Optional[float]:
    v = [float(x) for x in prior_counts if x is not None and x == x]
    return float(np.quantile(v, q)) if len(v) >= 20 else None


def in_slice(lead_class: str, phase_rank: Optional[int], prior: Optional[float], threshold: Optional[float]) -> bool:
    """Industry-led, phase 1/2 or later, the sponsor's prior registered trials known and at most the threshold."""
    return (threshold is not None and (lead_class or "").strip().lower() == INDUSTRY and phase_rank is not None
            and phase_rank >= SLICE_MIN_PHASE and prior is not None and prior == prior and prior <= threshold)


def pre_entry_vol(stock: Mapping, bench: Mapping, days: Sequence[date], i0: int, window=VOL_WINDOW,
                  min_days: int = VOL_MIN_DAYS) -> Optional[float]:
    """SD of daily abnormal log returns over the window, times sqrt(WINDOW_INTERVALS), in return units (0.30 = 30
    points). `days` is the benchmark calendar; a day missing either close breaks that day's return."""
    a, b = i0 + window[0], i0 + window[1]
    if a < 1 or b >= len(days):
        return None
    r = []
    for i in range(a, b + 1):
        d0, d1 = days[i - 1], days[i]
        s0, s1, x0, x1 = stock.get(d0), stock.get(d1), bench.get(d0), bench.get(d1)
        if None in (s0, s1, x0, x1) or min(s0, s1, x0, x1) <= 0:
            continue
        r.append(math.log(s1 / s0) - math.log(x1 / x0))
    if len(r) < min_days:
        return None
    return float(np.std(r, ddof=1) * math.sqrt(WINDOW_INTERVALS))


def inverse_variance_weights(vol: Sequence[Optional[float]], era: Sequence[str], cap: float = WEIGHT_CAP) -> np.ndarray:
    """1 / vol^2 scaled by the era's median and capped at `cap`; an event without a volatility gets the era's
    median weight (1), so a missing price history never drops or dominates a trade."""
    out = np.ones(len(vol))
    for e in sorted(set(era)):
        idx = [i for i, x in enumerate(era) if x == e]
        v = np.array([vol[i] if vol[i] else np.nan for i in idx], dtype=float)
        w = 1.0 / v ** 2
        med = np.nanmedian(w) if np.isfinite(w).any() else 1.0
        w = np.where(np.isfinite(w), np.minimum(w / med, cap), 1.0)
        out[idx] = w
    return out


def giveback(ann: np.ndarray, runup: np.ndarray, era: Sequence[str]) -> dict:
    """{era: slope} of the announcement return on the run-up's z-score within each era (points per SD of run-up);
    an event lacking a run-up is left out of the fit."""
    out = {}
    for e in sorted(set(era)):
        i = np.array([k for k, x in enumerate(era) if x == e and runup[k] == runup[k]])
        if len(i) < 10:
            out[e] = 0.0
            continue
        z = (runup[i] - runup[i].mean()) / runup[i].std()
        out[e] = float(np.polyfit(z, ann[i], 1)[0])
    return out


def residual(ann: np.ndarray, runup: np.ndarray, era: Sequence[str], slope: Mapping) -> np.ndarray:
    """The announcement return with the era's give-back removed (an event lacking a run-up is unchanged)."""
    res = ann.astype(float).copy()
    for e, b in slope.items():
        i = np.array([k for k, x in enumerate(era) if x == e and runup[k] == runup[k]])
        if len(i):
            z = (runup[i] - runup[i].mean()) / runup[i].std()
            res[i] = ann[i] - b * z
    return res


def books(scores: Sequence[float], keys: Sequence[str], era: Sequence[str], extra: Optional[np.ndarray] = None) -> tuple:
    """S11's rank-weighted books within each era, each weight times `extra` when given."""
    s = np.asarray(scores, dtype=float)
    wl, ws = np.zeros(len(s)), np.zeros(len(s))
    for e in sorted(set(era)):
        idx = [i for i, x in enumerate(era) if x == e]
        q = T.rank_fractions([s[i] for i in idx], [keys[i] for i in idx])
        wl[idx] = T.rule_weights(T.R_UPPER, q, s[idx], s[idx])
        ws[idx] = T.rule_weights(T.R_LOWER, q, s[idx], s[idx])
    if extra is not None:
        wl, ws = wl * extra, ws * extra
    return wl, ws


def spread(ret: np.ndarray, wl: np.ndarray, ws: np.ndarray) -> float:
    if wl.sum() <= 0 or ws.sum() <= 0:
        return float("nan")
    return float((wl * ret).sum() / wl.sum() - (ws * ret).sum() / ws.sum())


def drop_largest(ret: np.ndarray, wl: np.ndarray, ws: np.ndarray, k: int = DROP_TOP) -> float:
    keep = np.ones(len(ret), dtype=bool)
    keep[np.argsort(-np.abs(ret))[:k]] = False
    return spread(ret[keep], wl[keep], ws[keep])


class Look(NamedTuple):
    spread: float
    lower: float
    without_top: float
    verdict: str


def confirmatory(ann, runup, era, groups, wl, ws, reps: int = BOOT_REPS, seed: int = SEED, level: float = LEVEL_B) -> Look:
    """The one trade look: weights fixed, companies resampled within era, the give-back refitted each time."""
    ann, runup = np.asarray(ann, dtype=float), np.asarray(runup, dtype=float)
    era, groups = list(era), list(groups)
    res = residual(ann, runup, era, giveback(ann, runup, era))
    s = spread(res, wl, ws)
    top = drop_largest(res, wl, ws)
    rng = np.random.default_rng(seed)
    by = {}
    for e in sorted(set(era)):
        comp = sorted({groups[i] for i in range(len(era)) if era[i] == e})
        by[e] = [np.array([i for i in range(len(era)) if era[i] == e and groups[i] == c]) for c in comp]
    draws = []
    for _ in range(reps):
        i = np.concatenate([by[e][j] for e in by for j in rng.integers(0, len(by[e]), len(by[e]))])
        ee = [era[k] for k in i]
        r = residual(ann[i], runup[i], ee, giveback(ann[i], runup[i], ee))
        v = spread(r, wl[i], ws[i])
        if v == v:
            draws.append(v)
    lo = float(np.quantile(draws, 1 - level)) if draws else float("nan")
    return Look(s, lo, top, EDGE if (lo == lo and lo > 0 and top > 0) else NOT_SHOWN)


def adopt(gain_lower: float, auc_gain: float, confirm_gain: float) -> str:
    """(a)'s rule for one candidate (its lower bound already at ALPHA_A / 2)."""
    ok = gain_lower == gain_lower and gain_lower > 0 and auc_gain >= 0 and confirm_gain == confirm_gain and confirm_gain > 0
    return ADOPTED if ok else NOT_ADOPTED


def events_needed(jump: float, separation: float, sd: float, design: float, level: float = LEVEL_B,
                  power: float = 0.80) -> float:
    """D-186's formula: n = (z_a + z_b)^2 x design x sd^2 / (jump x separation)^2, in events."""
    from scipy.stats import norm
    d = jump * separation
    if not d > 0:
        return float("inf")
    return (norm.ppf(level) + norm.ppf(power)) ** 2 * design * sd ** 2 / d ** 2


def design_factor(wl: np.ndarray, ws: np.ndarray) -> float:
    """How unevenly the books weight their trades: n x (sum of squared normalised weights, both books)."""
    n = len(wl)
    a = (wl / wl.sum()) ** 2 if wl.sum() > 0 else 0
    b = (ws / ws.sum()) ** 2 if ws.sum() > 0 else 0
    return float(n * (np.sum(a) + np.sum(b)))
