"""D-121 (2026-12-06): the reproduction comparison reports every difference, none hidden."""
from __future__ import annotations

from trial_pos.services import run_comparison as C


def test_identical_runs_have_no_differences():
    m = {"results": {"headline": {"brier_skill": 0.1, "ci": [0.05, 0.15]}}, "train_n": 3}
    assert C.metric_differences(m, {**m}) == []


def test_any_changed_leaf_is_reported_with_its_path():
    a = {"results": {"headline": {"brier_skill": 0.1, "ci": [0.05, 0.15]}}, "train_n": 3}
    b = {"results": {"headline": {"brier_skill": 0.1, "ci": [0.05, 0.1500001]}}, "train_n": 3}
    assert C.metric_differences(a, b) == [("results.headline.ci.1", 0.15, 0.1500001)]
    assert C.metric_differences({"x": 1}, {"x": 1.0})           # int against float differs
    assert C.metric_differences({"x": 1}, {"y": 1}) == [("x", 1, "<absent>"),
                                                        ("y", "<absent>", 1)]
    assert C.metric_differences({"x": [1, 2]}, {"x": [1, 2, 3]})


def test_versions_are_skipped_in_the_comparison_and_reported_apart():
    a = {"final_model": {"trained_on": 5, "versions": {"sklearn": "1.5.0"}}}
    b = {"final_model": {"trained_on": 5, "versions": {"sklearn": "1.6.0"}}}
    assert C.metric_differences(a, b) == []
    assert C.versions_of(a) != C.versions_of(b)


def test_prediction_rows_compare_in_order():
    a = [["nct_id", "p"], ["NCT1", "0.1"], ["NCT2", "0.2"]]
    assert C.prediction_differences(a, [r[:] for r in a]) == []
    swapped = [a[0], a[2], a[1]]
    assert [d[0] for d in C.prediction_differences(a, swapped)] == [2, 3]
    assert C.prediction_differences(a, a[:2]) == [(3, ["NCT2", "0.2"], None)]


def test_largest_numeric_difference_ignores_non_numbers():
    diffs = [("a", 0.1, 0.1000001), ("b", 1.0, 1.5), ("c", "x", "y"), ("d", True, False),
             ("e", 2, "<absent>")]
    path, gap = C.largest_numeric_difference(diffs)
    assert path == "b" and abs(gap - 0.5) < 1e-12
    assert C.largest_numeric_difference([("c", "x", "y")]) is None
