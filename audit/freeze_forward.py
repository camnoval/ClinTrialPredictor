#!/usr/bin/env python3
"""D-178 (2026-12-20): the forward freeze, as of the AACT snapshot (2026-10-01). Every drug trial of
phase 2 or later whose readout can still come after the snapshot is scored by the frozen
registration-only endpoint met model (D-176) from the snapshot's own values, and the predictions
are written with the hashes of everything they were made from. Nothing dated after the snapshot is
read: no price, no release, no posted result. The trade rule is fixed after D-178's sizing and
before any price after 2026-10-01 is read; grading comes after that.

  .venv\\Scripts\\python.exe audit\\freeze_forward.py --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_prices as FP  # noqa: E402
import find_announcements as FA  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
from trial_pos.services import aact_snapshot as SNAP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.population import is_actual_date, parse_date, tribool  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
SUBMITTED = output_name("studies", "study_first_submitted_date")
PREDICTIONS_FILE = "forward_predictions.csv"
MANIFEST_FILE = "forward_freeze.json"
CODE = ("audit/freeze_forward.py", "audit/read_market_reaction.py", "src/trial_pos/services/market_trading.py",
        "src/trial_pos/services/modeling.py", "src/trial_pos/services/trial_features.py")
COLUMNS = ("nct_id", "tier", "phase", "primary_completion_date", "primary_completion_date_type", "overall_status",
           "registration_only_prediction", "training_phase_rate", "score")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rule(f"D-178, THE FORWARD FREEZE (as of the AACT snapshot, {T.FORWARD_FROM}; nothing dated after it is read)")
    fit = RMR.registration_only_fit()
    print(fit.line)
    cols = (I.NCT, "phase", "overall_status") + MR.POPULATION_COLUMNS
    aact = {r[I.NCT]: r for r in I.read_rows(FA.AACT_LABELS, cols)}
    registered = {r[I.NCT]: parse_date(r[SUBMITTED]) for r in I.read_rows(FIELDS, (I.NCT, SUBMITTED))}
    feats = {r[I.NCT]: r for r in I.read_rows(fit.features_path, (I.NCT,))}
    out, keep = Counter(), []
    for n in sorted(aact):
        r = aact[n]
        why, tier = T.forward_reason(tribool(r.get("is_drug_trial")), FP.phase_group(r.get("phase") or "") == FP.LATER,
                                     registered.get(n), r.get("overall_status") or "",
                                     parse_date(r.get("primary_completion_date")),
                                     is_actual_date(r.get("primary_completion_date_type")), n in feats)
        if why:
            out[why] += 1
        else:
            keep.append((n, tier))
    print(f"  AACT trials {len(aact):,}; in the freeze {len(keep):,}; out, by first reason: "
          + "; ".join(f"{k} {v:,}" for k, v in out.most_common()))
    tiers = Counter(t for _n, t in keep)
    print("  tiers: " + "; ".join(f"{k} {v:,}" for k, v in sorted(tiers.items())))
    ids = [n for n, _t in keep]
    rows = [feats[n] for n in ids]
    pred = np.asarray(fit.predict(rows), dtype=float)
    prate = np.asarray(fit.phase_rate(rows), dtype=float)
    ppath = args.out_dir / PREDICTIONS_FILE
    with ppath.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for (n, tier), a, b in zip(keep, pred, prate):
            r = aact[n]
            w.writerow((n, tier, r.get("phase") or "", r.get("primary_completion_date") or "",
                        r.get("primary_completion_date_type") or "", r.get("overall_status") or "",
                        f"{a:.6f}", f"{b:.6f}", f"{a - b:.6f}"))
    labels_dir, _f, models_dir = I.target_dirs(RMR.TARGET)
    inputs = {"features": fit.features_path, "metrics": models_dir / RMR.TARGET / RMR.METRICS,
              "targets": labels_dir / RF.TARGETS, "trial_labels": FA.AACT_LABELS, "registration_fields": FIELDS}
    manifest = {
        "decision": "D-178", "as_of": T.FORWARD_FROM.isoformat(),
        "aact_snapshot": {"file": SNAP.PINNED.file, "sha256": SNAP.PINNED.sha256},
        "written": datetime.now().isoformat(timespec="seconds"), "model": fit.line.strip(),
        "predictions": {"file": PREDICTIONS_FILE, "rows": len(ids), "sha256": sha256(ppath)},
        "inputs": {k: {"path": str(v), "sha256": sha256(v)} for k, v in inputs.items()},
        "code": {c: sha256(ROOT / c) for c in CODE},
        "rule": "no price, release or posted result dated after as_of is read before the trade rule is fixed (D-178)",
    }
    (args.out_dir / MANIFEST_FILE).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"  {PREDICTIONS_FILE}: {len(ids):,} trials; SHA-256 {manifest['predictions']['sha256']}")
    print(f"  {MANIFEST_FILE}: the inputs' and the code's SHA-256, the snapshot, the time written")
    rule("WHEN THEY READ OUT (the snapshot's primary completion dates; a readout follows, a median 60 days later)")
    by_q = Counter()
    for n, tier in keep:
        d = parse_date(aact[n].get("primary_completion_date"))
        by_q[(tier, f"{d.year} Q{(d.month - 1) // 3 + 1}" if d else "unknown")] += 1
    for tier in sorted(tiers):
        print(f"  {tier}: " + ", ".join(f"{q} {k:,}" for (t, q), k in sorted(by_q.items()) if t == tier))
    stale = sum(1 for n, tier in keep if tier == T.TIER_COMING
                and (parse_date(aact[n].get("primary_completion_date")) or T.FORWARD_FROM) < T.FORWARD_FROM)
    print(f"  of those still to come, an anticipated date already past at the snapshot (a stale record): {stale:,}")
    ph = Counter(aact[n].get("phase") or "" for n in ids)
    print("  by phase: " + "; ".join(f"{k} {v:,}" for k, v in sorted(ph.items())))
    qs = np.quantile(pred, [0.1, 0.5, 0.9]) if len(pred) else [float("nan")] * 3
    print(f"  predictions: 10th percentile {qs[0]:.3f}, median {qs[1]:.3f}, 90th {qs[2]:.3f}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing frozen.")
