"""Tests for services/december_check.py (D-151). Plain asserts."""
from __future__ import annotations

from datetime import date

from trial_pos.services import december_check as DC
from trial_pos.services import eligibility as EL


def test_candidates_are_unlabelled_for_want_of_a_result_and_in_the_features_file():
    rows = [{"nct_id": "A", "endpoint_met_label": "", "endpoint_met_reason": EL.REASON_NO_ANALYSIS_POSTED},
            {"nct_id": "B", "endpoint_met_label": "", "endpoint_met_reason": EL.REASON_READOUT_NOT_ACTUAL},
            {"nct_id": "C", "endpoint_met_label": "", "endpoint_met_reason": EL.REASON_NOT_PIVOTAL},
            {"nct_id": "D", "endpoint_met_label": "1", "endpoint_met_reason": ""},
            {"nct_id": "E", "endpoint_met_label": "", "endpoint_met_reason": EL.REASON_NO_ANALYSIS_POSTED}]
    ids, why = DC.candidates(rows, {"A", "B", "C", "D"})
    assert ids == ["A", "B"], "not pivotal, already labelled, or absent from the features file"
    assert why[EL.REASON_NO_ANALYSIS_POSTED] == 1 and why[EL.REASON_READOUT_NOT_ACTUAL] == 1


def test_graded_keeps_new_results_and_counts_the_rest():
    relabelled = {"A": (EL.ELIGIBLE, "", "1", date(2026, 11, 2)),
                  "B": (EL.ELIGIBLE, "", "0", date(2026, 9, 30)),
                  "C": (EL.INELIGIBLE, EL.REASON_NO_ANALYSIS_POSTED, "", None),
                  "D": (EL.ELIGIBLE, "", "0", None)}
    keep, why = DC.graded(["A", "B", "C", "D", "E"], relabelled)
    assert keep == {"A": 1, "D": 0}
    assert why[DC.EXCLUDED_EARLY] == 1, "posted the day before the snapshot: the snapshot missed it"
    assert why[DC.EXCLUDED_NOT_PULLED] == 1
    assert why[f"still unlabelled: {EL.REASON_NO_ANALYSIS_POSTED}"] == 1


def test_the_verdict_reads_the_interval_and_the_floor_stops_a_small_look():
    assert "HOLDS" in DC.verdict(0.05, 0.01, 0.09)
    assert "WORSE" in DC.verdict(-0.05, -0.09, -0.01)
    assert "spans 0" in DC.verdict(0.02, -0.01, 0.05)
    assert DC.size_ok(DC.MIN_GRADED) is None and DC.size_ok(DC.MIN_GRADED - 1)


def test_relabel_uses_build_targets_eligibility():
    # a row the eligibility function refuses (not a drug trial) never gets a label
    row = {"nct_id": "X", "is_drug_trial": "false", "endpoint_met_strict": "1",
           DC.POSTED: "2026-11-01"}
    out = DC.relabel([row], {"X": "2019-01-01"}, {})
    assert out["X"][0] == EL.INELIGIBLE and out["X"][2] == ""
    assert out["X"][3] == date(2026, 11, 1)
