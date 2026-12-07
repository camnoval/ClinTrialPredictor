"""D-121 (2026-12-06): hygiene checks are part of the gate on both machines.

The planted fixtures are plain strings, so this file itself is valid Python 3.11. Each
3.12-only fixture must be caught on EITHER interpreter: on 3.11 by compile(), on 3.12+ by the
token and AST scan, so the same assertion holds on the owner's machine and in the sandbox."""
from __future__ import annotations

import tempfile
from pathlib import Path

from trial_pos.services import code_hygiene as H

ROOT = Path(__file__).resolve().parent.parent

# Each is accepted by Python 3.12 and rejected by 3.11.
PY312_ONLY = {
    "same quote nested": 'x = 1\ny = f"{f"{x}"}"\n',
    "same quote plain string": 'd = {"a": 1}\ny = f"{d["a"]}"\n',
    "backslash in field": "y = f\"{'a\\\\nb'}\"\n",
    "comment in field": 'x = 1\ny = f"""{x # note\n}"""\n',
    "type alias": "type Pair = tuple\n",
    "type params": "def first[T](xs: list) -> object:\n    return xs[0]\n",
}
# Each is valid Python 3.11; none may be reported.
PY311_FINE = {
    "other quote nested": "x = 1\ny = f\"{f'{x}'}\"\n",
    "single inside triple": 'x = 1\ny = f"""{f"{x}"}"""\n',
    "plain string other quote": "d = {'a': 1}\ny = f\"{d['a']}\"\n",
    "backslash in literal part": 'x = 1\ny = f"a\\n{x}"\n',
    "format spec": 'x = 1.5\ny = f"{x:>8.2f}"\n',
}


def test_py312_only_syntax_is_caught_on_this_interpreter():
    for name, src in PY312_ONLY.items():
        assert H.py312_only_syntax(src, name), name


def test_py312_only_syntax_leaves_valid_311_code_alone():
    for name, src in PY311_FINE.items():
        assert H.py312_only_syntax(src, name) == [], (name, H.py312_only_syntax(src, name))


def test_py311_mode_reports_a_syntax_error_and_passes_clean_code():
    assert H.py312_only_syntax("def f(:\n", "bad", version=(3, 11))
    assert H.py312_only_syntax("x = 1\n", "ok", version=(3, 11)) == []


def test_undefined_names_finds_planted_names_in_every_scope():
    src = ("import os\n"
           "def f():\n    return missing_in_function + len(os.sep)\n"
           "class A:\n    def g(self):\n        return missing_in_method\n"
           "print(missing_at_module)\n"
           "h = lambda q: q + missing_in_lambda\n")
    names = {n for _, _, n in H.undefined_names(src, "planted")}
    assert names == {"missing_in_function", "missing_in_method", "missing_at_module",
                     "missing_in_lambda"}


def test_undefined_names_accepts_globals_assigned_in_functions_and_guarded_imports():
    src = ("def setup():\n    global CACHE\n    CACHE = 1\n"
           "def use():\n    return CACHE\n"
           "try:\n    import not_installed_anywhere as maybe\n"
           "except ImportError:\n    maybe = None\n"
           "def g(*, a=__name__):\n    return [x for x in range(3) if x], a, maybe\n")
    assert H.undefined_names(src, "clean") == []


def test_undefined_names_reports_syntax_errors_and_star_imports_instead_of_passing():
    assert H.undefined_names("def f(:\n", "bad")[0][1] == "SYNTAX"
    assert H.undefined_names("from os import *\nprint(sep)\n", "star")[0][1] == "STAR-IMPORT"


def test_crlf_helpers():
    assert not H.has_lf_only_newline(b"a\r\nb\r\n")
    assert H.has_lf_only_newline(b"a\r\nb\n")
    assert not H.has_lf_only_newline(b"")
    assert H.to_crlf(b"a\nb\r\nc\n") == b"a\r\nb\r\nc\r\n"


def test_repo_file_walk_reads_only_the_source_folders_and_named_root_files():
    # Files the owner's checkout holds that are not repo source must never be read.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        inside = ("scripts/b.py", "src/a/z.py", "src/a/b.py", "tests/t.py", "docs/n.md",
                  "pyproject.toml")
        outside = ("archive/old.py", "probe_results/x.md", ".vscode/settings.json",
                   ".mypy_cache/3.13/x.json", "notebooks/n.py", "stray.py",
                   "src/a/__pycache__/z.py", "audit/review_sheet.csv")
        for rel in inside + outside:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(b"x = 1\n")
        got = [p.relative_to(root).as_posix() for p in H.iter_repo_files(root, {".py"})]
        assert got == ["scripts/b.py", "src/a/b.py", "src/a/z.py", "tests/t.py"]
        assert H.non_crlf_files(root) == ["docs/n.md", "pyproject.toml", "scripts/b.py",
                                          "src/a/b.py", "src/a/z.py", "tests/t.py"]


# ---- the gate's repo-wide checks ------------------------------------------------------------
# Each repo-wide check names what it found: a bare failure on the owner's machine cost a run.
def test_repo_has_no_undefined_names():
    found = H.scan_python(ROOT, H.undefined_names)
    assert found == [], "undefined names: " + "; ".join(map(str, found))


def test_repo_has_no_python_312_only_syntax():
    found = H.scan_python(ROOT, H.py312_only_syntax)
    assert found == [], "3.12-only syntax: " + "; ".join(map(str, found))


def test_repo_text_files_are_crlf():
    found = H.non_crlf_files(ROOT)
    assert found == [], "not CRLF (convert, or report if not repo source): " + ", ".join(found)
