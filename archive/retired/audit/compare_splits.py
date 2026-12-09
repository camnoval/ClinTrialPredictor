#!/usr/bin/env python3
"""D-121 (2026-12-07): the split and every slice, old code against the service, on real files.

The decisive check that moving train_target.py onto services/training_side.py changed no
trial's side or slice. It trains nothing and reads no library numerics, so unlike a model
rerun it cannot be confounded by a numpy or sklearn upgrade. For each target, on its
headline label and its sensitivity label, it compares train, test, valid, inner, early and
inner_before_early, in content AND order. Not good if anything differs. Exit 0 when every
list is identical, 1 otherwise.

Endpoint met and advancement read the frozen folders, market the UNII run's (D-99), as the
served and held models did.

Usage (PowerShell), from the repo root:
  python audit\\compare_splits.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN, sensitivity_column  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import training_side_legacy as L  # noqa: E402
from trial_pos.services.trial_features import TARGETS  # noqa: E402


def label_columns(target: str) -> list:
    """(kind, column) for the headline label, and the D-73 sensitivity where the target has
    one (endpoint met has none: its sensitivity runs inside, D-54)."""
    out = [("headline", LABEL_COLUMN[target])]
    try:
        out.append(("sensitivity", sensitivity_column(target)))
    except ValueError:
        pass
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    args = ap.parse_args()
    fields = args.aact_dir / RF.REGISTRATION_FIELDS
    bad = 0
    for target in TARGETS:
        labels_dir, features_dir, _models = I.target_dirs(target)
        for kind, column in label_columns(target):
            data, _ = I.load_labelled(labels_dir / RF.TARGETS, fields,
                                      features_dir / RF.FEATURES, column)
            sides = TS.split_sides(target, data.label, data.readout, data.start, data.rows)
            slices = TS.training_slices(target, sides.train, data.readout)
            diffs = L.split_differences(target, data.label, data.readout, data.start,
                                        data.rows, sides, slices)
            sizes = (f"train {len(sides.train):,}, test {len(sides.test):,}, valid "
                     f"{len(slices.valid):,}, inner {len(slices.inner):,}, early "
                     f"{len(slices.early):,}, before early {len(slices.inner_before_early):,}")
            print(f"{target:13} {kind:11} ({column}; {labels_dir}): "
                  f"{'IDENTICAL' if not diffs else 'DIFFERENT'}\n    {sizes}")
            for name, n_old, n_new, first in diffs:
                print(f"    !! {name}: {n_old} by the 2026-11-18 code, {n_new} by the service; "
                      f"first differing ID {first}")
            bad += bool(diffs)
    verdict = "IDENTICAL" if not bad else "DIFFERENT"
    print(f"VERDICT: {verdict}")
    return 0 if not bad else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
