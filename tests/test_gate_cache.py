"""D-125: the gate may be skipped only when nothing it checks has changed."""
from __future__ import annotations

import tempfile
from pathlib import Path

from trial_pos.services import gate_cache as GC


def _repo(d: Path) -> Path:
    for rel, text in (("src/a.py", "x = 1\r\n"), ("tests/t.py", "y = 2\r\n"),
                      ("docs/delivery.json", "{}\r\n"), ("pyproject.toml", "[x]\r\n")):
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_bytes(text.encode())
    return d


def test_any_change_to_source_lock_or_interpreter_changes_the_fingerprint():
    with tempfile.TemporaryDirectory() as d:
        root = _repo(Path(d))
        base = GC.fingerprint(root, "/venv/python", "3.13.0")
        assert GC.fingerprint(root, "/venv/python", "3.13.0") == base           # stable
        assert GC.fingerprint(root, "/other/python", "3.13.0") != base
        assert GC.fingerprint(root, "/venv/python", "3.13.1") != base
        (root / "requirements-lock.txt").write_text("numpy==2\n")
        with_lock = GC.fingerprint(root, "/venv/python", "3.13.0")
        assert with_lock != base
        (root / "src" / "a.py").write_bytes(b"x = 2\r\n")
        assert GC.fingerprint(root, "/venv/python", "3.13.0") != with_lock
        (root / "docs" / "delivery.json").write_bytes(b'{"v": 2}\r\n')


def test_files_outside_the_source_do_not_matter():
    with tempfile.TemporaryDirectory() as d:
        root = _repo(Path(d))
        base = GC.fingerprint(root, "p", "3")
        (root / "data").mkdir()
        (root / "data" / "big.csv").write_text("1")
        (root / "probe_results").mkdir()
        (root / "probe_results" / "run.txt").write_text("1")
        assert GC.fingerprint(root, "p", "3") == base


def test_the_record_round_trips_and_a_broken_one_means_run_the_gate():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        assert GC.last_green(root) is None
        GC.record_green(root, "abc", 1330, "2026-12-09T12:00:00")
        assert GC.last_green(root) == {"fingerprint": "abc", "passed": 1330,
                                       "when": "2026-12-09T12:00:00"}
        (root / GC.CACHE_FILE).write_text("{not json")
        assert GC.last_green(root) is None
