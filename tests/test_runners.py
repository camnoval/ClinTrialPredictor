"""D-121 (2026-12-06): static rules for scripts\\*.ps1. The sandbox has no PowerShell, so these
check the text; scripts\\check_runner.ps1 checks the behaviour once on the owner's machine."""
from __future__ import annotations

import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
LIBRARY = SCRIPTS / "_runner.ps1"
DOT_SOURCE = ". (Join-Path $PSScriptRoot '_runner.ps1')"
# A native python call outside Invoke-Py (bare, in a scriptblock, or with the call operator)
# would bypass the stderr capture and the step log.
_RAW_PYTHON = re.compile(r"(^|[{;&|]\s*)python(\.exe)?\s", re.IGNORECASE)


def _runners() -> list:
    return sorted(p for p in SCRIPTS.glob("*.ps1") if p != LIBRARY)


def _code_lines(path: Path) -> list:
    return [ln for ln in path.read_text(encoding="ascii").splitlines()
            if not ln.lstrip().startswith("#")]


def test_every_runner_is_ascii_so_windows_powershell_51_reads_it_correctly():
    for p in [LIBRARY, *_runners()]:
        p.read_bytes().decode("ascii")          # raises on any non-ASCII byte


def test_every_runner_uses_the_shared_library_and_a_run_folder():
    assert _runners()
    for p in _runners():
        text = p.read_text(encoding="ascii")
        assert DOT_SOURCE in text, p.name
        assert "New-RunFolder" in text, p.name
        assert not re.search(r"^\s*function\s+Step\b", text, re.MULTILINE), p.name


def test_no_runner_calls_python_outside_invoke_py():
    for p in _runners():
        bad = [ln for ln in _code_lines(p) if _RAW_PYTHON.search(ln)]
        assert not bad, (p.name, bad)


def test_the_library_merges_stderr_under_a_local_continue():
    text = LIBRARY.read_text(encoding="ascii")
    body = text[text.index("function Invoke-Py"):]
    assert body.index("$ErrorActionPreference = 'Continue'") < body.index("2>&1")
    assert "$global:LASTEXITCODE = 0" in body
    assert "finally" in body


def test_the_library_runs_the_repo_venv_python_not_whatever_is_on_path():
    text = LIBRARY.read_text(encoding="ascii")
    assert "'.venv\\Scripts\\python.exe'" in text
    body = text[text.index("function Invoke-Py"):]
    assert "& $Python @PyArgs" in body
    assert "& python" not in text.lower()
