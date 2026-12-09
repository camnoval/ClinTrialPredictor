#!/usr/bin/env python3
"""D-118 B: size each market label fix before making it (services/label_fix_sizing.py).

Reads the UNII run's current files (data\\labels_unii). Writes nothing. The combination rule
is sized by the matcher's own section 5 (match_form_approvals output).

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\size_label_fixes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import market_columns  # noqa: E402
from trial_pos.services import label_fix_sizing as Z  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.training_design import MARKET_HEADLINE_WINDOW_YEARS  # noqa: E402
from trial_pos.services.trial_features import TARGET_MARKET  # noqa: E402

RECENT_YEARS = (2016, 2017, 2018, 2019, 2020, 2021)   # item 10 names 2019-21; three before


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    labels_dir = I.target_dirs(TARGET_MARKET)[0]
    _verdict, reason_col, label_col = market_columns(MARKET_HEADLINE_WINDOW_YEARS)
    agents = I.read_all(labels_dir / RF.DRUG_AGENTS, ("nct_id", "agent_status", "name_used"))
    targets = I.read_all(labels_dir / RF.TARGETS, ("nct_id", "readout_date", label_col,
                                                   reason_col))
    label_of = {t["nct_id"]: t[label_col] for t in targets}
    print(f"{labels_dir}: {len(agents):,} agents, {len(targets):,} trials; label {label_col}")
    rule("Each fix: agents, trials, and those trials' CURRENT labels (the upper bound it "
         "can move)")
    for s in Z.size_fixes(agents, label_of):
        labelled = s.labels.get("1", 0) + s.labels.get("0", 0)
        print(f"\n[{s.fix_id}] {s.what}\n  agents {s.agents:,}, trials {s.trials:,}, "
              f"labelled {labelled:,} (1: {s.labels.get('1', 0):,}, 0: {s.labels.get('0', 0):,}"
              f", unlabelled {s.labels.get('', 0):,}); statuses {s.statuses}")
        for name, n in s.top_names:
            print(f"    {n:>5}  {name}")
    rule(f"Item 10: trials whose W={MARKET_HEADLINE_WINDOW_YEARS} reason is "
         "a_tested_agent_not_resolved, by readout year")
    for y, n, hit, names in Z.unresolved_by_year(targets, agents, reason_col, RECENT_YEARS):
        print(f"\n  {y}: {hit:,} of {n:,} trials with a verdict ({pct(hit, n)}); most frequent "
              "unresolved names:")
        for name, k in names:
            print(f"    {k:>5}  {name}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
