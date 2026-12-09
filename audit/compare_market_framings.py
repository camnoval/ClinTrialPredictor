#!/usr/bin/env python3
"""Attempt 3's training-side choice for market (D-124): today's framing against the survival
framing (services/survival_framing.py), on the SAME closed 5-year windows. The test side
never enters. Writes nothing.

Fixed before the run (D-124, 2026-12-09):
- both framings use train_target.py's feature specs, its leakage check and attempt 2's
  adopted bundle (D-112); each model family is compared with itself;
- the validation look fits on the inner slice and scores the validation slice; the early
  look fits on the slice before it and scores the early slice (D-113);
- on the training side this tests the FRAMING only: survival's extra trials (3 years known
  before the cutoff, 5 not) are exactly the trials each look scores, which the leakage
  guard excludes; the extra recent data reaches the model only at the real boundary;
- D-125 (fixed 2026-12-09, before any real result; it replaces D-124's 'strictly better'):
  survival is ADOPTED only if, in BOTH families, it is NO WORSE than today on both looks.
  Otherwise attempt 3 keeps today's framing.
Exit 0 either way; 1 when an input is missing or the labels contradict each other.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_market_framings.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import market_columns  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import survival_framing as S  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TEST  # noqa: E402

TARGET = F.TARGET_MARKET
WITH_BUNDLE = True              # D-112: attempt 2 adopted the bundle on validation


def _specs(features_dir: Path) -> tuple:
    manifest = json.loads((features_dir / RF.FEATURES_MANIFEST).read_text(encoding="utf-8"))
    names = [f["name"] for f in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(names))
    if [s.name for s in specs] != names:
        raise SystemExit("!! the features manifest does not match the code's feature list: "
                         "rebuild with scripts\\build_features.py")
    bad = F.leakage_violations(specs, TARGET)
    if bad:
        raise SystemExit(f"!! leakage registry refuses {TARGET}: {bad[:5]}")
    return F.served(specs, WITH_BUNDLE)


def _fit_predict(family, specs, rows, fit, y, score) -> np.ndarray:
    m = M.fit(family, specs, [rows[n] for n in fit], y)
    return M.predict(m, [rows[n] for n in score])


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    labels_dir, features_dir, _ = I.target_dirs(TARGET)
    targets = labels_dir / RF.TARGETS
    fields = Path("data") / "aact" / RF.REGISTRATION_FIELDS
    feats = features_dir / RF.FEATURES
    col5 = market_columns(D.MARKET_HEADLINE_WINDOW_YEARS)[2]
    col3 = market_columns(D.MARKET_SENSITIVITY_WINDOW_YEARS)[2]
    specs = _specs(features_dir)
    d5, _ = I.load_labelled(targets, fields, feats, col5)
    d3, _ = I.load_labelled(targets, fields, feats, col3)
    label5, label3 = dict(d5.label), dict(d3.label)
    bad = S.consistent(label3, label5)
    if bad:
        print(f"!! {len(bad)} trials approved within 3 years but not within 5: {bad[:5]}")
        return 1
    readout = {**d3.readout, **d5.readout}
    start = {**d3.start, **d5.start}
    rows = {**d3.rows, **d5.rows}
    sides = TS.split_sides(TARGET, label5, d5.readout, d5.start, d5.rows)
    sl = TS.training_slices(TARGET, sides.train, d5.readout)
    allowed = {n for n in set(label3) | set(label5) if n in start and n in rows
               and D.split_side_for(TARGET, readout[n], *start[n])[0] != SIDE_TEST}
    print(f"{labels_dir}: labelled W=5 {len(label5):,}, W=3 {len(label3):,}; training side "
          f"(W=5) {len(sides.train):,}; may train under survival {len(allowed):,}")
    looks = (("valid", sl.inner, sl.valid, sl.valid_from),
             ("early", sl.inner_before_early, sl.early, sl.early_from))
    result = {}
    for family in M.FAMILIES:
        rule(f"family {family}")
        for look, pool, scored, cutoff in looks:
            pool, scored = list(pool), list(scored)
            y = np.array([label5[n] for n in scored])
            p_today = _fit_predict(family, specs, rows, pool, [label5[n] for n in pool], scored)
            out = {"today": p_today}
            for name, may in (("survival", allowed),):
                iv = S.interval_rows(label3, label5, readout, may, cutoff, exclude=scored)
                h1 = _fit_predict(family, specs, rows, [n for n, _ in iv.first],
                                  [e for _, e in iv.first], scored)
                h2 = _fit_predict(family, specs, rows, [n for n, _ in iv.second],
                                  [e for _, e in iv.second], scored)
                out[name] = S.five_year_probability(h1, h2)
                extra = len({n for n, _ in iv.first} - set(pool))
                print(f"  {look:10s} {name:17s} rows: interval 1 {len(iv.first):,} "
                      f"(trials beyond today's pool {extra:,}), interval 2 {len(iv.second):,}")
            print(f"  {look:10s} scored {len(scored):,} trials, observed rate {y.mean():.3f}")
            for name, p in out.items():
                b = M.brier(p, y)
                result.setdefault((family, name), {})[look] = b
                line = f"    {name:17s} Brier {b:.4f}  mean predicted {p.mean():.3f}"
                if name != "today":
                    lo, hi = M.paired_bootstrap(lambda a, c, t: M.brier(a, t) - M.brier(c, t),
                                                (p, p_today, y))
                    line += (f"  minus today {b - result[(family, 'today')][look]:+.4f} "
                             f"[{lo:+.4f}, {hi:+.4f}]")
                print(line)
    rule("THE RULE (D-125, fixed before the run): survival adopted only if it is no worse on "
         "both looks in BOTH families")
    verdicts = {f: S.adopt_survival(result[(f, "today")], result[(f, "survival")])
                for f in M.FAMILIES}
    for f, v in verdicts.items():
        print(f"  {f:18s} survival no worse on both looks: {v}")
    adopted = all(v is True for v in verdicts.values())
    print(f"\nVERDICT: attempt 3 uses the {'SURVIVAL' if adopted else 'TODAY'} framing")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
