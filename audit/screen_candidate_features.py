#!/usr/bin/env python3
"""The candidate-feature screen (D-81): factors beyond the drug, judged on the TRAINING SIDE
ONLY. READ-ONLY: writes nothing, changes no model. The test side is never scored; the only
test-side figures printed are coverage shares, which read no label.

For each target and each candidate group (services/candidate_features.py):
  1. coverage: how often each candidate has a value, training side against test side;
  2. the served features (data/models/<target>/final_model.pkl; market, not trained yet:
     the served groups without the bundle, family chosen on validation) fitted on the inner
     training trials, with and without the group, scored on the validation slice (the
     training side's last 2 years of outcomes) and on the 2 years before it (the early
     slice, the inner model refitted without them);
  3. D-81's rule, fixed before the run: a group PASSES when the Bonferroni-adjusted paired
     interval of its validation Brier difference lies wholly below 0 and the early slice
     moves the same way. Passing groups become the candidates for ONE next attempt, logged
     before it runs; nothing here changes a served model.

Usage (PowerShell), one line:
  python audit\\screen_candidate_features.py | Out-File -Encoding utf8 screen_candidate_features_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import (  # noqa: E402
    LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST, PHASE, RESULTS_PUBLIC, SUBMITTED,
)
from build_targets import OUT_TARGETS  # noqa: E402
from pull_aact_fields import OUT_FIELDS, OUT_TEXT  # noqa: E402
from resolve_trial_drugs import OUT_AGENTS  # noqa: E402
from trial_pos.services import candidate_features as C  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.aact_rows import file_name  # noqa: E402
from trial_pos.services.advancement_label import name_keys  # noqa: E402
from trial_pos.services.eligibility import normalize_phase, years_after  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST, SIDE_TRAIN, outcome_known_on  # noqa: E402

csv.field_size_limit(10 ** 9)

PHASE_FEATURE = "phase"
MODEL_FILE = "final_model.pkl"
LEAD = "lead"
STATUS = output_name("studies", "overall_status")
COMPLETION = output_name("studies", "completion_date")
COMPLETION_TYPE = output_name("studies", "completion_date_type")
PRIMARY = output_name("studies", "primary_completion_date")
PRIMARY_TYPE = output_name("studies", "primary_completion_date_type")
LAST_UPDATE = output_name("studies", "last_update_posted_date")
START = output_name("studies", "start_date")
START_TYPE = output_name("studies", "start_date_type")
WHY = output_name("studies", "why_stopped")
BRIEF = output_name("studies", "brief_title")
OFFICIAL = output_name("studies", "official_title")
CRITERIA = output_name("eligibilities", "criteria")
NEED_FIELDS = (SUBMITTED, PHASE, RESULTS_PUBLIC, STATUS, COMPLETION, COMPLETION_TYPE, PRIMARY,
               PRIMARY_TYPE, LAST_UPDATE, START, START_TYPE)
NEED_TEXT = (WHY, BRIEF, OFFICIAL, CRITERIA)


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78, flush=True)


def _need(path: Path, cols) -> None:
    with path.open(encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    missing = [c for c in cols if c not in header]
    if missing:
        raise SystemExit(f"!! {path.name} lacks {missing}. Nothing concluded.")


def _pct(n, d) -> str:
    return "  n/a " if not d else f"{100.0 * n / d:5.1f}%"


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
             "targets": args.labels_dir / OUT_TARGETS, "agents": args.labels_dir / OUT_AGENTS,
             "fields": a / OUT_FIELDS, "text": a / OUT_TEXT,
             "sponsors": a / file_name("sponsors"), "facilities": a / file_name("facilities"),
             "conditions": a / file_name("browse_conditions"),
             "mesh_terms": a / file_name("mesh_terms")}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    _need(paths["fields"], NEED_FIELDS)
    _need(paths["text"], NEED_TEXT)
    groups = C.CANDIDATE_GROUPS
    level = C.screen_level(len(groups), M.CI_LEVEL)
    lookback = D.HISTORY_LOOKBACK_YEARS

    _rule("SETTINGS")
    print(f"  groups {len(groups)}: {', '.join(groups)}")
    print(f"  rule (D-81, fixed before the run): PASS when the {100 * level:.2f}% paired "
          f"interval (Bonferroni over {len(groups)} groups) of validation Brier WITH minus "
          f"WITHOUT the group lies below 0, AND the early slice's difference is below 0")
    print(f"  validation: the training side's last {M.VALIDATION_YEARS}y of outcomes; early "
          f"slice: the {M.VALIDATION_YEARS}y before it | stops count from actual completion + "
          f"{C.STATUS_UPDATE_DAYS} days | lookback {lookback}y | competition window "
          f"{C.COMPETITION_WINDOW_YEARS}y | bootstrap {M.BOOTSTRAP_REPLICATES}")
    print("  TEST SIDE: never fitted, never scored; only label-free coverage is read there")

    # ---- the features file must be the code's --------------------------------------------
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    fnames = [f["name"] for f in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    if [s.name for s in specs] != fnames:
        raise SystemExit("!! the features file is not the code's: rebuild it first")
    by_name = {s.name: s for s in specs}

    # ---- labels ---------------------------------------------------------------------------
    label = {t: {} for t in F.TARGETS}
    readout = {}
    for r in read_csv(paths["targets"]):
        for t in F.TARGETS:
            if r[LABEL_COLUMN[t]] != "":
                label[t][r["nct_id"]] = int(r[LABEL_COLUMN[t]])
                readout[r["nct_id"]] = parse_date(r["readout_date"])
    focal = set().union(*(set(v) for v in label.values()))

    # ---- registry facts -------------------------------------------------------------------
    why, titles, criteria = {}, {}, {}
    for r in read_csv(paths["text"]):
        n = r["nct_id"]
        if r.get(WHY):
            why[n] = r[WHY]
        if n in focal:
            titles[n] = (r.get(BRIEF), r.get(OFFICIAL))
            criteria[n] = r.get(CRITERIA)
    registered, phase, public, start, closure = {}, {}, {}, {}, {}
    for r in read_csv(paths["fields"]):
        n = r["nct_id"]
        registered[n] = parse_date(r.get(SUBMITTED))
        phase[n] = normalize_phase(r.get(PHASE))
        public[n] = parse_date(r.get(RESULTS_PUBLIC))
        start[n] = (parse_date(r.get(START)), r.get(START_TYPE))
        c = C.closure(r.get(STATUS), parse_date(r.get(COMPLETION)), r.get(COMPLETION_TYPE),
                      parse_date(r.get(PRIMARY)), r.get(PRIMARY_TYPE),
                      parse_date(r.get(LAST_UPDATE)), why.get(n))
        if c is not None:
            closure[n] = c
    lead = {}
    for r in read_csv(paths["sponsors"]):
        if (r.get("lead_or_collaborator") or "").lower() == LEAD:
            lead[r["nct_id"]] = F.entity_key(r.get("name"))
    sites, countries = defaultdict(set), defaultdict(set)
    for r in read_csv(paths["facilities"]):
        k = F.site_key(r.get("name"), r.get("city"), r.get("country"))
        if k:
            sites[r["nct_id"]].add(k)
        if (r.get("country") or "").strip():
            countries[r["nct_id"]].add(r["country"].strip().casefold())
    term_codes = defaultdict(set)
    for r in read_csv(paths["mesh_terms"]):
        term_codes[r["downcase_mesh_term"]] |= F.top_codes([(r.get("tree_number") or "").strip()])
    codes = defaultdict(set)
    for r in read_csv(paths["conditions"]):
        if r.get("mesh_type") == F.MESH_LIST_TYPE:
            codes[r["nct_id"]] |= term_codes.get(r["downcase_mesh_term"], set())
    keys = defaultdict(set)
    for r in read_csv(paths["agents"]):
        keys[r["nct_id"]] |= name_keys(r["name_used"])
    reasons = Counter((c.stopped, c.reason) for c in closure.values())
    print(f"  trials {len(registered)}; ended with a public day {len(closure)} (completed "
          f"{sum(v for (s, _r), v in reasons.items() if not s)}, stopped "
          f"{sum(v for (s, _r), v in reasons.items() if s)}: "
          + ", ".join(f"{r_} {v}" for (s, r_), v in sorted(reasons.items()) if s) + ")")

    # ---- histories and indexes ----------------------------------------------------------------
    def stops(fn_keys, wanted=None):
        return C.PrefixHistory((k, c.known, c.stopped and (wanted is None or c.reason == wanted))
                               for n, c in closure.items() for k in fn_keys(n))
    by_sponsor = lambda n: (lead.get(n),)                                    # noqa: E731
    h_stop = {"sponsor": stops(by_sponsor), "site": stops(lambda n: sites.get(n, ())),
              "country": stops(lambda n: countries.get(n, ())),
              "drug": stops(lambda n: keys.get(n, ()))}
    h_reason = {("sponsor", C.REASON_ACCRUAL): stops(by_sponsor, C.REASON_ACCRUAL),
                ("site", C.REASON_ACCRUAL): stops(lambda n: sites.get(n, ()), C.REASON_ACCRUAL),
                ("drug", C.REASON_EFFICACY_SAFETY): stops(lambda n: keys.get(n, ()),
                                                          C.REASON_EFFICACY_SAFETY),
                ("sponsor", C.REASON_BUSINESS): stops(by_sponsor, C.REASON_BUSINESS)}
    em = label[F.TARGET_ENDPOINT_MET]
    h_site_rec = C.PrefixHistory((s, public.get(n), y) for n, y in em.items()
                                 for s in sites.get(n, ()))
    dkey = lambda n, c_: f"{phase.get(n) or ''}|{c_}"                           # noqa: E731
    h_dis_rec = C.PrefixHistory((dkey(n, c_), public.get(n), y) for n, y in em.items()
                                for c_ in codes.get(n, ()))
    timeline = C.DrugTimeline((k, registered.get(n), n, lead.get(n), codes.get(n, ()))
                              for n in keys for k in keys[n])
    competition = C.DatedIndex(((s, c_), registered.get(n)) for n in sites
                               for s in sites[n] for c_ in codes.get(n, ()))
    familiar = C.DatedIndex(((lead.get(n), s), registered.get(n)) for n in sites
                            if lead.get(n) for s in sites[n])

    rows = {}
    for r in read_csv(paths["features"]):
        if r["nct_id"] in focal:
            rows[r["nct_id"]] = r

    def own(n, positive_of):
        c = closure.get(n)
        return None if c is None else (c.known, positive_of(c))

    cand = {}
    for n in sorted(rows):
        when = registered.get(n)
        v = {}
        for who, ks in (("sponsor", (lead.get(n),)), ("site", sites.get(n, ())),
                        ("country", countries.get(n, ())), ("drug", keys.get(n, ()))):
            fn = C.largest_share if who in ("sponsor", "drug") else C.median_share
            v[f"{who}_prior_stop_share"] = fn(h_stop[who], ks, when,
                                              own(n, lambda c: c.stopped))
        for (who, reason), h in h_reason.items():
            ks = {"sponsor": (lead.get(n),), "site": sites.get(n, ()),
                  "drug": keys.get(n, ())}[who]
            fn = C.largest_share if who in ("sponsor", "drug") else C.median_share
            v[f"{who}_prior_{reason}_stop_share"] = fn(
                h, ks, when, own(n, lambda c, r_=reason: c.stopped and c.reason == r_))
        own_em = (public.get(n), em[n]) if n in em else None
        v["site_track_record"] = C.median_share(h_site_rec, sites.get(n, ()), when, own_em)
        v.update(C.title_features(*titles.get(n, (None, None))))
        v.update(timeline.pace(keys.get(n, ()), when, n, lookback))
        v["disease_track_record"] = C.median_share(
            h_dis_rec, [dkey(n, c_) for c_ in codes.get(n, ())], when, own_em)
        v["site_competition"] = C.site_competition(competition, sites.get(n, ()),
                                                   codes.get(n, ()), when)
        v["sponsor_site_familiarity"] = C.sponsor_familiarity(familiar, lead.get(n, ""),
                                                              sites.get(n, ()), when, lookback)
        v["sponsor_disease_focus"] = C.ratio(rows[n].get("sponsor_prior_same_category"),
                                             rows[n].get("sponsor_prior_trials"))
        v.update(C.eligibility_detail(criteria.get(n)))
        cand[n] = {k: F.csv_cell(x) for k, x in v.items()}
    cspecs = C.candidate_specs()
    missing = sorted({s.name for s in cspecs} - set(next(iter(cand.values()))))
    if missing:
        raise SystemExit(f"!! candidate values not computed: {missing}")

    # ---- per target ---------------------------------------------------------------------------
    summary = {}
    for target in F.TARGETS:
        lab = label[target]
        side = {n: D.split_side_for(target, readout[n], *start.get(n, (None, None)))[0]
                for n in lab if n in rows}
        train = sorted(n for n, s_ in side.items() if s_ == SIDE_TRAIN)
        test = sorted(n for n, s_ in side.items() if s_ == SIDE_TEST)
        _rule(f"{target.upper()}: train {len(train)}, test {len(test)} (test: coverage only)")
        print("  coverage, non-missing share: train | test | difference")
        for s_ in cspecs:
            tr = sum(cand[n][s_.name] != "" for n in train)
            te = sum(cand[n][s_.name] != "" for n in test)
            print(f"    {s_.group:26s} {s_.name:40s} {_pct(tr, len(train))} | "
                  f"{_pct(te, len(test))} | {100 * (te / max(len(test), 1) - tr / max(len(train), 1)):+6.1f}")
        lag = D.LABEL_LAG_YEARS[target]
        known = {n: outcome_known_on(readout[n], lag, D.TRAIN_RULE) for n in train}
        v_from = years_after(D.SPLIT_BOUNDARY, -M.VALIDATION_YEARS)
        e_from = years_after(v_from, -M.VALIDATION_YEARS)
        valid = [n for n in train if known[n] >= v_from]
        inner = [n for n in train if known[n] < v_from]
        early = [n for n in inner if known[n] >= e_from]
        inner2 = [n for n in inner if known[n] < e_from]
        used = set(valid) | set(inner) | set(early) | set(inner2)
        if used - set(train):
            raise SystemExit("!! a non-training trial entered the screen. Nothing concluded.")
        y = lambda ids: np.array([lab[n] for n in ids])                     # noqa: E731
        merged = lambda ids: [{**rows[n], **cand[n]} for n in ids]          # noqa: E731
        model_path = args.models_dir / target / MODEL_FILE
        if model_path.exists():
            with model_path.open("rb") as f:
                served = pickle.load(f)
            base = tuple(by_name[x] for x in served["features"])
            family, how = served["family"], f"served model ({model_path})"
        else:
            base = F.served(specs)
            vb = {fam: M.brier(M.predict(M.fit(fam, base, merged(inner), y(inner)),
                                         merged(valid)), y(valid)) for fam in M.FAMILIES}
            family = min(M.FAMILIES, key=lambda f_: (vb[f_], M.FAMILIES.index(f_)))
            how = "not trained yet: served groups without the bundle, family on validation"
        print(f"\n  base: {len(base)} features, {family} ({how})")
        for nm, ids in (("validation", valid), ("inner", inner), ("early", early),
                        ("inner before early", inner2)):
            yy = y(ids)
            print(f"    {nm:20s} n {len(ids):6d}, positive {int(yy.sum()) if len(ids) else 0}")
        if min(len(valid), len(inner)) == 0 or len(set(y(valid))) < 2:
            print("  cannot be screened: an empty or one-class slice")
            continue

        def run(specs_, fit_ids, score_ids):
            return M.predict(M.fit(family, specs_, merged(fit_ids), y(fit_ids)),
                             merged(score_ids))
        pb = run(base, inner, valid)
        can_early = len(early) > 0 and len(inner2) > 0 and len(set(y(early))) == 2 \
            and len(set(y(inner2))) == 2
        pe = run(base, inner2, early) if can_early else None
        diff = lambda a_, b_, yy: M.brier(a_, yy) - M.brier(b_, yy)          # noqa: E731
        print(f"\n  base validation Brier {M.brier(pb, y(valid)):.4f}"
              + (f"; early {M.brier(pe, y(early)):.4f}" if can_early else "; early: none"))
        print("  group | features | validation difference [adjusted interval] | early "
              "difference | verdict")
        passed = []
        for g in groups:
            gs = C.specs_of(g)
            pg = run(base + gs, inner, valid)
            d_v = diff(pg, pb, y(valid))
            iv = M.paired_bootstrap(diff, (pg, pb, y(valid)), level=level)
            d_e = diff(run(base + gs, inner2, early), pe, y(early)) if can_early else None
            ok = C.passes_screen(iv, d_e)
            if ok:
                passed.append(g)
            print(f"    {g:26s} {len(gs):3d}  {d_v:+.4f} [{iv[0]:+.4f}, {iv[1]:+.4f}]  "
                  + (f"{d_e:+.4f}" if d_e is not None else "  n/a  ")
                  + "  " + {True: "PASS", False: "no", None: "cannot judge"}[ok])
        if passed:
            allg = base + tuple(s_ for g in passed for s_ in C.specs_of(g))
            pa = run(allg, inner, valid)
            print(f"  passing groups together (information, not a rule): validation "
                  f"difference {diff(pa, pb, y(valid)):+.4f}")
        summary[target] = passed

    _rule("SUMMARY (D-81): groups that pass, per target")
    for t in F.TARGETS:
        print(f"  {t:14s} " + (", ".join(summary[t]) if summary.get(t) else
                               "none" if t in summary else "not screened"))
    print("  Nothing has changed. A passing group enters a served model only through ONE new "
          "pre-registered attempt, logged before it runs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
