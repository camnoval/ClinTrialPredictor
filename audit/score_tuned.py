#!/usr/bin/env python3
"""D-114 (2026-11-18): score a target's tuned settings ONCE on its test side, with calibration
fitted in the proper order. Reads only; writes nothing; changes no served model.

The sweep (D-113) cross-fitted calibration WITHIN each slice, which lets the calibrator learn
that slice's own era. In use, a calibrator is fitted on past trials and applied to new ones.
So here:
  1. training-side check of the order: a model fitted on the trials before the early slice;
     its calibrator fitted on the EARLY slice and applied to the later VALIDATION slice;
  2. the test score: the model refitted on the whole training side; its calibrator fitted on
     the validation slice's predictions from the inner model; applied to the test side;
  3. against the current settings (no calibration), on the same test trials, with a paired
     interval; market also with the trial's own endpoint-met result (after-result mode),
     overall and where the result is known.
The test side of every target has been seen before: these scores are a guide, not proof.

Usage (PowerShell), one per block:
  python audit\\score_tuned.py --target market | Out-File -Encoding utf8 probe_results\\score_tuned_market.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from pathlib import Path

from datetime import timedelta

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST  # noqa: E402
from build_targets import OUT_TARGETS  # noqa: E402
from edge_sweep import AFTER_RESULT, DEFAULT_DIRS, DIRS, MODEL_FILE, PHASE_FEATURE  # noqa: E402
from trial_pos.services.unii import FROZEN_FEATURES_DIR, FROZEN_LABELS_DIR, FROZEN_MODELS_DIR  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from trial_pos.services import edge_sweep as E  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.eligibility import years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on  # noqa: E402

csv.field_size_limit(10 ** 9)
START = output_name("studies", "start_date")
START_TYPE = output_name("studies", "start_date_type")
RESULTS_SUBMITTED = output_name("studies", "results_first_submitted_date")
# D-115: FDAAA requires results within one year of primary completion unless the sponsor
# certifies a delay to await approval. A result counts only if submitted by then, so the
# after-result feature uses only what was public at that moment (today's snapshot leaks:
# posting can wait for the approval being predicted).
RESULT_HORIZON = timedelta(days=365)
# The sweep's winners that won on BOTH slices (D-113, owner's run 2026-11-18). Only market's did.
TUNED = {F.TARGET_MARKET: (M.FAMILY_BOOSTING,
                           {"max_depth": 5, "learning_rate": 0.05, "max_iter": 300,
                            "min_samples_leaf": 20, "l2_regularization": 1.0},
                           E.CAL_ISOTONIC)}


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", required=True, choices=sorted(TUNED))
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    args = ap.parse_args()
    target = args.target
    t_family, t_params, t_cal = TUNED[target]
    labels_dir, features_dir, models_dir = DIRS.get(target, DEFAULT_DIRS)
    paths = {"features": features_dir / OUT_FEATURES, "manifest": features_dir / OUT_MANIFEST,
             "targets": labels_dir / OUT_TARGETS, "fields": args.aact_dir / OUT_FIELDS,
             "model": models_dir / target / MODEL_FILE}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    with paths["model"].open("rb") as f:
        served = pickle.load(f)
    fnames = [x["name"] for x in
              json.loads(paths["manifest"].read_text(encoding="utf-8"))["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    by_name = {s.name: s for s in specs}
    base = tuple(by_name[x] for x in served["features"])
    cur_family = served["family"]

    label, readout, own = {}, {}, {}
    lab_col, em_col = LABEL_COLUMN[target], LABEL_COLUMN[F.TARGET_ENDPOINT_MET]
    for r in read_csv(paths["targets"]):
        if r[lab_col] != "":
            label[r["nct_id"]] = int(r[lab_col])
            readout[r["nct_id"]] = parse_date(r["readout_date"])
            own[r["nct_id"]] = r.get(em_col, "")
    start, submitted = {}, {}
    for r in read_csv(paths["fields"]):
        start[r["nct_id"]] = (parse_date(r.get(START)), r.get(START_TYPE))
        submitted[r["nct_id"]] = parse_date(r.get(RESULTS_SUBMITTED))
    own_asof = {n: (v if v != "" and submitted.get(n) and readout.get(n)
                    and submitted[n] <= readout[n] + RESULT_HORIZON else "")
                for n, v in own.items()}
    rows = {r["nct_id"]: r for r in read_csv(paths["features"]) if r["nct_id"] in label}
    side = {n: D.split_side_for(target, readout[n], *start.get(n, (None, None)))[0]
            for n in rows}
    train = sorted(n for n, s_ in side.items() if s_ == SIDE_TRAIN)
    test = sorted(n for n, s_ in side.items() if s_ == SIDE_TEST)
    known = {n: outcome_known_on(readout[n], D.LABEL_LAG_YEARS[target], D.TRAIN_RULE)
             for n in train}
    v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
    e_from = years_after(v_from, -M.VALIDATION_YEARS)
    valid = [n for n in train if known[n] >= v_from]
    inner = [n for n in train if known[n] < v_from]
    early = [n for n in inner if known[n] >= e_from]
    inner2 = [n for n in inner if known[n] < e_from]

    def y(ids):
        return np.array([label[n] for n in ids])

    def X(ids, extra=False):
        """extra: False, 'today' (the snapshot's result) or 'asof' (submitted within the
        horizon)."""
        if not extra:
            return [rows[n] for n in ids]
        src = own if extra == "today" else own_asof
        return [{**rows[n], AFTER_RESULT: src.get(n, "")} for n in ids]

    def ref(fit_ids, score_ids):
        t = M.rate_table([rows[n].get(PHASE_FEATURE) for n in fit_ids], y(fit_ids))
        return M.rate_predict(t, [rows[n].get(PHASE_FEATURE) for n in score_ids])

    def tuned_predict(specs_, cal_model_ids, cal_ids, final_ids, score_ids, extra=False):
        """The proper order: a model fitted on cal_model_ids predicts cal_ids, the later
        slice; the calibrator is fitted on those predictions; the final model, fitted on
        final_ids, predicts score_ids, and the calibrator is applied to them."""
        m_cal = M.fit(t_family, specs_, X(cal_model_ids, extra), y(cal_model_ids), t_params)
        cal = E.fit_calibrator(t_cal, M.predict(m_cal, X(cal_ids, extra)), y(cal_ids))
        m = M.fit(t_family, specs_, X(final_ids, extra), y(final_ids), t_params)
        return cal(M.predict(m, X(score_ids, extra)))

    spec_ar = F.FeatureSpec(AFTER_RESULT, "after result", F.KIND_TRISTATE,
                            (("trial_labels", "endpoint_met"),), "the trial's own result")

    _rule(f"SETTINGS (D-114): {target}")
    print(f"  tuned: {t_family} {E.label_of(t_params)}, calibration {t_cal} | current: "
          f"{cur_family} defaults, no calibration | base {len(base)} served features")
    print(f"  train {len(train)} (inner {len(inner)}, validation {len(valid)}, early "
          f"{len(early)}) | test {len(test)}, positive {int(y(test).sum())}")
    print("  the test side has been seen before: a guide, not proof")

    _rule("1. TRAINING-SIDE CHECK OF THE ORDER: calibrator fitted on the early slice, applied "
          "to the later validation slice")
    yv = y(valid)
    m2 = M.fit(t_family, base, X(inner2), y(inner2), t_params)
    cal_e = E.fit_calibrator(t_cal, M.predict(m2, X(early)), y(early))
    raw_v = M.predict(m2, X(valid))
    rv = ref(inner2, valid)
    print(f"  validation skill, model on the trials before the early slice: raw "
          f"{E.skill(raw_v, rv, yv):+.4f}; calibrated in the proper order "
          f"{E.skill(cal_e(raw_v), rv, yv):+.4f}")

    _rule("2. TEST SIDE: the reference is the training side's phase rate (D-55)")
    yt, rt = y(test), ref(train, test)
    cur = M.predict(M.fit(cur_family, base, X(train), y(train)), X(test))
    tun = tuned_predict(base, inner, valid, train, test)
    variants = [("current settings", cur), ("tuned + calibrated", tun)]
    if target == F.TARGET_MARKET:
        ba = base + (spec_ar,)
        today = M.predict(M.fit(cur_family, ba, X(train, "today"), y(train)), X(test, "today"))
        asof = M.predict(M.fit(cur_family, ba, X(train, "asof"), y(train)), X(test, "asof"))
        variants += [("current + own result, TODAY's snapshot", today),
                     ("current + own result, AS OF readout+1y", asof)]
        for nm, ids in (("train", train), ("test", test)):
            print(f"  {nm}: result known today {sum(own.get(n, '') != '' for n in ids)}, "
                  f"submitted within 1 year of readout "
                  f"{sum(own_asof.get(n, '') != '' for n in ids)} of {len(ids)}")
    for nm, p in variants:
        bss = M.brier_skill(p, rt, yt)
        iv = M.paired_bootstrap(M.brier_skill, (p, rt, yt))
        print(f"  {nm:32s} BSS {bss:+.4f} [{iv[0]:+.4f}, {iv[1]:+.4f}]  bar "
              f"{'PASS' if M.passes_bar(bss, iv) else 'FAIL'}  AUROC {M.auroc(p, yt):.3f}  "
              f"ECE {M.ece(p, yt):.4f}")

    def diff(a_, b_, yy):
        return M.brier(a_, yy) - M.brier(b_, yy)
    for nm, p in variants[1:]:
        iv = M.paired_bootstrap(diff, (p, cur, yt))
        print(f"  {nm} minus current, Brier {diff(p, cur, yt):+.4f} [{iv[0]:+.4f}, {iv[1]:+.4f}]")
    if target == F.TARGET_MARKET:
        # Where is the gain? If the BLANK rows gain as much as the known ones, the blank is
        # carrying the signal: the mark of a leak through posting behaviour.
        for nm, p, src in (("today", today, own), ("as of", asof, own_asof)):
            k = np.array([src.get(n, "") != "" for n in test])
            for part, mask in (("result known", k), ("result blank", ~k)):
                if mask.sum() > 1 and len(set(yt[mask].tolist())) == 2:
                    iv = M.paired_bootstrap(M.brier_skill, (p[mask], rt[mask], yt[mask]))
                    print(f"  {nm:6s} {part:13s} n {int(mask.sum()):4d}: own-result BSS "
                          f"{M.brier_skill(p[mask], rt[mask], yt[mask]):+.4f} [{iv[0]:+.4f}, "
                          f"{iv[1]:+.4f}]; current without it "
                          f"{M.brier_skill(cur[mask], rt[mask], yt[mask]):+.4f}")

    if target == F.TARGET_MARKET:
        _rule("3. THE READOUT IS KNOWN (the trading use): among trials WITH a result, does "
              "knowing whether it met its endpoint help?")
        # D-116: the selection into 'has a posted result' is entangled with approval, so both
        # models are fitted, and the reference taken, within that group only. The only
        # difference between the two models is the result's value.
        tr_k = [n for n in train if own.get(n, "") != ""]
        te_k = [n for n in test if own.get(n, "") != ""]
        if min(len(tr_k), len(te_k)) > 1 and len(set(y(te_k).tolist())) == 2:
            yk, rk = y(te_k), ref(tr_k, te_k)
            pk0 = M.predict(M.fit(cur_family, base, X(tr_k), y(tr_k)), X(te_k))
            pk1 = M.predict(M.fit(cur_family, ba, X(tr_k, "today"), y(tr_k)), X(te_k, "today"))
            print(f"  train {len(tr_k)} (positive {int(y(tr_k).sum())}), test {len(te_k)} "
                  f"(positive {int(yk.sum())}); reference: the group's own training phase rate")
            for nm, p in (("without the result", pk0), ("with the result", pk1)):
                iv = M.paired_bootstrap(M.brier_skill, (p, rk, yk))
                print(f"  {nm:20s} BSS {M.brier_skill(p, rk, yk):+.4f} [{iv[0]:+.4f}, "
                      f"{iv[1]:+.4f}]  AUROC {M.auroc(p, yk):.3f}")
            iv = M.paired_bootstrap(diff, (pk1, pk0, yk))
            print(f"  with minus without, Brier {diff(pk1, pk0, yk):+.4f} [{iv[0]:+.4f}, "
                  f"{iv[1]:+.4f}]")
            met = np.array([own[n] == "1" for n in te_k])
            for nm, m in (("met", met), ("not met", ~met)):
                if m.any():
                    print(f"  test trials whose result {nm:7s}: {int(m.sum()):4d}, approved "
                          f"within 5 years {100 * yk[m].mean():.1f}%")

    if target == F.TARGET_MARKET:
        _rule("4. THE CHAIN: P(approval) = P(met) x P(approval | met) + (1 - P(met)) x "
              "P(approval | not met)")
        # D-117: endpoint met has a proven edge; the readout moves approval odds strongly.
        # P(met) comes from an endpoint-met model fitted HERE on endpoint met's own training
        # side, with every market test trial removed (the served model saw all its trials).
        em = F.TARGET_ENDPOINT_MET
        em_paths = {"features": FROZEN_FEATURES_DIR / OUT_FEATURES,
                    "targets": FROZEN_LABELS_DIR / OUT_TARGETS,
                    "model": FROZEN_MODELS_DIR / em / MODEL_FILE}
        missing = [str(p_) for p_ in em_paths.values() if not p_.exists()]
        if missing:
            print(f"  cannot chain: {missing} not found")
        else:
            with em_paths["model"].open("rb") as f:
                em_served = pickle.load(f)
            em_feats = [x for x in em_served["features"]]
            absent = [x for x in em_feats if x not in by_name]
            if absent:
                print(f"  cannot chain: {len(absent)} endpoint-met features are not in the market "
                      f"features file, e.g. {absent[:3]}")
            else:
                em_label, em_read = {}, {}
                for r in read_csv(em_paths["targets"]):
                    if r[em_col] != "":
                        em_label[r["nct_id"]] = int(r[em_col])
                        em_read[r["nct_id"]] = parse_date(r["readout_date"])
                em_rows = {r["nct_id"]: r for r in read_csv(em_paths["features"])
                           if r["nct_id"] in em_label}
                test_set = set(test)
                em_train = sorted(
                    n for n in em_rows if n not in test_set
                    and D.split_side_for(em, em_read[n], *start.get(n, (None, None)))[0]
                    == SIDE_TRAIN)
                em_specs = tuple(by_name[x] for x in em_feats)
                m_em = M.fit(em_served["family"], em_specs, [em_rows[n] for n in em_train],
                             np.array([em_label[n] for n in em_train]))
                pm = M.predict(m_em, X(test))
                print(f"  P(met): {em_served['family']} on endpoint met's training side "
                      f"({len(em_train)} trials, market test trials removed)")
                # P(approval | met / not met): the section-3 model read at each value, and the
                # plain training rates of the trials with a result.
                fm = M.fit(cur_family, ba, X(tr_k, "today"), y(tr_k))
                rows1 = [{**rows[n], AFTER_RESULT: "1"} for n in test]
                rows0 = [{**rows[n], AFTER_RESULT: "0"} for n in test]
                f1, f0 = M.predict(fm, rows1), M.predict(fm, rows0)
                ytk = y(tr_k)
                metk = np.array([own[n] == "1" for n in tr_k])
                r1, r0 = float(ytk[metk].mean()), float(ytk[~metk].mean())
                chain_m = pm * f1 + (1 - pm) * f0
                chain_r = pm * r1 + (1 - pm) * r0
                print(f"  training rates: approved after met {100 * r1:.1f}%, after not met "
                      f"{100 * r0:.1f}% (trials with a posted result: enriched for approval)")
                for nm, p_ in (("current market model", cur), ("chain, model odds", chain_m),
                               ("chain, training rates", chain_r)):
                    iv = M.paired_bootstrap(M.brier_skill, (p_, rt, yt))
                    print(f"  {nm:22s} BSS {M.brier_skill(p_, rt, yt):+.4f} [{iv[0]:+.4f}, "
                          f"{iv[1]:+.4f}]  AUROC {M.auroc(p_, yt):.3f}  ECE {M.ece(p_, yt):.4f}  "
                          f"mean {p_.mean():.3f} (observed {yt.mean():.3f})")
                for nm, p_ in (("chain, model odds", chain_m), ("chain, training rates", chain_r)):
                    iv = M.paired_bootstrap(diff, (p_, cur, yt))
                    print(f"  {nm} minus current, Brier {diff(p_, cur, yt):+.4f} "
                          f"[{iv[0]:+.4f}, {iv[1]:+.4f}]")

    _rule("5. RELIABILITY OF THE TUNED, CALIBRATED MODEL (test): bin | n | predicted | observed")
    for row in M.reliability(tun, yt):
        print("  " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
