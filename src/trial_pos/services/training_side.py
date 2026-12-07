"""The decided split and the training-side slices, in one place (D-121, 2026-12-06).

Every training, screening and sweep script derived these itself: scripts/train_target.py and
seven audit and training scripts each re-derived the validation slice, and the sweeps the
early slice too. A slip in one copy would score a candidate on different trials from the
served model's. This module is the only derivation; tests/test_training_side.py pins it.

Definitions (D-59, D-81, D-113):
- sides: D-58/D-59's split by ``training_design.split_side_for`` (D-57's left cut included),
  over trials that have a label, a registration-fields row (their start date) and a
  features row. Train and test are sorted by NCT ID.
- known: the date a training trial's label is determined (``outcome_known_on``: readout plus
  the target's label lag).
- validation: training trials known on or after the split boundary minus VALIDATION_YEARS;
  inner: the rest of the training side.
- early: inner trials known on or after the validation start minus VALIDATION_YEARS (the
  second look, D-113); inner_before_early: the rest of inner.
Every slice keeps the training side's order.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping

from trial_pos.services import training_design as D
from trial_pos.services.eligibility import years_after
from trial_pos.services.modeling import VALIDATION_YEARS
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on


@dataclass(frozen=True)
class Sides:
    train: tuple
    test: tuple
    side: Mapping                           # nct_id -> side, for every trial assigned one


@dataclass(frozen=True)
class Slices:
    valid_from: date
    early_from: date
    inner: tuple
    valid: tuple
    early: tuple
    inner_before_early: tuple


def split_sides(target: str, labelled: Iterable, readout: Mapping, start: Mapping,
                has_features: Mapping, boundary: date = D.SPLIT_BOUNDARY) -> Sides:
    """labelled: trial IDs with a label; readout: id -> date; start: id -> (start date,
    start date type), from the fields file (a trial missing there gets no side);
    has_features: any mapping keyed by the IDs with a features row. ``boundary`` is moved
    only by D-67's rolling diagnostic."""
    side = {n: D.split_side_for(target, readout[n], *start[n], boundary=boundary)[0]
            for n in labelled if n in start}
    train = tuple(sorted(n for n, s in side.items() if s == SIDE_TRAIN and n in has_features))
    test = tuple(sorted(n for n, s in side.items() if s == SIDE_TEST and n in has_features))
    return Sides(train, test, side)


def known_dates(target: str, ids: Iterable, readout: Mapping) -> dict:
    """id -> the date its label is determined, under the decided train rule."""
    lag = D.LABEL_LAG_YEARS[target]
    return {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in ids}


def training_slices(target: str, train: Iterable, readout: Mapping,
                    boundary: date = D.SPLIT_BOUNDARY) -> Slices:
    """The validation and early slices of the training side. Raises ValueError when a
    training trial has no known date (it could not have been assigned to train)."""
    train = tuple(train)
    known = known_dates(target, train, readout)
    missing = sorted(n for n, k in known.items() if k is None)
    if missing:
        raise ValueError(f"training trials without a known date: {missing[:5]}")
    valid_from = years_after(boundary, -VALIDATION_YEARS)
    early_from = years_after(valid_from, -VALIDATION_YEARS)
    valid = tuple(n for n in train if known[n] >= valid_from)
    inner = tuple(n for n in train if known[n] < valid_from)
    early = tuple(n for n in inner if known[n] >= early_from)
    inner_before_early = tuple(n for n in inner if known[n] < early_from)
    return Slices(valid_from, early_from, inner, valid, early, inner_before_early)
