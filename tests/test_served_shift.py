"""Tests for D-80's served shift (recalibration.matching_shift, shift_interval)."""
from __future__ import annotations

import numpy as np

from trial_pos.services import recalibration as RC

TOL = 1e-9


def test_the_shift_brings_the_mean_prediction_onto_the_observed_rate():
    rng = np.random.default_rng(4)
    p = rng.uniform(0.2, 0.9, 641)
    target = 0.554
    d = RC.matching_shift(p, target)
    assert abs(float(RC.apply_shift(p, d).mean()) - target) < TOL


def test_no_shift_when_the_model_already_explains_the_rate():
    p = np.array([0.3, 0.5, 0.7, 0.9])
    assert abs(RC.matching_shift(p, float(p.mean()))) < TOL


def test_on_unchanged_make_up_it_equals_the_raw_rate_shift():
    fitted, recent = 0.607, 0.554
    p = np.full(100, fitted)                     # recent trials look like everything fitted
    assert abs(RC.matching_shift(p, recent) - RC.prior_shift(fitted, recent)) < TOL


def test_when_features_explain_part_of_the_fall_the_shift_is_smaller():
    fitted, recent = 0.607, 0.554
    p = np.full(100, 0.57)                       # the model already predicts them lower
    d = RC.matching_shift(p, recent)
    assert RC.prior_shift(fitted, recent) < d < 0


def test_bad_rates_and_empty_inputs_fail_closed():
    for args in (([0.5], 0.0), ([0.5], 1.0), ([0.5], float("nan")), ([], 0.5)):
        try:
            RC.matching_shift(*args)
        except ValueError:
            continue
        raise AssertionError(f"{args} accepted")


def test_the_interval_is_deterministic_and_holds_the_point():
    rng = np.random.default_rng(8)
    p = rng.uniform(0.3, 0.8, 300)
    y = (rng.uniform(size=300) < p - 0.04).astype(int)
    d = RC.matching_shift(p, float(y.mean()))
    a = RC.shift_interval(p, y, 300, 7, 0.95)
    assert a == RC.shift_interval(p, y, 300, 7, 0.95)
    assert a[0] <= d <= a[1]
