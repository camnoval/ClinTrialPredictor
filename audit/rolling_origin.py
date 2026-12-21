#!/usr/bin/env python3
"""D-186 (2026-12-20): step 2, rolling-origin predictions for readouts of 2008 to 2016 (services/rolling_origin.py).

  1. the frozen registration-only fit (read_market_reaction.registration_only_fit, itself reproduced
     against metrics.json) and this script's 2017 origin must give IDENTICAL test predictions, or the run
     stops: one code path for every origin;
  2. for each origin year Y from 2008 to 2017: the frozen family and features refitted on the outcomes known
     before 1 January Y; scored on the outcomes that became known during Y (AUROC, Brier skill against the
     training phase rate, the S11 books' separation with a bootstrap interval) and on every trial whose
     primary completion falls in Y (the backtest's candidates);
  3. the separation of the 2008 to 2016 outcomes POOLED (each scored by its own origin) against the frozen fit's
     on its test side (D-182 RESULT's sizing basis), and the worth per event (the ratio squared), read by the
     rule fixed in D-186 (0.8 nearly in full, 0.5 or less a quarter or less); each year alone printed beside;
  4. the predictions written with their SHA-256 before any price is joined (rolling_predictions.csv and
     .json). No return, price or event is read here.

  .venv\\Scripts\\python.exe audit\\rolling_origin.py --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import read_market_reaction as RMR  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import rolling_origin as RO  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

PCD = output_name("studies", "primary_completion_date")
OUT_CSV, OUT_JSON = "rolling_predictions.csv", "rolling_predictions.json"


def parse(d: str):
    try:
        return datetime.strptime((d or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    target = RMR.TARGET
    rule("D-186, STEP 2: ROLLING-ORIGIN PREDICTIONS, READOUTS OF 2008 TO 2016 (no return or price read)")

    # ---- 1. the frozen fit, and this script's 2017 origin on the same code path ----------------------
    frozen = RMR.registration_only_fit()
    print(frozen.line)
    labels_dir, features_dir, models_dir = I.target_dirs(target)
    paths = {"targets": labels_dir / RF.TARGETS, "fields": RMR.AACT / RF.REGISTRATION_FIELDS,
             "features": features_dir / RF.FEATURES, "manifest": features_dir / RF.FEATURES_MANIFEST,
             "metrics": models_dir / target / RMR.METRICS}
    miss = I.first_missing(paths)
    if miss:
        raise I.MissingInput(f"{miss} not found")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    specs = F.build_specs(F.disease_codes_from_names([f["name"] for f in manifest["features"]]))
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    family, cand = metrics["family"], metrics["adopted_candidate"]
    reg = tuple(s for s in D.without_era_dependent(target, F.served(specs, cand == "with_bundle"))
                if F.is_registration_only(s))
    data, _x = I.load_labelled(paths["targets"], paths["fields"], paths["features"], LABEL_COLUMN[target])
    known = TS.known_dates(target, list(data.label), data.readout)
    label = data.label
    y = lambda ids: np.array([label[n] for n in ids], dtype=float)          # noqa: E731

    def fit_at(year: int):
        sides = TS.split_sides(target, label, data.readout, data.start, data.rows, boundary=RO.boundary(year))
        train = list(sides.train)
        if len(train) < RO.MIN_TRAIN or len(set(y(train))) < 2:
            return train, None, None
        m = M.fit(family, reg, [data.rows[n] for n in train], y(train))
        table = M.rate_table([data.rows[n]["phase"] for n in train], y(train))
        return train, m, table

    train17, m17, t17 = fit_at(RO.REFERENCE_ORIGIN)
    p17 = M.predict(m17, [data.rows[n] for n in frozen.test_ids])
    same = len(frozen.test_ids) and np.array_equal(np.asarray(p17), np.asarray(frozen.test_prediction))
    print(f"  this script's 2017 origin: trained on {len(train17):,}; its predictions on the frozen fit's "
          f"{len(frozen.test_ids):,} test trials {'IDENTICAL' if same else 'DIFFER'}"
          f" (largest difference {float(np.max(np.abs(np.asarray(p17) - np.asarray(frozen.test_prediction)))):.2e})")
    if not same:
        print("!! the 2017 origin is not the frozen fit. Nothing written.")
        return 3

    # ---- 2. every origin ---------------------------------------------------------------------------
    rule("2. EACH ORIGIN: trained on outcomes known before 1 January Y; scored on outcomes known during Y")
    feats = {r[I.NCT]: r for r in I.read_rows(paths["features"], (I.NCT,))}
    pcd = {r[I.NCT]: parse(r[PCD]) for r in I.read_rows(paths["fields"], (I.NCT, PCD)) if r[I.NCT] in feats}
    out_rows, table = [], []
    print(f"  {'origin':6s} {'train':>7s} {'eval':>6s} {'met %':>6s} {'AUROC':>6s} {'BSS':>8s} "
          f"{'separation [90%]':>24s} {'candidates':>10s}")
    for year in RO.ORIGINS:
        train, m, tab = fit_at(year)
        if m is None:
            print(f"  {year:6d} {len(train):7,d}   not fitted (under {RO.MIN_TRAIN} training trials or one class)")
            table.append(dict(origin=year, train=len(train), fitted=False))
            continue
        tr = set(train)
        ev = [n for n in RO.known_in_year(known, year, exclude=tr) if n in data.rows]
        rows_ev = [data.rows[n] for n in ev]
        raw_ev = np.asarray(M.predict(m, rows_ev), dtype=float) if ev else np.array([])
        pr_ev = np.asarray(M.rate_predict(tab, [r["phase"] for r in rows_ev]), dtype=float) if ev else np.array([])
        rec = dict(origin=year, train=len(train), fitted=True, eval=len(ev))
        if len(ev) >= RO.MIN_EVAL and len(set(y(ev))) == 2:
            rec.update(_raw=list(raw_ev), _pr=list(pr_ev), _y=list(y(ev)), _ids=list(ev))
            rec.update(met=float(y(ev).mean()), auroc=M.auroc(raw_ev, y(ev)),
                       bss=M.brier_skill(raw_ev, pr_ev, y(ev)),
                       sep=RO.separation(raw_ev, pr_ev, y(ev), ev),
                       sep_iv=RO.separation_interval(raw_ev, pr_ev, y(ev), ev))
        cands = sorted(n for n, d in pcd.items() if RO.in_year(d, year) and n not in tr)
        if cands:
            rc = [feats[n] for n in cands]
            raw_c = M.predict(m, rc)
            pr_c = M.rate_predict(tab, [r["phase"] for r in rc])
            out_rows += [dict(nct_id=n, origin=year, primary_completion=pcd[n].isoformat(), raw=float(a),
                              phase_rate=float(b)) for n, a, b in zip(cands, raw_c, pr_c)]
        rec["candidates"] = len(cands)
        table.append(rec)
        if "sep" in rec:
            print(f"  {year:6d} {len(train):7,d} {len(ev):6,d} {100 * rec['met']:6.1f} {rec['auroc']:6.3f} "
                  f"{rec['bss']:+8.4f} {100 * rec['sep']:+7.1f} [{100 * rec['sep_iv'][0]:+6.1f}, "
                  f"{100 * rec['sep_iv'][1]:+6.1f}] {len(cands):10,d}")
        else:
            print(f"  {year:6d} {len(train):7,d} {len(ev):6,d}   evaluation too small to read{'':16s} {len(cands):10,d}")

    # ---- 3. worth per event ---------------------------------------------------------------------------
    rule("3. WORTH PER EVENT: (separation / the frozen fit's)^2, POOLED over 2008 to 2016 (the rule fixed in D-186)")
    ref = RO.separation(frozen.test_prediction, frozen.test_phase_rate, frozen.test_label, frozen.test_ids)
    print(f"  reference: the frozen fit's separation on its {len(frozen.test_ids):,} test trials {100 * ref:+.1f} points "
          "(met rate above phase, long book minus short; the basis of D-182 RESULT's sizing)")
    if not (ref == ref and ref > 0):
        print("!! the reference separation is not positive: no worth can be read. Predictions still written.")
    pool_raw, pool_pr, pool_y, pool_ids = [], [], [], []
    for r in table:
        if "sep" not in r:
            continue
        ratio = r["sep"] / ref if ref == ref and ref > 0 else float("nan")
        r.update(ratio=ratio)
        print(f"  {r['origin']} alone: ratio {ratio:.2f} [{r['sep_iv'][0] / ref:.2f}, {r['sep_iv'][1] / ref:.2f}] "
              f"on {r['eval']:,} outcomes (one year: noisy; information, not the reading)" if ratio == ratio
              else f"  {r['origin']} alone: {RO.UNREAD}")
        if r["origin"] != RO.REFERENCE_ORIGIN:
            pool_raw += r.pop("_raw"); pool_pr += r.pop("_pr"); pool_y += r.pop("_y"); pool_ids += r.pop("_ids")
        else:
            for k in ("_raw", "_pr", "_y", "_ids"):
                r.pop(k, None)
    if pool_ids and ref == ref and ref > 0:
        s = RO.separation(pool_raw, pool_pr, pool_y, pool_ids)
        iv = RO.separation_interval(pool_raw, pool_pr, pool_y, pool_ids)
        ratio = s / ref
        pooled = dict(separation=s, interval=list(iv), ratio=ratio, ratio_interval=[iv[0] / ref, iv[1] / ref],
                      worth=RO.worth(ratio), verdict=RO.verdict(ratio), outcomes=len(pool_ids))
        print(f"  POOLED 2008 to 2016 ({len(pool_ids):,} outcomes, each scored by its own origin): separation "
              f"{100 * s:+.1f} [{100 * iv[0]:+.1f}, {100 * iv[1]:+.1f}]; ratio {ratio:.2f} [{iv[0] / ref:.2f}, "
              f"{iv[1] / ref:.2f}]; worth per event {RO.worth(ratio):.2f}: {RO.verdict(ratio).upper()}")
    else:
        pooled = dict(verdict=RO.UNREAD)
        print(f"  POOLED 2008 to 2016: {RO.UNREAD}")
    print("  reading (D-186): step 4 counts a 2008 to 2016 event at the pooled worth; 0.8 or more in ratio counts nearly "
          "in full, 0.5 or less a quarter or less")

    # ---- 4. the predictions, frozen ---------------------------------------------------------------
    csv_p, json_p = args.out_dir / OUT_CSV, args.out_dir / OUT_JSON
    with csv_p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ("nct_id", "origin", "primary_completion", "raw", "phase_rate"))
        w.writeheader()
        for r in sorted(out_rows, key=lambda x: (x["origin"], x["nct_id"])):
            w.writerow({**r, "raw": f"{r['raw']:.12f}", "phase_rate": f"{r['phase_rate']:.12f}"})
    meta = dict(decision="D-186", written=datetime.now().isoformat(timespec="seconds"), family=family, candidate=cand,
                features=len(reg), predictions=len(out_rows), predictions_digest=RO.predictions_digest(out_rows),
                file_sha256=hashlib.sha256(csv_p.read_bytes()).hexdigest(),
                pooled=pooled, origins=[{k: (list(v) if isinstance(v, tuple) else v) for k, v in r.items()} for r in table])
    json_p.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"\n  written: {OUT_CSV} ({len(out_rows):,} predictions; digest {meta['predictions_digest'][:16]}...) and "
          f"{OUT_JSON}, before any price is joined")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
