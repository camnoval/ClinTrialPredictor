"""D-121 (2026-12-06): services/training_side.py replaces the per-script derivations.

The two reference functions below are the derivations as they stood in the 2026-11-18
snapshot, copied verbatim apart from their inputs: scripts/train_target.py (sides and the
validation slice, which the served models were trained with) and audit/edge_sweep.py (the
early slice, D-113). The service must reproduce both on a population built to hit every
edge: no readout, no fields row, no features row, straddlers, advancement's left cut, the
exact slice boundaries and 29 February."""
from __future__ import annotations

import random
from datetime import date, timedelta

from trial_pos.services import training_design as D
from trial_pos.services import training_side as TS
from trial_pos.services.eligibility import years_after
from trial_pos.services.modeling import VALIDATION_YEARS
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on
from trial_pos.services.trial_features import TARGETS

SEEDS = (1, 2, 3)
TRIALS = 600
START_TYPES = ("ACTUAL", "ANTICIPATED", "")


def _reference_train_target(target, label, readout, start, rows, boundary=D.SPLIT_BOUNDARY):
    # scripts/train_target.py, 2026-11-18, section 2 (and 6a with ``boundary``)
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


def _reference_edge_sweep(target, train, readout):
    # audit/edge_sweep.py, 2026-11-18
    lag = D.LABEL_LAG_YEARS[target]
    known = {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in train}
    v_from = years_after(D.SPLIT_BOUNDARY, -VALIDATION_YEARS)
    e_from = years_after(v_from, -VALIDATION_YEARS)
    valid = [n for n in train if known[n] >= v_from]
    inner = [n for n in train if known[n] < v_from]
    early = [n for n in inner if known[n] >= e_from]
    inner2 = [n for n in inner if known[n] < e_from]
    return v_from, e_from, valid, inner, early, inner2


def _population(seed: int):
    """Synthetic trials around the decided dates. Readouts cluster on the boundaries that
    matter: the split, the validation and early starts (moved back by each target's lag),
    advancement's left cut, and 29 February."""
    rnd = random.Random(seed)
    v_from = years_after(D.SPLIT_BOUNDARY, -VALIDATION_YEARS)
    e_from = years_after(v_from, -VALIDATION_YEARS)
    anchors = [D.SPLIT_BOUNDARY, v_from, e_from, D.ADVANCEMENT_LEFT_CUT, date(2012, 2, 29),
               date(2016, 2, 29)]
    for lag in set(D.LABEL_LAG_YEARS.values()):
        anchors += [years_after(a, -lag) for a in (D.SPLIT_BOUNDARY, v_from, e_from)]
    label, readout, start, rows = {}, {}, {}, {}
    for i in range(TRIALS):
        n = f"NCT{i:08d}"
        label[n] = rnd.randint(0, 1)
        if rnd.random() < 0.03:
            r = None
        elif rnd.random() < 0.5:
            r = rnd.choice(anchors) + timedelta(days=rnd.choice((-1, 0, 0, 1)))
        else:
            r = date(2004, 1, 1) + timedelta(days=rnd.randrange(22 * 365))
        readout[n] = r
        if rnd.random() > 0.03:
            base = r or date(2015, 1, 1)
            start[n] = (base - timedelta(days=rnd.randrange(0, 6 * 365)),
                        rnd.choice(START_TYPES))
        if rnd.random() > 0.03:
            rows[n] = {"nct_id": n}
    # insertion order must not matter: shuffle the dict order
    keys = list(label)
    rnd.shuffle(keys)
    return {k: label[k] for k in keys}, readout, start, rows


def test_split_and_validation_slice_reproduce_train_target_for_every_target():
    for seed in SEEDS:
        label, readout, start, rows = _population(seed)
        for target in TARGETS:
            side, train, test, v_from, valid, inner = _reference_train_target(
                target, label, readout, start, rows)
            got = TS.split_sides(target, label, readout, start, rows)
            assert dict(got.side) == side, (seed, target)
            assert list(got.train) == train and list(got.test) == test, (seed, target)
            sl = TS.training_slices(target, got.train, readout)
            assert (sl.valid_from, list(sl.valid), list(sl.inner)) == (v_from, valid, inner)
            assert train and test and valid and inner, (seed, target)   # the fixture bites


def test_early_slice_reproduces_the_edge_sweep():
    for seed in SEEDS:
        label, readout, start, rows = _population(seed)
        for target in TARGETS:
            train = TS.split_sides(target, label, readout, start, rows).train
            v_from, e_from, valid, inner, early, inner2 = _reference_edge_sweep(
                target, list(train), readout)
            sl = TS.training_slices(target, train, readout)
            assert (sl.valid_from, sl.early_from) == (v_from, e_from)
            assert (list(sl.valid), list(sl.inner), list(sl.early),
                    list(sl.inner_before_early)) == (valid, inner, early, inner2)


def test_rolling_boundaries_reproduce_train_target():
    label, readout, start, rows = _population(SEEDS[0])
    for target in TARGETS:
        for b in D.ROLLING_BOUNDARIES:
            _side, train, test, *_ = _reference_train_target(target, label, readout, start,
                                                             rows, boundary=b)
            got = TS.split_sides(target, label, readout, start, rows, boundary=b)
            assert (list(got.train), list(got.test)) == (train, test), (target, b)


def test_slices_partition_the_training_side_in_order():
    label, readout, start, rows = _population(SEEDS[1])
    for target in TARGETS:
        train = TS.split_sides(target, label, readout, start, rows).train
        sl = TS.training_slices(target, train, readout)
        assert sorted(sl.valid + sl.inner) == sorted(train)
        assert sorted(sl.early + sl.inner_before_early) == sorted(sl.inner)
        assert not set(sl.valid) & set(sl.inner)
        for part in (sl.valid, sl.inner, sl.early, sl.inner_before_early):
            assert list(part) == [n for n in train if n in set(part)]


def test_a_training_trial_without_a_known_date_is_refused():
    try:
        TS.training_slices(TARGETS[0], ["NCT1"], {"NCT1": None})
    except ValueError:
        return
    raise AssertionError("a trial with no readout cannot be sliced")
