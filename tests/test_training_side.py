"""D-121: services/training_side.py is the one derivation of the split and the slices.

Its move off the per-script copies was proven on the owner's real files on 2026-12-07
(audit/compare_splits.py: IDENTICAL for all three targets and their sensitivity labels; the
frozen copy of the old code was then deleted, as its docstring required). These tests pin
the DEFINITION, stated in the service's docstring, on synthetic trials built to hit every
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


def test_sides_follow_split_side_for_and_need_a_fields_row_and_a_features_row():
    for seed in SEEDS:
        label, readout, start, rows = _population(seed)
        for target in TARGETS:
            got = TS.split_sides(target, label, readout, start, rows)
            for n in label:
                if n not in start:
                    assert n not in got.side
                    continue
                expected = D.split_side_for(target, readout[n], *start[n])[0]
                assert got.side[n] == expected
                assert (n in got.train) == (expected == SIDE_TRAIN and n in rows)
                assert (n in got.test) == (expected == SIDE_TEST and n in rows)
            assert list(got.train) == sorted(got.train) and list(got.test) == sorted(got.test)
            assert got.train and got.test, (seed, target)          # the fixture bites


def test_slices_follow_their_definition_at_the_exact_boundaries():
    for seed in SEEDS:
        label, readout, start, rows = _population(seed)
        for target in TARGETS:
            train = TS.split_sides(target, label, readout, start, rows).train
            sl = TS.training_slices(target, train, readout)
            assert sl.valid_from == years_after(D.SPLIT_BOUNDARY, -VALIDATION_YEARS)
            assert sl.early_from == years_after(sl.valid_from, -VALIDATION_YEARS)
            lag = D.LABEL_LAG_YEARS[target]
            on_a_boundary = 0
            for n in train:
                known = outcome_known_on(readout[n], lag, D.TRAIN_RULE)
                assert (n in sl.valid) == (known >= sl.valid_from)
                assert (n in sl.early) == (sl.early_from <= known < sl.valid_from)
                on_a_boundary += known in (sl.valid_from, sl.early_from)
            assert sl.valid and sl.inner and sl.early and sl.inner_before_early
            assert on_a_boundary, (seed, target)     # the exact-boundary case is exercised


def test_a_moved_boundary_moves_the_split_as_split_side_for_says():
    label, readout, start, rows = _population(SEEDS[0])
    for target in TARGETS:
        for b in D.ROLLING_BOUNDARIES:
            got = TS.split_sides(target, label, readout, start, rows, boundary=b)
            for n in got.train:
                assert D.split_side_for(target, readout[n], *start[n], boundary=b)[0] == SIDE_TRAIN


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


def test_a_training_trial_without_a_known_date_is_refused():
    try:
        TS.training_slices(TARGETS[0], ["NCT1"], {"NCT1": None})
    except ValueError:
        return
    raise AssertionError("a trial with no readout cannot be sliced")
