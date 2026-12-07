"""D-113 (2026-11-18): the edge sweep. Pure pieces; `audit/edge_sweep.py` ran them on the
TRAINING SIDE ONLY (validation slice, then the early slice as a second look).

STATUS (D-121, 2026-12-06): the sweep is CLOSED. Tuning and calibration gave nothing that
survived a proper-order test (D-115), and the after-result feature is ruled out (D-118). The
scripts that ran it are in archive/retired/. This module stays because its comparison pieces
(the phase reference, Brier, paired intervals) serve Part 3's harness (D-120); the grid and
the calibrators are research-only: do not rerun them without a new reason.

What is swept, per target:
  - model settings: a small fixed grid per family (`param_grid`), the current defaults among
    them, so "no change" is always a candidate;
  - calibration of the predicted probabilities: none, Platt (a logistic fit on the logit of
    the prediction) or isotonic, each CROSS-FITTED on the validation slice (`cross_fit`): a
    trial's calibrated value comes from a calibrator that never saw its outcome;
  - for market, the after-result feature (the trial's own endpoint-met result).
Choosing the best of many settings on one slice flatters it (winner's curse), so the script
re-checks the winner on the early slice, and reports the gain over the defaults with a paired
interval. Nothing here touches the test side.
"""
from __future__ import annotations

import hashlib
import itertools
import math
from collections import defaultdict
from typing import Callable, Iterable, Sequence

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from trial_pos.services.modeling import DEFAULT_PARAMS, FAMILY_BOOSTING, FAMILY_LOGISTIC

# ---- the grid (each list holds the current default) ----------------------------------------
LOGISTIC_GRID = {"C": (0.1, 1.0, 10.0)}
BOOSTING_GRID = {"max_depth": (2, 3, 5), "learning_rate": (0.03, 0.05, 0.1),
                 "max_iter": (300, 800), "min_samples_leaf": (20, 50, 150),
                 "l2_regularization": (1.0,)}
GRIDS = {FAMILY_LOGISTIC: LOGISTIC_GRID, FAMILY_BOOSTING: BOOSTING_GRID}

CAL_NONE, CAL_PLATT, CAL_ISOTONIC = "none", "platt", "isotonic"
CALIBRATIONS = (CAL_NONE, CAL_PLATT, CAL_ISOTONIC)
CAL_FOLDS = 5
PROB_EPS = 1e-6
PLATT_C = 1e6                    # effectively unpenalised: two parameters, many trials


def param_grid(family: str) -> list:
    """Every combination of the family's grid, in a fixed order; the defaults are among them."""
    grid = GRIDS[family]
    keys = sorted(grid)
    out = [dict(zip(keys, vals)) for vals in itertools.product(*(grid[k] for k in keys))]
    if DEFAULT_PARAMS[family] not in out:
        raise ValueError(f"{family}: the defaults {DEFAULT_PARAMS[family]} are not in the grid")
    return out


def label_of(params: dict) -> str:
    return ",".join(f"{k}={params[k]}" for k in sorted(params))


def fold_of(trial: str, k: int = CAL_FOLDS) -> int:
    return int(hashlib.sha256(trial.encode("utf-8")).hexdigest(), 16) % k


def _logit(p: np.ndarray) -> np.ndarray:
    q = np.clip(p, PROB_EPS, 1 - PROB_EPS)
    return np.log(q / (1 - q))


def fit_calibrator(method: str, p: Sequence[float], y: Sequence[int]) -> Callable:
    """-> a function mapping raw predictions to calibrated ones."""
    p, y = np.asarray(p, float), np.asarray(y, int)
    if method == CAL_NONE:
        return lambda q: np.asarray(q, float)
    if len(set(y.tolist())) < 2:
        return lambda q: np.asarray(q, float)           # one class: nothing to learn
    if method == CAL_PLATT:
        m = LogisticRegression(C=PLATT_C, max_iter=1000).fit(_logit(p).reshape(-1, 1), y)
        return lambda q: m.predict_proba(_logit(np.asarray(q, float)).reshape(-1, 1))[:, 1]
    if method == CAL_ISOTONIC:
        m = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(p, y)
        return lambda q: np.clip(m.predict(np.asarray(q, float)), PROB_EPS, 1 - PROB_EPS)
    raise ValueError(f"calibration {method!r} not in {CALIBRATIONS}")


def cross_fit(method: str, ids: Sequence[str], p: Sequence[float], y: Sequence[int],
              k: int = CAL_FOLDS) -> np.ndarray:
    """Calibrated predictions where each trial's value comes from a calibrator fitted on the
    OTHER folds only."""
    p, y = np.asarray(p, float), np.asarray(y, int)
    if method == CAL_NONE:
        return p.copy()
    folds = np.array([fold_of(t, k) for t in ids])
    out = np.empty_like(p)
    for f in range(k):
        held = folds == f
        if not held.any():
            continue
        cal = fit_calibrator(method, p[~held], y[~held])
        out[held] = cal(p[held])
    return out


def phase_reference(inner_phase: Iterable, inner_y: Iterable[int],
                    score_phase: Iterable) -> np.ndarray:
    """The pipeline's reference: the inner trials' rate by phase, the overall inner rate for a
    phase the inner trials never had."""
    tot, pos = defaultdict(int), defaultdict(int)
    ys = list(inner_y)
    for ph, y in zip(inner_phase, ys):
        tot[ph] += 1
        pos[ph] += int(y)
    overall = sum(ys) / len(ys) if ys else math.nan
    return np.array([pos[ph] / tot[ph] if tot.get(ph) else overall for ph in score_phase])


def brier(p: Sequence[float], y: Sequence[int]) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def skill(p: Sequence[float], ref: Sequence[float], y: Sequence[int]) -> float:
    b_ref = brier(ref, y)
    return math.nan if b_ref == 0 else 1 - brier(p, y) / b_ref


def best(results: Sequence[tuple]) -> tuple:
    """(key, validation Brier, ...) tuples -> the lowest Brier; ties keep the earlier one."""
    return min(enumerate(results), key=lambda iv: (iv[1][1], iv[0]))[1]
