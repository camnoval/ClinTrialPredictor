#!/usr/bin/env python3
"""D-145: genetic support, step 3b, for endpoint met: a TARGETED ADJUSTMENT on the training
side only. The served model is untouched; only genetically supported trials' predictions move,
by one logit shift. The test side is never fitted, scored or read. Writes nothing.

Fixed before the run (D-145; genetic_support.adjustment_verdict):
- the model: the served features and the served family, as step 3's V0;
- the shift: the one that makes the OUT-OF-FOLD predictions (D-80's sponsor-grouped folds) of
  the supported trials average their observed rate, with a bootstrap 95% interval, then
  shrunk toward 0 by that interval (never larger, never of the other sign);
- (a) over the whole training side the interval lies wholly above 0; then on each look
  (validation and early, each shift learned from that look's own fitting pool only):
  (b) the shrunk shift lowers the supported scored trials' Brier, (c) it is positive,
  (d) they are not over-predicted after it;
- every other trial's prediction is identical (checked and printed).
ADOPTED makes it a candidate for a separately logged test-side attempt; nothing is served.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_genetic_adjustment.py [--release 26.12]
"""
from __future__ import annotations

import argparse
import sys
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
from trial_pos.services import grouped_split as GS  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import recalibration as RC  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.advancement_label import name_keys  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

TARGET = F.TARGET_ENDPOINT_MET
CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
SHIFT_REPLICATES = 2000
SHIFT_SEED = 20261214


def oof(family, specs, rows, label, pool, folds) -> np.ndarray:
    """Out-of-fold predictions for `pool`, one fit per fold."""
    out, at = np.zeros(len(pool)), {n: i for i, n in enumerate(pool)}
    for f in range(D.GROUPED_FOLDS):
        held = [n for n in pool if folds.fold_of[n] == f]
        fit_on = [n for n in pool if folds.fold_of[n] != f]
        m = M.fit(family, specs, [rows[n] for n in fit_on], [label[n] for n in fit_on])
        out[[at[n] for n in held]] = M.predict(m, [rows[n] for n in held])
    return out


def pool_shift(family, specs, rows, label, pool, sup, drug_keys, sponsor) -> tuple:
    """-> (raw shift, (lo, hi), shrunk shift, n supported) from `pool`'s out-of-fold predictions."""
    pool = sorted(pool)
    folds = GS.assign_folds(pool, drug_keys, sponsor, D.GROUPED_FOLDS)
    if folds.grouping is None:
        raise I.MissingInput(f"no usable fold grouping for {len(pool)} trials: {folds.tried}")
    p = oof(family, specs, rows, label, pool, folds)
    idx = [i for i, n in enumerate(pool) if sup[n]]
    ps, ys = p[idx], np.array([label[pool[i]] for i in idx])
    raw = RC.matching_shift(ps, float(ys.mean()))
    lo, hi = RC.shift_interval(ps, ys, SHIFT_REPLICATES, SHIFT_SEED, 0.95)
    print(f"    pool {len(pool):,} ({folds.grouping} folds, largest group {folds.largest_group}); "
          f"supported {len(idx):,}: observed {ys.mean():.3f}, out-of-fold mean {ps.mean():.3f}; "
          f"shift {raw:+.3f} [{lo:+.3f}, {hi:+.3f}] -> shrunk {G.shrunk_shift(raw, lo, hi):+.3f}")
    return raw, (lo, hi), G.shrunk_shift(raw, lo, hi), len(idx)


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
    for p in GI.required_paths(CONDITIONS) + (SPONSORS,):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    rule("0. INPUTS (as step 2 read them)")
    A = GI.assemble(ROOT, release, pq, TARGET, LABEL_COLUMN[TARGET], CONDITIONS, MESH_LIST_TYPE)
    failed = sorted(s for s, d in A.dating.items() if G.verdict_2a(d))
    headline = G.headline_after_2a(failed)
    data = A.data
    sup = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), A.ev,
                        headline, True).status == G.SUPPORTED for n in A.ids}
    labels_dir, features_dir, models_dir = I.target_dirs(TARGET)
    specs, family = GI.served_specs(features_dir, models_dir, TARGET)
    print(f"  headline sources {list(headline)}; served features {len(specs)}, family {family} "
          "(the served family only: this adjusts the served model)")
    drug_keys = {}
    for r in I.read_rows(labels_dir / RF.DRUG_AGENTS, ("nct_id", "name_used")):
        if r["nct_id"] in data.label:
            drug_keys.setdefault(r["nct_id"], set()).update(name_keys(r["name_used"]))
    sponsor = {}
    for r in I.read_rows(SPONSORS, ("nct_id", "lead_or_collaborator", "name")):
        if r["nct_id"] in data.label and (r["lead_or_collaborator"] or "").lower() == "lead":
            sponsor[r["nct_id"]] = F.entity_key(r["name"])
    rows = {n: data.rows[n] for n in data.rows if n in sup}
    sides = TS.split_sides(TARGET, data.label, data.readout, data.start, rows)
    sl = TS.training_slices(TARGET, sides.train, data.readout)

    rule("1. (a) THE WHOLE TRAINING SIDE, out of fold")
    _, full_iv, _, _ = pool_shift(family, specs, rows, data.label, sides.train, sup, drug_keys,
                                  sponsor)

    looks = []
    for look, pool, scored in (("valid", sl.inner, sl.valid),
                               ("early", sl.inner_before_early, sl.early)):
        rule(f"2. LOOK {look}: the shift from its own pool, applied to its scored slice")
        _, _, shift, _ = pool_shift(family, specs, rows, data.label, pool, sup, drug_keys, sponsor)
        pool, scored = list(pool), list(scored)
        m = M.fit(family, specs, [rows[n] for n in pool], [data.label[n] for n in pool])
        p = M.predict(m, [rows[n] for n in scored])
        mask = np.array([sup[n] for n in scored])
        q = G.adjust(p, mask, shift)
        y = np.array([data.label[n] for n in scored])
        if not np.array_equal(p[~mask], q[~mask]):
            raise AssertionError("an unsupported trial's prediction moved")
        a = G.LookAdjustment(look, shift, int(mask.sum()), float(y[mask].mean()),
                             float(p[mask].mean()), float(q[mask].mean()),
                             M.brier(p[mask], y[mask]), M.brier(q[mask], y[mask]))
        looks.append(a)
        lo, hi = M.paired_bootstrap(lambda u, v, t: M.brier(u, t) - M.brier(v, t), (q, p, y))
        print(f"    scored {len(scored):,}; supported {a.n}: observed {a.observed:.3f}, predicted "
              f"{a.before:.3f} -> {a.after:.3f}; their Brier {a.brier_before:.4f} -> "
              f"{a.brier_after:.4f}")
        print(f"    the other {int((~mask).sum()):,} trials: predictions IDENTICAL (checked)")
        print(f"    the whole slice: Brier {M.brier(p, y):.4f} -> {M.brier(q, y):.4f}; difference "
              f"{M.brier(q, y) - M.brier(p, y):+.5f} [{lo:+.5f}, {hi:+.5f}]")

    rule("3. THE RULE (D-145, fixed before the run)")
    adopted, why = G.adjustment_verdict(full_iv, looks)
    for w in why:
        print(f"  - {w}")
    print(f"\nVERDICT: {'ADOPTED as a candidate for a logged test-side attempt' if adopted else 'not adopted: no adjustment'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
