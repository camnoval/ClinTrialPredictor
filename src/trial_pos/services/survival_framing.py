"""Market as time to approval: a discrete-time hazard over two intervals (D-120 item 1;
attempt 3's training-side choice, D-124). 2026-12-09.

Interval 1 is years 0 to 3 after readout (the W=3 label: approved within 3 years); interval 2
is years 3 to 5 for a trial not approved by year 3 (the W=5 label given W=3 = 0). One hazard
model per interval; the 5-year probability is 1 - (1 - h1)(1 - h2). Each interval's outcome
is known at readout + its end (temporal_split.outcome_known_on, the train rule), so a trial
whose 5-year window has not closed before a cutoff still teaches interval 1 if its 3-year
window has: that is the gain over today's framing, which needs the 5-year window closed.

Fail closed against leakage: a trial in the slice being scored contributes NO rows (its
3-year outcome is part of its 5-year label), and only rows known before the cutoff count."""
from __future__ import annotations

from datetime import date
from typing import Iterable, Mapping, NamedTuple, Optional

import numpy as np

from trial_pos.services import training_design as D
from trial_pos.services.temporal_split import outcome_known_on

INTERVAL_1_END = D.MARKET_SENSITIVITY_WINDOW_YEARS      # 3
INTERVAL_2_END = D.MARKET_HEADLINE_WINDOW_YEARS         # 5


class Intervals(NamedTuple):
    first: tuple                     # ((nct_id, event), ...): approved within 3 years
    second: tuple                    # ((nct_id, event), ...): approved in years 3-5, not by 3


def interval_rows(label3: Mapping, label5: Mapping, readout: Mapping, allowed: Iterable,
                  cutoff: date, exclude: Iterable = ()) -> Intervals:
    """The person-period rows usable before `cutoff`. label3 / label5: nct_id -> 0 or 1 for
    trials labelled at that window (closed windows only, as build_targets writes them);
    allowed: the trials that may train (not the test side, with a features row); exclude:
    the trials being scored. Sorted by NCT ID."""
    allowed, exclude = set(allowed), set(exclude)
    pool = sorted(n for n in allowed if n not in exclude)
    first, second = [], []
    for n in pool:
        r = readout.get(n)
        if r is None:                          # nothing is known of a trial with no readout
            continue
        if n in label3 and outcome_known_on(r, INTERVAL_1_END, D.TRAIN_RULE) < cutoff:
            first.append((n, int(label3[n])))
        if (label3.get(n) == 0 and n in label5
                and outcome_known_on(r, INTERVAL_2_END, D.TRAIN_RULE) < cutoff):
            second.append((n, int(label5[n])))
    return Intervals(tuple(first), tuple(second))


def five_year_probability(h1, h2) -> np.ndarray:
    """P(approved within 5 years) from the two interval hazards."""
    h1, h2 = np.asarray(h1, float), np.asarray(h2, float)
    if ((h1 < 0) | (h1 > 1) | (h2 < 0) | (h2 > 1)).any():
        raise ValueError("hazards must lie in [0, 1]")
    return 1.0 - (1.0 - h1) * (1.0 - h2)


def consistent(label3: Mapping, label5: Mapping) -> list:
    """Trials whose labels contradict each other (approved within 3 years but not within 5):
    the framing assumes none; any found must stop the run."""
    return sorted(n for n, v in label3.items() if v == 1 and label5.get(n) == 0)


def adopt_survival(today: Mapping, survival: Mapping) -> Optional[bool]:
    """The rule, fixed 2026-12-09 before any real result (D-125): survival is NO WORSE on
    both training-side looks. Why not 'better': on the training side its extra trials (3
    years known before the cutoff, 5 not) are exactly the trials being scored, which the
    leakage guard excludes, so the training side tests the FRAMING only; the extra recent
    data reaches the model only at the real boundary. today / survival: {'valid': Brier,
    'early': Brier}. None when a Brier is missing."""
    try:
        dv = survival["valid"] - today["valid"]
        de = survival["early"] - today["early"]
    except KeyError:
        return None
    return bool(dv <= 0 and de <= 0)
