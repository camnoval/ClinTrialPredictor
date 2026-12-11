"""What is under data/, and how much of it the current code stands on (D-135). Pure.

Every file is placed against the D-122 manifest: DECLARED (a tier in data_sources.json),
EXCLUDED (a rule in data_registry.EXCLUDED, with its written reason) or UNDECLARED (neither:
D-122 says each new file is declared or excluded, so these are the gaps). Beside that, a
second, weaker opinion: whether live code (src/, scripts/, audit/) NAMES the file or folder
in a string literal. Readers often build names (DrugCentral's tables are fetched through the
extractor's manifest, AACT's as rows__<table>.csv), so NOT NAMED never means unused; it
means "look before deleting". Nothing here deletes or moves anything.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable, Mapping, Optional

CLASS_DECLARED = "declared"
CLASS_EXCLUDED = "excluded"
CLASS_UNDECLARED = "undeclared"
CLASSES = (CLASS_DECLARED, CLASS_EXCLUDED, CLASS_UNDECLARED)

NAMED = "named in live code"
ARCHIVE_ONLY = "named only in archive/"
NOT_NAMED = "not named (may be read under a built name)"


def matching_rule(path: str, excluded: Iterable[tuple]) -> Optional[tuple]:
    """The first (pattern, reason) of `excluded` covering `path`, or None. A pattern ending
    in '/' covers everything below it (data_registry.exclusion_reason's rule)."""
    for pattern, reason in excluded:
        if path == pattern or (pattern.endswith("/") and path.startswith(pattern)):
            return pattern, reason
    return None


def classify(path: str, declared: Mapping, excluded: Iterable[tuple]) -> tuple:
    """-> (class, key): the tier for a declared file, the rule's pattern for an excluded one,
    '' for an undeclared one. A declared file is declared even if a rule also covers it."""
    if path in declared:
        return CLASS_DECLARED, declared[path]
    rule = matching_rule(path, excluded)
    if rule is not None:
        return CLASS_EXCLUDED, rule[0]
    return CLASS_UNDECLARED, ""


def summarise(files: Iterable[tuple], declared: Mapping, excluded: Iterable[tuple]) -> dict:
    """files: (path, bytes, mtime). -> {'totals': {class: [files, bytes]},
    'tiers': {tier: [files, bytes]}, 'rules': {pattern: [files, bytes, newest mtime]},
    'declared': [(path, bytes, tier)], 'undeclared': [(path, bytes, mtime)],
    'absent': declared paths not on disk}; lists sorted by bytes, largest first."""
    totals = {c: [0, 0] for c in CLASSES}
    tiers, rules = defaultdict(lambda: [0, 0]), {}
    dec, und, seen = [], [], set()
    for path, size, mtime in files:
        cls, key = classify(path, declared, excluded)
        totals[cls][0] += 1
        totals[cls][1] += size
        if cls == CLASS_DECLARED:
            seen.add(path)
            tiers[key][0] += 1
            tiers[key][1] += size
            dec.append((path, size, key))
        elif cls == CLASS_EXCLUDED:
            r = rules.setdefault(key, [0, 0, mtime])
            r[0] += 1
            r[1] += size
            r[2] = max(r[2], mtime)
        else:
            und.append((path, size, mtime))
    order = lambda rows: sorted(rows, key=lambda r: (-r[1], r[0]))  # noqa: E731
    return {"totals": totals, "tiers": dict(tiers), "rules": rules, "declared": order(dec),
            "undeclared": order(und), "absent": sorted(set(declared) - seen)}


LIVE_DIRS = ("src", "scripts", "audit")
CODE_SUFFIXES = (".py", ".ps1", ".R")
# Code that names data files only to LIST them, never to read them: the manifest's own code
# names every declared and excluded file by design (counting it made every exclusion rule
# look "named": the owner's run 20261210_1051, D-135 RESULT); inspect_data_dir.py is the
# Gen-1 inventory, whose EXPECTED list names Gen-1 files it only reports on.
REGISTRY_FILES = frozenset({"src/trial_pos/services/data_registry.py",
                            "scripts/build_data_registry.py",
                            "scripts/inspect_data_dir.py",
                            "src/trial_pos/services/data_usage.py",
                            "audit/probe_data_usage.py"})


def is_live_code(rel: str) -> bool:
    """`rel` (repo-relative, '/'-separated) is code whose string literals count as naming a
    data file: under LIVE_DIRS, a code suffix, not a cache, not the registry's own code."""
    parts = rel.split("/")
    return (len(parts) > 1 and parts[0] in LIVE_DIRS and "__pycache__" not in parts
            and rel.endswith(CODE_SUFFIXES) and rel not in REGISTRY_FILES)


def literal_pattern(component: str):
    """A regex finding `component` as a whole path component inside a quoted string literal:
    "pg", "data/pg/aact" and 'data\\\\pg' all name the folder pg; "pgdump" does not."""
    c = re.escape(component)
    sep = r"(?:/|\\\\|\\)"
    return re.compile(r"[\"'](?:[^\"'\n]*" + sep + r")?" + c + r"(?:" + sep + r"[^\"'\n]*)?[\"']")


def mention(component: str, live_texts: Iterable[str], archive_texts: Iterable[str]) -> str:
    """NAMED, ARCHIVE_ONLY or NOT_NAMED for a file's base name or a folder's name."""
    pat = literal_pattern(component)
    if any(pat.search(t) for t in live_texts):
        return NAMED
    if any(pat.search(t) for t in archive_texts):
        return ARCHIVE_ONLY
    return NOT_NAMED


def rule_component(pattern: str) -> str:
    """The name to look for in code for an exclusion rule: a folder rule's last folder
    ('data/models_repro/' -> 'models_repro'), a file rule's base name."""
    return pattern.rstrip("/").rsplit("/", 1)[-1]
