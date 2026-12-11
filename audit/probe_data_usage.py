#!/usr/bin/env python3
"""D-135: everything under data\\, against the D-122 manifest, by size (services/data_usage.py).

Read-only; hashes nothing (build_data_registry.py --check / --verify do that), so it takes
seconds. Prints:
  1. totals: declared (by tier), excluded, undeclared: files and size;
  2. each exclusion rule: files, size, newest change, whether live code names it, its reason;
  3. undeclared files (D-122: each must be declared or excluded with a reason);
  4. declared files not named in live code, and declared files absent from disk;
  5. the largest files overall.
"Named in live code" is a weak signal: readers often build names (DrugCentral's tables come
through the extractor's manifest), so "not named" means look before deleting, never unused.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_data_usage.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import data_usage as U  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

DATA = ROOT / R.DATA_ROOT
ARCHIVE_DIRS = ("archive",)
TOP_FILES = 15
MAX_LISTED = 60                       # undeclared files listed one by one; the rest summed
REASON_WIDTH = 70


def _size(n: int) -> str:
    for unit, div in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= div:
            return f"{n / div:,.2f} {unit}"
    return f"{n:,} B"


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def _texts(dirs, keep) -> list:
    out = []
    for d in dirs:
        for p in sorted((ROOT / d).rglob("*")):
            if p.is_file() and keep(p.relative_to(ROOT).as_posix()):
                out.append(p.read_text(encoding="utf-8", errors="replace"))
    return out


def _archive_code(rel: str) -> bool:
    return rel.endswith(U.CODE_SUFFIXES) and "__pycache__" not in rel


def _files() -> list:
    out = []
    for dirpath, dirnames, filenames in os.walk(DATA):
        dirnames.sort()
        for f in sorted(filenames):
            p = Path(dirpath) / f
            st = p.stat()
            out.append((p.relative_to(ROOT).as_posix(), st.st_size, st.st_mtime))
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    if not DATA.is_dir():
        sys.exit(f"!! {DATA} not found. Nothing concluded.")
    reg = json.loads((ROOT / "data_sources.json").read_text(encoding="utf-8"))
    declared = {f["path"]: f["tier"] for f in reg["files"]}
    files = _files()
    s = U.summarise(files, declared, R.EXCLUDED)
    live, archive = _texts(U.LIVE_DIRS, U.is_live_code), _texts(ARCHIVE_DIRS, _archive_code)
    total = sum(b for _, b, _ in files)
    print(f"{DATA}: {len(files):,} files, {_size(total)}; manifest declares {len(declared)}")

    rule("1. TOTALS BY CLASS (the D-122 manifest)")
    for c in U.CLASSES:
        n, b = s["totals"][c]
        print(f"  {c:11s} {n:9,} files {_size(b):>12s}  {pct(b, total):>7}")
    for t in sorted(s["tiers"]):
        n, b = s["tiers"][t]
        print(f"    declared, tier {t:8s} {n:5,} files {_size(b):>12s}")

    rule("2. EXCLUSION RULES: files, size, newest change, named in live code, reason")
    for pattern, (n, b, newest) in sorted(s["rules"].items(), key=lambda kv: -kv[1][1]):
        reason = dict(R.EXCLUDED)[pattern]
        named = U.mention(U.rule_component(pattern), live, archive)
        print(f"  {pattern}\n      {n:,} files, {_size(b)}, newest {_day(newest)}; {named}\n"
              f"      reason: {reason[:REASON_WIDTH]}{'...' if len(reason) > REASON_WIDTH else ''}")
    unused_rules = [p for p, _ in R.EXCLUDED if p not in s["rules"]]
    if unused_rules:
        print("  rules matching nothing on disk: " + ", ".join(unused_rules))

    rule("3. UNDECLARED FILES (neither declared nor excluded: D-122 gaps)")
    und = s["undeclared"]
    if not und:
        print("  none")
    for p, b, m in und[:MAX_LISTED]:
        print(f"  {_size(b):>12s}  {_day(m)}  {p}  [{U.mention(Path(p).name, live, archive)}]")
    if len(und) > MAX_LISTED:
        rest = und[MAX_LISTED:]
        print(f"  ... and {len(rest):,} more, {_size(sum(b for _, b, _ in rest))}")

    rule("4. DECLARED FILES: those not named in live code; those absent from disk")
    quiet = [(p, b, t) for p, b, t in s["declared"]
             if U.mention(Path(p).name, live, archive) != U.NAMED]
    for p, b, t in quiet:
        print(f"  {_size(b):>12s}  {t:8s} {p}")
    print(f"  {len(quiet)} of {len(s['declared'])} declared files not named by base name "
          "(most are read under a built name; check before acting)")
    for p in s["absent"]:
        print(f"  ABSENT: {p}")

    rule(f"5. THE {TOP_FILES} LARGEST FILES")
    for p, b, m in sorted(files, key=lambda r: (-r[1], r[0]))[:TOP_FILES]:
        c, k = U.classify(p, declared, R.EXCLUDED)
        print(f"  {_size(b):>12s}  {_day(m)}  {c:10s} {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
