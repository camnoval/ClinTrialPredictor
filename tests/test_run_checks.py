"""D-121 (2026-12-06): the gate reads the delivery stamp and the runner's own summary line."""
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "_gate_under_test", Path(__file__).resolve().parent.parent / "scripts" / "run_checks.py")
G = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(G)


def test_summary_counts_reads_pytest_and_stdlib_lines():
    assert G.summary_counts(["...", "1259 passed in 12.30s"]) == {
        "passed": 1259, "failed": 0, "errors": 0}
    assert G.summary_counts(["2 failed, 1250 passed, 1 error, 3 warnings in 9s"]) == {
        "passed": 1250, "failed": 2, "errors": 1}
    assert G.summary_counts(["1259 passed, 0 failed", ""]) == {
        "passed": 1259, "failed": 0, "errors": 0}
    assert G.summary_counts(["1 xpassed, 4 passed"])["passed"] == 4


def test_summary_counts_takes_the_last_summary_and_refuses_none():
    assert G.summary_counts(["3 passed", "noise", "5 passed, 0 failed"])["passed"] == 5
    try:
        G.summary_counts(["no numbers here"])
    except ValueError:
        return
    raise AssertionError("a run without a summary line must not pass")


def test_verdict_is_red_on_any_failure_or_count_mismatch():
    clean = {"passed": 10, "failed": 0, "errors": 0}
    assert G.verdict(0, clean, 10) == []
    assert G.verdict(0, clean, 11)                      # an older or partial install
    assert G.verdict(1, clean, 10)                      # runner exit code
    assert G.verdict(0, {**clean, "errors": 1}, 10)     # a collection error


def test_read_stamp_fails_closed():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "delivery.json"
        for bad in (None, {"delivery": "x"}, {"delivery": "", "expected_gate": 3},
                    {"delivery": "x", "expected_gate": "3"}):
            if bad is not None:
                p.write_text(json.dumps(bad), encoding="utf-8")
            try:
                G.read_stamp(p)
            except ValueError:
                continue
            raise AssertionError(bad)
        p.write_text(json.dumps({"delivery": "x.zip", "expected_gate": 3}), encoding="utf-8")
        assert G.read_stamp(p)["expected_gate"] == 3


def test_the_repo_stamp_is_readable():
    assert G.read_stamp()["delivery"].endswith(".zip")


def test_leftovers_lists_removed_files_still_on_disk():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "scripts").mkdir()
        (root / "scripts" / "old.ps1").write_text("x", encoding="ascii")
        assert G.leftovers(root, ["scripts/gone.py", "scripts/old.ps1"]) == ["scripts/old.ps1"]
        assert G.leftovers(root, []) == []
