#!/usr/bin/env python3
"""The registration-text screen (D-88), endpoint met and advancement (market is held, D-85).
TRAINING SIDE ONLY, READ-ONLY: writes nothing, changes no model; the test side is not read.

For each target and each text source (services/text_score.py): a cross-fitted text score is
added to the served model (data/models/<target>/final_model.pkl), fitted on the inner
training trials and scored on the validation slice, then again on the early slice. D-88's
rule, fixed before the run, is D-81's: PASS when the Bonferroni-adjusted paired interval of
the validation Brier difference lies wholly below 0 AND the early slice moves the same way.

Usage (PowerShell), one line:
  python audit\\screen_text_score.py | Out-File -Encoding utf8 screen_text_score_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST  # noqa: E402
from build_targets import OUT_TARGETS  # noqa: E402
from pull_aact_fields import OUT_FIELDS, OUT_TEXT  # noqa: E402
from trial_pos.services import candidate_features as C  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import text_score as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.aact_rows import file_name  # noqa: E402
from trial_pos.services.eligibility import years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TRAIN, outcome_known_on  # noqa: E402

csv.field_size_limit(10 ** 9)

# D-88: market is held (D-85), so only these two are screened.
SCREENED = (F.TARGET_ENDPOINT_MET, F.TARGET_ADVANCEMENT)
GROUP_TEXT = "cand_text_score"
MODEL_FILE = "final_model.pkl"
LEAD = "lead"
START = output_name("studies", "start_date")
START_TYPE = output_name("studies", "start_date_type")
BRIEF = output_name("studies", "brief_title")
OFFICIAL = output_name("studies", "official_title")
SUMMARY = output_name("brief_summaries", "description")
CRITERIA = output_name("eligibilities", "criteria")


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78, flush=True)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--labels-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--features-dir", type=Path, default=Path("data") / "features")
    ap.add_argument("--models-dir", type=Path, default=Path("data") / "models")
    args = ap.parse_args()
    a = args.aact_dir
    paths = {"features": args.features_dir / OUT_FEATURES,
             "manifest": args.features_dir / OUT_MANIFEST,
             "targets": args.labels_dir / OUT_TARGETS, "fields": a / OUT_FIELDS,
             "text": a / OUT_TEXT, "sponsors": a / file_name("sponsors"),
             "conditions": a / file_name("browse_conditions"),
             "interventions": a / file_name("interventions")}
    paths.update({t: args.models_dir / t / MODEL_FILE for t in SCREENED})
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    with paths["text"].open(encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    missing = [c for c in (BRIEF, OFFICIAL, SUMMARY, CRITERIA) if c not in header]
    if missing:
        raise SystemExit(f"!! {OUT_TEXT} lacks {missing}. Nothing concluded.")
    level = C.screen_level(len(T.SOURCES), M.CI_LEVEL)

    _rule("SETTINGS")
    print(f"  targets {', '.join(SCREENED)} (market held, D-85) | sources {', '.join(T.SOURCES)}")
    print(f"  rule (D-88 = D-81's, fixed before the run): PASS when the {100 * level:.2f}% "
          f"paired interval (Bonferroni over {len(T.SOURCES)} sources) of validation Brier "
          "WITH minus WITHOUT the text score lies below 0, AND the early slice agrees")
    print(f"  text model: TF-IDF {T.NGRAMS}-grams, min document frequency {T.MIN_DOC_FREQ}, "
          f"at most {T.MAX_WORDS} terms, L2 logistic C={T.TEXT_C}; cross-fitted in "
          f"{T.TEXT_FOLDS} folds by lead sponsor; {len(T.RESULT_WORDS)} result words removed")
    print("  TEST SIDE: not read")

    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    fnames = [f_["name"] for f_ in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    if [s.name for s in specs] != fnames:
        raise SystemExit("!! the features file is not the code's: rebuild it first")
    by_name = {s.name: s for s in specs}

    label = {t: {} for t in SCREENED}
    readout = {}
    for r in read_csv(paths["targets"]):
        for t in SCREENED:
            if r[LABEL_COLUMN[t]] != "":
                label[t][r["nct_id"]] = int(r[LABEL_COLUMN[t]])
                readout[r["nct_id"]] = parse_date(r["readout_date"])
    focal = set().union(*(set(v) for v in label.values()))
    start = {}
    for r in read_csv(paths["fields"]):
        if r["nct_id"] in focal:
            start[r["nct_id"]] = (parse_date(r.get(START)), r.get(START_TYPE))
    lead, terms, names = {}, defaultdict(set), defaultdict(set)
    for r in read_csv(paths["sponsors"]):
        if r["nct_id"] in focal and (r.get("lead_or_collaborator") or "").lower() == LEAD:
            lead[r["nct_id"]] = F.entity_key(r.get("name"))
    for r in read_csv(paths["conditions"]):
        if r["nct_id"] in focal and r.get("mesh_type") == F.MESH_LIST_TYPE:
            terms[r["nct_id"]].add(r["downcase_mesh_term"])
    for r in read_csv(paths["interventions"]):
        if r["nct_id"] in focal:
            names[r["nct_id"]].add(r.get("name") or "")
    texts = {}
    for r in read_csv(paths["text"]):
        n = r["nct_id"]
        if n in focal:
            texts[n] = T.Texts(r.get(BRIEF) or "", r.get(OFFICIAL) or "", r.get(SUMMARY) or "",
                               r.get(CRITERIA) or "", T.joined(terms.get(n)),
                               T.joined(names.get(n)))
    empty = T.Texts("", "", "", "", "", "")
    rows = {r["nct_id"]: r for r in read_csv(paths["features"]) if r["nct_id"] in focal}

    summary = {}
    for target in SCREENED:
        lab = label[target]
        side = {n: D.split_side_for(target, readout[n], *start.get(n, (None, None)))[0]
                for n in lab if n in rows}
        train = sorted(n for n, s_ in side.items() if s_ == SIDE_TRAIN)
        known = {n: outcome_known_on(readout[n], D.LABEL_LAG_YEARS[target], D.TRAIN_RULE)
                 for n in train}
        v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
        e_from = years_after(v_from, -M.VALIDATION_YEARS)
        valid = [n for n in train if known[n] >= v_from]
        inner = [n for n in train if known[n] < v_from]
        early = [n for n in inner if known[n] >= e_from]
        inner2 = [n for n in inner if known[n] < e_from]
        if (set(valid) | set(inner)) - set(train):
            raise SystemExit("!! a non-training trial entered the screen. Nothing concluded.")
        with paths[target].open("rb") as f:
            served = pickle.load(f)
        base = tuple(by_name[x] for x in served["features"])
        family = served["family"]
        _rule(f"{target.upper()}: train {len(train)} (validation {len(valid)}, inner "
              f"{len(inner)}, early {len(early)}, before early {len(inner2)})")
        print(f"  base: {len(base)} served features, {family}")
        y = lambda ids: np.array([lab[n] for n in ids])                     # noqa: E731

        def fit_score(specs_, fit_ids, score_ids, extra):
            fr = [{**rows[n], **extra.get(n, {})} for n in fit_ids]
            sr = [{**rows[n], **extra.get(n, {})} for n in score_ids]
            return M.predict(M.fit(family, specs_, fr, y(fit_ids)), sr)

        pb = fit_score(base, inner, valid, {})
        pe = fit_score(base, inner2, early, {})
        diff = lambda a_, b_, yy: M.brier(a_, yy) - M.brier(b_, yy)          # noqa: E731
        print(f"  base validation Brier {M.brier(pb, y(valid)):.4f}; early "
              f"{M.brier(pe, y(early)):.4f}")
        print("  source | text-only AUROC on validation | validation difference [adjusted "
              "interval] | early difference | verdict")
        passed = []
        for src in T.SOURCES:
            docs = {n: T.document(texts.get(n, empty), src) for n in train}
            nm = T.score_name(src)
            spec = F.FeatureSpec(nm, GROUP_TEXT, F.KIND_NUMERIC, (("registration", src),), nm)
            sv = T.cross_fitted(inner, valid, docs, lab, lead)
            se = T.cross_fitted(inner2, early, docs, lab, lead)
            cell = lambda sc: {n: {nm: F.csv_cell(v)} for n, v in sc.items()}  # noqa: E731
            pg = fit_score(base + (spec,), inner, valid, cell(sv))
            pge = fit_score(base + (spec,), inner2, early, cell(se))
            d_v = diff(pg, pb, y(valid))
            iv = M.paired_bootstrap(diff, (pg, pb, y(valid)), level=level)
            d_e = diff(pge, pe, y(early))
            ok = C.passes_screen(iv, d_e)
            if ok:
                passed.append(src)
            au = M.auroc(np.array([sv[n] for n in valid]), y(valid))
            print(f"    {src:24s} {au:.3f}  {d_v:+.4f} [{iv[0]:+.4f}, {iv[1]:+.4f}]  "
                  f"{d_e:+.4f}  " + {True: "PASS", False: "no", None: "cannot judge"}[ok])
        summary[target] = passed

    _rule("SUMMARY (D-88): text sources that pass, per target")
    for t in SCREENED:
        print(f"  {t:14s} " + (", ".join(summary[t]) if summary[t] else "none"))
    print("  Nothing has changed. A passing source enters a served model only through ONE new "
          "pre-registered attempt, logged before it runs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
