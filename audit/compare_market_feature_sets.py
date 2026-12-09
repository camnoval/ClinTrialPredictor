#!/usr/bin/env python3
"""D-127: market's era-invariant feature sets against today's, on the training side only.
Today's framing; the test side never enters. Writes nothing.

Fixed before the run (D-127, 2026-12-09):
- era-dependent features: SERVED features (the late-fields group and calendar time are never
  served, D-60) whose filled share differs by era_probe.ERA_SWING_MAX (0.30) or more between
  readout eras, over all W=5 labelled trials, from features only (no label);
- V0 today's specs (attempt 2's, with the bundle, D-112); V1 without the era-dependent
  features;
- the same two looks as D-125 (validation on the inner slice, early on the slice before it);
- a variant is ADOPTED only if it beats V0 on BOTH looks in BOTH families; of two adopted,
  the lower mean validation Brier;
- NOT GOOD IF the early look's overshoot (mean predicted minus observed; +0.16 today) does
  not shrink by at least half: then coverage drift is not the mechanism.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_market_feature_sets.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import market_columns  # noqa: E402
from compare_market_framings import _specs  # noqa: E402  (the same specs and checks)
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

TARGET = F.TARGET_MARKET


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    labels_dir, features_dir, _ = I.target_dirs(TARGET)
    fields = Path("data") / "aact" / RF.REGISTRATION_FIELDS
    col5 = market_columns(D.MARKET_HEADLINE_WINDOW_YEARS)[2]
    v0 = _specs(features_dir)
    data, _ = I.load_labelled(labels_dir / RF.TARGETS, fields, features_dir / RF.FEATURES, col5)
    era = lambda n: E.year_bin(data.readout[n].year if data.readout.get(n) else None)  # noqa: E731
    coverage = E.coverage_by_year(data.rows, data.label, era, [s.name for s in v0])
    drop = set(E.era_dependent(coverage))
    variants = {"V0 today": v0,
                "V1 era-invariant": tuple(s for s in v0 if s.name not in drop)}
    for name, specs in variants.items():
        print(f"{name}: {len(specs)} features")
    print(f"era-dependent served features (swing >= {E.ERA_SWING_MAX}): {len(drop)} of {len(v0)}")
    for f in sorted(drop):
        c = coverage[f]
        print(f"    {f:34s} swing {max(c.values()) - min(c.values()):.2f}")
    sides = TS.split_sides(TARGET, data.label, data.readout, data.start, data.rows)
    sl = TS.training_slices(TARGET, sides.train, data.readout)
    looks = (("valid", sl.inner, sl.valid), ("early", sl.inner_before_early, sl.early))
    result, gaps = {}, {}
    for family in M.FAMILIES:
        rule(f"family {family}")
        for look, pool, scored in looks:
            pool, scored = list(pool), list(scored)
            y = np.array([data.label[n] for n in scored])
            preds = {}
            for name, specs in variants.items():
                m = M.fit(family, specs, [data.rows[n] for n in pool],
                          [data.label[n] for n in pool])
                preds[name] = M.predict(m, [data.rows[n] for n in scored])
            print(f"  {look}: fit {len(pool):,}, scored {len(scored):,}, observed {y.mean():.3f}")
            for name, p in preds.items():
                b = M.brier(p, y)
                result.setdefault((family, name), {})[look] = b
                gaps[(family, name, look)] = float(p.mean() - y.mean())
                line = (f"    {name:18s} Brier {b:.4f}  mean predicted {p.mean():.3f} "
                        f"(gap {p.mean() - y.mean():+.3f})")
                if name != "V0 today":
                    lo, hi = M.paired_bootstrap(lambda a, c, t: M.brier(a, t) - M.brier(c, t),
                                                (p, preds["V0 today"], y))
                    line += f"  minus V0 {b - result[(family, 'V0 today')][look]:+.4f} [{lo:+.4f}, {hi:+.4f}]"
                print(line)
    rule("THE RULES (D-127, fixed before the run)")
    adopted = []
    for name in list(variants)[1:]:
        wins = {f: E.adopt_feature_set(result[(f, "V0 today")], result[(f, name)])
                for f in M.FAMILIES}
        halved = {f: E.overshoot_halved(gaps[(f, "V0 today", "early")],
                                        gaps[(f, name, "early")]) for f in M.FAMILIES}
        print(f"  {name}: beats V0 on both looks {wins}; early overshoot halved {halved}")
        if all(v is True for v in wins.values()):
            adopted.append((np.mean([result[(f, name)]["valid"] for f in M.FAMILIES]), name))
    mechanism = any(E.overshoot_halved(gaps[(f, "V0 today", "early")], gaps[(f, n, "early")])
                    for f in M.FAMILIES for n in list(variants)[1:])
    print(f"\n  coverage drift {'IS' if mechanism else 'is NOT'} the mechanism of the overshoot "
          "(halved in at least one family and variant)")
    print(f"\nVERDICT: {'adopt ' + min(adopted)[1] if adopted else 'keep V0 (no variant adopted)'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
