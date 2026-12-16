#!/usr/bin/env python3
"""D-151 (2026-12-15): the December check (services/december_check.py), an early
out-of-sample look at endpoint met: trials without a result in the October snapshot that have
posted one since, scored by the served model from their OCTOBER features (nothing refit) and
graded by December's results. Report-only; never touches the October files.

  --write-ids FILE   the candidates (October, unlabelled for want of a result, in the features
                     file), one nct_id per line, for scripts\\pull_aact_results.py --ids-file
  --labels FILE      December's trial_labels.csv from that pull: relabel, then grade

Usage (PowerShell), from the repo root (scripts\\run_december_check.ps1 runs all of it):
  .venv\\Scripts\\python.exe audit\\december_check.py --write-ids <file>
  .venv\\Scripts\\python.exe audit\\december_check.py --labels data\\aact_202612\\trial_labels.csv
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import load_primary_classes, load_submitted_dates, read_csv  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from train_target import PHASE_FEATURE  # noqa: E402
from trial_pos.services import december_check as DC  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import recalibration as RC  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

T = TARGET_ENDPOINT_MET
OCT_FIELDS = Path("data") / "aact" / "trial_registration_fields.csv"
OCT_TITLES = Path("data") / "aact" / "trial_design_outcomes.csv"
# The served model's own test side (§2, train_endpoint_met_20261001_attempt3_d80.txt).
LOGGED = ("skill +0.0963 [+0.0784, +0.1135]; Brier 0.210 (phase rate 0.233); AUROC 0.713 "
          "(phase rate 0.616); calibration error 0.020; 3,950 trials started 2017 on, 59.1% met")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-ids", type=Path, default=None)
    ap.add_argument("--labels", type=Path, default=None)
    ap.add_argument("--min-graded", type=int, default=DC.MIN_GRADED,
                    help="the floor (D-151: 200, fixed before the run); lower only as the "
                         "owner's logged override (D-152), and the output says so")
    args = ap.parse_args()
    if (args.write_ids is None) == (args.labels is None):
        sys.exit("!! give --write-ids or --labels. Nothing done.")
    labels_dir, features_dir, models_dir = I.target_dirs(T)
    features_path = features_dir / RF.FEATURES
    features = {r[I.NCT]: r for r in I.read_rows(features_path, (I.NCT,))}
    october = list(I.read_rows(labels_dir / RF.TARGETS,
                               ("nct_id", "endpoint_met_label", "endpoint_met_reason")))
    cands, reasons = DC.candidates(october, features)
    rule("0. THE CANDIDATES (October: in the features file, unlabelled for want of a result)")
    print(f"  {len(cands):,}: " + "; ".join(f"{k} {v:,}" for k, v in reasons.most_common()))
    if args.write_ids:
        args.write_ids.parent.mkdir(parents=True, exist_ok=True)
        args.write_ids.write_text("\n".join(cands) + "\n", encoding="utf-8")
        print(f"  written to {args.write_ids}")
        return 0

    man = Path(str(args.labels) + ".manifest.json")
    as_of = json.loads(man.read_text(encoding="utf-8")).get("as_of") if man.exists() else None
    if as_of is None:
        sys.exit(f"!! {man} has no as_of: the pull's date is unknown. Nothing concluded.")
    want = set(cands)
    dec = [r for r in read_csv(args.labels) if r["nct_id"] in want]
    rel = DC.relabel(dec, load_submitted_dates(OCT_FIELDS), load_primary_classes(OCT_TITLES))
    keep, why = DC.graded(cands, rel)
    labelled_oct = {r["nct_id"] for r in october if r["endpoint_met_label"] != ""}
    if set(keep) & labelled_oct:
        sys.exit("!! a graded trial carries an October label: the check is not out-of-sample. "
                 "Nothing concluded.")
    rule(f"1. DECEMBER (pull as_of {as_of}): {len(keep):,} GRADED")
    print(f"  December rows for the candidates {len(dec):,}; not graded: " + "; ".join(
        f"{k} {v:,}" for k, v in why.most_common()))
    months = Counter(rel[n][3].strftime("%Y-%m") for n in keep if rel[n][3])
    print("  graded by month the result was first posted: " + "; ".join(
        f"{k} {v:,}" for k, v in sorted(months.items())))
    print(f"  files: model {sha256(I.served_model_path(models_dir, T))[:16]}; October features "
          f"{sha256(features_path)[:16]}; December labels {sha256(args.labels)[:16]}")
    stop = DC.size_ok(len(keep), args.min_graded)
    if stop:
        print(f"  {stop}")
        return 0
    below = len(keep) < DC.MIN_GRADED
    if below:
        print(f"  !! {len(keep)} graded, BELOW the floor of {DC.MIN_GRADED} fixed before the run "
              f"(D-151): read on the owner's override (D-152); INDICATIVE ONLY, nothing concluded")

    ids = sorted(keep)
    y = np.array([keep[n] for n in ids])
    m = I.load_served(models_dir, T)
    p = RC.apply_shift(M.predict(m["fitted"], [features[n] for n in ids]), m.get("logit_shift", 0.0))
    data, _ = I.load_labelled(labels_dir / RF.TARGETS, OCT_FIELDS, features_path, LABEL_COLUMN[T])
    sides = TS.split_sides(T, data.label, data.readout, data.start, data.rows)
    table = M.rate_table([data.rows[n][PHASE_FEATURE] for n in sides.train],
                         [data.label[n] for n in sides.train])
    ref = M.rate_predict(table, [features[n][PHASE_FEATURE] for n in ids])
    skill = M.brier_skill(p, ref, y)
    lo, hi = M.paired_bootstrap(lambda a, b, t: M.brier_skill(a, b, t), (p, ref, y))
    rule("2. THE GRADE (served model, October features, logit shift "
         f"{m.get('logit_shift', 0.0):+.4f}; reference: the training side's phase rate)")
    print(f"  observed {y.mean():.3f} met; mean predicted {p.mean():.3f} (phase rate {ref.mean():.3f})")
    print(f"  Brier {M.brier(p, y):.4f} (phase rate {M.brier(ref, y):.4f}); SKILL {skill:+.4f} "
          f"[{lo:+.4f}, {hi:+.4f}]")
    print(f"  AUROC {M.auroc(p, y):.3f} (phase rate {M.auroc(ref, y):.3f}); log loss "
          f"{M.log_loss(p, y):.3f} (phase rate {M.log_loss(ref, y):.3f}); calibration error "
          f"{M.ece(p, y):.3f}")
    q = np.quantile(p, [0.25, 0.75])
    for name, mask in (("bottom quarter", p < q[0]), ("middle half", (p >= q[0]) & (p < q[1])),
                       ("top quarter", p >= q[1])):
        print(f"  {name:14s} {int(mask.sum()):5,}: observed {y[mask].mean():.3f}, predicted "
              f"{p[mask].mean():.3f}")
    print("  reliability (predicted band: n, mean predicted, observed):")
    for a, b, k, mp, oy in M.reliability(p, y):
        print(f"    {a:.1f}-{b:.1f}: {k:5,}  {mp:.3f}  {oy:.3f}")
    ph = Counter(features[n][PHASE_FEATURE] for n in ids)
    print("  by phase: " + "; ".join(f"{k or 'unknown'} {v:,} {pct(v, len(ids))}"
                                     for k, v in ph.most_common()))
    rule("3. READING (fixed before the run, D-151)")
    print(f"  {DC.verdict(skill, lo, hi)}"
          + (f" (INDICATIVE ONLY: {len(keep)} graded, under the floor of {DC.MIN_GRADED})"
             if below else ""))
    print(f"  the model's own test side, for comparison: {LOGGED}")
    print("  Caveats: results posted to ClinicalTrials.gov often follow a press release, so this "
          "is out-of-sample for the model, not before the market; quick posters are over-"
          "represented; endpoint met only (advancement's window cannot close in months).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
