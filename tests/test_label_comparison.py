"""Tests for services/label_comparison.py (D-101). Synthetic rows; plain asserts."""
from __future__ import annotations

from datetime import date

from trial_pos.services import label_comparison as C
from trial_pos.services.unii import NAME_CLASSES

L, R, RO = "market_w5_label", "market_w5_reason", "readout_date"
SEP, SSEP, RES, UNII_SRC = ";", "+", "resolved", "unii"


def _row(label, reason="", readout="2010-05-01"):
    return {L: label, R: reason, RO: readout}


def _parse(x):
    return date.fromisoformat(x) if x else None


def test_states_and_transitions_cover_both_files():
    old = {"A": _row("1"), "B": _row("", "no_tested_agent_resolved"), "C": _row("0")}
    new = {"A": _row("1"), "B": _row("0"), "D": _row("1")}
    t = C.transitions(old, new, L, R)
    assert t[("1", "1")] == 1
    assert t[(C.UNLABELLED + "no_tested_agent_resolved", "0")] == 1
    assert t[("0", C.ABSENT)] == 1 and t[(C.ABSENT, "1")] == 1
    assert sum(t.values()) == 4
    assert C.state(_row("", ""), L, R) == C.UNLABELLED + "no reason recorded"


def test_column_differences_include_one_sided_trials():
    a = {"A": {"x": "1"}, "B": {"x": "0"}}
    b = {"A": {"x": "1"}, "B": {"x": "1"}, "C": {"x": ""}}
    assert C.column_differences(a, b, ["x"]) == ["B", "C"]
    assert C.column_differences(a, dict(a), ["x"]) == []


def test_summary_and_bands():
    rows = {"A": _row("1", readout="2007-02-01"), "B": _row("0", readout="2009-12-31"),
            "C": _row("1", readout="2010-01-01"), "D": _row("", "x"), "E": _row("1", readout="")}
    assert C.summary(rows, L) == (4, 3)
    assert C.band_rates(rows, L, RO, 3, _parse) == {2007: (2, 1), 2010: (1, 1)}
    shares = C.band_shares(rows, R, RO, "x", 3, _parse, ["A", "D"])
    assert shares == {2007: (1, 0), 2010: (1, 1)}
    assert C.rate(0, 0) is None and C.rate(4, 1) == 0.25


def test_trial_routes_take_the_most_specific_route():
    created = {-5}
    agents = [{"nct_id": "A", "agent_status": RES, "drugs": "-5", "source": UNII_SRC},
              {"nct_id": "A", "agent_status": RES, "drugs": "7", "source": "synonym"},
              {"nct_id": "B", "agent_status": RES, "drugs": "7", "source": "unii"},
              {"nct_id": "C", "agent_status": RES, "drugs": "7", "source": "synonym+fda_brand"},
              {"nct_id": "D", "agent_status": "unresolved", "drugs": "", "source": ""}]
    got = C.trial_routes(agents, created, UNII_SRC, RES, SEP, SSEP)
    assert got == {"A": C.ROUTE_CREATED, "B": C.ROUTE_UNII_NAME, "C": C.ROUTE_EXISTING}


def test_trial_name_class_takes_the_least_official_identity():
    official, code, other = (c for c in NAME_CLASSES)
    class_of = {-1: official, -2: other, -3: code}
    agents = [{"nct_id": "A", "agent_status": RES, "drugs": "-1;-2"},
              {"nct_id": "B", "agent_status": RES, "drugs": "-1"},
              {"nct_id": "B", "agent_status": RES, "drugs": "-3"},
              {"nct_id": "C", "agent_status": RES, "drugs": "9"}]
    assert C.trial_name_class(agents, class_of, RES, SEP) == {"A": other, "B": code}


def test_band_rates_by_group_splits_trials_and_skips_ungrouped():
    rows = {"A": _row("1", readout="2007-02-01"), "B": _row("0", readout="2007-03-01"),
            "C": _row("1", readout="2010-01-01"), "D": _row("1", readout="2010-01-01")}
    got = C.band_rates_by_group(rows, {"A": "x", "B": "y", "C": "x"}, L, RO, 3, _parse)
    assert got == {"x": {2007: (1, 1), 2010: (1, 1)}, "y": {2007: (1, 0)}}
