#!/usr/bin/env python3
"""Gate: import check + tests. Green = safe to build.

D-121 (2026-12-06): the gate also checks the test count against the delivery stamp
(docs/delivery.json) and prints which delivery and which interpreter ran, so a run on an
older install or the wrong Python is visible in every output and turns the gate RED. pytest
runs when installed (the owner's machine), tests/_run_stdlib.py otherwise (the sandbox).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
STAMP = ROOT / "docs" / "delivery.json"
# pytest's last line ("3 failed, 1250 passed, 2 warnings in 12.3s") and the stdlib runner's
# ("1259 passed, 0 failed") both name each outcome as "<count> <word>".
_COUNT = re.compile(r"(\d+) (passed|failed|errors?)\b")


def read_stamp(path: Path = STAMP) -> dict:
    """-> the stamp. Raises ValueError when it is missing or malformed (fail closed)."""
    if not path.exists():
        raise ValueError(f"{path} not found")
    stamp = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(stamp.get("expected_gate"), int) or not stamp.get("delivery"):
        raise ValueError(f"{path} lacks 'delivery' or an integer 'expected_gate'")
    return stamp


def summary_counts(lines: list) -> dict:
    """-> {'passed', 'failed', 'errors'} from the LAST line of the output that names a count.
    Missing outcomes are 0; no such line at all raises ValueError."""
    for line in reversed(lines):
        found = _COUNT.findall(line)
        if found:
            out = {"passed": 0, "failed": 0, "errors": 0}
            for n, word in found:
                out["errors" if word.startswith("error") else word] += int(n)
            return out
    raise ValueError("no test summary line in the output")


def leftovers(root: Path, removed) -> list:
    """Paths the delivery removed (moved to archive/ or deleted) that still exist under root.
    Expand-Archive cannot delete, so an install leaves them behind unless removed by hand."""
    return sorted(r for r in removed if (root / r).exists())


def verdict(rc: int, counts: dict, expected: int) -> list:
    """-> reasons the gate is RED (empty = GREEN)."""
    why = []
    if rc != 0:
        why.append(f"test runner exit code {rc}")
    if counts["failed"] or counts["errors"]:
        why.append(f"{counts['failed']} failed, {counts['errors']} errors")
    if counts["passed"] != expected:
        why.append(f"{counts['passed']} passed, the delivery stamp expects {expected}")
    return why


def _run(cmd: list) -> tuple:
    """Run cmd, echoing its output; -> (exit code, output lines)."""
    proc = subprocess.Popen(cmd, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="backslashreplace")
    lines = []
    for line in proc.stdout:
        sys.stdout.write(line)
        lines.append(line.rstrip("\n"))
    return proc.wait(), lines


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    print(f"python {sys.version.split()[0]} at {sys.executable}")
    try:
        stamp = read_stamp()
    except ValueError as e:
        print(f"!! delivery stamp: {e}")
        print("GATE: RED")
        return 1
    print(f"delivery {stamp['delivery']} (base {stamp.get('base_snapshot', '?')}), "
          f"expected gate {stamp['expected_gate']}")
    ok = subprocess.run(
        [sys.executable, "-c", "import trial_pos; print('import OK', trial_pos.__version__)"],
        env=ENV,
    ).returncode == 0
    has_pytest = subprocess.run([sys.executable, "-c", "import pytest"], capture_output=True).returncode == 0
    if has_pytest:
        rc, lines = _run([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests")])
    else:
        rc, lines = _run([sys.executable, str(ROOT / "tests" / "_run_stdlib.py")])
    try:
        why = verdict(rc, summary_counts(lines), stamp["expected_gate"])
    except ValueError as e:
        why = [str(e)]
    if not ok:
        why.insert(0, "import trial_pos failed")
    left = leftovers(ROOT, stamp.get("removed", []))
    if left:
        why.append(f"{len(left)} file(s) this delivery removed are still present; from the "
                   "repo root run:\n   Remove-Item " + ", ".join(x.replace("/", "\\") for x in left))
    for w in why:
        print(f"!! {w}")
    print("GATE:", "GREEN" if not why else "RED")
    return 0 if not why else 1


if __name__ == "__main__":
    sys.exit(main())
