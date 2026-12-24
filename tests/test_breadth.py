"""D-206: the breadth design's sizing (services/breadth.py)."""
from __future__ import annotations

import math

from trial_pos.services import breadth as BR


def test_window_noise_adds_months_beyond_the_first():
    assert BR.window_sd(1, 25.0) == BR.ANNOUNCEMENT_SD
    assert abs(BR.window_sd(6, 25.0) - math.sqrt(64.0 ** 2 + 5 * 25.0 ** 2)) < 1e-12


def test_events_needed_reproduces_d205_and_scales_with_the_square():
    n = BR.events_needed(47.7, 0.227, 64.0)
    assert 1250 < n < 1550          # D-205's measured SE gave 1,297; this formula (design 5.3) D-204's ~1,450
    assert abs(BR.events_needed(47.7, 0.227 / 2, 64.0) / n - 4) < 1e-9
    assert BR.events_needed(47.7, 0.0, 64.0) == float("inf")


def test_pooling_weights_each_group_by_its_readouts():
    n, c = BR.pooled({"small": (100, 48.0, 0.25), "big": (300, 18.0, 0.30)})
    assert n == 400 and abs(c - (100 * 12.0 + 300 * 5.4) / 400) < 1e-12
    assert BR.pooled({})[0] == 0


def test_power_and_the_detectable_unpriced_share_agree():
    n, ceil, sd = 3000, 10.8, 70.0
    share = BR.priced_share_detectable(n, ceil, sd)
    assert abs(BR.power_at(n, ceil * share, sd) - BR.POWER) < 1e-9
    assert BR.power_at(0, 10.0, 60.0) == 0.0 and BR.power_at(100, -1.0, 60.0) == 0.0
    assert BR.multiplier(1500, 496) > 3 and math.isnan(BR.multiplier(1, 0))
