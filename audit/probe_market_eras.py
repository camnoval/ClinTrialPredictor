#!/usr/bin/env python3
"""D-126: size market's era artefacts before fixing any (services/era_probe.py). Read-only.

Prints, for market's W=5 labelled trials (the D-124 UNII labels and features):
1. the approval rate by readout era and registration timing (training-side and straddler
   trials only: test-side labels are never read);
2. the test side's registration timing, by era (counts only);
3. the features whose coverage swings most across eras (all labelled trials; features only);
4. time from start to readout: the rate by duration (not the test side), and how the
   test side's durations compare (counts only).

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_market_eras.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import market_columns  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST  # noqa: E402

TARGET = F.TARGET_MARKET
SUBMITTED = output_name("studies", "study_first_submitted_date")
TOP_SWINGS = 20                       # features shown in the coverage table


def _rate(nk) -> str:
    n, k = nk
    return f"{n:6,} {pct(k, n):>7}"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    labels_dir, features_dir, _ = I.target_dirs(TARGET)
    fields = Path("data") / "aact" / RF.REGISTRATION_FIELDS
    col5 = market_columns(D.MARKET_HEADLINE_WINDOW_YEARS)[2]
    data, _ = I.load_labelled(labels_dir / RF.TARGETS, fields, features_dir / RF.FEATURES, col5)
    submitted = {r["nct_id"]: parse_date(r[SUBMITTED])
                 for r in I.read_rows(fields, ("nct_id", SUBMITTED)) if r["nct_id"] in data.label}
    start = {n: s for n, (s, _t) in data.start.items()}
    side = {n: D.split_side_for(TARGET, data.readout[n], *data.start[n])[0]
            for n in data.label if n in data.start}
    test = sorted(n for n, s in side.items() if s == SIDE_TEST)
    seen = sorted(n for n in data.label if side.get(n) != SIDE_TEST)   # labels may be read
    era = lambda n: E.year_bin(data.readout[n].year if data.readout.get(n) else None)  # noqa: E731
    reg = lambda n: E.registration_bucket(submitted.get(n), start.get(n))  # noqa: E731
    dur = lambda n: E.duration_bucket(start.get(n), data.readout.get(n))  # noqa: E731
    print(f"{labels_dir}: W=5 labelled {len(data.label):,}; not test side {len(seen):,} "
          f"(labels read); test side {len(test):,} (labels NOT read)")

    rule("1. APPROVAL RATE BY READOUT ERA AND REGISTRATION TIMING (not the test side): "
         "n and rate")
    eras = E.bin_labels()
    print("  registration: " + "; ".join(f"{E.BUCKET_SHORT[b]} = {b}" for b in E.BUCKETS))
    print(f"\n  {'era':10s} {'all':>14s}  " + "  ".join(f"{E.BUCKET_SHORT[b]:>14s}"
                                                       for b in E.BUCKETS))
    for e in eras:
        ids = [n for n in seen if era(n) == e]
        if not ids:
            continue
        by = E.rates(ids, data.label, reg)
        print(f"  {e:10s} {_rate(E.rates(ids, data.label, lambda n: 'x').get('x', (0, 0)))}  "
              + "  ".join(f"{_rate(by.get(b, (0, 0))):>14s}" for b in E.BUCKETS))

    rule("2. THE TEST SIDE'S REGISTRATION TIMING, BY ERA (counts only)")
    for e in eras:
        c = E.counts([n for n in test if era(n) == e], reg)
        if sum(c.values()):
            print(f"  {e:10s} " + "  ".join(f"{E.BUCKET_SHORT[b]}: {c.get(b, 0):,}"
                                            for b in E.BUCKETS))

    rule(f"3. FEATURES WHOSE COVERAGE SWINGS MOST ACROSS ERAS (share non-empty; top {TOP_SWINGS})")
    manifest = json.loads((features_dir / RF.FEATURES_MANIFEST).read_text(encoding="utf-8"))
    feats = [f["name"] for f in manifest["features"]]
    cov = E.coverage_by_year(data.rows, data.label, era, feats)
    print(f"  {'feature':34s} {'swing':>6s}  " + " ".join(f"{e:>9s}" for e in eras))
    for f, swing, c in E.largest_swings(cov, TOP_SWINGS):
        print(f"  {f:34s} {swing:6.2f}  " + " ".join(
            f"{c[e]:9.2f}" if e in c else f"{'-':>9s}" for e in eras))

    rule("4. TIME FROM START TO READOUT: rate (not the test side) and the test side's mix")
    by = E.rates(seen, data.label, dur)
    tc = E.counts(test, dur)
    sc = E.counts(seen, dur)
    print(f"  {'duration':9s} {'not test: n, rate':>18s}  {'share':>6s}  {'test: n':>8s} "
          f"{'share':>6s}")
    for b in E.duration_labels():
        print(f"  {b:9s} {_rate(by.get(b, (0, 0))):>18s}  {pct(sc.get(b, 0), len(seen)):>6s}  "
              f"{tc.get(b, 0):8,} {pct(tc.get(b, 0), len(test)):>6s}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
