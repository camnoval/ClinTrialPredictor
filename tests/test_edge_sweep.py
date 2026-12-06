"""Tests for services/edge_sweep.py (D-113). Synthetic data; plain asserts."""
from __future__ import annotations

import numpy as np

from trial_pos.services import edge_sweep as E
from trial_pos.services.modeling import DEFAULT_PARAMS, FAMILY_BOOSTING, FAMILY_LOGISTIC


def test_grids_hold_the_defaults_and_are_ordered():
    for fam in (FAMILY_LOGISTIC, FAMILY_BOOSTING):
        g = E.param_grid(fam)
        assert DEFAULT_PARAMS[fam] in g and g == E.param_grid(fam)
        assert len({E.label_of(x) for x in g}) == len(g)


def test_folds_are_deterministic_and_spread():
    ids = [f"NCT{i:08d}" for i in range(500)]
    f = [E.fold_of(t) for t in ids]
    assert f == [E.fold_of(t) for t in ids]
    assert set(f) == set(range(E.CAL_FOLDS))


def test_calibration_fixes_an_overconfident_forecast():
    rng = np.random.default_rng(0)
    truth = rng.uniform(0.2, 0.8, 4000)
    y = (rng.uniform(size=4000) < truth).astype(int)
    over = np.clip(0.5 + 2.0 * (truth - 0.5), 0.01, 0.99)    # stretched toward 0 and 1
    ids = [f"T{i}" for i in range(4000)]
    raw = E.brier(over, y)
    for m in (E.CAL_PLATT, E.CAL_ISOTONIC):
        assert E.brier(E.cross_fit(m, ids, over, y), y) < raw
    assert np.array_equal(E.cross_fit(E.CAL_NONE, ids, over, y), over)


def test_cross_fit_never_uses_a_trials_own_outcome():
    ids = [f"T{i}" for i in range(200)]
    p = np.linspace(0.05, 0.95, 200)
    y = (p > 0.5).astype(int)
    a = E.cross_fit(E.CAL_ISOTONIC, ids, p, y)
    flipped = y.copy()
    flipped[0] = 1 - flipped[0]
    b = E.cross_fit(E.CAL_ISOTONIC, ids, p, flipped)
    assert a[0] == b[0]                      # its own label changed; its value did not


def test_phase_reference_and_skill():
    ref = E.phase_reference(["p3", "p3", "p2"], [1, 0, 1], ["p3", "p2", "p9"])
    assert list(ref) == [0.5, 1.0, 2 / 3]
    y = [1, 0]
    assert E.skill([1.0, 0.0], [0.5, 0.5], y) == 1.0
    assert E.skill([0.5, 0.5], [0.5, 0.5], y) == 0.0
    assert E.best([("a", 0.3), ("b", 0.2), ("c", 0.2)])[0] == "b"
