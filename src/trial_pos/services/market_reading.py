"""D-165 (2026-12-18): step 4 of the market reaction test, the reading (D-154 (a) and (b), D-164's
conditions, D-165's legs). Pure statistics; the script is audit/read_market_reaction.py.

(a) validity, labelled events only, announcement leg: the mean abnormal return of met trials minus
    that of not-met trials, with a company-clustered bootstrap interval; NOT GOOD unless the interval
    lies wholly above 0 (D-154: the run stops there). It is also the check that the days are real:
    with wrong days, met and not-met trials would move alike.
(b) for each leg: Spearman between the registration-only prediction and the abnormal return, and
    the top-minus-bottom quarter difference in mean abnormal return, both with company-clustered
    intervals. Per leg, read on the quarter difference at VERDICT_LEVEL (D-165: three legs, 95%
    shared among them, so a false "not priced" is no likelier than with one leg at 95%):
      NOT PRICED   the interval lies wholly above 0;
      PRICED       the leg's no-pricing benchmark is above 0 and the interval's upper end lies
                   below it (benchmark: the quarters' predicted gap times the leg's met-minus-
                   not-met difference: what the gap would be if prices ignored the model);
      INCONCLUSIVE otherwise.
Controls (D-154): the training-side phase rate in the model's place must show no slope (its
Spearman interval at 95% containing 0), else that leg's reading is NOT GOOD (phase, not the model).
D-164 (2): an edge is claimed only if the hand-verified pairs agree in sign with the full set.
"""
from __future__ import annotations

from typing import Callable, Optional, Sequence

import numpy as np

BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20261218
CI_LEVEL = 0.95
LEGS_READ = 3                                   # run-up, announcement, after (hold-through: no verdict)
VERDICT_LEVEL = 1 - (1 - CI_LEVEL) / LEGS_READ  # 0.9833
NOT_PRICED, PRICED, INCONCLUSIVE = "NOT PRICED", "PRICED", "INCONCLUSIVE"


def ranks(x) -> np.ndarray:
    """Average ranks (ties share the mean of their positions), from 1."""
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x), dtype=float)
    r[order] = np.arange(1, len(x) + 1)
    s = x[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        if j > i:
            r[order[i:j + 1]] = (i + j + 2) / 2.0
        i = j + 1
    return r


def spearman(x, y) -> float:
    """Spearman's rank correlation; nan when either side is constant or fewer than 3 points."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) < 3:
        return float("nan")
    rx, ry = ranks(x), ranks(y)
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def quarters(pred, keys=None) -> tuple:
    """(bottom, top) index arrays: the lowest and highest floor(n/4) predictions, ties broken by
    `keys` (the NCT IDs) so the split never rests on the input order."""
    pred = np.asarray(pred, dtype=float)
    n = len(pred)
    k = n // 4
    keys = list(range(n)) if keys is None else list(keys)
    order = sorted(range(n), key=lambda i: (pred[i], keys[i]))
    return np.array(order[:k], dtype=int), np.array(order[n - k:], dtype=int)


def quarter_gap(pred, ret, keys=None) -> float:
    """Mean abnormal return of the top quarter of predictions minus the bottom quarter's."""
    lo, hi = quarters(pred, keys)
    if len(lo) == 0:
        return float("nan")
    ret = np.asarray(ret, dtype=float)
    return float(ret[hi].mean() - ret[lo].mean())


def predicted_gap(pred, keys=None) -> float:
    lo, hi = quarters(pred, keys)
    if len(lo) == 0:
        return float("nan")
    pred = np.asarray(pred, dtype=float)
    return float(pred[hi].mean() - pred[lo].mean())


def met_gap(ret, label) -> float:
    """Mean abnormal return of met (1) minus not met (0); nan without both."""
    ret, label = np.asarray(ret, dtype=float), np.asarray(label, dtype=int)
    if not (label == 1).any() or not (label == 0).any():
        return float("nan")
    return float(ret[label == 1].mean() - ret[label == 0].mean())


def cluster_bootstrap(stat: Callable, clusters: Sequence, arrays: Sequence, level: float = CI_LEVEL,
                      replicates: int = BOOTSTRAP_REPLICATES, seed: int = BOOTSTRAP_SEED) -> tuple:
    """Percentile interval of stat(*arrays) when whole clusters (companies) are resampled with
    replacement. Replicates whose statistic is nan are dropped; (nan, nan) when over half are."""
    clusters = list(clusters)
    names = sorted(set(clusters))
    members = {c: [i for i, x in enumerate(clusters) if x == c] for c in names}
    arrays = [np.asarray(a) for a in arrays]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(replicates):
        pick = rng.integers(0, len(names), len(names))
        idx = np.concatenate([members[names[j]] for j in pick]).astype(int)
        v = stat(*[a[idx] for a in arrays])
        if v == v:
            out.append(v)
    if len(out) < replicates / 2:
        return (float("nan"), float("nan"))
    a = (1 - level) / 2
    return (float(np.quantile(out, a)), float(np.quantile(out, 1 - a)))


def verdict(interval: tuple, benchmark: float) -> str:
    lo, hi = interval
    if lo != lo or hi != hi:
        return INCONCLUSIVE
    if lo > 0:
        return NOT_PRICED
    if benchmark == benchmark and benchmark > 0 and hi < benchmark:
        return PRICED
    return INCONCLUSIVE


def excludes_zero(interval: tuple) -> bool:
    lo, hi = interval
    return lo == lo and hi == hi and (lo > 0 or hi < 0)


def same_sign(a: float, b: float) -> Optional[bool]:
    if a != a or b != b:
        return None
    return (a > 0 and b > 0) or (a < 0 and b < 0)


def wilson(k: int, n: int, z: float = 1.959964) -> tuple:
    """Wilson score interval for k of n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return ((c - h) / d, (c + h) / d)
