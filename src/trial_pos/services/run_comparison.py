"""Compare two runs of scripts/train_target.py (D-121, 2026-12-06).

Used to show that a refactor reproduces the served models exactly: the switched
train_target.py is rerun into a separate folder and compared with the served one. Not good
if ANY prediction or ANY metric differs; no tolerance, because the run is deterministic
(fixed seeds) and a tolerance would hide a changed split. The recorded library versions are
reported apart: if they differ, a numeric difference may be theirs, not the code's.

D-121 addendum (2026-12-07): the first reproduction ran under numpy 2.5.2 against models
trained under 2.3.0. All 3,950 test predictions matched, but 34 metrics differed (most in the
16th digit, the logistic comparison model's near the 7th). A no-tolerance comparison across
library versions cannot separate the code from the libraries, so a model comparison is a
code check only when the versions match; across versions it is reported, largest difference
first. A code check must train nothing: D-121's was the split compared ID by ID
(archive/retired/audit/compare_splits.py, IDENTICAL on 2026-12-07)."""
from __future__ import annotations

from typing import Iterable

VERSIONS_PATH = ("final_model", "versions")


def _walk(a, b, path: tuple, out: list, skip: frozenset) -> None:
    if path in skip:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append((".".join(map(str, path + (k,))), a.get(k, "<absent>"),
                            b.get(k, "<absent>")))
            else:
                _walk(a[k], b[k], path + (k,), out, skip)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, path + (i,), out, skip)
    elif a != b or type(a) is not type(b):
        out.append((".".join(map(str, path)), a, b))


def metric_differences(a: dict, b: dict, skip: Iterable = (VERSIONS_PATH,)) -> list:
    """-> [(dotted path, value in a, value in b)] for every leaf that differs, in path
    order. Paths in ``skip`` (tuples) are not compared."""
    out = []
    _walk(a, b, (), out, frozenset(tuple(s) for s in skip))
    return out


def versions_of(metrics: dict) -> dict:
    node = metrics
    for k in VERSIONS_PATH:
        node = node.get(k, {}) if isinstance(node, dict) else {}
    return node


def prediction_differences(a_rows: list, b_rows: list) -> list:
    """-> [(row number, row in a, row in b)] for rows that differ, row order included (the
    test side is sorted by NCT ID, so a moved row is a changed split)."""
    out = []
    for i in range(max(len(a_rows), len(b_rows))):
        x = a_rows[i] if i < len(a_rows) else None
        y = b_rows[i] if i < len(b_rows) else None
        if x != y:
            out.append((i + 1, x, y))
    return out


def largest_numeric_difference(diffs: list):
    """-> (path, |a - b|) of the largest difference between two numbers in ``diffs`` (from
    metric_differences), or None when no differing pair is numeric on both sides."""
    best = None
    for path, a, b in diffs:
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
                and not isinstance(a, bool) and not isinstance(b, bool):
            gap = abs(a - b)
            if best is None or gap > best[1]:
                best = (path, gap)
    return best
