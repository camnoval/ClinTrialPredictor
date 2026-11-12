#!/usr/bin/env python3
"""The middle-band report (D-75): does each served model still separate the trials a team
would actually bring? READ-ONLY. Reads data/models/<target>/predictions.csv (the test side,
scored once by train_target.py) and changes nothing; no model is refitted.

Usage (PowerShell), one line:
  python audit\\probe_middle_band.py | Out-File -Encoding utf8 probe_middle_band_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import band_metrics as B  # noqa: E402
from trial_pos.services.trial_features import TARGETS  # noqa: E402

PREDICTIONS = "predictions.csv"
NEED = ("nct_id", "label", "reference", "headline")
SERVED = "served"          # D-77: the probabilities served (recalibrated when adopted)


def _iv(t, fmt: str = "+.4f") -> str:
    return f"[{t[0]:{fmt}}, {t[1]:{fmt}}]"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models-dir", type=Path, default=Path("data") / "models")
    args = ap.parse_args()
    print("=" * 78 + "\nMIDDLE BAND (D-75): test trials whose prediction lies between the "
          f"{100 * B.BAND_LOWER:.0f}th and {100 * B.BAND_UPPER:.0f}th percentiles of the same "
          "predictions\n" + "=" * 78)
    print("  a REPORT: nothing is chosen by it. A narrower range lowers AUROC for any model; "
          "the question is only whether the band AUROC's interval clears "
          f"{B.NO_DISCRIMINATION}")
    seen = 0
    for t in TARGETS:
        path = args.models_dir / t / PREDICTIONS
        if not path.exists():
            print(f"\n  {t}: {path} not found (not trained yet)")
            continue
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        if not rows or any(c not in rows[0] for c in NEED):
            raise SystemExit(f"!! {path}: columns {NEED} not all present. Nothing concluded.")
        y = [int(r["label"]) for r in rows]
        col = SERVED if SERVED in rows[0] else "headline"
        b = B.band_report([float(r[col]) for r in rows],
                          [float(r["reference"]) for r in rows], y)
        seen += 1
        print(f"\n  {t}: test n {len(rows)}, positive {sum(y)}; read column {col!r}")
        if b is None:
            print("    the band holds one class only: nothing to rank")
            continue
        print(f"    band: predictions {b.lower:.3f} to {b.upper:.3f}; n {b.n}, events {b.events}")
        print(f"    AUROC in band {b.auroc:.3f} {_iv(b.auroc_interval, ".3f")} | phase-rate reference "
              f"{b.reference_auroc:.3f} on the same trials")
        print(f"    Brier skill vs reference in band {b.skill:+.4f} {_iv(b.skill_interval)}")
        print(f"    calibration in band: mean predicted {b.mean_predicted:.3f}, observed "
              f"{b.observed:.3f}")
        print(f"    tails: below the band n {b.below_n} observed {b.below_observed:.3f} | "
              f"above n {b.above_n} observed {b.above_observed:.3f}")
        v = B.ranks_in_band(b)
        print("    ranks inside the band: " + {True: "YES (interval above 0.5)",
                                                 False: "NO (interval reaches 0.5)",
                                                 None: "undefined"}[v])
    if not seen:
        raise SystemExit("!! no predictions file found. Nothing concluded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
