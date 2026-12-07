#!/usr/bin/env python3
"""D-113 (2026-11-18): the edge sweep for one target, on the TRAINING SIDE ONLY. Reads the
target's features file, labels and served model; writes nothing; changes no model.

  1. every setting in the family grids (services/edge_sweep.py), fitted on the inner training
     trials, scored on the validation slice (the training side's last 2 years of outcomes);
  2. the five best, each with no calibration, cross-fitted Platt and cross-fitted isotonic;
  3. the winner against the current settings: validation gain with a paired interval, then
     the same two refitted on the trials before the early slice and scored on it (a second
     look that the winner was not picked on);
  4. market only: the after-result feature (the trial's own endpoint-met result) added to the
     winner, on both slices.
The test side is never read.

Usage (PowerShell), one per block:
  python audit\\edge_sweep.py --target market | Out-File -Encoding utf8 probe_results\\edge_sweep_market.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST  # noqa: E402
from build_targets import OUT_TARGETS  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from trial_pos.services import edge_sweep as E  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.eligibility import years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TRAIN, outcome_known_on  # noqa: E402
from trial_pos.services.unii import (  # noqa: E402
    FROZEN_FEATURES_DIR, FROZEN_LABELS_DIR, FROZEN_MODELS_DIR, UNII_FEATURES_DIR,
    UNII_LABELS_DIR, UNII_MODELS_DIR,
)

csv.field_size_limit(10 ** 9)
MODEL_FILE = "final_model.pkl"
PHASE_FEATURE = "phase"
START = output_name("studies", "start_date")
START_TYPE = output_name("studies", "start_date_type")
TOP = 5                                   # settings carried into the calibration step
AFTER_RESULT = "own_endpoint_met"         # market only: the trial's own result
DIRS = {F.TARGET_MARKET: (UNII_LABELS_DIR, UNII_FEATURES_DIR, UNII_MODELS_DIR)}
DEFAULT_DIRS = (FROZEN_LABELS_DIR, FROZEN_FEATURES_DIR, FROZEN_MODELS_DIR)


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", required=True, choices=F.TARGETS)
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    args = ap.parse_args()
    target = args.target
    labels_dir, features_dir, models_dir = DIRS.get(target, DEFAULT_DIRS)
    paths = {"features": features_dir / OUT_FEATURES, "manifest": features_dir / OUT_MANIFEST,
             "targets": labels_dir / OUT_TARGETS, "fields": args.aact_dir / OUT_FIELDS,
             "model": models_dir / target / MODEL_FILE}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    with paths["model"].open("rb") as f:
        served = pickle.load(f)
    fnames = [x["name"] for x in json.loads(paths["manifest"].read_text(encoding="utf-8"))["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    by_name = {s.name: s for s in specs}
    base = tuple(by_name[x] for x in served["features"])
    cur_family = served["family"]

    label, readout, own = {}, {}, {}
    lab_col = LABEL_COLUMN[target]
    em_col = LABEL_COLUMN[F.TARGET_ENDPOINT_MET]
    for r in read_csv(paths["targets"]):
        if r[lab_col] != "":
            label[r["nct_id"]] = int(r[lab_col])
            readout[r["nct_id"]] = parse_date(r["readout_date"])
            own[r["nct_id"]] = r.get(em_col, "")
    start = {}
    for r in read_csv(paths["fields"]):
        start[r["nct_id"]] = (parse_date(r.get(START)), r.get(START_TYPE))
    rows = {r["nct_id"]: r for r in read_csv(paths["features"]) if r["nct_id"] in label}
    side = {n: D.split_side_for(target, readout[n], *start.get(n, (None, None)))[0]
            for n in rows}
    train = sorted(n for n, s_ in side.items() if s_ == SIDE_TRAIN)
    lag = D.LABEL_LAG_YEARS[target]
    known = {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in train}
    v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
    e_from = years_after(v_from, -M.VALIDATION_YEARS)
    valid = [n for n in train if known[n] >= v_from]
    inner = [n for n in train if known[n] < v_from]
    early = [n for n in inner if known[n] >= e_from]
    inner2 = [n for n in inner if known[n] < e_from]

    def y(ids):
        return np.array([label[n] for n in ids])

    def X(ids, extra=False):
        return [{**rows[n], **({AFTER_RESULT: own.get(n, "")} if extra else {})} for n in ids]

    def ref(fit_ids, score_ids):
        return E.phase_reference([rows[n].get(PHASE_FEATURE) for n in fit_ids], y(fit_ids),
                                 [rows[n].get(PHASE_FEATURE) for n in score_ids])

    _rule(f"SETTINGS (D-113): {target}, training side only")
    print(f"  label {lab_col}; base: the served model's {len(base)} features, family "
          f"{cur_family}; grid {sum(len(E.param_grid(f_)) for f_ in M.FAMILIES)} settings; "
          f"calibrations {E.CALIBRATIONS} ({E.CAL_FOLDS}-fold cross-fitted)")
    for nm, ids in (("inner", inner), ("validation", valid), ("inner before early", inner2),
                    ("early", early)):
        print(f"    {nm:20s} n {len(ids):6d}, positive {int(y(ids).sum()) if ids else 0}")
    if min(len(valid), len(inner), len(early), len(inner2)) == 0:
        raise SystemExit("!! an empty slice. Nothing concluded.")
    rv, re_ = ref(inner, valid), ref(inner2, early)
    yv, ye = y(valid), y(early)

    _rule("1. SETTINGS ON THE VALIDATION SLICE (Brier; skill vs the inner phase rate)")
    results = []
    for fam in M.FAMILIES:
        for prm in E.param_grid(fam):
            p = M.predict(M.fit(fam, base, X(inner), y(inner), prm), X(valid))
            results.append(((fam, E.label_of(prm)), E.brier(p, yv), p, prm))
    current = next(r for r in results if r[0] == (cur_family, E.label_of(M.DEFAULT_PARAMS[cur_family])))
    ranked = sorted(results, key=lambda r: r[1])
    for (fam, lab), b, p, _prm in ranked[:12]:
        mark = "  <- current" if (fam, lab) == current[0] else ""
        print(f"  {b:.4f}  skill {E.skill(p, rv, yv):+.4f}  {fam:16s} {lab}{mark}")
    print(f"  current settings rank {[r[0] for r in ranked].index(current[0]) + 1} of {len(ranked)}")

    _rule(f"2. CALIBRATION OF THE {TOP} BEST (cross-fitted on the validation slice)")
    combos = []
    top_keys = [r[0] for r in ranked[:TOP]]
    carried = ranked[:TOP] + ([] if current[0] in top_keys else [current])
    for (fam, lab), b, p, prm in carried:
        for cal in E.CALIBRATIONS:
            pc = E.cross_fit(cal, valid, p, yv)
            combos.append(((fam, lab, cal), E.brier(pc, yv), pc, prm))
            print(f"  {E.brier(pc, yv):.4f}  skill {E.skill(pc, rv, yv):+.4f}  {fam:16s} "
                  f"{cal:9s} {lab}")
    win = E.best(combos)
    cur_none = next(c for c in combos if c[0] == (current[0][0], current[0][1], E.CAL_NONE))

    _rule("3. THE WINNER AGAINST THE CURRENT SETTINGS")
    (wfam, wlab, wcal), wb, wp, wprm = win

    def diff(a_, b_, yy):
        return E.brier(a_, yy) - E.brier(b_, yy)
    iv = M.paired_bootstrap(diff, (wp, cur_none[2], yv))
    print(f"  winner  {wfam} {wcal} {wlab}")
    print(f"  validation: current skill {E.skill(cur_none[2], rv, yv):+.4f}, winner "
          f"{E.skill(wp, rv, yv):+.4f}; Brier difference {diff(wp, cur_none[2], yv):+.4f} "
          f"[{iv[0]:+.4f}, {iv[1]:+.4f}] (picked on this slice: optimistic)")
    pe_cur = M.predict(M.fit(current[0][0], base, X(inner2), y(inner2), current[3]), X(early))
    pe_win = E.cross_fit(wcal, early, M.predict(M.fit(wfam, base, X(inner2), y(inner2), wprm),
                                                 X(early)), ye)
    ive = M.paired_bootstrap(diff, (pe_win, pe_cur, ye))
    print(f"  early slice (second look): current skill {E.skill(pe_cur, re_, ye):+.4f}, "
          f"winner {E.skill(pe_win, re_, ye):+.4f}; Brier difference "
          f"{diff(pe_win, pe_cur, ye):+.4f} [{ive[0]:+.4f}, {ive[1]:+.4f}]")

    if target == F.TARGET_MARKET:
        _rule("4. AFTER-RESULT: the trial's own endpoint-met result added (market)")
        cov = sum(own.get(n, "") != "" for n in train) / len(train)
        print(f"  the result is known for {100 * cov:.1f}% of training trials (blank elsewhere)")
        spec = F.FeatureSpec(AFTER_RESULT, "after result", F.KIND_TRISTATE,
                             (("trial_labels", "endpoint_met"),), "the trial's own result")
        ba = base + (spec,)
        pa = E.cross_fit(wcal, valid, M.predict(M.fit(wfam, ba, X(inner, True), y(inner), wprm),
                                                X(valid, True)), yv)
        pae = E.cross_fit(wcal, early, M.predict(M.fit(wfam, ba, X(inner2, True), y(inner2),
                                                       wprm), X(early, True)), ye)
        iva = M.paired_bootstrap(diff, (pa, wp, yv))
        print(f"  validation: winner {E.skill(wp, rv, yv):+.4f}, with the result "
              f"{E.skill(pa, rv, yv):+.4f}; Brier difference {diff(pa, wp, yv):+.4f} "
              f"[{iva[0]:+.4f}, {iva[1]:+.4f}]")
        print(f"  early slice: winner {E.skill(pe_win, re_, ye):+.4f}, with the result "
              f"{E.skill(pae, re_, ye):+.4f}")

    _rule("SUMMARY")
    print(f"  {target}: current validation skill {E.skill(cur_none[2], rv, yv):+.4f} -> winner "
          f"{E.skill(wp, rv, yv):+.4f} ({wfam}, {wcal}); early slice "
          f"{E.skill(pe_cur, re_, ye):+.4f} -> {E.skill(pe_win, re_, ye):+.4f}")
    print("  A setting is worth taking only if it wins on BOTH slices. Nothing has changed yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
