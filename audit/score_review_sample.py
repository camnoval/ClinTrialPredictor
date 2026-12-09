#!/usr/bin/env python3
"""D-106 (pre-registered 2026-11-16): score the filled review sheet. Reads only.

Refuses a sheet whose rows are not the drawn rows in the drawn order (sorted or edited in
Excel), whose answers are not a prefix ending at a stop point, or whose labels file changed
since the draw. Prints the wrong share per stratum (Wilson interval) and overall (strata
weighted by population, normal interval), then every 'n' row and every 'label looks wrong'
mark, for a person to read.

Usage (PowerShell), one per block:
  python audit\\score_review_sample.py | Out-File -Encoding utf8 probe_results\\score_review_sample_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import OUT_TARGETS, market_columns  # noqa: E402
from draw_review_sample import SHEET_ENCODING, sheet_path, sidecar_path  # noqa: E402
from trial_pos.services import review_sample as S  # noqa: E402
from trial_pos.services.training_design import MARKET_HEADLINE_WINDOW_YEARS  # noqa: E402
from trial_pos.services.unii import UNII_LABELS_DIR  # noqa: E402

csv.field_size_limit(10 ** 9)
LABEL_WRONG_MARK = "x"


# D-121 item 7: the shared helper (services/report_format.py) under its old name.
from trial_pos.services.report_format import rule as _rule  # noqa: E402,F401


def _pct(x: float) -> str:
    return "undefined" if math.isnan(x) else f"{100 * x:.1f}%"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sheet", type=Path, default=sheet_path(S.REVIEW_SEED))
    ap.add_argument("--labels-dir", type=Path, default=UNII_LABELS_DIR)
    args = ap.parse_args()
    side_p = sidecar_path(args.sheet)
    if not args.sheet.exists() or not side_p.exists():
        raise SystemExit(f"!! {args.sheet} or {side_p} not found: run draw_review_sample.py")
    side = json.loads(side_p.read_text(encoding="utf-8"))
    try:
        with args.sheet.open(newline="", encoding=SHEET_ENCODING, errors="strict") as f:
            rows = list(csv.DictReader(f))
    except UnicodeDecodeError:
        raise SystemExit("!! the sheet is not UTF-8: save it from Excel as 'CSV UTF-8'")

    _rule("0. THE SHEET IS THE DRAW")
    drawn = [tuple(x) for x in side["order"]]
    found = [(r.get("stratum", ""), r.get("nct_id", "")) for r in rows]
    if found != drawn:
        first = next((i for i, (a, b) in enumerate(zip(found, drawn)) if a != b),
                     min(len(found), len(drawn)))
        raise SystemExit(f"!! row {first + 1} differs from the draw (rows sorted, added or "
                         "deleted?): score the sheet as drawn. Nothing scored.")
    now = hashlib.sha256((args.labels_dir / OUT_TARGETS).read_bytes()).hexdigest()
    if now != side["targets_sha256"]:
        raise SystemExit("!! the labels file changed since the draw: this sample describes the "
                         "old labels. Draw a new one (D-106). Nothing scored.")
    try:
        n = S.reviewed_prefix([r.get("drug_right", "") for r in rows], side["stop_points"])
    except ValueError as exc:
        raise SystemExit(f"!! {exc}. Nothing scored.")
    print(f"  seed {side['seed']}; rows reviewed {n} of {len(rows)}; population "
          f"{side['population']}")
    # Only the answer columns are read. Labels shown below come from the labels file, never
    # from the sheet (2026-11-18: a label cell was edited; Excel also rewrites ISO dates).
    _vc, _rc, lc = market_columns(MARKET_HEADLINE_WINDOW_YEARS)
    with (args.labels_dir / OUT_TARGETS).open(newline="", encoding="utf-8") as f:
        wanted = {r["nct_id"] for r in rows}
        label_of = {r["nct_id"]: r[lc] for r in csv.DictReader(f) if r["nct_id"] in wanted}
    for row, sheet, real in S.edited_labels(rows, label_of, "label_w5"):
        print(f"  note: row {row} label_w5 edited in the sheet ({sheet!r}); the labels file "
              f"says {real!r}, which is what is reported")

    _rule("1. WRONG SHARE: at least one tested agent matched to the wrong drug")
    got = S.score([(r["stratum"], r["drug_right"]) for r in rows[:n]], side["population"])
    for s, c in got["strata"].items():
        lo, hi = c["interval"]
        print(f"  {s:42s} rows {c['rows']:4d}  right {c['right']:4d}  wrong {c['wrong']:4d}  "
              f"unsure {c['unsure']:3d}  wrong {_pct(c['wrong_share']):>9s} "
              f"[{_pct(lo)}, {_pct(hi)}]  weight {c['weight']:.3f}")
    lo, hi = got["overall"]["interval"]
    print(f"\n  overall (weighted by population): {_pct(got['overall']['wrong_share'])} "
          f"[{_pct(lo)}, {_pct(hi)}] at {S.CONFIDENCE:.0%}")

    _rule("2. ROWS MARKED n (read each: which agent, and why)")
    for r in rows[:n]:
        if r["drug_right"].strip().lower() == S.ANSWER_WRONG:
            print(f"  {r['row']:>4s} {r['nct_id']} [{r['stratum']}] label {label_of.get(r['nct_id'])}\n"
                  f"       {r['tested_agents'][:300]}\n       note: {r.get('note', '')}")

    _rule("3. LABELS MARKED AS LOOKING WRONG (optional column; not a rate)")
    marks = [r for r in rows[:n]
             if (r.get("label_looks_wrong") or "").strip().lower() == LABEL_WRONG_MARK]
    print(f"  {len(marks)} marked")
    for r in marks:
        print(f"  {r['row']:>4s} {r['nct_id']} label {label_of.get(r['nct_id'])} first approval "
              f"{r['first_strict_approval'] or '-'}  note: {r.get('note', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
