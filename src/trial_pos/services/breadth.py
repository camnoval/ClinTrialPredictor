"""D-206 (2026-12-23): the breadth design, step 1 (outcomes only; no price or return read).

The model's strength is ranking many different trials (+30 separation on posted outcomes); the readout
tests used 496 linked 2017-25 readouts of the most homogeneous slice. The breadth design holds each listed
company through the window in which its trial is expected to read out (long when the model rates the trial
above its phase rate, short when below), so every readout counts, linked or not. Step 1 sizes it: how many
readouts the universe holds, how well the frozen model ranks them on posted outcomes, and how many it would
take, against the noise of holding a whole window rather than four days.
"""
from __future__ import annotations

import math
from typing import Mapping, Sequence

from scipy.stats import norm

LEVEL = 0.975                   # the trade look's one-sided level (as D-205)
POWER = 0.80
DESIGN = 5.3                    # S11's rank-weighted books (D-186)
ANNOUNCEMENT_SD = 64.0          # D-205 T3: the readout window's SD, points
JUMP = {"small": 47.7, "big": 18.1, "OTC ADR": 18.1}   # D-205 T1 (traded, mostly small); D-170 big (assumed for ADRs)
WINDOW_MONTHS = (3, 6, 12)      # how long a position is held around its expected readout (step 2 measures the dates)
MONTH_SD = (15.0, 25.0)         # a month's abnormal return SD for a small or mid biotech, points (assumed; step 2 measures)
MIN_PHASE_RANK = 2              # PHASE1/PHASE2 or later (advancement_label.PHASE_RANK), as the trades


def window_sd(months: int, month_sd: float, announcement_sd: float = ANNOUNCEMENT_SD) -> float:
    """A position's SD over a holding window that contains the readout: the readout's own spread plus the
    window's ordinary months (the readout window already holds about one month's worth)."""
    return math.sqrt(announcement_sd ** 2 + max(months - 1, 0) * month_sd ** 2)


def events_needed(jump: float, separation: float, sd: float, design: float = DESIGN, level: float = LEVEL,
                  power: float = POWER) -> float:
    """D-186's formula; separation as a fraction (0.25 = 25 points)."""
    d = jump * separation
    return float("inf") if d <= 0 else (norm.ppf(level) + norm.ppf(power)) ** 2 * design * sd ** 2 / d ** 2


def pooled(groups: Mapping[str, tuple]) -> tuple:
    """{group: (readouts, jump, separation)} -> (readouts, the readout-weighted ceiling jump x separation)."""
    n = sum(v[0] for v in groups.values())
    if n == 0:
        return 0, float("nan")
    return n, sum(v[0] * v[1] * v[2] for v in groups.values()) / n


def power_at(n: float, ceiling: float, sd: float, design: float = DESIGN, level: float = LEVEL) -> float:
    """Power of the one-sided test with n readouts when the best-case ceiling is `ceiling` points per readout."""
    if n <= 0 or not ceiling > 0:
        return 0.0
    se = sd * math.sqrt(design / n)
    return float(norm.cdf(ceiling / se - norm.ppf(level)))


def multiplier(universe: int, traded: int) -> float:
    return float("nan") if traded <= 0 else universe / traded


def priced_share_detectable(n: float, ceiling: float, sd: float, design: float = DESIGN, level: float = LEVEL,
                            power: float = POWER) -> float:
    """The smallest UNPRICED share of the best case the test finds with `power` (above 1: not even the best case)."""
    if n <= 0 or not ceiling > 0:
        return float("inf")
    se = sd * math.sqrt(design / n)
    return (norm.ppf(level) + norm.ppf(power)) * se / ceiling
