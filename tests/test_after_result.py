"""Tests for after_result (D-90, D-91). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

from datetime import date

from trial_pos.services import after_result as A
from trial_pos.services.eligibility import years_after

W = 3
READOUT = date(2014, 6, 1)
PUBLIC = date(2015, 3, 1)


def test_an_advance_registered_after_the_result_keeps_its_label():
    r = A.after_result_label(1, READOUT, PUBLIC, [date(2015, 9, 1)], W)
    assert r == A.AfterResult(A.STATUS_KEPT, 1)
    assert A.after_result_label(0, READOUT, PUBLIC, [], W) == A.AfterResult(A.STATUS_KEPT, 0)


def test_an_advance_already_registered_on_the_public_day_is_left_out():
    for first in (PUBLIC, date(2014, 1, 1)):
        r = A.after_result_label(1, READOUT, PUBLIC, [date(2016, 1, 1), first], W)
        assert r == A.AfterResult(A.STATUS_ALREADY_ADVANCED, None)


def test_a_result_public_after_the_window_or_never_is_left_out():
    late = years_after(READOUT, W) + (date(2000, 1, 2) - date(2000, 1, 1))
    assert A.after_result_label(0, READOUT, late, [], W).status == A.STATUS_AFTER_WINDOW
    on_edge = years_after(READOUT, W)
    assert A.after_result_label(0, READOUT, on_edge, [], W).status == A.STATUS_KEPT
    assert A.after_result_label(0, READOUT, None, [], W).status == A.STATUS_NO_RESULT


def test_links_that_contradict_the_label_fail_closed():
    for label, links in ((1, []), (0, [date(2016, 1, 1)]), (2, [])):
        try:
            A.after_result_label(label, READOUT, PUBLIC, links, W)
        except ValueError:
            continue
        raise AssertionError(f"label {label} with links {links} accepted")


def test_result_features_carry_the_result_and_the_posting_delay():
    f = A.result_features(1, 0, READOUT, PUBLIC)
    assert f == {"own_any_primary_met": True, "own_all_primaries_met": False,
                 "days_readout_to_result": (PUBLIC - READOUT).days}
    assert A.result_features(None, None, READOUT, None) == {
        "own_any_primary_met": None, "own_all_primaries_met": None,
        "days_readout_to_result": None}
    assert [s.name for s in A.result_specs()] == list(A.RESULT_FEATURES)
