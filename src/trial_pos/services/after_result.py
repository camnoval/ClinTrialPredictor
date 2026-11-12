"""The after-result mode for advancement (D-90, D-91). Pure.

The question it answers: on the day a trial's own result became public, would a later-phase
trial of the same drug in the same disease follow within the advancement window? The
prediction is made at that day, so:
  - a trial whose next-phase trial was registered ON OR BEFORE its result was public is left
    out (D-90): the answer was already public;
  - a trial whose result became public after its window had closed is left out: the answer
    was settled before the result could inform it;
  - otherwise the label is the headline advancement label, unchanged (a later trial, if any,
    came after the result).
The trial's own result enters as features: any primary met, all primaries met, and the days
from readout to the result's posting.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable, NamedTuple, Optional

from trial_pos.services.eligibility import years_after
from trial_pos.services.trial_features import KIND_NUMERIC, KIND_TRISTATE, FeatureSpec

STATUS_KEPT = "kept"
STATUS_ALREADY_ADVANCED = "excluded: next-phase trial registered by the day the result was public"
STATUS_AFTER_WINDOW = "excluded: result public after the advancement window closed"
STATUS_NO_RESULT = "excluded: no public result"
STATUSES = (STATUS_KEPT, STATUS_ALREADY_ADVANCED, STATUS_AFTER_WINDOW, STATUS_NO_RESULT)

GROUP_RESULT = "own_result"
RESULT_FEATURES = ("own_any_primary_met", "own_all_primaries_met", "days_readout_to_result")


class AfterResult(NamedTuple):
    status: str
    label: Optional[int]           # None unless kept


def after_result_label(label: int, readout: Optional[date], public: Optional[date],
                       link_dates: Iterable[date], window_years: int) -> AfterResult:
    """`label`: the trial's headline advancement label (0 or 1); `link_dates`: registration
    dates of the later-phase trials behind a 1 (empty for a 0)."""
    if label not in (0, 1):
        raise ValueError(f"label {label!r} is not 0 or 1")
    links = sorted(d for d in link_dates if d is not None)
    if label == 1 and not links:
        raise ValueError("a label of 1 with no linked trial: the links are not the label's")
    if label == 0 and links:
        raise ValueError("a label of 0 with linked trials: the links are not the label's")
    if public is None:
        return AfterResult(STATUS_NO_RESULT, None)
    if readout is None or public > years_after(readout, window_years):
        return AfterResult(STATUS_AFTER_WINDOW, None)
    if links and links[0] <= public:
        return AfterResult(STATUS_ALREADY_ADVANCED, None)
    return AfterResult(STATUS_KEPT, label)


def result_features(any_met: Optional[int], all_met: Optional[int],
                    readout: Optional[date], public: Optional[date]) -> dict:
    days = (public - readout).days if public is not None and readout is not None else None
    tri = lambda v: None if v is None else bool(v)                     # noqa: E731
    return {"own_any_primary_met": tri(any_met), "own_all_primaries_met": tri(all_met),
            "days_readout_to_result": days}


def result_specs() -> tuple:
    src = (("other_trials", "own_result_public_at_prediction"),)
    return (FeatureSpec("own_any_primary_met", GROUP_RESULT, KIND_TRISTATE, src,
                        "the trial's own result: any primary endpoint met"),
            FeatureSpec("own_all_primaries_met", GROUP_RESULT, KIND_TRISTATE, src,
                        "the trial's own result: every primary endpoint met"),
            FeatureSpec("days_readout_to_result", GROUP_RESULT, KIND_NUMERIC, src,
                        "days from readout to the result's posting"))
