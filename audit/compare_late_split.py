#!/usr/bin/env python3
"""D-148 (2026-12-15): D-144's step 2d. Selection for curated genetic support and sponsor
public before registration, on both targets, on the late split's TRAINING SIDE ONLY (outcome
known before 2020-01-01). The late test is never fitted, scored or read: its labels are never
parsed (late_split.load_presence). Writes nothing.

Fixed before the run (D-143's rule as D-144 restates it; late_split.selection_verdict):
- V0 the target's served features; V1 V0 plus the feature ("1", "0", "" unknown); VC V0 plus
  its coverage-only control (the same missingness, no information);
- the two looks on the late training side's own slices (validation: outcome known 2018-19,
  fitted on the rest; early: known 2016-17, fitted on what was known before), both families;
- ADOPTED for the late test (2e) only if V1 beats V0 AND VC on both looks in both families,
  and moves the mean prediction by at most 0.01 per 5% of scored trials covered.
- First, a reproduction check: endpoint met's V0 at the SERVED boundary must give D-143
  RESULT's Brier scores (4 decimals), else the comparison stops before any late look.
- Sponsor public is recomputed with v2's form fix and must pass D-144's coverage rule again on
  the late training side before it is compared.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_late_split.py
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import genetic_support as G  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
# D-143 RESULT (owner's run 20261214_1406_genetic_step3): endpoint met, V0, served boundary.
REPRODUCE = True
REPRO_V0 = {(M.FAMILY_LOGISTIC, "valid"): 0.2191, (M.FAMILY_LOGISTIC, "early"): 0.2094,
            (M.FAMILY_BOOSTING, "valid"): 0.2157, (M.FAMILY_BOOSTING, "early"): 0.2027}
# D-147 RESULT: curated genetic support's covered late-training trials, per target. The one
# evidence pass for both targets must give the same (else the run stops).
LOGGED_GENETIC = {F.TARGET_ENDPOINT_MET: 302, F.TARGET_ADVANCEMENT: 255}
GENETIC, SPONSOR = "genetic support (curated, seven sources)", "sponsor public before registration"
COLUMNS = {GENETIC: (G.FEATURE_NAME, G.CONTROL_NAME),
           SPONSOR: ("sponsor_public", "sponsor_matched")}


def specs_for(feature: str) -> tuple:
    if feature == GENETIC:
        group, source = F.GROUP_GENETIC, F.AS_OF_GENETIC
    else:
        group, source = F.GROUP_SPONSOR_PUBLIC, F.AS_OF_SEC
    return tuple(F.FeatureSpec(c, group, F.KIND_TRISTATE, (source,), "D-148 step 2d")
                 for c in COLUMNS[feature])


def looks_for(target, sides_train, readout, boundary) -> tuple:
    sl = TS.training_slices(target, sides_train, readout, boundary)
    return sl, (("valid", list(sl.inner), list(sl.valid)),
                ("early", list(sl.inner_before_early), list(sl.early)))


def fit_score(family, specs, rows, label, pool, scored):
    m = M.fit(family, specs, [rows[n] for n in pool], [label[n] for n in pool])
    return M.predict(m, [rows[n] for n in scored])


def reproduce(t, v0, rows, data) -> None:
    rule(f"0b. REPRODUCTION: {t} V0 at the served boundary against D-143 RESULT")
    sides = TS.split_sides(t, data.label, data.readout, data.start, rows)
    _, looks = looks_for(t, sides.train, data.readout, D.SPLIT_BOUNDARY)
    bad = []
    for family in M.FAMILIES:
        for look, pool, scored in looks:
            y = np.array([data.label[n] for n in scored])
            b = M.brier(fit_score(family, v0, rows, data.label, pool, scored), y)
            want = REPRO_V0[(family, look)]
            ok = round(b, 4) == want
            print(f"  {family:9s} {look:5s}: fit {len(pool):,}, scored {len(scored):,}: Brier "
                  f"{b:.4f} (logged {want:.4f}) {'same' if ok else 'DIFFERS'}")
            bad += [] if ok else [(family, look)]
    if bad:
        raise I.MissingInput(f"V0 does not reproduce D-143 at the served boundary on {bad}: the "
                             f"comparison is not the one D-143 ran; no late look was made")


_T0 = time.monotonic()


def elapsed() -> str:
    s = int(time.monotonic() - _T0)
    return f"[{s // 60}m{s % 60:02d}s]"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None)
    args = ap.parse_args()
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    for p in GI.required_paths(CONDITIONS) + (SPONSORS,):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
    pinned = OI.pinned_releases(ROOT)
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None:
        raise I.MissingInput(f"pinned releases {pinned}: pass --release")

    rule("0. INPUTS (every pinned file verified first)")
    sec_files = LS.verified_manifest(ROOT, ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST)
    idx, _ = LS.cik_index(ROOT)
    registered = {r["nct_id"]: parse_date(r[GI.SUBMITTED])
                  for r in I.read_rows(GI.FIELDS, ("nct_id", GI.SUBMITTED))}
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))
    print(f"  SEC files {len(sec_files)} verified; late boundary {LS.LATE_BOUNDARY}")

    per_target = {}
    for t in LS.LATE_TARGETS:
        labels_dir, features_dir, models_dir = I.target_dirs(t)
        data = LS.load_presence(labels_dir / RF.TARGETS, GI.FIELDS, features_dir / RF.FEATURES,
                                LABEL_COLUMN[t], t)
        matches = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in data.label}
        per_target[t] = dict(data=data, matches=matches, dirs=(features_dir, models_dir))
    ciks = {int(m.cik) for v in per_target.values() for m in v["matches"].values()
            if m.status == S.MATCHED}
    periodic, _, audit = LS.periodic_from_indexes(ROOT, sec_files, ciks)
    print(f"  matched CIKs {len(ciks):,}; with a periodic report {len(periodic):,} (v1 counted "
          f"636 with the overflow bug); index lines kept {audit['lines']:,}, overflow skipped "
          f"{audit['overflow']:,} {elapsed()}")
    # Genetic support depends on the trial only (its drugs' targets, its diseases, its
    # registration date), never on the target, and both targets read the same labels folder:
    # ONE pass over the evidence for the union of their trials (the slowest step, D-148).
    datas = [per_target[t]["data"] for t in LS.LATE_TARGETS]
    union = I.Labelled({n: LS.UNREAD for d in datas for n in d.label},
                       {n: v for d in datas for n, v in d.readout.items()},
                       {n: v for d in datas for n, v in d.start.items()},
                       {n: v for d in datas for n, v in d.rows.items()})
    A = GI.assemble(ROOT, release, pq, LS.LATE_TARGETS[0], LABEL_COLUMN[LS.LATE_TARGETS[0]],
                    CONDITIONS, MESH_LIST_TYPE, log=lambda *_: None, data=union)
    failed = [s for s in O.GENETIC_SOURCES if G.verdict_2a(A.dating[s])]
    headline = G.headline_after_2a(failed)
    sup = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), A.ev,
                        headline) for n in A.ids}
    print(f"  genetic evidence: one pass for {len(union.label):,} trials of both targets; headline "
          f"sources {list(headline)} {elapsed()}")

    verdicts = {}
    for t in LS.LATE_TARGETS:
        st = per_target[t]
        data = st["data"]
        rule(f"1. {t.upper()}: THE FEATURES ON THE LATE SPLIT {elapsed()}")
        spv = LS.sponsor_public(data.label, st["matches"], periodic, registered)
        values = {GENETIC: {n: G.feature_value(sup[n]) if n in sup else "" for n in data.label},
                  SPONSOR: spv}
        v0, family_served = GI.served_specs(*st["dirs"], t)
        rows = {}
        for n, r in data.rows.items():
            extra = {}
            for feat, (col, ctl) in COLUMNS.items():
                v = values[feat].get(n, "")
                extra[col], extra[ctl] = v, LS.control_of(v)
            rows[n] = {**r, **extra}
        if REPRODUCE and t == F.TARGET_ENDPOINT_MET:
            reproduce(t, v0, rows, data)
        late = TS.split_sides(t, data.label, data.readout, data.start, rows, LS.LATE_BOUNDARY)
        sl, looks = looks_for(t, late.train, data.readout, LS.LATE_BOUNDARY)
        k_gen = sum(1 for n in late.train if values[GENETIC].get(n) == "1")
        print(f"  curated genetic support covered on late training {k_gen:,} (D-147 RESULT "
              f"{LOGGED_GENETIC[t]:,})")
        if REPRODUCE and k_gen != LOGGED_GENETIC[t]:
            raise I.MissingInput(f"{t}: curated genetic support covers {k_gen:,} late-training "
                                 f"trials, D-147 measured {LOGGED_GENETIC[t]:,}: no late look made")
        print(f"  V0 {len(v0)} served features (served family {family_served}); late training "
              f"{len(late.train):,}; validation from {sl.valid_from}, early from {sl.early_from}")
        # sponsor public must pass D-144's coverage rule again, with the fix
        cov = lambda n: spv.get(n) == SEC.SP_PUBLIC  # noqa: E731
        k = sum(1 for n in late.train if cov(n))
        sw, ratio = LS.era_rules(LS.era_shares(late.train, data.readout, cov))
        why_cov = LS.coverage_verdict(k, sw, ratio)
        print(f"  sponsor public, recomputed: covered {k:,} of {len(late.train):,} (v1 counted "
              f"{ {'endpoint_met': 2520, 'advancement': 3001}[t]:,}); swing "
              f"{'-' if sw is None else f'{sw:.3f}'}; ratio {'-' if ratio is None else f'{ratio:.2f}'}"
              f": {LS.VERDICT_PASS if not why_cov else 'NOT GOOD ' + str(why_cov)}")
        features = [GENETIC] + ([SPONSOR] if not why_cov else [])
        for feat in features:
            col = COLUMNS[feat][0]
            for look, pool, scored in looks:
                for part, ids in (("fitted on", pool), ("scored", scored)):
                    c = Counter(rows[n][col] for n in ids)
                    print(f"    {feat}, {look} {part} {len(ids):,}: covered "
                          f"{c['1']:,} {pct(c['1'], len(ids))}, without {c['0']:,}, unknown {c['']:,}")
        brier, means, preds_v0 = {}, {}, {}
        for family in M.FAMILIES:
            rule(f"2. {t.upper()}: FAMILY {family} {elapsed()}")
            for look, pool, scored in looks:
                y = np.array([data.label[n] for n in scored])
                p0 = fit_score(family, v0, rows, data.label, pool, scored)
                preds_v0[(family, look)] = p0
                print(f"  {look}: fit {len(pool):,}, scored {len(scored):,}, observed {y.mean():.3f}; "
                      f"V0 Brier {M.brier(p0, y):.4f}, mean {p0.mean():.3f}")
                for feat in features:
                    feat_spec, ctl_spec = specs_for(feat)
                    variants = {LS.V0: v0, LS.V1: v0 + (feat_spec,), LS.VC: v0 + (ctl_spec,)}
                    for name, specs in variants.items():
                        bad = F.leakage_violations(specs, t)
                        if bad:
                            raise I.MissingInput(f"leakage registry refuses {name}: {bad[:5]}")
                    preds = {LS.V0: p0,
                             LS.V1: fit_score(family, variants[LS.V1], rows, data.label, pool, scored),
                             LS.VC: fit_score(family, variants[LS.VC], rows, data.label, pool, scored)}
                    b, mn = brier.setdefault(feat, {}), means.setdefault(feat, {})
                    for name, pr in preds.items():
                        b.setdefault((family, name), {})[look] = M.brier(pr, y)
                        mn[(family, name, look)] = float(pr.mean())
                    line = []
                    for a, c in ((LS.V1, LS.V0), (LS.V1, LS.VC), (LS.VC, LS.V0)):
                        lo, hi = M.paired_bootstrap(lambda p, q, tt: M.brier(p, tt) - M.brier(q, tt),
                                                    (preds[a], preds[c], y))
                        line.append(f"{a.split()[0]}-{c.split()[0]} "
                                    f"{b[(family, a)][look] - b[(family, c)][look]:+.5f} "
                                    f"[{lo:+.5f}, {hi:+.5f}]")
                    s_ids = [i for i, n in enumerate(scored) if rows[n][COLUMNS[feat][0]] == "1"]
                    tail = ""
                    if s_ids:
                        tail = (f"; its {len(s_ids)} covered: observed {y[s_ids].mean():.3f}, "
                                f"V0 {preds[LS.V0][s_ids].mean():.3f}, V1 {preds[LS.V1][s_ids].mean():.3f}")
                    print(f"    {feat}: " + "; ".join(line) + tail)
        for feat in features:
            col = COLUMNS[feat][0]
            covered = {look: sum(1 for n in scored if rows[n][col] == "1") / len(scored)
                       for look, _, scored in looks}
            verdicts[(t, feat)] = LS.selection_verdict(brier[feat], means[feat], covered,
                                                       M.FAMILIES)
        if SPONSOR not in features:
            verdicts[(t, SPONSOR)] = (False, [f"fails coverage with the fix: {why_cov}"])

    rule(f"3. THE RULE (D-143 as D-144 restates it; fixed before the run) {elapsed()}")
    for (t, feat), (ok, why) in verdicts.items():
        print(f"  {t:13s} {feat}: {'ADOPTED for the late test (2e)' if ok else 'not adopted'}")
        for w in why:
            print(f"      - {w}")
    print("  The late test is scored only in 2e, once, for V0 and what was adopted here.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
