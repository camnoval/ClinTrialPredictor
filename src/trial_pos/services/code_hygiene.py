"""Repository hygiene checks run by the gate on both machines (D-121, 2026-12-06).

These lived as throwaway sandbox scripts and were lost when the sandbox reset; they are now a
tested service called from tests/test_hygiene.py, so they run under pytest (the owner's
machine) and under tests/_run_stdlib.py (the assistant's sandbox) alike.

Three checks, each returning a sorted list of findings (empty = clean):

1. ``undefined_names``: names a module reads that nothing defines (a ``symtable`` walk). It
   catches the NameError that only fires when a rarely used branch runs. Limitation: names
   created dynamically (``globals()[...] = ``, ``from x import *``) are not seen; a module
   with a star import is skipped and reported as such.
2. ``py312_only_syntax``: syntax that Python 3.12 accepts and 3.11 rejects. The owner's
   machine may run 3.11 (pyproject: requires-python >= 3.11); the sandbox runs 3.12, where
   ``compile()`` cannot see the difference. On 3.12+ the f-string tokens and the AST are
   scanned; on 3.11 ``compile()`` itself rejects the same code, so both machines enforce it.
   Limitation: 3.12-only standard-library APIs are not checked (none are used today).
3. ``non_crlf_files``: repo text files with any newline not preceded by a carriage return
   (the owner's rule: repo files are CRLF).
"""
from __future__ import annotations

import ast
import builtins
import io
import symtable
import sys
import tokenize
from pathlib import Path
from typing import Iterable

# The checks read ONLY the repo's own source: these folders and these root files. An
# explicit scope, not a list of exclusions: the owner's checkout also holds files that were
# never part of the repo (editor settings, tool caches, run outputs), and a check that walked
# the whole folder failed on one of them there while passing in the sandbox (2026-12-06).
# archive/ (retired code) and probe_results/ (evidence from runs) are deliberately outside.
SOURCE_DIRS = ("src", "scripts", "audit", "tests", "docs")
ROOT_FILES = (".gitattributes", ".gitignore", "README.md", "config.yaml", "data_sources.json",
              "environment.yml", "pyproject.toml")
# Inside the source folders, generated artefacts are skipped.
SKIPPED_DIRS = frozenset({"__pycache__", "trial_pos.egg-info"})
PYTHON_SUFFIX = ".py"
# Text files held to CRLF. Data files (*.csv, *.txt) are excluded: the scripts write them
# (csv module, newline='') or Excel does, and reviewers edit them; they are not source.
CRLF_SUFFIXES = frozenset({".py", ".ps1", ".md", ".toml", ".yaml", ".yml", ".json"})

# Module-level names Python provides without an assignment.
_IMPLICIT_MODULE_NAMES = frozenset({
    "__file__", "__name__", "__doc__", "__builtins__", "__spec__", "__loader__",
    "__package__", "__path__", "__annotations__", "__dict__", "__module__", "__qualname__",
    "__class__", "__debug__",
})
_BUILTINS = frozenset(dir(builtins)) | _IMPLICIT_MODULE_NAMES
# The first Python release whose f-string tokens tokenize separately (PEP 701).
_PEP701_VERSION = (3, 12)
_STRING_PREFIX_CHARS = "rRbBfFuU"
_TRIPLE_SINGLE, _TRIPLE_DOUBLE = "'" * 3, '"' * 3


def iter_repo_files(root: Path, suffixes: Iterable[str], root_files: Iterable[str] = ()) -> list:
    """Files with one of the suffixes under SOURCE_DIRS (skipping SKIPPED_DIRS), plus the
    named root files that exist, sorted by their POSIX path relative to root."""
    suffixes = frozenset(suffixes)
    out = [root / n for n in root_files if (root / n).is_file()]
    for d in SOURCE_DIRS:
        for p in (root / d).rglob("*"):
            rel = p.relative_to(root)
            if p.is_file() and p.suffix in suffixes and not SKIPPED_DIRS & set(rel.parts[:-1]):
                out.append(p)
    return sorted(set(out), key=lambda q: q.relative_to(root).as_posix())


# ---- 1. undefined names -------------------------------------------------------------------
def _module_level_names(top: symtable.SymbolTable) -> set:
    names = {s.get_name() for s in top.get_symbols()
             if s.is_assigned() or s.is_imported() or s.is_namespace()}

    def walk(t):
        for s in t.get_symbols():
            if s.is_declared_global() and (s.is_assigned() or s.is_imported()):
                names.add(s.get_name())
        for c in t.get_children():
            walk(c)

    walk(top)
    return names


def undefined_names(source: str, label: str) -> list:
    """-> sorted (label, scope, name) for each name read but never defined. A file that does
    not parse yields one ('SYNTAX', message) finding instead."""
    try:
        top = symtable.symtable(source, label, "exec")
    except SyntaxError as e:
        return [(label, "SYNTAX", f"line {e.lineno}: {e.msg}")]
    if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)
           for n in ast.walk(ast.parse(source, label))):
        return [(label, "STAR-IMPORT", "skipped: names from a star import cannot be seen")]
    defined = _module_level_names(top) | _BUILTINS
    found = set()

    def walk(t):
        is_module = t.get_type() == "module"
        for s in t.get_symbols():
            if not s.is_referenced():
                continue
            reads_global = s.is_global() or (is_module and not s.is_assigned()
                                              and not s.is_imported())
            if reads_global and s.get_name() not in defined:
                found.add((label, t.get_name(), s.get_name()))
        for c in t.get_children():
            walk(c)

    walk(top)
    return sorted(found)


# ---- 2. Python 3.12-only syntax -----------------------------------------------------------
def _quote_of(token_text: str) -> str:
    """The opening quote sequence of a string or f-string token: one or three quotes."""
    body = token_text.lstrip(_STRING_PREFIX_CHARS)
    return body[:3] if body[:3] in (_TRIPLE_SINGLE, _TRIPLE_DOUBLE) else body[:1]


def _closes(inner: str, outer: str) -> bool:
    """True when a string opened with ``inner`` inside a replacement field of an f-string
    opened with ``outer`` would end the outer one under Python 3.11: a single-quoted outer
    is ended by any string starting with its character; a triple-quoted outer only by the
    same triple."""
    if len(outer) == 1:
        return inner[0] == outer
    return inner == outer


def py312_only_syntax(source: str, label: str, version: tuple = None) -> list:
    """-> sorted (label, line, reason) for syntax Python 3.11 rejects.

    On 3.11 (or ``version`` below 3.12) this is ``compile()``; on 3.12+ it scans for:
    an f-string nested in one that uses the same quote; a backslash or a comment inside an
    f-string's replacement field; ``type X = ...`` statements; PEP 695 type parameters."""
    version = tuple(version or sys.version_info[:2])
    if version < _PEP701_VERSION:
        try:
            compile(source, label, "exec", dont_inherit=True)
        except SyntaxError as e:
            return [(label, e.lineno or 0, f"rejected by Python {version[0]}.{version[1]}: "
                                            f"{e.msg}")]
        return []
    out = set()
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError) as e:
        return [(label, 0, f"does not tokenize: {e}")]
    open_quotes = []                      # one entry per f-string currently open
    fstring_start = getattr(tokenize, "FSTRING_START", None)
    fstring_middle = getattr(tokenize, "FSTRING_MIDDLE", None)
    fstring_end = getattr(tokenize, "FSTRING_END", None)
    for t in tokens:
        line = t.start[0]
        if t.type == fstring_start:
            q = _quote_of(t.string)
            if any(_closes(q, outer) for outer in open_quotes):
                out.add((label, line, "f-string nested in one with the same quote"))
            open_quotes.append(q)
        elif t.type == fstring_end:
            if open_quotes:
                open_quotes.pop()
        elif not open_quotes:
            continue
        elif t.type == tokenize.COMMENT:
            out.add((label, line, "comment inside an f-string replacement field"))
        elif t.type == tokenize.STRING:
            if "\\" in t.string:
                out.add((label, line, "backslash inside an f-string replacement field"))
            if any(_closes(_quote_of(t.string), outer) for outer in open_quotes):
                out.add((label, line, "string reusing the enclosing f-string's quote"))
        elif t.type == fstring_middle and len(open_quotes) > 1 and "\\" in t.string:
            out.add((label, line, "backslash inside an f-string replacement field"))
    try:
        tree = ast.parse(source, label)
    except SyntaxError as e:
        return sorted(out | {(label, e.lineno or 0, f"does not parse: {e.msg}")})
    type_alias = getattr(ast, "TypeAlias", None)
    for node in ast.walk(tree):
        if type_alias is not None and isinstance(node, type_alias):
            out.add((label, node.lineno, "'type' alias statement (PEP 695)"))
        elif getattr(node, "type_params", None):
            out.add((label, node.lineno, "type parameters (PEP 695)"))
    return sorted(out)


# ---- 3. line endings ----------------------------------------------------------------------
def has_lf_only_newline(data: bytes) -> bool:
    """True when some newline in data is not CRLF. Empty or single-line files are fine."""
    return data.count(b"\n") != data.count(b"\r\n")


def to_crlf(data: bytes) -> bytes:
    """Every newline as CRLF; existing CRLFs unchanged."""
    return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


# ---- repo-wide drivers --------------------------------------------------------------------
def scan_python(root: Path, check) -> list:
    out = []
    for p in iter_repo_files(root, {PYTHON_SUFFIX}):
        out.extend(check(p.read_text(encoding="utf-8"), p.relative_to(root).as_posix()))
    return sorted(out)


def non_crlf_files(root: Path) -> list:
    return [p.relative_to(root).as_posix()
            for p in iter_repo_files(root, CRLF_SUFFIXES, ROOT_FILES)
            if has_lf_only_newline(p.read_bytes())]
