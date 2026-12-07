#!/usr/bin/env python3
"""D-121 (2026-12-06): compare a rerun of train_target.py with the served run.

Not good if any prediction or metric differs (services/run_comparison.py). Exit 0 when
identical, 1 when anything differs or a file is missing.

Usage (PowerShell), from the repo root:
  python audit\\compare_model_runs.py --target endpoint_met --a data\\models --b data\\models_repro
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import run_comparison as C  # noqa: E402
from trial_pos.services.trial_features import TARGETS  # noqa: E402

PREDICTIONS, METRICS = "predictions.csv", "metrics.json"   # scripts/train_target.py
SHOW = 20                                                  # differences printed per file


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", required=True, choices=TARGETS)
    ap.add_argument("--a", type=Path, required=True, help="the served models folder")
    ap.add_argument("--b", type=Path, required=True, help="the rerun's models folder")
    args = ap.parse_args()
    da, db = args.a / args.target, args.b / args.target
    for p in (da / PREDICTIONS, db / PREDICTIONS, da / METRICS, db / METRICS):
        if not p.exists():
            print(f"!! {p} not found. Nothing concluded.")
            return 1
    ma = json.loads((da / METRICS).read_text(encoding="utf-8"))
    mb = json.loads((db / METRICS).read_text(encoding="utf-8"))
    rows = []
    for d in (da, db):
        with (d / PREDICTIONS).open(newline="", encoding="utf-8") as f:
            rows.append(list(csv.reader(f)))
    va, vb = C.versions_of(ma), C.versions_of(mb)
    print(f"target {args.target}\n  versions a {va}\n  versions b {vb}"
          + ("" if va == vb else "\n  !! library versions differ: a numeric difference "
                                 "below may be theirs, not the code's"))
    dm, dp = C.metric_differences(ma, mb), C.prediction_differences(*rows)
    print(f"  metrics: {len(dm)} differing values; predictions: {len(dp)} differing rows "
          f"(of {len(rows[0]) - 1} and {len(rows[1]) - 1})")
    for path, x, y in dm[:SHOW]:
        print(f"    {path}: {x!r} -> {y!r}")
    for i, x, y in dp[:SHOW]:
        print(f"    row {i}: {x} -> {y}")
    verdict = "IDENTICAL" if not dm and not dp else "DIFFERENT"
    print(f"VERDICT: {verdict}")
    return 0 if verdict == "IDENTICAL" else 1


if __name__ == "__main__":
    sys.exit(main())
