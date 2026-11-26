"""Tests for services/orphan.py (D-95, D-102). Synthetic rows; plain asserts."""
from __future__ import annotations

from datetime import date

from trial_pos.services import orphan as O


def _raises(fn, *args, exc=ValueError):
    try:
        fn(*args)
    except exc:
        return True
    return False


HDR = list(O.ORPHAN_COLUMNS)


def _r(num, name="drugx", text="Treatment of X.", when="2001-02-03", status="Designated"):
    return [str(num), name, text, when, status]


def test_reader_keeps_name_text_and_date_and_never_the_status():
    rows, audit = O.read_orphan_designations([HDR, _r(2, status="Designated/Approved"),
                                              _r(1, "drugy", when="1999-01-01")])
    assert rows[0] == O.Designation("drugx", "Treatment of X.", date(2001, 2, 3))
    assert all(not hasattr(x, "designation_status") for x in rows)
    assert all("Approved" not in str(v) for x in rows for v in x)
    assert audit["designations"] == 2


def test_reader_fails_closed():
    assert _raises(O.read_orphan_designations, [HDR[:-1], _r(1)[:-1]])
    assert _raises(O.read_orphan_designations, [HDR, _r(1)[:-1]])
    assert _raises(O.read_orphan_designations, [HDR, _r(1), _r(1)])          # repeated number
    assert _raises(O.read_orphan_designations, [HDR, _r("a")])
    assert _raises(O.read_orphan_designations, [HDR, _r(1, name=" ")])
    assert _raises(O.read_orphan_designations, [HDR, _r(1, when="03/02/2001")])
    assert _raises(O.read_orphan_designations, [HDR, _r(1, status="")])
    assert _raises(O.read_orphan_designations, [HDR])


def test_first_designation_per_drug_and_strictly_before_registration():
    rows = O.read_orphan_designations([HDR, _r(1, "a", when="2005-01-01"),
                                       _r(2, "a", when="2003-06-01"),
                                       _r(3, "b", when="2004-01-01"),
                                       _r(4, "zz", when="2000-01-01")])[0]
    names = {"a": frozenset({1}), "b": frozenset({1, 2})}
    first, audit = O.first_designations(rows, lambda n: names.get(n, frozenset()))
    assert first == {1: date(2003, 6, 1), 2: date(2004, 1, 1)}
    assert audit["names not resolved"] == 1 and audit["designations resolved"] == 3
    assert O.designated_before({2}, date(2004, 1, 2), first) is True
    assert O.designated_before({2}, date(2004, 1, 1), first) is False      # same day: not before
    assert O.designated_before({9}, date(2020, 1, 1), first) is False
    assert O.designated_before({2}, None, first) is None


def test_approved_names_are_diagnostic_and_fail_closed_on_new_statuses():
    rows = [HDR, _r(1, "a", status="Designated/Approved"),
            _r(2, "b", status="Designated/Approved/Designation Withdrawn or Revoked"),
            _r(3, "c", status="Designated"), _r(4, "a", status="Designated/Approved")]
    names, audit = O.approved_designation_names(rows)
    assert names == ("a", "b") and audit["approved designations"] == 3
    assert _raises(O.approved_designation_names, [HDR, _r(1, status="Approved?")])
    assert all(s in O.KNOWN_STATUSES for s in ("Designated", "Designated/Approved"))
