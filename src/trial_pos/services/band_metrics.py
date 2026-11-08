"""How well a served model separates the trials users actually bring (D-75). Pure.

A team will not score a trial everyone already expects to fail, nor one that is a formality,
so the value of the tool lies in the MIDDLE of its predictions. This reads a model's test-side
predictions and reports, inside the middle band (the trials whose prediction lies between the
BAND_LOWER and BAND_UPPER quantiles of the same predictions, ends included):
  - discrimination: AUROC of the model, with a paired-bootstrap interval, and of the
    phase-rate reference on the same trials;
  - probability quality: Brier skill against the reference, with its interval;
  - calibration: mean predicted against observed rate.
And, beside it, the observed rate in each tail, to show what separation exists at the ends.

READ WITH CARE: selecting trials on their prediction narrows the range, and a narrower range
lowers AUROC for any model (range restriction). The band AUROC answers "inside this band,
does the model still rank trials?", not "is the model good?". It is a REPORT, never a choice:
nothing is selected or changed by it (D-75).
"""
from __future__ import annotations

import math
from typing import NamedTuple, Optional, Sequence

import numpy as np

from trial_pos.services.modeling import auroc, brier_skill, paired_bootstrap

# The owner's middle half: "the 25-75th percentile of cases where we need distinguishing
# power" (2026-11-05).
BAND_LOWER = 0.25
BAND_UPPER = 0.75
NO_DISCRIMINATION = 0.5          # AUROC of a ranking that carries no information


class Band(NamedTuple):
    lower: float                  # the prediction at BAND_LOWER
    upper: float                  # the prediction at BAND_UPPER
    n: int
    events: int                   # positives in the band
    auroc: float
    auroc_interval: tuple
    reference_auroc: float
    skill: float                  # Brier skill against the reference, in the band
    skill_interval: tuple
    mean_predicted: float
    observed: float
    below_n: int                  # trials under the band and their observed rate
    below_observed: float
    above_n: int
    above_observed: float


def in_band(p: Sequence[float], lower_q: float = BAND_LOWER,
            upper_q: float = BAND_UPPER) -> tuple:
    """(mask, lower, upper): trials whose prediction lies in [q_lower, q_upper] of `p`."""
    if not 0 <= lower_q < upper_q <= 1:
        raise ValueError(f"quantiles {lower_q}, {upper_q} are not ordered in [0, 1]")
    p = np.asarray(p, float)
    if not p.size or np.isnan(p).any():
        raise ValueError("predictions must be non-empty and have no NaN")
    lo, hi = (float(x) for x in np.quantile(p, (lower_q, upper_q)))
    return (p >= lo) & (p <= hi), lo, hi


def _rate(y) -> float:
    return float(np.mean(y)) if len(y) else math.nan


def band_report(p, ref, y, lower_q: float = BAND_LOWER,
                upper_q: float = BAND_UPPER) -> Optional[Band]:
    """The band's figures; None when the band holds one class only (nothing to rank:
    fail closed)."""
    p, ref, y = np.asarray(p, float), np.asarray(ref, float), np.asarray(y, int)
    if not (len(p) == len(ref) == len(y)):
        raise ValueError("predictions, reference and labels differ in length")
    if set(np.unique(y).tolist()) - {0, 1}:
        raise ValueError("labels must be 0 or 1")
    m, lo, hi = in_band(p, lower_q, upper_q)
    pb, rb, yb = p[m], ref[m], y[m]
    if len(set(yb.tolist())) < 2:
        return None
    return Band(lo, hi, int(m.sum()), int(yb.sum()),
                auroc(pb, yb), paired_bootstrap(auroc, (pb, yb)), auroc(rb, yb),
                brier_skill(pb, rb, yb), paired_bootstrap(brier_skill, (pb, rb, yb)),
                float(pb.mean()), _rate(yb),
                int((p < lo).sum()), _rate(y[p < lo]), int((p > hi).sum()), _rate(y[p > hi]))


def ranks_in_band(b: Band) -> Optional[bool]:
    """True when the band AUROC's interval lies above NO_DISCRIMINATION; None if undefined."""
    if b is None or math.isnan(b.auroc_interval[0]):
        return None
    return b.auroc_interval[0] > NO_DISCRIMINATION
