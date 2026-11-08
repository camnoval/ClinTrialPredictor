"""Tests for band_metrics (D-75). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from trial_pos.services import band_metrics as B

ROOT = Path(__file__).resolve().parent.parent
N = 400


def _data(seed=0, informative=True):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.05, 0.95, N)
    y = (rng.uniform(0, 1, N) < (p if informative else 0.5)).astype(int)
    ref = np.full(N, y.mean())
    return p, ref, y


def test_the_band_is_the_middle_half_of_the_predictions_ends_included():
    p, _r, _y = _data()
    m, lo, hi = B.in_band(p)
    q_lo, q_hi = np.quantile(p, (B.BAND_LOWER, B.BAND_UPPER))
    assert (lo, hi) == (q_lo, q_hi)
    assert m.tolist() == ((p >= q_lo) & (p <= q_hi)).tolist()
    assert p[m].min() == lo or not (p == lo).any()


def test_band_quantiles_and_inputs_fail_closed():
    for bad in ((0.75, 0.25), (-0.1, 0.5), (0.5, 1.1)):
        try:
            B.in_band([0.1, 0.2], *bad)
        except ValueError:
            continue
        raise AssertionError(f"quantiles {bad} accepted")
    for bad in ([], [0.1, math.nan]):
        try:
            B.in_band(bad)
        except ValueError:
            continue
        raise AssertionError(f"predictions {bad} accepted")


def test_an_informative_model_ranks_in_the_band_and_a_random_one_does_not_clear_it():
    p, ref, y = _data(informative=True)
    b = B.band_report(p, ref, y)
    assert b.n == int(B.in_band(p)[0].sum()) and b.events == int(y[B.in_band(p)[0]].sum())
    assert b.below_n == int((p < b.lower).sum()) and b.above_n == int((p > b.upper).sum())
    assert b.auroc_interval[0] <= b.auroc <= b.auroc_interval[1]
    assert B.ranks_in_band(b) is True
    q, ref2, y2 = _data(informative=False)
    assert B.ranks_in_band(B.band_report(q, ref2, y2)) is False


def test_tails_report_the_observed_rate_outside_the_band():
    p, ref, y = _data()
    b = B.band_report(p, ref, y)
    assert b.below_observed == float(y[p < b.lower].mean())
    assert b.above_observed == float(y[p > b.upper].mean())
    assert b.mean_predicted == float(p[(p >= b.lower) & (p <= b.upper)].mean())


def test_one_class_in_the_band_is_none_and_bad_inputs_raise():
    p = np.linspace(0.1, 0.9, N)
    y = (p > B.BAND_UPPER).astype(int)          # nothing positive inside the band
    assert B.band_report(p, np.full(N, 0.5), y) is None
    assert B.ranks_in_band(None) is None
    for args in ((p, p[:-1], y), (p, p, y + 1)):
        try:
            B.band_report(*args)
        except ValueError:
            continue
        raise AssertionError("bad input accepted")


_SNIPPET = """
import numpy as np
from trial_pos.services import band_metrics as B
rng = np.random.default_rng(3)
p = rng.uniform(0, 1, 300); y = (rng.uniform(0, 1, 300) < p).astype(int)
print(repr(B.band_report(p, np.full(300, y.mean()), y)))
"""


def test_the_report_is_the_same_under_every_hash_seed():
    outs = set()
    for seed in ("0", "1", "123"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
        outs.add(subprocess.run([sys.executable, "-c", _SNIPPET], env=env, check=True,
                                capture_output=True, text=True).stdout)
    assert len(outs) == 1
