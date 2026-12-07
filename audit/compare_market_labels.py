#!/usr/bin/env python3
"""D-101 (pre-registered 2026-11-16): the frozen labels against the labels rebuilt with UNII
names. Reads only; writes nothing; chooses nothing.

  1. endpoint met must be identical (it never reads drug resolution): the probe STOPS if not
  2. advancement differences, printed: expected wherever the agent's name_used moved
  3. market W=5 (headline) and W=3: labelled, positive rate, transitions old -> new
  4. positive rate by readout band, old and new (the selection signature)
  5. new labels by how their drugs were found, and new UNII identities by name class
  6. top names among trials newly labelled 0 and newly labelled 1 (false-match review)
  7. known codes: how each resolves and how its trials are labelled
  8. still-unresolved share of market-eligible trials, by band
  9. with --predictions (after attempt 2 only): skill on trials labelled alike in both runs
     against newly labelled trials. Printed, never used to choose.

Usage (PowerShell), one per block:
  python audit\\compare_market_labels.py | Out-File -Encoding utf8 probe_results\\compare_market_labels_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import (  # noqa: E402
    ERA_BAND_YEARS, OUT_TARGETS, TARGET_COLUMNS, advancement_columns, market_columns,
)
from resolve_trial_drugs import DC_MANIFEST, OUT_AGENTS, OUT_UNII  # noqa: E402
from trial_pos.services import label_comparison as C  # noqa: E402
from trial_pos.services.advancement_label import DISEASE_RULES  # noqa: E402
from trial_pos.services.drug_dictionary import SRC_UNII, UNII_KIND_CREATED  # noqa: E402
from trial_pos.services.drug_names import compact, key  # noqa: E402
from trial_pos.services.drug_resolution import AGENT_RESOLVED, DRUG_SEP, STEP_SEP  # noqa: E402
from trial_pos.services.eligibility import (  # noqa: E402
    ADVANCEMENT_WINDOW_YEARS_REPORTED, MARKET_WINDOW_YEARS_REPORTED,
)
from trial_pos.services.market_label import REASON_UNRESOLVED  # noqa: E402
from trial_pos.services.modeling import brier_skill, paired_bootstrap  # noqa: E402
from trial_pos.services.training_design import (  # noqa: E402
    MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS,
)
from trial_pos.services.unii import (  # noqa: E402
    FROZEN_LABELS_DIR, NAME_CLASSES, UNII_LABELS_DIR, resolution_unii,
)

csv.field_size_limit(10 ** 9)
DEFAULT_SHOW = 25
ENDPOINT_PREFIX = "endpoint_met_"
# Codes whose resolution is checked by name. The expected identity comes from the record:
# LCZ696, QVA149 and AC2993 were unresolved names of later-approved drugs in
# probe_market_unresolved_20261001.txt; SHR-1210 and MK-8507 are D-50's two known-wrong
# learned codes. The approval facts are left to the approvals file, not asserted here.
KNOWN_CODES = (("lcz696", "sacubitril + valsartan (Entresto)"),
               ("qva149", "indacaterol + glycopyrronium (Utibron)"),
               ("ac2993", "exenatide"),
               ("shr-1210", "camrelizumab, never apatinib (D-50)"),
               ("mk-8507", "ulonivirine, never clofedanol (D-50)"))


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def _parse(x):
    x = (x or "").strip()
    return date.fromisoformat(x) if x else None


# D-121: the shared fail-closed reader (services/run_inputs.py) under this script's old name.
from trial_pos.services.run_inputs import MissingInput, read_all as read_csv  # noqa: E402,F401


def by_trial(rows: list) -> dict:
    out = {}
    for r in rows:
        if r["nct_id"] in out:
            raise SystemExit(f"!! {r['nct_id']} repeats in a targets file")
        out[r["nct_id"]] = r
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--frozen-dir", type=Path, default=FROZEN_LABELS_DIR)
    ap.add_argument("--unii-labels-dir", type=Path, default=UNII_LABELS_DIR)
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--predictions", type=Path, default=None,
                    help="market attempt 2's predictions.csv; section 9 only")
    ap.add_argument("--show", type=int, default=DEFAULT_SHOW)
    args = ap.parse_args()

    _rule("0. INPUTS")
    try:
        old_unii, new_unii = (resolution_unii(args.frozen_dir),
                              resolution_unii(args.unii_labels_dir))
    except ValueError as exc:
        raise SystemExit(f"!! {exc}")
    if old_unii is not None or new_unii is None:
        raise SystemExit(f"!! expected {args.frozen_dir} without UNII and "
                         f"{args.unii_labels_dir} with it; found {old_unii} and {new_unii}")
    print(f"  frozen {args.frozen_dir} | rebuilt {args.unii_labels_dir}")
    print(f"  UNII files: {json.dumps(new_unii)}")
    old = by_trial(read_csv(args.frozen_dir / OUT_TARGETS))
    new = by_trial(read_csv(args.unii_labels_dir / OUT_TARGETS))
    old_agents = read_csv(args.frozen_dir / OUT_AGENTS)
    new_agents = read_csv(args.unii_labels_dir / OUT_AGENTS)
    identities = read_csv(args.unii_labels_dir / OUT_UNII)
    created, class_of, name_of = set(), {}, {}
    for r in identities:
        if r["kind"] == UNII_KIND_CREATED:
            for x in r["drugs"].split(DRUG_SEP):
                created.add(int(x))
                name_of.setdefault(int(x), r["display_name"].lower() + " [UNII]")
                class_of.setdefault(int(x), r["name_class"])
    m = json.loads((args.dc_dir / DC_MANIFEST).read_text(encoding="utf-8"))
    for r in read_csv(args.dc_dir / m["tables"]["structures"]["file"]):
        name_of[int(r["id"])] = r["name"]
    print(f"  trials: frozen {len(old)}, rebuilt {len(new)}; agents {len(old_agents)} / "
          f"{len(new_agents)}; UNII identities {len(identities)} (new {len(created)})")

    def names(drugs: str) -> str:
        return " + ".join(sorted(name_of.get(int(x), x) for x in drugs.split(DRUG_SEP)
                                 if x.strip())) or "-"

    _rule("1. ENDPOINT MET: must be identical (it never reads drug resolution)")
    ep_cols = [c for c in TARGET_COLUMNS if c.startswith(ENDPOINT_PREFIX)]
    diff = C.column_differences(old, new, ep_cols)
    print(f"  columns {ep_cols}: trials differing {len(diff)}")
    if diff:
        raise SystemExit(f"!! endpoint met moved for {len(diff)} trials, e.g. {diff[:10]}: "
                         "the rebuild touched more than market. Stopped (D-101).")

    _rule("2. ADVANCEMENT: differences, and whether the agent's name_used moved (expected)")
    used = lambda rows: {(r["nct_id"], r["intervention_id"]): key(r["name_used"])  # noqa: E731
                         for r in rows}
    u_old, u_new = used(old_agents), used(new_agents)
    moved = {n for (n, _i), k in u_new.items() if u_old.get((n, _i)) != k}
    for w in ADVANCEMENT_WINDOW_YEARS_REPORTED:
        for rule in DISEASE_RULES:
            d = C.column_differences(old, new, advancement_columns(w, rule))
            print(f"  W={w} {rule:7s}: trials differing {len(d):6d}; of them with a moved "
                  f"name_used {sum(1 for n in d if n in moved):6d}")
    print("  The UNII folder's advancement columns are never trained on (D-99, D-103).")

    routes = C.trial_routes(new_agents, created, SRC_UNII, AGENT_RESOLVED, DRUG_SEP, STEP_SEP)
    klass = C.trial_name_class(new_agents, class_of, AGENT_RESOLVED, DRUG_SEP)
    for w in (MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS):
        if w not in MARKET_WINDOW_YEARS_REPORTED:
            raise SystemExit(f"!! W={w} is not a column of the targets file")
        _vc, rc, lc = market_columns(w)
        tag = "HEADLINE" if w == MARKET_HEADLINE_WINDOW_YEARS else "sensitivity"
        _rule(f"3. MARKET W={w} ({tag}): labelled, positive rate, transitions")
        for label, rows in (("frozen", old), ("rebuilt", new)):
            n, pos = C.summary(rows, lc)
            print(f"  {label:8s} labelled {n:6d}  positive {pos:6d}  rate {_pct(pos, n)}")
        t = C.transitions(old, new, lc, rc)
        print("\n  old state -> new state (trials):")
        for (a, b), k in sorted(t.items(), key=lambda kv: (-kv[1], kv[0])):
            if a != b:
                print(f"    {k:6d}  {a[:44]:44s} -> {b[:44]}")
        print(f"    unchanged {sum(k for (a, b), k in t.items() if a == b)}")


    w = MARKET_HEADLINE_WINDOW_YEARS
    _vc, rc, lc = market_columns(w)
    _rule(f"4. MARKET W={w}: positive rate by readout band ({ERA_BAND_YEARS}-year bands)")
    bo = C.band_rates(old, lc, "readout_date", ERA_BAND_YEARS, _parse)
    bn = C.band_rates(new, lc, "readout_date", ERA_BAND_YEARS, _parse)
    for b in sorted(set(bo) | set(bn)):
        (no, po), (nn, pn) = bo.get(b, (0, 0)), bn.get(b, (0, 0))
        print(f"  {b}-{b + ERA_BAND_YEARS - 1}  frozen {no:6d} at {_pct(po, no):>9s}  "
              f"rebuilt {nn:6d} at {_pct(pn, nn):>9s}")

    _rule(f"5. MARKET W={w}: rebuilt labels by how their drugs were found (D-98)")
    newly = {n for n, r in new.items() if C.state(r, lc, rc) in C.LABELS
             and C.state(old.get(n), lc, rc) not in C.LABELS}
    for group, members in (("all rebuilt labels", [n for n in new
                                                   if C.state(new[n], lc, rc) in C.LABELS]),
                           ("newly labelled", sorted(newly))):
        print(f"\n  {group}: {len(members)}")
        for route in C.ROUTES:
            ms = [n for n in members if routes.get(n) == route]
            pos = sum(1 for n in ms if new[n][lc] == C.LABELS[0])
            print(f"    {route:42s} {len(ms):6d}  positive {_pct(pos, len(ms))}")
    print("\n  newly labelled with a new UNII identity, by its least official name class:")
    for c in NAME_CLASSES:
        ms = [n for n in newly if klass.get(n) == c]
        pos = sum(1 for n in ms if new[n][lc] == C.LABELS[0])
        print(f"    {c:10s} {len(ms):6d}  positive {_pct(pos, len(ms))}")

    _rule(f"6. MARKET W={w}: top {args.show} names among newly labelled trials")
    for lab in C.LABELS:
        ms = {n for n in newly if new[n][lc] == lab}
        top = Counter((key(r["name_used"])[:50], names(r["drugs"])[:40]) for r in new_agents
                      if r["nct_id"] in ms and r["agent_status"] == AGENT_RESOLVED)
        print(f"\n  newly labelled {lab}: {len(ms)} trials (agents | name | drugs)")
        for (nm, dr), k in sorted(top.items(), key=lambda kv: (-kv[1], kv[0]))[:args.show]:
            print(f"    {k:5d}  {nm:50s} {dr}")

    _rule("7. KNOWN CODES: resolution before and after, and the rebuilt labels")
    print("  An intervention counts when EITHER file used the code as its name, so a frozen")
    print("  agent resolved through a partner's other name (D-50) shows under that name.")
    for code, expected in KNOWN_CODES:
        print(f"\n  {code}  (expected: {expected})")
        keys = {(r["nct_id"], r["intervention_id"]) for rows in (old_agents, new_agents)
                for r in rows if compact(r["name_used"]) == compact(code)}
        for label, rows in (("frozen", old_agents), ("rebuilt", new_agents)):
            hits = Counter((r["agent_status"], key(r["name_used"])[:30], names(r["drugs"]))
                           for r in rows if (r["nct_id"], r["intervention_id"]) in keys)
            print(f"    {label:8s} " + ("; ".join(f"{k} x {s} as '{nm}' -> {d}"
                                                  for (s, nm, d), k in sorted(hits.items()))
                                      or "no agent"))
        labs = Counter(C.state(new.get(n), lc, rc) for n in sorted({n for n, _i in keys}))
        print(f"    rebuilt W={w} states of its trials: {dict(sorted(labs.items()))}")

    _rule(f"8. MARKET W={w}: still no tested agent resolved, among market-eligible trials")
    eligible = [n for n, r in old.items()
                if C.state(r, lc, rc) in C.LABELS or (r.get(rc) or "") == REASON_UNRESOLVED]
    so = C.band_shares(old, rc, "readout_date", REASON_UNRESOLVED, ERA_BAND_YEARS, _parse,
                       eligible)
    sn = C.band_shares(new, rc, "readout_date", REASON_UNRESOLVED, ERA_BAND_YEARS, _parse,
                       eligible)
    print("  (trials labelled or unresolved in the frozen file; share unresolved)")
    for b in sorted(set(so) | set(sn)):
        (n1, u1), (n2, u2) = so.get(b, (0, 0)), sn.get(b, (0, 0))
        print(f"  {b}-{b + ERA_BAND_YEARS - 1}  {n1:6d}  frozen {_pct(u1, n1):>9s}  "
              f"rebuilt {_pct(u2, n2):>9s}")

    if args.predictions is not None:
        _rule("9. ATTEMPT 2 TEST SIDE: skill on trials labelled alike in both runs vs newly "
              "labelled (printed, never used to choose)")
        pred = read_csv(args.predictions)
        groups = defaultdict(list)
        for r in pred:
            o = C.state(old.get(r["nct_id"]), lc, rc)
            g = ("labelled alike in both" if o == r["label"] else
                 "newly labelled" if o not in C.LABELS else "label changed")
            groups[g].append((float(r["headline"]), float(r["reference"]), int(r["label"])))
        for g in sorted(groups):
            p, ref, y = (list(v) for v in zip(*groups[g]))
            sk = brier_skill(p, ref, y)
            lo, hi = paired_bootstrap(brier_skill, [p, ref, y])
            print(f"  {g:24s} n {len(y):5d} events {sum(y):5d}  skill {sk:+.4f} "
                  f"[{lo:+.4f}, {hi:+.4f}]")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
