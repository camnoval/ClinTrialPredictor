"""D-206 (2026-12-24): what the AACT quarterly slices hold, before anything uses them. Offline; no outcome is read.

  1. each slice: trials, columns present (the early archives lack some)
  2. gaps: trials missing from a slice yet present before and after it (an archive's omission, never 'not yet
     registered'): the rule is to carry the last earlier record forward
  3. the as-of anticipated completion against the ACTUAL one (the mapped universe's date), from the last slice
     at least --lead days before it: how close, how often already marked actual: the holding window's size
  4. slippage: how often a trial's anticipated primary completion moved later before it completed (hypothesis B's
     raw material), and lead-sponsor changes across slices (acquisitions), by group
Writes aact_slice_audit.csv (one row per universe trial).

  .venv\\Scripts\\python.exe audit\\aact_slice_audit.py --mapped <mapped files> --out-dir <run folder> [--lead 90]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services.report_format import rule  # noqa: E402

SLICES = ROOT / "data" / "aact_slices"
OUT = "aact_slice_audit.csv"


def day(s):
    s = (s or "").strip()
    for n in (10, 7):
        try:
            return date.fromisoformat(s[:10]) if n == 10 else date.fromisoformat(s[:7] + "-15")
        except ValueError:
            continue
    return None


def as_type(row, snap: date) -> str:
    """The completion-date type; where the early archives lack it, a date after the snapshot is anticipated by
    definition, and one on or before it is taken as actual-or-overdue."""
    t = (row.get("primary_completion_date_type") or "").strip().upper()
    if t:
        return t
    d = day(row.get("primary_completion_date"))
    return "" if d is None else ("ANTICIPATED (by date)" if d > snap else "ACTUAL OR OVERDUE (by date)")


def main(slices_dir: Path = SLICES) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--lead", type=int, default=90)
    args = ap.parse_args()
    rule("D-206, THE AACT SLICES AUDITED (offline; no outcome read)")
    files = sorted(slices_dir.glob("*.csv.gz"))
    if not files:
        print(f"!! no slices in {slices_dir}")
        return 2
    snaps, data, cols = [], {}, {}
    for f in files:
        d = date(int(f.name[:4]), int(f.name[4:6]), int(f.name[6:8]))
        with gzip.open(f, "rt", encoding="utf-8", newline="") as h:
            r = csv.DictReader(h)
            cols[d] = r.fieldnames or []
            data[d] = {row["nct_id"]: row for row in r}
        snaps.append(d)
    every = sorted({c for v in cols.values() for c in v})
    rule("1. EACH SLICE")
    for d in snaps:
        missing = [c for c in every if c not in cols[d]]
        print(f"  {d}: {len(data[d]):6,} trials; columns {len(cols[d])}" + (f"; lacks {', '.join(missing)}" if missing else ""))
    rule("2. GAPS: MISSING FROM A SLICE, PRESENT BEFORE AND AFTER")
    seen = defaultdict(list)
    for k, d in enumerate(snaps):
        for n in data[d]:
            seen[n].append(k)
    gaps = Counter()
    for n, ks in seen.items():
        for k in range(ks[0], ks[-1] + 1):
            if k not in set(ks):
                gaps[snaps[k]] += 1
    for d in snaps:
        if gaps[d]:
            print(f"  {d}: {gaps[d]:,} trials missing (carry their last earlier record forward)")
    print(f"  slices with gaps: {sum(1 for d in snaps if gaps[d])} of {len(snaps)}; trial-slices missing {sum(gaps.values()):,}")
    rule(f"3. THE AS-OF ANTICIPATED COMPLETION, FROM THE LAST SLICE AT LEAST {args.lead} DAYS BEFORE THE ACTUAL ONE")
    uni = {}
    for f in args.mapped:
        with f.open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                a = day(r.get("primary_completion"))
                if a and a.year >= 2017:
                    uni[r["nct_id"]] = (r.get("group", ""), a)
    rows, err, kinds, slips_by, spons_by = [], defaultdict(list), Counter(), defaultdict(list), defaultdict(list)
    for n, (g, actual) in sorted(uni.items()):
        ks = seen.get(n, [])
        hist = [(snaps[k], data[snaps[k]][n]) for k in ks]
        before = [(d, r) for d, r in hist if (actual - d).days >= args.lead]
        rec = before[-1] if before else None
        ant, typ, e = None, "", None
        if rec:
            ant, typ = day(rec[1].get("primary_completion_date")), as_type(rec[1], rec[0])
            e = (actual - ant).days if ant else None
            kinds[typ.split(" ")[0] or "none"] += 1
            if e is not None and typ.startswith("ANTICIPATED"):
                err[g].append(e)
        else:
            kinds["not yet in any slice"] += 1
        pre = [(d, day(r.get("primary_completion_date"))) for d, r in hist if d < actual]
        moves = [b for (_d1, a1), (_d2, b) in zip(pre, pre[1:]) if a1 and b and b > a1]
        slip_days = (pre[-1][1] - pre[0][1]).days if len(pre) >= 2 and pre[0][1] and pre[-1][1] else 0
        sponsors = {(r.get("lead_sponsor_name") or "").strip().lower() for _d, r in hist if r.get("lead_sponsor_name")}
        slips_by[g].append(len(moves))
        spons_by[g].append(len(sponsors) > 1)
        rows.append((n, g, actual, len(ks), rec[0] if rec else "", ant or "", typ, "" if e is None else e, len(moves), slip_days,
                     len(sponsors)))
    print("  the as-of record's type: " + "; ".join(f"{k} {v:,}" for k, v in kinds.most_common()))
    for g in sorted(err):
        v = np.abs(np.array(err[g]))
        print(f"  {g:8s} anticipated then (n {len(v):,}): actual minus anticipated median {np.median(err[g]):+.0f} days; within 3 months "
              f"{np.mean(v <= 92):.0%}, 6 months {np.mean(v <= 183):.0%}, 12 months {np.mean(v <= 366):.0%}")
    rule("4. SLIPPAGE AND SPONSOR CHANGES (no outcome read)")
    for g in sorted(slips_by):
        s = np.array(slips_by[g])
        print(f"  {g:8s} trials {len(s):,}: the anticipated date moved later at least once {np.mean(s > 0):.0%} (mean moves {s.mean():.2f}); "
              f"lead sponsor changed across slices {np.mean(spons_by[g]):.0%}")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("nct_id", "group", "actual_completion", "slices_present", "as_of_slice", "anticipated_then", "type_then",
                    "actual_minus_anticipated_days", "moves_later", "slip_days", "lead_sponsors_seen"))
        w.writerows(rows)
    (args.out_dir / "aact_slice_audit.json").write_text(json.dumps({"slices": len(snaps), "gaps": {str(k): v for k, v in gaps.items()}}),
                                                       encoding="utf-8")
    print(f"\n  written {OUT} ({len(rows):,} trials)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
