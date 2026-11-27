#!/usr/bin/env python3
"""D-106 (2026-11-18): carry the owner's reviewed answers into a fresh draw of the same seed.
A recurring trial whose matches are unchanged keeps its answers; a moved label is flagged on
its 'label looks wrong' mark; new or changed trials are left blank with a note, so the scorer
refuses the sheet until they are answered. Never overwrites a sheet that holds answers.

Usage (PowerShell), one per block:
  python audit\\carry_review_answers.py
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from draw_review_sample import SHEET_COLUMNS, SHEET_ENCODING, sheet_path  # noqa: E402
from trial_pos.services import review_sample as S  # noqa: E402

csv.field_size_limit(10 ** 9)
SAME_COLUMNS = ("tested_agents", "registry_names")      # what a reviewer judged
SCORED_DIR = Path("audit") / "scored"


def read_sheet(path: Path) -> list:
    if not path.exists():
        raise SystemExit(f"!! {path} not found")
    with path.open(newline="", encoding=SHEET_ENCODING) as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != SHEET_COLUMNS:
            raise SystemExit(f"!! {path}: columns changed from {SHEET_COLUMNS}")
        return list(reader)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sheet = sheet_path(S.REVIEW_SEED)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from-sheet", type=Path, default=SCORED_DIR / sheet.name)
    ap.add_argument("--sheet", type=Path, default=sheet)
    args = ap.parse_args()
    old, new = read_sheet(args.from_sheet), read_sheet(args.sheet)
    try:
        todo = S.carry_answers(new, old, "drug_right", "label_looks_wrong", "note",
                               SAME_COLUMNS, "label_w5")
    except ValueError as exc:
        raise SystemExit(f"!! {exc}. Nothing written.")
    with args.sheet.open("w", newline="", encoding=SHEET_ENCODING) as f:
        w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(new)
    print(f"  carried {len(new) - sum(1 for _n, why in todo if why in (S.CARRY_NEW, S.CARRY_MATCH_CHANGED))}"
          f" of {len(new)} rows from {args.from_sheet}; {len(todo)} rows to look at:")
    for n, why in todo:
        print(f"    row {n:3d}  {why}")
    print("  Answer the blank rows (and re-check flagged marks) in Excel, save as CSV UTF-8, "
          "then run score_review_sample.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
