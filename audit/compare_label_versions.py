#!/usr/bin/env python3
"""D-124: market labels before and after a rebuild, trial by trial (old -> new).

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_label_versions.py --old OLD.csv --new data\\labels_unii\\trial_targets.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import market_columns  # noqa: E402
from trial_pos.services import label_fix_sizing as Z  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.training_design import (  # noqa: E402
    MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS,
)

SHOWN = {"": "none"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, required=True)
    args = ap.parse_args()
    for w in (MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS):
        col = market_columns(w)[2]
        pairs, only_old, only_new = Z.label_transitions(
            I.read_all(args.old, ("nct_id", col)), I.read_all(args.new, ("nct_id", col)), col)
        moved = sum(n for (a, b), n in pairs.items() if a != b)
        print(f"\n{col}: {moved:,} trials changed label; only in old {only_old:,}, only in "
              f"new {only_new:,}")
        for (a, b), n in sorted(pairs.items()):
            if a != b:
                print(f"    {SHOWN.get(a, a):>4} -> {SHOWN.get(b, b):<4} {n:6,}")
        for lab in ("1", "0"):
            print(f"    labelled {lab}: {sum(n for (a, _b), n in pairs.items() if a == lab):,} "
                  f"-> {sum(n for (_a, b), n in pairs.items() if b == lab):,}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
