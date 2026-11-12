"""D-77's prior-shift recalibration. Pure.

When a target's base rate drifts, a model fitted on older trials predicts the older rate.
The prior shift moves every prediction by one amount on the logit scale, so that the
fitted data's rate becomes the most recent rate (Saerens, Latinne & Decaestecker 2002, the
correction for a changed prior):

    logit(p') = logit(p) + logit(recent rate) - logit(fitted rate)

It changes the level of the probabilities, never their order, so ranking is untouched.

The rule, fixed before it runs (D-77), uses the training side only:
  - inner model: fitted on the inner training trials (outcome known before the validation
    slice); its shift is computed from the inner trials whose outcome became known in the
    RECALIBRATION_YEARS before the slice;
  - ADOPTED only if that shift lowers the Brier score on the validation slice, strictly.
The test side never decides it. Once adopted, the headline's shift comes from the
validation slice against the whole training side, and the served model's from the latest
RECALIBRATION_YEARS of outcomes against everything it was fitted on.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Iterable, Mapping, Sequence

import numpy as np

from trial_pos.services.eligibility import years_after
from trial_pos.services.modeling import PROB_CLIP, VALIDATION_YEARS, brier

# D-77: the recent window is the same two years as the validation slice.
RECALIBRATION_YEARS = VALIDATION_YEARS


def logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, float), PROB_CLIP, 1 - PROB_CLIP)
    return np.log(p / (1 - p))


def expit(z) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.asarray(z, float)))


def prior_shift(fitted_rate: float, recent_rate: float) -> float:
    """logit(recent) - logit(fitted). Raises when either rate is 0, 1 or not a number: a
    shift to or from certainty is not a correction."""
    for r in (fitted_rate, recent_rate):
        if not (isinstance(r, float) or isinstance(r, int)) or math.isnan(r) or not 0 < r < 1:
            raise ValueError(f"rate {r!r} must lie strictly between 0 and 1")
    return float(logit(recent_rate) - logit(fitted_rate))


def apply_shift(p, delta: float) -> np.ndarray:
    return expit(logit(p) + delta)


def rate(y) -> float:
    y = np.asarray(y, float)
    if not y.size:
        raise ValueError("no trials to take a rate from")
    return float(y.mean())


def recent(ids: Iterable[str], known_on: Mapping[str, date], end: date,
           years: int = RECALIBRATION_YEARS) -> list:
    """Trials whose outcome became known in [end - years, end), in the given order; a trial
    with no known date is never recent."""
    start = years_after(end, -years)
    return [n for n in ids if known_on.get(n) is not None and start <= known_on[n] < end]


def adopt(p_valid: Sequence[float], y_valid: Sequence[int], delta: float) -> bool:
    """D-77's rule: the shift is adopted only if it strictly lowers the validation Brier."""
    return brier(apply_shift(p_valid, delta), y_valid) < brier(p_valid, y_valid)


# ---- D-80: the served shift, measured against what the model already explains ---------------
# A raw-rate shift subtracts the whole fall in the success rate. When recent trials differ in
# make-up (more phase 2, more academic sponsors), the model already predicts them lower, and
# that part would be counted twice. The served shift is instead the one that makes the
# model's OUT-OF-FOLD predictions on the recent trials average their observed rate: it
# equals the raw-rate shift when their make-up is unchanged and is smaller when it is not.
SHIFT_SEARCH_BOUND = 10.0         # logit; far beyond any real drift, so the search brackets it
SHIFT_ITERATIONS = 200            # bisection halvings; far below float resolution


def matching_shift(p, target_rate: float) -> float:
    """The one logit shift that makes mean(apply_shift(p, shift)) equal target_rate."""
    p = np.asarray(p, float)
    if not p.size:
        raise ValueError("no predictions to match")
    if math.isnan(target_rate) or not 0 < target_rate < 1:
        raise ValueError(f"rate {target_rate!r} must lie strictly between 0 and 1")
    lo, hi = -SHIFT_SEARCH_BOUND, SHIFT_SEARCH_BOUND
    for _ in range(SHIFT_ITERATIONS):
        mid = (lo + hi) / 2
        if float(apply_shift(p, mid).mean()) < target_rate:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def shift_interval(p, y, replicates: int, seed: int, level: float) -> tuple:
    """Percentile interval of the matching shift over resamples of the recent trials: how
    much the served shift could move with a different draw of the same number of trials."""
    p, y = np.asarray(p, float), np.asarray(y, int)
    if not len(p) or len(p) != len(y):
        raise ValueError("predictions and labels must be non-empty and of one length")
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(replicates):
        i = rng.integers(0, len(p), len(p))
        r = float(y[i].mean())
        if 0 < r < 1:
            vals.append(matching_shift(p[i], r))
    if not vals:
        return (math.nan, math.nan)
    tail = (1 - level) / 2
    return (float(np.quantile(vals, tail)), float(np.quantile(vals, 1 - tail)))
