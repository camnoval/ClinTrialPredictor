"""D-194 (2026-12-22): the training-side importance report (proposed 2026-12-14). Pure; the script is
audit/importance_report.py.

What it measures. The frozen registration-only endpoint met model (D-176: frozen feature-wise for the trading
test) is refitted on the training side's inner trials and scored on its validation slice (the first look,
D-113), and on inner_before_early -> early (the second look). Each feature, and each feature group of the
code's own (trial_features.FeatureSpec.group), is then PERMUTED across the scored trials (one shuffle shared by
a group's features, so their joint values travel together) and the loss is read in three measures: AUROC,
Brier skill against the training phase rate, and the S11 books' separation (rolling_origin.separation, the
trading test's own measure). Report-only: it adds, removes or reweights nothing; the test side is never read.
"""
from __future__ import annotations

import hashlib
from typing import Callable, Mapping, Sequence

import numpy as np

REPEATS = 10                 # shuffles per feature or group; the drop is their mean
BOOT_REPS = 200              # trial resamples for a group's interval
BOOT_LEVEL = 0.95
BASE_SEED = 20261222


def seed_for(name: str, repeat: int, base: int = BASE_SEED) -> int:
    """A shuffle's seed from the feature's name and the repeat: independent of the order features are run."""
    return int(hashlib.sha256(f"{base}|{name}|{repeat}".encode("utf-8")).hexdigest()[:12], 16)


def permuted(rows: Sequence[Mapping], names: Sequence[str], seed: int) -> list:
    """Copies of rows with the values of `names` moved together by one permutation of the rows; every
    other key untouched; the permutation is np.random.default_rng(seed).permutation (deterministic)."""
    perm = np.random.default_rng(seed).permutation(len(rows))
    out = [dict(r) for r in rows]
    for i, j in enumerate(perm):
        for n in names:
            out[i][n] = rows[j][n]
    return out


def groups_of(specs: Sequence) -> dict:
    """{group: (feature names in spec order)}, groups in first-seen order."""
    out: dict = {}
    for s in specs:
        out.setdefault(s.group, []).append(s.name)
    return {g: tuple(v) for g, v in out.items()}


def drop_table(base: Mapping, permuted_runs: Sequence[Mapping]) -> dict:
    """{measure: (mean drop, smallest, largest)} over repeats: base minus permuted (positive = it carried that)."""
    out = {}
    for k, b in base.items():
        d = np.array([b - r[k] for r in permuted_runs], dtype=float)
        out[k] = (float(d.mean()), float(d.min()), float(d.max())) if len(d) else (float("nan"),) * 3
    return out


def paired_interval(stat: Callable, y: np.ndarray, base_p: np.ndarray, perm_ps: Sequence[np.ndarray], ids: Sequence[str],
                    extra: Sequence[np.ndarray] = (), reps: int = BOOT_REPS, seed: int = BASE_SEED,
                    level: float = BOOT_LEVEL) -> tuple:
    """Percentile interval of stat(base) - mean over repeats of stat(permuted), trials resampled with
    replacement (the same resample for both sides). stat(p, y, ids, *extra) -> float."""
    n = len(y)
    if n < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    out = []
    ids = list(ids)
    for _ in range(reps):
        i = rng.integers(0, n, n)
        rid = [f"{ids[j]}#{k}" for k, j in enumerate(i)]
        ex = [np.asarray(e)[i] for e in extra]
        b = stat(np.asarray(base_p)[i], y[i], rid, *ex)
        pm = [stat(np.asarray(p)[i], y[i], rid, *ex) for p in perm_ps]
        v = b - float(np.mean(pm))
        if v == v:
            out.append(v)
    if not out:
        return float("nan"), float("nan")
    a = (1 - level) / 2
    return float(np.quantile(out, a)), float(np.quantile(out, 1 - a))
