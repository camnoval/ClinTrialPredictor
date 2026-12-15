#!/usr/bin/env python3
"""D-143: genetic support, step 3, for endpoint met: the direct test D-141 skipped, on the
TRAINING SIDE ONLY. The test side is never fitted, scored or read. Writes nothing.

Fixed before the run (D-140, D-143; genetic_support.step3_verdict):
- V0 the served features (the names in data\\models\\endpoint_met\\final_model.pkl); V1 V0 plus
  genetic_support ("1" supported, "0" a candidate without support, "" unknown); VC V0 plus
  genetic_candidate (the same missingness, no genetic information);
- the feature exactly as step 2 measured it: services/genetic_inputs.py, the headline sources
  left after 2a's rule, evidence dated strictly before registration;
- the two looks of D-125/D-127 (validation on the inner slice, early on the slice before it),
  in both families;
- ADOPTED only if V1 beats V0 AND VC on both looks in both families, and moves the mean
  prediction by no more than 0.01 on any. Adoption makes it a candidate for a separately
  logged test-side attempt; this script serves nothing.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_genetic_support.py [--release 26.12]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import genetic_support as G  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TARGET = F.TARGET_ENDPOINT_MET
CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None, help="default: the one pinned (if only one)")
    args = ap.parse_args()
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    pinned = OI.pinned_releases(ROOT)
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None:
        sys.exit(f"!! pinned releases {pinned}: pass --release. Nothing concluded.")
    for p in GI.required_paths(CONDITIONS):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    rule("0. INPUTS (as step 2 read them)")
    A = GI.assemble(ROOT, release, pq, TARGET, LABEL_COLUMN[TARGET], CONDITIONS, MESH_LIST_TYPE)
    failed = sorted(s for s, d in A.dating.items() if G.verdict_2a(d))
    headline = G.headline_after_2a(failed)
    print(f"  2a drops {failed}; headline sources {list(headline)}")
    data = A.data
    sup = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), A.ev,
                        headline, True) for n in A.ids}

    _, features_dir, models_dir = I.target_dirs(TARGET)
    v0, served_family = GI.served_specs(features_dir, models_dir, TARGET)
    extra = {G.FEATURE_NAME: G.feature_value, G.CONTROL_NAME: G.control_value}
    spec = {name: F.FeatureSpec(name, F.GROUP_GENETIC, F.KIND_TRISTATE, (F.AS_OF_GENETIC,),
                                "D-143 step 3") for name in extra}
    variants = {G.V0: v0, G.V1: v0 + (spec[G.FEATURE_NAME],), G.VC: v0 + (spec[G.CONTROL_NAME],)}
    for name, specs in variants.items():
        bad = F.leakage_violations(specs, TARGET)
        if bad:
            raise I.MissingInput(f"leakage registry refuses {name}: {bad[:5]}")
        print(f"  {name}: {len(specs)} features")
    print(f"  served family {served_family}; both families are fitted (D-127's rule)")
    rows = {n: {**data.rows[n], **{k: fn(sup[n]) for k, fn in extra.items()}} for n in data.rows
            if n in sup}

    sides = TS.split_sides(TARGET, data.label, data.readout, data.start, rows)
    sl = TS.training_slices(TARGET, sides.train, data.readout)
    print(f"  training side {len(sides.train):,} (step 2 counted {len(A.train):,}); validation from "
          f"{sl.valid_from}, early from {sl.early_from}")
    looks = (("valid", sl.inner, sl.valid), ("early", sl.inner_before_early, sl.early))
    for look, pool, scored in looks:
        for part, ids in (("fitted on", pool), ("scored", scored)):
            c = Counter(sup[n].status for n in ids)
            print(f"    {look:5s} {part:9s} {len(ids):6,}: supported {c[G.SUPPORTED]:,} "
                  f"{pct(c[G.SUPPORTED], len(ids))}, candidates without {c[G.NOT_SUPPORTED]:,}, "
                  f"unknown {c[G.UNKNOWN]:,}")

    brier, means = {}, {}
    for family in M.FAMILIES:
        rule(f"1. FAMILY {family}")
        for look, pool, scored in looks:
            pool, scored = list(pool), list(scored)
            y = np.array([data.label[n] for n in scored])
            preds = {}
            for name, specs in variants.items():
                m = M.fit(family, specs, [rows[n] for n in pool], [data.label[n] for n in pool])
                preds[name] = M.predict(m, [rows[n] for n in scored])
                brier.setdefault((family, name), {})[look] = M.brier(preds[name], y)
                means[(family, name, look)] = float(preds[name].mean())
            print(f"  {look}: fit {len(pool):,}, scored {len(scored):,}, observed {y.mean():.3f}")
            for name in variants:
                print(f"    {name:22s} Brier {brier[(family, name)][look]:.4f}  mean predicted "
                      f"{means[(family, name, look)]:.3f}")
            for a, b in ((G.V1, G.V0), (G.V1, G.VC), (G.VC, G.V0)):
                lo, hi = M.paired_bootstrap(lambda p, q, t: M.brier(p, t) - M.brier(q, t),
                                            (preds[a], preds[b], y))
                d = brier[(family, a)][look] - brier[(family, b)][look]
                print(f"    {a} minus {b}: {d:+.5f} [{lo:+.5f}, {hi:+.5f}]")
            s_ids = [i for i, n in enumerate(scored) if sup[n].status == G.SUPPORTED]
            if s_ids:
                yy = y[s_ids]
                print(f"    the {len(s_ids)} supported scored trials: observed {yy.mean():.3f}; mean "
                      f"predicted V0 {preds[G.V0][s_ids].mean():.3f}, V1 {preds[G.V1][s_ids].mean():.3f}")

    rule("2. THE RULE (D-143, fixed before the run)")
    adopted, why = G.step3_verdict(brier, means, M.FAMILIES)
    for w in why:
        print(f"  - {w}")
    print(f"\nVERDICT: {'V1 ADOPTED as a candidate for a logged test-side attempt' if adopted else 'keep V0 (V1 not adopted)'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
