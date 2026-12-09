"""FROZEN copy of the split and slice derivations as they stood on 2026-11-18 (D-121).

Kept ONLY to verify services/training_side.py: tests/test_training_side.py checks the
service against it on synthetic trials, and audit/compare_splits.py on the owner's real
files. Never call it from a pipeline. Delete it once D-121's check has passed on the owner's
machine and the decision log records that.

``train_target_2026_11_18`` is scripts/train_target.py's section 2 (and 6a with
``boundary``); ``edge_sweep_2026_11_18`` is audit/edge_sweep.py's slicing. Both are verbatim
apart from taking their inputs as arguments."""
from __future__ import annotations

from trial_pos.services import training_design as D
from trial_pos.services.eligibility import years_after
from trial_pos.services.modeling import VALIDATION_YEARS
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on


def train_target_2026_11_18(target, label, readout, start, rows, boundary=D.SPLIT_BOUNDARY):
    side = {}
    for n in label:
        if n in start:
            side[n] = D.split_side_for(target, readout[n], *start[n], boundary=boundary)[0]
    train = sorted(n for n in label if side.get(n) == SIDE_TRAIN and n in rows)
    test = sorted(n for n in label if side.get(n) == SIDE_TEST and n in rows)
    valid_from = years_after(D.SPLIT_BOUNDARY, -VALIDATION_YEARS)
    lag = D.LABEL_LAG_YEARS[target]
    valid = [n for n in train
             if outcome_known_on(readout[n], lag, D.TRAIN_RULE) >= valid_from]
    inner = [n for n in train if n not in set(valid)]
    return side, train, test, valid_from, valid, inner


def edge_sweep_2026_11_18(target, train, readout):
    lag = D.LABEL_LAG_YEARS[target]
    known = {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in train}
    v_from = years_after(D.SPLIT_BOUNDARY, -VALIDATION_YEARS)
    e_from = years_after(v_from, -VALIDATION_YEARS)
    valid = [n for n in train if known[n] >= v_from]
    inner = [n for n in train if known[n] < v_from]
    early = [n for n in inner if known[n] >= e_from]
    inner2 = [n for n in inner if known[n] < e_from]
    return v_from, e_from, valid, inner, early, inner2


def split_differences(target, label, readout, start, rows, sides, slices) -> list:
    """-> [(list name, size by the 2026-11-18 code, size by the service, first differing ID)]
    for every list that is not identical in content AND order. Empty means identical."""
    _side, train, test, v_from, valid, inner = train_target_2026_11_18(
        target, label, readout, start, rows)
    _v, e_from, _valid, _inner, early, inner2 = edge_sweep_2026_11_18(target, train, readout)
    pairs = (("train", train, sides.train), ("test", test, sides.test),
             ("valid", valid, slices.valid), ("inner", inner, slices.inner),
             ("early", early, slices.early), ("inner_before_early", inner2,
                                              slices.inner_before_early))
    out = []
    for name, old, new in pairs:
        old, new = list(old), list(new)
        if old != new:
            first = next((a if a != b else None for a, b in zip(old, new) if a != b), None)
            out.append((name, len(old), len(new), first or "(lengths differ)"))
    if (v_from, e_from) != (slices.valid_from, slices.early_from):
        out.append(("slice start dates", str((v_from, e_from)),
                    str((slices.valid_from, slices.early_from)), "-"))
    return out
