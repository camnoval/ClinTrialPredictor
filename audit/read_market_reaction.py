#!/usr/bin/env python3
"""D-165 (2026-12-18): step 4 of the market reaction test (D-154), the reading; report-only, one
look. Reads step 3's events (market_reaction_returns.csv, no labels) from this run's folder.

The prediction (D-154 (b)): the registration-only endpoint met model, refitted on the training
side with the served attempt's family and candidate (read from data\\models\\endpoint_met\\
metrics.json); before it is used, its test-side Brier and AUROC must reproduce that file's
registration-only variant within REPRODUCE_TOLERANCE, else the run stops (it would not be the
model the log describes). Nothing from the readout reaches it: the trial's first listing only.

Then (services/market_reading.py has the rules): (a) validity on the announcement leg, stopping
the run unless met beat not met; (b) each leg's Spearman and quarter difference with its verdict;
the phase-rate control; D-164's second look on the hand-verified pairs; the attenuation stated.

  .venv\\Scripts\\python.exe audit\\read_market_reaction.py --run-dir <this run's folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_prices as FP  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_reading as RD  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

TARGET = F.TARGET_ENDPOINT_MET
AACT = Path("data") / "aact"
METRICS = "metrics.json"
VARIANT = "registration_only"          # train_target.py's name for the D-56 variant
REPRODUCE_TOLERANCE = 0.001            # D-121: reruns differ only below the fourth decimal
HANDCHECK_4 = ROOT / "docs" / "market_reaction" / "handcheck_4_assistant.csv"
PRECISION_LABELS = ROOT / "docs" / "market_reaction" / "link_test_precision_2_at080_assistant.csv"   # D-174
READING_FILE = "market_reaction_reading.csv"
PREDICTIONS_FILE = "market_reaction_predictions.csv"
LEG_NAMES = tuple(n for n, _a, _b in MP.LEGS)


class RegistrationOnly(NamedTuple):
    """D-177 (2026-12-20): the refit and its scored test side, for the trading test's sizing."""
    predict: object            # rows -> predictions
    phase_rate: object         # rows -> training-side phase rates
    line: str                  # the reproduction line
    features_path: Path
    test_ids: list
    test_prediction: object    # np.ndarray over test_ids
    test_phase_rate: object
    test_label: object


def registration_only_model():
    """-> (predict(rows) function, phase-rate function, reproduction line, features path). Stops on
    any mismatch."""
    f = registration_only_fit()
    return f.predict, f.phase_rate, f.line, f.features_path


def registration_only_fit() -> RegistrationOnly:
    """The registration-only refit, reproduced against metrics.json (else the run stops)."""
    labels_dir, features_dir, models_dir = I.target_dirs(TARGET)
    paths = {"targets": labels_dir / RF.TARGETS, "fields": AACT / RF.REGISTRATION_FIELDS,
             "features": features_dir / RF.FEATURES, "manifest": features_dir / RF.FEATURES_MANIFEST,
             "metrics": models_dir / TARGET / METRICS}
    miss = I.first_missing(paths)
    if miss:
        raise I.MissingInput(f"{miss} not found")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    names = [f["name"] for f in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(names))
    if [s.name for s in specs] != names:
        raise SystemExit("!! the features manifest does not match the code's feature list. Nothing concluded.")
    if F.leakage_violations(specs, TARGET):
        raise SystemExit("!! the leakage registry refuses endpoint met. Nothing concluded.")
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    family, cand = metrics.get("family"), metrics.get("adopted_candidate")
    logged = (metrics.get("results") or {}).get(VARIANT) or {}
    if family not in M.FAMILIES or cand not in ("without_bundle", "with_bundle") or "auroc" not in logged:
        raise SystemExit(f"!! {paths['metrics']} lacks the family, the candidate or the {VARIANT} result. "
                         "Nothing concluded.")
    headline = D.without_era_dependent(TARGET, F.served(specs, cand == "with_bundle"))
    reg = tuple(s for s in headline if F.is_registration_only(s))
    data, _x = I.load_labelled(paths["targets"], paths["fields"], paths["features"], LABEL_COLUMN[TARGET])
    split = TS.split_sides(TARGET, data.label, data.readout, data.start, data.rows)
    train, test = list(split.train), list(split.test)
    y = lambda ids: np.array([data.label[n] for n in ids])          # noqa: E731
    fitted = M.fit(family, reg, [data.rows[n] for n in train], y(train))
    p_test = M.predict(fitted, [data.rows[n] for n in test])
    table = M.rate_table([data.rows[n]["phase"] for n in train], y(train))
    b, a = M.brier(p_test, y(test)), M.auroc(p_test, y(test))
    same = abs(b - logged["brier"]) <= REPRODUCE_TOLERANCE and abs(a - logged["auroc"]) <= REPRODUCE_TOLERANCE
    line = (f"  registration-only endpoint met model: family {family}, candidate {cand}, {len(reg)} features, trained "
            f"on {len(train):,} trials. Reproduction on its {len(test):,} test trials: Brier {b:.4f} (logged "
            f"{logged['brier']:.4f}), AUROC {a:.3f} (logged {logged['auroc']:.3f}): "
            f"{'REPRODUCED' if same else 'NOT REPRODUCED'}")
    if not same:
        print(line)
        raise SystemExit("!! the refit is not the logged registration-only model. Nothing concluded.")
    return RegistrationOnly((lambda rows: M.predict(fitted, rows)),
                            (lambda rows: M.rate_predict(table, [r["phase"] for r in rows])), line, paths["features"],
                            test, p_test, M.rate_predict(table, [data.rows[n]["phase"] for n in test]), y(test))


def fmt(v: float, pts: bool = True) -> str:
    if v != v:
        return "  n/a "
    return f"{100 * v:+.1f}" if pts else f"{v:+.3f}"


def iv(t: tuple, pts: bool = True) -> str:
    return f"[{fmt(t[0], pts)}, {fmt(t[1], pts)}]"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--precision-labels", type=Path, default=PRECISION_LABELS,
                    help="the hand-checked precision sheet of these events (D-169 RESULT); sheet 4 if absent")
    args = ap.parse_args()
    ev_path = args.run_dir / FP.RETURNS_FILE
    labels_path = args.precision_labels if args.precision_labels.exists() else HANDCHECK_4
    if not ev_path.exists() or not labels_path.exists():
        raise I.MissingInput(f"{ev_path if not ev_path.exists() else labels_path} not found")
    rule("STEP 4, THE READING (D-154, D-164, D-165; report-only; one look; rules fixed before any return was read)")
    predict, phase_rate, line, features_path = registration_only_model()
    print(line)
    events = [r for r in csv.DictReader(ev_path.open(encoding="utf-8")) if r["status"] == FP.OK]
    ids = {r["nct_id"] for r in events}
    feats = {r[I.NCT]: r for r in I.read_rows(features_path, (I.NCT,)) if r[I.NCT] in ids}
    dropped = sorted(ids - set(feats))
    events = [r for r in events if r["nct_id"] in feats]
    order = sorted(feats)
    pred = dict(zip(order, predict([feats[n] for n in order])))
    prate = dict(zip(order, phase_rate([feats[n] for n in order])))
    labels_dir, _, _ = I.target_dirs(TARGET)
    label = {r[I.NCT]: r[LABEL_COLUMN[TARGET]] for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, LABEL_COLUMN[TARGET]))
             if r[I.NCT] in ids}
    print(f"  priced events read: {len(events):,}" + (f"; {len(dropped)} without a features row, dropped" if dropped else ""))
    print("  OTC ADR sponsors: none here (their announcement days need company sources, not built: D-159)")

    calls = list(csv.DictReader(labels_path.open(encoding="utf-8-sig")))
    qcol = "answer" if "answer" in calls[0] else next(k for k in calls[0] if k.startswith("is this"))
    calls = [r for r in calls if r[qcol].strip().lower() in ("yes", "no")]
    wrong = sum(1 for r in calls if r[qcol].strip().lower() == "no")
    lo, hi = RD.wilson(wrong, len(calls))
    print(f"  D-164 (1), attenuation: {labels_path.name} put {wrong} of {len(calls)} events wrong ({wrong / len(calls):.0%} "
          f"[{lo:.0%}, {hi:.0%}]). If a wrong pair's return is noise, every gap below is expected at about "
          f"{1 - wrong / len(calls):.2f} times the true one: the matched look can understate an edge, not invent one, "
          "except through a sibling trial's news, which the hand-verified look guards (D-164 (2)).")

    def subset(look, pg=FP.LATER, group=MR.COMBINED, phase3=False):
        return [r for r in events if r["look"] == look and FP.phase_group(r["phase"]) == pg
                and (group == MR.COMBINED or r["group"] == group) and (not phase3 or r["phase"] == "PHASE3")]

    def col(rs, name):
        return np.array([float(r[name]) if r[name] != "" else np.nan for r in rs])

    out_rows = []

    rule("(a) VALIDITY (D-154): announcement leg, labelled events, met minus not met; NOT GOOD unless wholly above 0")
    va = {}
    for g in (MR.COMBINED, MR.SMALL, MR.BIG):
        rs = [r for r in subset(FP.LOOK_ALL, group=g) if label.get(r["nct_id"]) in ("0", "1")]
        ar = col(rs, MP.ANNOUNCEMENT)
        lab = np.array([int(label[r["nct_id"]]) for r in rs])
        keep = ~np.isnan(ar)
        ar, lab, cl = ar[keep], lab[keep], [r["cik"] for r, k in zip(rs, keep) if k]
        p = np.array([pred[r["nct_id"]] for r, k in zip(rs, keep) if k])
        d = RD.met_gap(ar, lab)
        ci = RD.cluster_bootstrap(RD.met_gap, cl, (ar, lab))
        auc = M.auroc(p, lab) if 0 < lab.sum() < len(lab) else float("nan")
        va[g] = (d, ci)
        print(f"  {g:9s} met {int(lab.sum()):3d}, not met {int(len(lab) - lab.sum()):3d}, companies {len(set(cl)):3d}: "
              f"met minus not met {fmt(d)} points {iv(ci)}; the model's AUROC in this set {auc:.3f}")
        out_rows.append(("validity", FP.LOOK_ALL, g, MP.ANNOUNCEMENT, len(lab), len(set(cl)), "met_minus_not_met", d, *ci, ""))
    d, ci = va[MR.COMBINED]
    if not ci[0] > 0:
        print("  (a) NOT GOOD: with these days, met trials did not move above not-met ones on the announcement. "
              "The run stops here (D-154); nothing below would mean anything.")
        write(args.run_dir, out_rows, pred, prate)
        return 0
    print("  (a) PASSES: the announcement days carry the outcome (combined decides)")

    rule("(b) EACH LEG (D-165): Spearman and top-minus-bottom quarter, company-clustered intervals; "
         f"verdict on the quarter difference at {RD.VERDICT_LEVEL:.1%}")
    print("  points are abnormal return against XBI, in percentage points; the benchmark is the gap prices would "
          "show if they ignored the model (predicted gap times the leg's met-minus-not-met)")
    decided = {}
    for leg in LEG_NAMES + (MP.HOLD,):
        print(f"\n  -- {leg} --")
        for look in (FP.LOOK_ALL, FP.LOOK_VERIFIED):
            blocks = [(FP.LATER, g, False) for g in (MR.COMBINED, MR.SMALL, MR.BIG)]
            if look == FP.LOOK_ALL:
                blocks += [(FP.LATER, MR.COMBINED, True), (FP.EARLY, MR.COMBINED, False)]
            for pg, g, ph3 in blocks:
                rs = [r for r in subset(look, pg, g, ph3) if r[leg] != ""]
                if len(rs) < 8:
                    print(f"    {look:14s} {('phase 3' if ph3 else pg):16s} {g:9s} n {len(rs):3d}: too few to read")
                    continue
                ar = col(rs, leg)
                p = np.array([pred[r["nct_id"]] for r in rs])
                pr = np.array([prate[r["nct_id"]] for r in rs])
                keys = [r["nct_id"] for r in rs]
                cl = [r["cik"] for r in rs]
                rho = RD.spearman(p, ar)
                rho_ci = RD.cluster_bootstrap(RD.spearman, cl, (p, ar))
                qg = RD.quarter_gap(p, ar, keys)
                qstat = lambda a_, b_, k_: RD.quarter_gap(a_, b_, list(k_))      # noqa: E731
                qg_ci = RD.cluster_bootstrap(qstat, cl, (p, ar, np.array(keys)))
                qg_v = RD.cluster_bootstrap(qstat, cl, (p, ar, np.array(keys)), level=RD.VERDICT_LEVEL)
                lab = [(r, label.get(r["nct_id"])) for r in rs]
                lab_ar = np.array([float(r[leg]) for r, l_ in lab if l_ in ("0", "1")])
                lab_y = np.array([int(l_) for r, l_ in lab if l_ in ("0", "1")])
                bench = RD.predicted_gap(p, keys) * RD.met_gap(lab_ar, lab_y)
                ctrl = RD.cluster_bootstrap(RD.spearman, cl, (pr, ar))
                v = RD.verdict(qg_v, bench) if leg != MP.HOLD else "(no verdict)"
                tag = "phase 3" if ph3 else pg
                print(f"    {look:14s} {tag:16s} {g:9s} n {len(rs):3d} ({len(set(cl)):3d} companies): Spearman "
                      f"{fmt(rho, False)} {iv(rho_ci, False)}; quarter gap {fmt(qg)} {iv(qg_ci)} "
                      f"({RD.VERDICT_LEVEL:.1%}: {iv(qg_v)}); benchmark {fmt(bench)}; {v}; phase-rate control "
                      f"{iv(ctrl, False)}{' SHOWS A SLOPE' if RD.excludes_zero(ctrl) else ''}")
                out_rows.append(("leg", look, g, leg, len(rs), len(set(cl)), f"spearman|{tag}", rho, *rho_ci, ""))
                out_rows.append(("leg", look, g, leg, len(rs), len(set(cl)), f"quarter_gap|{tag}", qg, *qg_v, v))
                if g == MR.COMBINED and pg == FP.LATER and not ph3:
                    decided[(leg, look)] = (v, rho, qg, RD.excludes_zero(ctrl))
        if leg == MP.ANNOUNCEMENT:
            rs = [r for r in subset(FP.LOOK_ALL) if r["announcement_vs_sp500"] != ""]
            ar = col(rs, "announcement_vs_sp500")
            p = np.array([pred[r["nct_id"]] for r in rs])
            print(f"    beside (D-154): against the S&P 500 instead, n {len(rs)}: Spearman {fmt(RD.spearman(p, ar), False)}; "
                  f"quarter gap {fmt(RD.quarter_gap(p, ar, [r['nct_id'] for r in rs]))}")

    rule("WHAT THE READING SAYS (phase 2 or later, small and big combined, decides; D-164 (2): the verified look must agree)")
    for leg in LEG_NAMES:
        v, rho, qg, slope = decided.get((leg, FP.LOOK_ALL), (RD.INCONCLUSIVE, float("nan"), float("nan"), False))
        vv = decided.get((leg, FP.LOOK_VERIFIED))
        agree = vv is not None and RD.same_sign(rho, vv[1]) and RD.same_sign(qg, vv[2])
        if slope:
            say = "NOT GOOD: the phase rate shows a slope, so the leg cannot be credited to the model"
        elif v == RD.NOT_PRICED and agree:
            say = "NOT PRICED: the model's ranking carries return the market had not priced (both looks agree)"
        elif v == RD.NOT_PRICED:
            say = "not claimed: the matched look says NOT PRICED but the hand-verified look does not agree in sign"
        else:
            say = v
        print(f"  {leg:13s} {say}")
    print("  hold-through (run-up, announcement and after together) is printed above without a verdict")
    write(args.run_dir, out_rows, pred, prate)
    return 0


def write(run_dir: Path, out_rows: list, pred: dict, prate: dict) -> None:
    with (run_dir / READING_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("part", "look", "group", "leg", "n", "companies", "statistic", "value", "low", "high", "verdict"))
        for r in out_rows:
            w.writerow(tuple(f"{x:.6f}" if isinstance(x, float) else x for x in r))
    with (run_dir / PREDICTIONS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "registration_only_prediction", "training_phase_rate"))
        for n in sorted(pred):
            w.writerow((n, f"{pred[n]:.6f}", f"{prate[n]:.6f}"))
    print(f"\n  written: {READING_FILE}, {PREDICTIONS_FILE} (no labels)")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
