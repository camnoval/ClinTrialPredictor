#!/usr/bin/env python3
"""D-194 (2026-12-22): the training-side importance report for the frozen registration-only endpoint met model
(services/importance.py has the method). Report-only; the test side is never read; no feature is added,
removed or reweighted by it (D-176: the model stays frozen for the trading test).

  1. the frozen fit reproduced against metrics.json (read_market_reaction.registration_only_fit), else stop;
  2. two looks (D-113): fit on the inner trials, score the validation slice; fit on inner_before_early, score
     the early slice;
  3. each feature group, then each feature, permuted REPEATS times across the scored trials; the drop in AUROC,
     in Brier skill against the training phase rate and in the S11 books' separation (points); groups with a
     95% interval by resampling trials.

  .venv\\\\Scripts\\\\python.exe audit\\\\importance_report.py --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import importance as IM  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import rolling_origin as RO  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

OUT_CSV = "importance_features.csv"
TOP = 25


def measures(p, pr, y, ids) -> dict:
    return {"auroc": M.auroc(p, y), "brier skill": M.brier_skill(p, pr, y), "separation": RO.separation(p, pr, y, ids)}


def one_look(name: str, family: str, specs, fit_rows, fit_y, ev_rows, ev_y, ev_ids, repeats: int = IM.REPEATS,
             boot: int = IM.BOOT_REPS) -> list:
    """One look: the fit, its base measures, every group's and feature's drops. -> CSV rows."""
    rule(f"{name.upper()}: fitted on {len(fit_rows):,}, scored on {len(ev_rows):,} ({100 * float(np.mean(ev_y)):.1f}% met)")
    m = M.fit(family, specs, fit_rows, fit_y)
    table = M.rate_table([r["phase"] for r in fit_rows], fit_y)
    pr = np.asarray(M.rate_predict(table, [r["phase"] for r in ev_rows]), dtype=float)
    y = np.asarray(ev_y, dtype=float)
    base_p = np.asarray(M.predict(m, ev_rows), dtype=float)
    base = measures(base_p, pr, y, ev_ids)
    print(f"  base: AUROC {base['auroc']:.3f}; Brier skill {base['brier skill']:+.4f}; separation {100 * base['separation']:+.1f} points")
    out = []
    st_auc = lambda p, yy, _i, _pr: M.auroc(p, yy)                              # noqa: E731
    st_sep = lambda p, yy, i, prr: RO.separation(p, prr, yy, i)                  # noqa: E731
    print(f"  {'group':22s} {'features':>8s} {'AUROC drop [95%]':>26s} {'Brier skill drop':>17s} {'separation drop, points [95%]':>32s}")
    for g, names in IM.groups_of(specs).items():
        ps = [np.asarray(M.predict(m, IM.permuted(ev_rows, names, IM.seed_for("group " + g, r))), dtype=float)
              for r in range(repeats)]
        d = IM.drop_table(base, [measures(p, pr, y, ev_ids) for p in ps])
        ia = IM.paired_interval(st_auc, y, base_p, ps, ev_ids, extra=(pr,), reps=boot)
        isp = IM.paired_interval(st_sep, y, base_p, ps, ev_ids, extra=(pr,), reps=boot)
        print(f"  {g:22s} {len(names):8d} {d['auroc'][0]:+8.3f} [{ia[0]:+.3f}, {ia[1]:+.3f}] {d['brier skill'][0]:+17.4f} "
              f"{100 * d['separation'][0]:+12.1f} [{100 * isp[0]:+.1f}, {100 * isp[1]:+.1f}]")
        out.append(dict(look=name, level="group", name=g, group=g, features=len(names),
                        **{f"{k} drop": f"{v[0]:.6f}" for k, v in d.items()},
                        **{f"{k} drop range": f"{v[1]:.6f} to {v[2]:.6f}" for k, v in d.items()},
                        **{"auroc drop interval": f"{ia[0]:.6f} to {ia[1]:.6f}", "separation drop interval": f"{isp[0]:.6f} to {isp[1]:.6f}"}))
    feats = []
    for s in specs:
        ps = [np.asarray(M.predict(m, IM.permuted(ev_rows, (s.name,), IM.seed_for(s.name, r))), dtype=float) for r in range(repeats)]
        d = IM.drop_table(base, [measures(p, pr, y, ev_ids) for p in ps])
        feats.append((s, d))
        out.append(dict(look=name, level="feature", name=s.name, group=s.group, features=1,
                        **{f"{k} drop": f"{v[0]:.6f}" for k, v in d.items()},
                        **{f"{k} drop range": f"{v[1]:.6f} to {v[2]:.6f}" for k, v in d.items()}))
    for key, label in (("separation", "separation drop, points"), ("auroc", "AUROC drop")):
        print(f"\n  features by {label} (top {min(TOP, len(feats))} of {len(feats)}; mean over {repeats} shuffles, range beside)")
        for s, d in sorted(feats, key=lambda x: (-x[1][key][0], x[0].name))[:TOP]:
            k = 100 if key == "separation" else 1
            fmt = "+7.1f" if key == "separation" else "+7.3f"
            print(f"    {k * d[key][0]:{fmt}} ({k * d[key][1]:{fmt}} to {k * d[key][2]:{fmt}})  {s.name} [{s.group}]")
    none = sum(1 for _s, d in feats if all(d[k][2] <= 0 for k in d))
    print(f"\n  features whose every shuffle lowered no measure: {none} of {len(feats)}")
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    import read_market_reaction as RMR
    from build_features import LABEL_COLUMN
    from trial_pos.services import repo_files as RF
    from trial_pos.services import run_inputs as I
    from trial_pos.services import trial_features as F
    from trial_pos.services import training_design as D
    from trial_pos.services import training_side as TS
    rule("D-194: TRAINING-SIDE IMPORTANCE, THE FROZEN REGISTRATION-ONLY ENDPOINT MET MODEL (report-only; test side unread)")
    frozen = RMR.registration_only_fit()
    print(frozen.line)
    target = RMR.TARGET
    labels_dir, features_dir, models_dir = I.target_dirs(target)
    paths = {"targets": labels_dir / RF.TARGETS, "fields": RMR.AACT / RF.REGISTRATION_FIELDS,
             "features": features_dir / RF.FEATURES, "manifest": features_dir / RF.FEATURES_MANIFEST,
             "metrics": models_dir / target / RMR.METRICS}
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    specs = F.build_specs(F.disease_codes_from_names([f["name"] for f in manifest["features"]]))
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    family, cand = metrics["family"], metrics["adopted_candidate"]
    reg = tuple(s for s in D.without_era_dependent(target, F.served(specs, cand == "with_bundle")) if F.is_registration_only(s))
    data, _x = I.load_labelled(paths["targets"], paths["fields"], paths["features"], LABEL_COLUMN[target])
    sides = TS.split_sides(target, data.label, data.readout, data.start, data.rows)
    sl = TS.training_slices(target, sides.train, data.readout)
    test = set(sides.test)
    print(f"  family {family}; {len(reg)} registration-only features in {len(IM.groups_of(reg))} groups; training side "
          f"{len(sides.train):,} (test side {len(test):,}, never read)")
    print("  each look refits the FROZEN RECIPE (the same features, family and settings) on earlier training trials, so the\n"
          "  trials it scores are unseen; those fits are discarded at the end. The frozen model, its predictions and every\n"
          "  backtest input are untouched (D-176); the line above shows the frozen fit itself reproduced exactly")
    out = []
    for name, fit_ids, ev_ids in (("validation slice (first look)", sl.inner, sl.valid),
                                  ("early slice (second look)", sl.inner_before_early, sl.early)):
        if set(ev_ids) & test or set(fit_ids) & test:
            raise SystemExit("!! a look holds a test-side trial. Nothing concluded.")
        out += one_look(name, family, reg, [data.rows[n] for n in fit_ids], [data.label[n] for n in fit_ids],
                        [data.rows[n] for n in ev_ids], [data.label[n] for n in ev_ids], list(ev_ids))
    cols = sorted({k for r in out for k in r}, key=lambda k: (k not in ("look", "level", "name", "group", "features"), k))
    with (args.out_dir / OUT_CSV).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(out)
    print(f"\n  written: {OUT_CSV} ({len(out):,} rows). Read (D-194): where the separation sits, for the readout-time "
          "model's design; nothing here changes the frozen model")
    return 0


if __name__ == "__main__":
    sys.exit(main())
