#!/usr/bin/env python3
"""Train and score the after-result advancement model (D-91): attempt 1 on its own test side.

Population: advancement-labelled trials whose own result is public and that D-90 keeps
(data/labels/after_result_advancement.csv). Features: advancement's served features without
the text score, plus the trial's own result (services/after_result). The split, its lag and
the left cut are advancement's. The family is chosen on the validation slice. The headline
is scored once on the test side against the training-side phase rate of THIS population
(D-55), and beside it the same model WITHOUT the result features on the same trials: the
difference is what knowing the result adds. The middle band (D-75) is printed.

Writes data/models/advancement_after_result/{predictions.csv, metrics.json, final_model.pkl}.

Usage (PowerShell), one line:
  python scripts\\train_after_result.py | Out-File -Encoding utf8 train_after_result_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_after_result_labels import OUT_AFTER  # noqa: E402
from build_features import OUT_FEATURES, OUT_MANIFEST  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from trial_pos.services import after_result as A  # noqa: E402
from trial_pos.services import band_metrics as B  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import text_score as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.eligibility import years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on  # noqa: E402

TARGET = F.TARGET_ADVANCEMENT
OUT_NAME = "advancement_after_result"
PHASE_FEATURE = "phase"
BASE_MODEL = Path(TARGET) / "final_model.pkl"


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78, flush=True)


def _ci(iv) -> str:
    return f"[{iv[0]:+.4f}, {iv[1]:+.4f}]"


def _events(y) -> str:
    y = np.asarray(y)
    return f"n {len(y)}, positive {int(y.sum())} ({100.0 * y.mean():.1f}%)" if len(y) else "n 0"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--labels-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--features-dir", type=Path, default=Path("data") / "features")
    ap.add_argument("--models-dir", type=Path, default=Path("data") / "models")
    args = ap.parse_args()
    paths = {"after": args.labels_dir / OUT_AFTER, "features": args.features_dir / OUT_FEATURES,
             "manifest": args.features_dir / OUT_MANIFEST, "fields": args.aact_dir / OUT_FIELDS,
             "base": args.models_dir / BASE_MODEL}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing written.")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    fnames = [f_["name"] for f_ in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    if [s.name for s in specs] != fnames:
        raise SystemExit("!! the features file is not the code's: rebuild it first")
    by_name = {s.name: s for s in specs}
    with paths["base"].open("rb") as f:
        served = pickle.load(f)
    text_names = {T.score_name(s) for s in T.SOURCES}
    base = tuple(by_name[x] for x in served["features"] if x not in text_names)
    with_result = base + A.result_specs()

    label, readout, result = {}, {}, {}
    for r in read_csv(paths["after"]):
        if r["status"] == A.STATUS_KEPT:
            n = r["nct_id"]
            label[n] = int(r["label"])
            readout[n] = parse_date(r["readout"])
            v = lambda c: None if r[c] == "" else int(r[c])           # noqa: E731
            result[n] = A.result_features(v("own_any_primary_met"), v("own_all_primaries_met"),
                                          readout[n], parse_date(r["result_public"]))
    start_col, type_col = output_name("studies", "start_date"), output_name("studies",
                                                                            "start_date_type")
    side = {}
    for r in read_csv(paths["fields"]):
        n = r["nct_id"]
        if n in label:
            side[n] = D.split_side_for(TARGET, readout[n], parse_date(r.get(start_col)),
                                       r.get(type_col))[0]
    rows = {}
    for r in read_csv(paths["features"]):
        n = r["nct_id"]
        if n in label:
            rows[n] = {**r, **{k: F.csv_cell(x) for k, x in result[n].items()}}
    train = sorted(n for n in label if side.get(n) == SIDE_TRAIN and n in rows)
    test = sorted(n for n in label if side.get(n) == SIDE_TEST and n in rows)
    if not train or not test:
        raise SystemExit(f"!! empty side: train {len(train)}, test {len(test)}")
    lag = D.LABEL_LAG_YEARS[TARGET]
    v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
    valid = [n for n in train if outcome_known_on(readout[n], lag, D.TRAIN_RULE) >= v_from]
    inner = [n for n in train if n not in set(valid)]
    y = lambda ids: np.array([label[n] for n in ids])                     # noqa: E731
    R_ = lambda ids: [rows[n] for n in ids]                               # noqa: E731

    _rule("SETTINGS")
    print(f"  after-result advancement (D-91) | attempt {D.AFTER_RESULT_ATTEMPT} on its own test "
          f"side | split {D.SPLIT_BOUNDARY}, advancement's lag {lag}y and left cut | base "
          f"{len(base)} served features (text score left out) + {len(A.result_specs())} "
          "result features | families " + ", ".join(M.FAMILIES))
    print(f"  kept trials {len(label)}; train {_events(y(train))}; test {_events(y(test))}")
    print(f"  validation {_events(y(valid))}; inner {_events(y(inner))}")

    _rule("FAMILY, CHOSEN ON THE VALIDATION SLICE (test side untouched)")
    vb = {}
    for fam in M.FAMILIES:
        vb[fam] = M.brier(M.predict(M.fit(fam, with_result, R_(inner), y(inner)), R_(valid)),
                          y(valid))
        print(f"  {fam:18s} validation Brier {vb[fam]:.4f}")
    family = min(M.FAMILIES, key=lambda f_: (vb[f_], M.FAMILIES.index(f_)))
    print(f"  chosen: {family}")

    _rule("HEADLINE: scored once on the test side")
    ph_tr, ph_te = [rows[n][PHASE_FEATURE] for n in train], [rows[n][PHASE_FEATURE] for n in test]
    ref = M.rate_predict(M.rate_table(ph_tr, y(train)), ph_te)
    p = M.predict(M.fit(family, with_result, R_(train), y(train)), R_(test))
    pre = M.predict(M.fit(family, base, R_(train), y(train)), R_(test))
    out = {}
    for nm, pp in (("headline (with own result)", p), ("same model without the result", pre),
                   ("reference itself", ref)):
        bss = M.brier_skill(pp, ref, y(test))
        iv = M.paired_bootstrap(M.brier_skill, (pp, ref, y(test)))
        out[nm] = {"brier": M.brier(pp, y(test)), "brier_skill": bss, "ci": iv,
                   "auroc": M.auroc(pp, y(test)), "ece": M.ece(pp, y(test))}
        print(f"  {nm:32s} Brier {out[nm]['brier']:.4f}  BSS {bss:+.4f} {_ci(iv)}  bar "
              f"{'PASS' if M.passes_bar(bss, iv) else 'FAIL'}  AUROC {out[nm]['auroc']:.3f}  "
              f"ECE {out[nm]['ece']:.4f}")
    diff = lambda a_, b_, yy: M.brier(a_, yy) - M.brier(b_, yy)               # noqa: E731
    d, iv = diff(p, pre, y(test)), M.paired_bootstrap(diff, (p, pre, y(test)))
    print(f"  what the result adds: Brier with minus without {d:+.4f} {_ci(iv)} (negative: "
          "knowing the result helps)")
    print("  reliability (test): bin | n | mean predicted | observed")
    for lo, hi, k, mp, oy in M.reliability(p, y(test)):
        print(f"    {lo:.1f}-{hi:.1f}  {k:6d}  {mp:.3f}  {oy:.3f}")
    band = B.band_report(p, ref, y(test))
    if band is not None:
        print(f"  middle band (D-75): predictions {band.lower:.3f}-{band.upper:.3f}, n {band.n}; "
              f"AUROC {band.auroc:.3f} [{band.auroc_interval[0]:.3f}, "
              f"{band.auroc_interval[1]:.3f}]; mean predicted {band.mean_predicted:.3f}, "
              f"observed {band.observed:.3f}")

    _rule("FINAL MODEL: every kept trial")
    pool = sorted(n for n in label if n in rows and not D.in_left_cut(TARGET, readout[n]))
    final = M.fit(family, with_result, R_(pool), y(pool))
    print(f"  {len(with_result)} features; fitted on {_events(y(pool))}")
    dest = args.models_dir / OUT_NAME
    dest.mkdir(parents=True, exist_ok=True)
    files = {"pred": dest / "predictions.csv", "met": dest / "metrics.json",
             "mod": dest / "final_model.pkl"}
    tmp = {k: Path(str(v) + ".partial") for k, v in files.items()}
    try:
        with tmp["pred"].open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["nct_id", "label", "reference", "headline", "served"])
            for n, r_, h in zip(test, ref, p):
                w.writerow([n, label[n], f"{r_:.6f}", f"{h:.6f}", f"{h:.6f}"])
        clean = lambda v: None if isinstance(v, float) and math.isnan(v) else v  # noqa: E731
        with tmp["met"].open("w", encoding="utf-8") as f:
            json.dump({"target": OUT_NAME, "family": family,
                       "attempt_on_this_test_side": D.AFTER_RESULT_ATTEMPT,
                       "results": {k: {kk: clean(vv) for kk, vv in v.items()}
                                   for k, v in out.items()},
                       "result_adds": {"brier_difference": d, "ci": iv}}, f, indent=2)
        with tmp["mod"].open("wb") as f:
            pickle.dump({"fitted": final, "family": family,
                         "features": [s_.name for s_ in with_result], "trained_on": len(pool),
                         "logit_shift": 0.0, "text_source": None, "text_model": None}, f)
        for k in files:
            os.replace(tmp[k], files[k])
    except BaseException:
        for t_ in tmp.values():
            t_.unlink(missing_ok=True)
        raise
    print("\n  WRITTEN: " + ", ".join(str(v) for v in files.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
