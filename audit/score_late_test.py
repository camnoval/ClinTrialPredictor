#!/usr/bin/env python3
"""D-150 (2026-12-15): D-144's step 2e, THE ONE LOOK at advancement's late test, for D-149's
only candidate: recent financing (an IPO or shelf registration, or an offering prospectus, in
the year before registration, for a lead sponsor matched to an SEC filer).

This is the only code that parses the late test's labels. Run it once; its result is logged
and the late test is then spent for this boundary.
Fixed before the run (D-150):
- V0 (advancement's served features) and V1 (V0 plus recent financing) are fitted on the WHOLE
  late training side (outcome known before 2020-01-01) and scored on the late test (started on
  or after it), in both families;
- recent financing HELPS ON NEWER TRIALS only if the paired bootstrap interval of V1 minus V0
  lies wholly below 0 in the SERVED family, at the Bonferroni level for D-149's one candidate
  (0.95); the other family is reported beside it;
- the coverage-only control (VC) is reported as information: a V1 gain that VC matches is
  coverage, not information (D-148);
- report-only: nothing is served; a pass sends it to the sponsor hand-check (D-144's
  wrong-match rule), a fail closes D-144.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\score_late_test.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TARGET = F.TARGET_ADVANCEMENT
SIGNAL = "recent_financing"
CANDIDATES = 1                                   # D-149 RESULT
LEVEL = 1 - (1 - M.CI_LEVEL) / CANDIDATES        # Bonferroni
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    if not SPONSORS.exists():
        raise I.MissingInput(f"{SPONSORS} not found")
    rule("0. INPUTS (every pinned file verified first)")
    sec_files = LS.verified_manifest(ROOT, ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST)
    idx, _ = LS.cik_index(ROOT)
    registered = {r["nct_id"]: parse_date(r[GI.SUBMITTED])
                  for r in I.read_rows(GI.FIELDS, ("nct_id", GI.SUBMITTED))}
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))
    labels_dir, features_dir, models_dir = I.target_dirs(TARGET)
    # THE ONE LOOK: every label is parsed here, the late test's included
    data, _ = I.load_labelled(labels_dir / RF.TARGETS, GI.FIELDS, features_dir / RF.FEATURES,
                              LABEL_COLUMN[TARGET])
    matches = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in data.label}
    cik_of = {n: int(m.cik) for n, m in matches.items() if m.status == S.MATCHED}
    filings, _, _ = LS.filings_from_indexes(ROOT, sec_files, set(cik_of.values()))
    rows = {}
    for n, r in data.rows.items():
        c = cik_of.get(n)
        v = SEC.sponsor_signals(filings.get(c) if c is not None else None,
                                registered.get(n))[SIGNAL]
        rows[n] = {**r, SIGNAL: v, SIGNAL + "__control": LS.control_of(v)}
    late = TS.split_sides(TARGET, data.label, data.readout, data.start, rows, LS.LATE_BOUNDARY)
    v0, served = GI.served_specs(features_dir, models_dir, TARGET)
    src = (F.AS_OF_SEC,)
    v1 = v0 + (F.FeatureSpec(SIGNAL, F.GROUP_SPONSOR_PUBLIC, F.KIND_TRISTATE, src, "D-150"),)
    vc = v0 + (F.FeatureSpec(SIGNAL + "__control", F.GROUP_SPONSOR_PUBLIC, F.KIND_TRISTATE, src,
                             "D-150 coverage-only control"),)
    for name, sp in (("V1", v1), ("VC", vc)):
        bad = F.leakage_violations(sp, TARGET)
        if bad:
            raise I.MissingInput(f"leakage registry refuses {name}: {bad[:3]}")
    train, test = list(late.train), list(late.test)
    print(f"  {len(sec_files)} SEC files verified; {TARGET}: late training {len(train):,}, LATE "
          f"TEST {len(test):,}; served family {served}; Bonferroni level {LEVEL:.3f} for "
          f"{CANDIDATES} candidate(s)")
    for side, ids in (("late training", train), ("late test", test)):
        c = [rows[n][SIGNAL] for n in ids]
        print(f"  {SIGNAL} on the {side}: covered {c.count('1'):,} {pct(c.count('1'), len(ids))}, "
              f"without {c.count('0'):,}, unknown {c.count(''):,}")
    y = np.array([data.label[n] for n in test])
    yt = [data.label[n] for n in train]
    cov = [i for i, n in enumerate(test) if rows[n][SIGNAL] == "1"]
    verdict = None
    for family in M.FAMILIES:
        rule(f"1. FAMILY {family}{' (SERVED: decides)' if family == served else ''}")
        pr = {}
        for name, sp in (("V0", v0), ("V1", v1), ("VC", vc)):
            m = M.fit(family, sp, [rows[n] for n in train], yt)
            pr[name] = M.predict(m, [rows[n] for n in test])
            print(f"  {name}: Brier {M.brier(pr[name], y):.5f}; mean {pr[name].mean():.4f} "
                  f"(observed {y.mean():.4f})")
        for a, b in (("V1", "V0"), ("V1", "VC"), ("VC", "V0")):
            lo, hi = M.paired_bootstrap(lambda p, q, t: M.brier(p, t) - M.brier(q, t),
                                        (pr[a], pr[b], y), level=LEVEL)
            d = M.brier(pr[a], y) - M.brier(pr[b], y)
            print(f"  {a} - {b}: {d:+.5f} [{lo:+.5f}, {hi:+.5f}]")
            if family == served and (a, b) == ("V1", "V0"):
                verdict = hi < 0
        if cov:
            print(f"  its {len(cov):,} covered late-test trials: observed {y[cov].mean():.4f}; "
                  f"V0 {pr['V0'][cov].mean():.4f}, V1 {pr['V1'][cov].mean():.4f}")
    rule("2. THE RULE (D-150, fixed before the run)")
    print(f"  recent financing on advancement: "
          f"{'HELPS ON NEWER TRIALS (report-only; next: the sponsor hand-check)' if verdict else 'DOES NOT HELP on newer trials: D-144 is closed'}")
    print("  The late test is now spent for this boundary; log this run.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
