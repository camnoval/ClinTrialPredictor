#!/usr/bin/env python3
"""D-106 (pre-registered 2026-11-16): two diagnostics of the rebuilt market labels. Reads only;
writes nothing; chooses nothing.

  1. ORPHAN CROSS-CHECK. Generic names with an approved orphan designation TODAY
     (orphan.approved_designation_names, diagnostic only: never a feature, never a label rule)
     are resolved with the labels' own dictionary. A resolved drug with no first approval in
     our files contradicts the orphan file: a product we lack, or a wrong identity. Each is
     listed, with the market W=5 trials of that drug and their states.
  2. POSITIVE RATE BY READOUT BAND, SPLIT BY ROUTE. Whether D-104's falling rate (50.3% in
     2010-12, 39.0% in 2019-21) comes from new UNII identities, or from existing drugs, which
     would point at an error rather than a change in who is tested.

Usage (PowerShell), one per block:
  python audit\\diagnose_market_labels.py | Out-File -Encoding utf8 probe_results\\diagnose_market_labels_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_drug_first_approvals import OUT_FIRST  # noqa: E402
from build_targets import ERA_BAND_YEARS, OUT_TARGETS, market_columns  # noqa: E402
from match_form_approvals import PURPLEBOOK_FILE  # noqa: E402
from resolve_trial_drugs import OUT_AGENTS, OUT_UNII  # noqa: E402
from size_unii_matches import build_unii_dictionary  # noqa: E402
from trial_pos.services import label_comparison as C  # noqa: E402
from trial_pos.services.drug_dictionary import SRC_UNII, UNII_KIND_CREATED  # noqa: E402
from trial_pos.services.drug_resolution import (  # noqa: E402
    AGENT_RESOLVED, DRUG_SEP, STEP_SEP, resolve_one_name,
)
from trial_pos.services.orphan import approved_designation_names  # noqa: E402
from trial_pos.services.training_design import MARKET_HEADLINE_WINDOW_YEARS  # noqa: E402
from trial_pos.services.unii import DEFAULT_UNII_DIR, UNII_LABELS_DIR, check_same_unii  # noqa: E402

csv.field_size_limit(10 ** 9)
DEFAULT_SHOW = 40
DEFAULT_ORPHAN = Path("data") / "orphan_designations.csv"


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def _parse(x):
    x = (x or "").strip()
    return date.fromisoformat(x) if x else None


# D-121: the shared fail-closed reader (services/run_inputs.py) under this script's old name.
from trial_pos.services.run_inputs import MissingInput, read_all as read_csv  # noqa: E402,F401


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels-dir", type=Path, default=UNII_LABELS_DIR)
    ap.add_argument("--unii-dir", type=Path, default=DEFAULT_UNII_DIR)
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--fda-dir", type=Path, default=Path("data") / "drugsatfda")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    ap.add_argument("--orphan", type=Path, default=DEFAULT_ORPHAN)
    ap.add_argument("--show", type=int, default=DEFAULT_SHOW)
    args = ap.parse_args()
    try:
        if check_same_unii(args.labels_dir, args.unii_dir) is None:
            raise SystemExit(f"!! {args.labels_dir} was resolved without UNII data")
    except ValueError as exc:
        raise SystemExit(f"!! {exc}")

    targets = {r["nct_id"]: r for r in read_csv(args.labels_dir / OUT_TARGETS)}
    agents = read_csv(args.labels_dir / OUT_AGENTS)
    identities = read_csv(args.labels_dir / OUT_UNII)
    first = {int(r["drug_id"]) for r in read_csv(args.labels_dir / OUT_FIRST)}
    _vc, rc, lc = market_columns(MARKET_HEADLINE_WINDOW_YEARS)

    _rule("1. ORPHAN CROSS-CHECK (today's approved designations; diagnostic only)")
    if not args.orphan.exists():
        raise SystemExit(f"!! {args.orphan} not found")
    with args.orphan.open(encoding="utf-8-sig", newline="") as f:
        approved, audit = approved_designation_names(csv.reader(f))
    print(f"  {dict(audit)}")
    d, _unii, name_of = build_unii_dictionary(args.dc_dir, args.fda_dir, args.purplebook,
                                              args.unii_dir)

    def names(ids) -> str:
        return " + ".join(sorted(str(name_of.get(x, x)) for x in ids)) or "-"

    resolved, unresolved, contradict = 0, [], defaultdict(list)
    for nm in approved:
        res = resolve_one_name(d, nm)
        if res.status != AGENT_RESOLVED:
            unresolved.append(nm)
            continue
        resolved += 1
        if not set(res.drugs) & first:
            contradict[frozenset(res.drugs)].append(nm)
    print(f"  approved names resolved {resolved}, not resolved {len(unresolved)} "
          f"({_pct(len(unresolved), len(approved))}: these cannot be checked)")
    trials_of = defaultdict(set)
    for r in agents:
        if r["agent_status"] == AGENT_RESOLVED:
            for x in r["drugs"].split(DRUG_SEP):
                if x.strip():
                    trials_of[int(x)].add(r["nct_id"])
    print(f"\n  CONTRADICTIONS: {len(contradict)} resolved drugs approved per the orphan file "
          "but with no first approval in our files")
    print("  (drugs | designation names | market W=5 states of trials testing them)")
    ranked = sorted(contradict.items(),
                    key=lambda kv: (-len(set().union(*(trials_of[x] for x in kv[0]))),
                                    names(kv[0])))
    for drugs, nms in ranked[:args.show]:
        ts = set().union(*(trials_of[x] for x in drugs))
        st = Counter(C.state(targets.get(n), lc, rc) for n in ts)
        lab = {k: v for k, v in st.items() if k in C.LABELS}
        print(f"    {names(drugs)[:40]:40s} | {nms[0][:40]:40s} | trials {len(ts):4d} "
              f"labelled {lab}")
    zeros = {n for drugs in contradict for x in drugs for n in trials_of[x]
             if C.state(targets.get(n), lc, rc) == C.LABELS[1]}
    print(f"\n  market W=5 zeros testing a contradicted drug: {len(zeros)} "
          "(each a possible wrong 0)")
    print(f"\n  approved names not resolved, first {args.show} (sorted):")
    for nm in unresolved[:args.show]:
        print(f"    {nm[:90]}")

    _rule(f"2. POSITIVE RATE BY READOUT BAND, SPLIT BY ROUTE (W={MARKET_HEADLINE_WINDOW_YEARS}, "
          f"{ERA_BAND_YEARS}-year bands)")
    created = {int(x) for r in identities if r["kind"] == UNII_KIND_CREATED
               for x in r["drugs"].split(DRUG_SEP)}
    routes = C.trial_routes(agents, created, SRC_UNII, AGENT_RESOLVED, DRUG_SEP, STEP_SEP)
    by = C.band_rates_by_group(targets, routes, lc, "readout_date", ERA_BAND_YEARS, _parse)
    bands = sorted({b for g in by.values() for b in g})
    print("  band       " + "".join(f"{r[:30]:>34s}" for r in C.ROUTES))
    for b in bands:
        cells = []
        for r in C.ROUTES:
            n, pos = by.get(r, {}).get(b, (0, 0))
            cells.append(f"{n:6d} at {_pct(pos, n):>9s}".rjust(34))
        print(f"  {b}-{b + ERA_BAND_YEARS - 1}  " + "".join(cells))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
