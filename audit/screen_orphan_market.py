#!/usr/bin/env python3
"""D-102 (pre-registered 2026-11-16): screen the orphan-designation feature on the REBUILT
market labels (data\\labels_unii, data\\features_unii), on the TRAINING SIDE ONLY, by D-81's
rule for one group. READ-ONLY: writes nothing, changes no model. The test side is never fitted
or scored; only label-free coverage is printed for it.

  feature   orphan_designation_before_registration: a resolved tested agent's drug held an
            orphan designation dated strictly before the trial's registration (the labels'
            own UNII dictionary resolves the designations' generic names; the designation
            STATUS is never read: services/orphan.read_orphan_designations drops it)
  base      D-81's market base: the served groups without the bundle, the model family chosen
            on validation (or the model in --models-dir, if one is there)
  rule      PASS when the paired interval (D-81's level for ONE group) of validation Brier
            WITH minus WITHOUT the feature lies wholly below 0, AND the early slice moves the
            same way. A pass makes the feature part of market attempt 2 (D-103), logged
            before it runs; a fail leaves attempt 2 without it.

Usage (PowerShell), one per block:
  python audit\\screen_orphan_market.py | Out-File -Encoding utf8 probe_results\\screen_orphan_market_20261001.txt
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
from build_features import LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST, SUBMITTED  # noqa: E402
from build_targets import OUT_TARGETS  # noqa: E402
from match_form_approvals import PURPLEBOOK_FILE  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from resolve_trial_drugs import OUT_AGENTS  # noqa: E402
from size_unii_matches import build_unii_dictionary  # noqa: E402
from trial_pos.services import candidate_features as C  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import orphan as O  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.drug_resolution import AGENT_RESOLVED, DRUG_SEP, resolve_one_name  # noqa: E402
from trial_pos.services.eligibility import years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on  # noqa: E402
from trial_pos.services.unii import (  # noqa: E402
    DEFAULT_UNII_DIR, UNII_FEATURES_DIR, UNII_LABELS_DIR, UNII_MODELS_DIR, check_same_unii,
    manifest_unii,
)

csv.field_size_limit(10 ** 9)
MODEL_FILE = "final_model.pkl"
START = output_name("studies", "start_date")
START_TYPE = output_name("studies", "start_date_type")
TARGET = F.TARGET_MARKET
N_GROUPS = 1                          # D-102: one group, so D-81's level for one group
# Exit code on a PASS, so run_market_attempt2.ps1 stops before training (the feature must
# first be built into the features file); 0 means attempt 2 may run without it.
PASS_EXIT = 10


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--labels-dir", type=Path, default=UNII_LABELS_DIR)
    ap.add_argument("--features-dir", type=Path, default=UNII_FEATURES_DIR)
    ap.add_argument("--models-dir", type=Path, default=UNII_MODELS_DIR)
    ap.add_argument("--unii-dir", type=Path, default=DEFAULT_UNII_DIR)
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--fda-dir", type=Path, default=Path("data") / "drugsatfda")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    ap.add_argument("--orphan", type=Path, default=Path("data") / "orphan_designations.csv")
    args = ap.parse_args()
    paths = {"features": args.features_dir / OUT_FEATURES,
             "manifest": args.features_dir / OUT_MANIFEST,
             "targets": args.labels_dir / OUT_TARGETS, "agents": args.labels_dir / OUT_AGENTS,
             "fields": args.aact_dir / OUT_FIELDS, "orphan": args.orphan}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    try:
        block = check_same_unii(args.labels_dir, args.unii_dir)
    except ValueError as exc:
        raise SystemExit(f"!! {exc}. Nothing concluded.")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    if block is None or manifest_unii(manifest) != block:
        raise SystemExit("!! the labels and the features file must both come from the same "
                         "UNII run (D-99). Nothing concluded.")
    fnames = [f["name"] for f in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    if [s.name for s in specs] != fnames:
        raise SystemExit("!! the features file is not the code's: rebuild it first")
    level = C.screen_level(N_GROUPS, M.CI_LEVEL)
    spec = O.orphan_spec()

    _rule("SETTINGS (D-102, fixed before the run)")
    print(f"  target {TARGET}, label {LABEL_COLUMN[TARGET]}; feature {spec.name}")
    print(f"  rule: PASS when the {100 * level:.2f}% paired interval of validation Brier WITH "
          "minus WITHOUT the feature lies below 0, AND the early slice's difference is below 0")
    print(f"  validation: the training side's last {M.VALIDATION_YEARS}y of outcomes; early "
          f"slice: the {M.VALIDATION_YEARS}y before it | bootstrap {M.BOOTSTRAP_REPLICATES}")
    print("  TEST SIDE: never fitted, never scored; only label-free coverage is read there")

    _rule("1. DESIGNATIONS, resolved with the labels' own dictionary")
    with paths["orphan"].open(encoding="utf-8-sig", newline="") as f:
        designations, audit = O.read_orphan_designations(csv.reader(f))
    d, _unii, _names = build_unii_dictionary(args.dc_dir, args.fda_dir, args.purplebook,
                                              args.unii_dir)

    def resolve(name):
        res = resolve_one_name(d, name)
        return frozenset(res.drugs) if res.status == AGENT_RESOLVED else frozenset()
    first, faudit = O.first_designations(designations, resolve)
    print(f"  designations {audit['designations']}; " + "; ".join(
        f"{k} {v}" for k, v in sorted(faudit.items())))
    print(f"  drugs with a designation {len(first)}")

    registered, start = {}, {}
    for r in read_csv(paths["fields"]):
        registered[r["nct_id"]] = parse_date(r.get(SUBMITTED))
        start[r["nct_id"]] = (parse_date(r.get(START)), r.get(START_TYPE))
    values = O.trial_orphan_values(read_csv(paths["agents"]), registered, first,
                                   AGENT_RESOLVED, DRUG_SEP)

    label, readout = {}, {}
    for r in read_csv(paths["targets"]):
        if r[LABEL_COLUMN[TARGET]] != "":
            label[r["nct_id"]] = int(r[LABEL_COLUMN[TARGET]])
            readout[r["nct_id"]] = parse_date(r["readout_date"])
    rows = {r["nct_id"]: r for r in read_csv(paths["features"]) if r["nct_id"] in label}
    cand = {n: {spec.name: F.csv_cell(values.get(n))} for n in rows}

    side = {n: D.split_side_for(TARGET, readout[n], *start.get(n, (None, None)))[0]
            for n in label if n in rows}
    train = sorted(n for n, s_ in side.items() if s_ == SIDE_TRAIN)
    test = sorted(n for n, s_ in side.items() if s_ == SIDE_TEST)
    _rule(f"2. COVERAGE (label-free): train {len(train)}, test {len(test)}")
    for nm, ids in (("train", train), ("test", test)):
        known = sum(cand[n][spec.name] != "" for n in ids)
        yes = sum(cand[n][spec.name] == "1" for n in ids)
        print(f"  {nm:6s} known {_pct(known, len(ids)):>7s}  designated before registration "
              f"{_pct(yes, len(ids)):>7s}")

    lag = D.LABEL_LAG_YEARS[TARGET]
    known_on = {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in train}
    v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
    e_from = years_after(v_from, -M.VALIDATION_YEARS)
    valid = [n for n in train if known_on[n] >= v_from]
    inner = [n for n in train if known_on[n] < v_from]
    early = [n for n in inner if known_on[n] >= e_from]
    inner2 = [n for n in inner if known_on[n] < e_from]
    if (set(valid) | set(inner)) - set(train):
        raise SystemExit("!! a non-training trial entered the screen. Nothing concluded.")

    def y(ids):
        return np.array([label[n] for n in ids])

    def merged(ids):
        return [{**rows[n], **cand[n]} for n in ids]

    by_name = {s.name: s for s in specs}
    model_path = args.models_dir / TARGET / MODEL_FILE
    if model_path.exists():
        with model_path.open("rb") as f:
            served = pickle.load(f)
        base = tuple(by_name[x] for x in served["features"])
        family, how = served["family"], f"served model ({model_path})"
    else:
        base = F.served(specs)
        vb = {fam: M.brier(M.predict(M.fit(fam, base, merged(inner), y(inner)), merged(valid)),
                           y(valid)) for fam in M.FAMILIES}
        family = min(M.FAMILIES, key=lambda f_: (vb[f_], M.FAMILIES.index(f_)))
        how = "not trained yet: served groups without the bundle, family on validation"

    _rule("3. THE SCREEN (training side only)")
    print(f"  base: {len(base)} features, {family} ({how})")
    for nm, ids in (("validation", valid), ("inner", inner), ("early", early),
                    ("inner before early", inner2)):
        print(f"    {nm:20s} n {len(ids):6d}, positive {int(y(ids).sum()) if ids else 0}")
    if min(len(valid), len(inner)) == 0 or len(set(y(valid))) < 2:
        print("  cannot be screened: an empty or one-class slice. Attempt 2 runs without it.")
        return 0

    def run(specs_, fit_ids, score_ids):
        return M.predict(M.fit(family, specs_, merged(fit_ids), y(fit_ids)), merged(score_ids))

    def diff(a_, b_, yy):
        return M.brier(a_, yy) - M.brier(b_, yy)

    pb = run(base, inner, valid)
    pg = run(base + (spec,), inner, valid)
    iv = M.paired_bootstrap(diff, (pg, pb, y(valid)), level=level)
    can_early = (len(early) > 0 and len(inner2) > 0 and len(set(y(early))) == 2
                 and len(set(y(inner2))) == 2)
    d_e = (diff(run(base + (spec,), inner2, early), run(base, inner2, early), y(early))
           if can_early else None)
    ok = C.passes_screen(iv, d_e)
    print(f"  validation Brier: without {M.brier(pb, y(valid)):.4f}, with "
          f"{M.brier(pg, y(valid)):.4f}; difference {diff(pg, pb, y(valid)):+.4f} "
          f"[{iv[0]:+.4f}, {iv[1]:+.4f}]")
    print("  early slice difference: " + (f"{d_e:+.4f}" if d_e is not None else "n/a"))
    _rule("VERDICT (D-102)")
    print("  " + {True: "PASS: the feature joins market attempt 2 (D-103), logged before it runs",
                  False: "NO PASS: market attempt 2 runs without it",
                  None: "CANNOT JUDGE: market attempt 2 runs without it"}[ok])
    return PASS_EXIT if ok else 0


if __name__ == "__main__":
    sys.exit(main())
