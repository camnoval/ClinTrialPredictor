#!/usr/bin/env python3
"""D-104 (pre-registered 2026-11-16): size three candidate guards against false UNII matches,
inspect named agents, list label flips, and size D-24's floor. Reads only; writes nothing;
chooses nothing (services/unii_audit.py).

  1. agents decided by a UNII name, and which guards (R1 short, R2 weak type, R3 new identity
     without INN/USAN/official/code) would stop them, alone and in unions
  2. rebuilt market W=5 states of the trials each guard set touches (a tested agent stopped)
  3. top names each guard stops: what it would remove, right or wrong
  4. top names among newly labelled 0s through a new UNII identity that NO guard stops
  5. inspections (--name): every agent of that name with its approvals row and label
  6. trials whose market label flipped between 0 and 1 (W=5 and W=3)
  7. D-24's floor: market trials that are 'full' yet have a tested agent not resolved
  8. D-105: guard L1 on D-98 rule 2, links to an existing drug made only through common,
     systematic or undocumented names: records refused, trials touched, top links refused
After D-105 (R1 on new identities, the fail-closed floor) sections 1 to 3 show what is LEFT.

Usage (PowerShell), one per block:
  python audit\\size_unii_matches.py | Out-File -Encoding utf8 probe_results\\size_unii_matches_20261001.txt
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

from build_targets import ERA_BAND_YEARS, OUT_TARGETS, market_columns  # noqa: E402
from match_form_approvals import OUT_APPROVALS, PURPLEBOOK_FILE  # noqa: E402
from resolve_trial_drugs import (  # noqa: E402
    DC_MANIFEST, DC_NEED, FDA_APPLICATIONS, FDA_PRODUCTS, OUT_AGENTS, OUT_UNII, load_fda,
    load_unii_inputs, read_rows,
)
from trial_pos.services import label_comparison as C  # noqa: E402
from trial_pos.services import unii_audit as A  # noqa: E402
from trial_pos.services.drug_dictionary import (  # noqa: E402
    HIT_NONE, SOURCES, SRC_UNII, UNII_KIND_CREATED, UNII_KIND_NAME, build_dictionary,
)
from trial_pos.services.drug_names import (  # noqa: E402
    INDEX_COMPACT, INDEX_EXACT, STEP_COMPACT, STEP_EXACT, Variant, compact, key,
)
from trial_pos.services.drug_resolution import AGENT_RESOLVED, DRUG_SEP, STEP_SEP  # noqa: E402
from trial_pos.services.purplebook import read_purplebook  # noqa: E402
from trial_pos.services.training_design import (  # noqa: E402
    MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS,
)
from trial_pos.services.unii import (  # noqa: E402
    DEFAULT_UNII_DIR, FROZEN_LABELS_DIR, UNII_LABELS_DIR, check_same_unii,
)

csv.field_size_limit(10 ** 9)
DEFAULT_SHOW = 25
# The names D-101's output raised (2026-11-16): a likely false match, a possibly wrong 0, a
# wrong identity for a real drug, and a target enzyme read as a drug.
DEFAULT_NAMES = ("iva", "human insulin inhalation powder", "s-1", "neprilysin")


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def _parse(x):
    x = (x or "").strip()
    return date.fromisoformat(x) if x else None


# D-121: the shared fail-closed reader (services/run_inputs.py) under this script's old name.
from trial_pos.services.run_inputs import MissingInput, read_all as read_csv  # noqa: E402,F401


def build_unii_dictionary(dc_dir: Path, fda_dir: Path, purplebook: Path, unii_dir: Path):
    """The dictionary exactly as the matcher builds it with UNII data -> (dictionary,
    unii.UniiData, {drug id: name}). Shared by D-104's and D-106's probes."""
    m = json.loads((dc_dir / DC_MANIFEST).read_text(encoding="utf-8"))
    dc = {t: list(read_rows(dc_dir / m["tables"][t]["file"], n)) for t, n in DC_NEED.items()}
    if not purplebook.exists():
        raise SystemExit(f"!! {purplebook} not found")
    with purplebook.open(encoding="utf-8", newline="") as f:
        pb_rows, _pb = read_purplebook(csv.DictReader(f))
    unii = load_unii_inputs(unii_dir, dc_dir, m)
    d = build_dictionary(dc["synonyms"], dc["structures"], dc["struct2parent"],
                         dc["ob_product"], dc["struct2obprod"],
                         load_fda(fda_dir, FDA_PRODUCTS), load_fda(fda_dir, FDA_APPLICATIONS),
                         pb_rows, unii=unii)
    name_of = {int(r["id"]): r["name"] for r in dc["structures"]}
    name_of.update(d.pb_names)
    name_of.update({k: f"{v.lower()} [UNII]" for k, v in d.unii_names.items()})
    return d, unii, name_of


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels-dir", type=Path, default=UNII_LABELS_DIR)
    ap.add_argument("--frozen-dir", type=Path, default=FROZEN_LABELS_DIR)
    ap.add_argument("--unii-dir", type=Path, default=DEFAULT_UNII_DIR)
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--fda-dir", type=Path, default=Path("data") / "drugsatfda")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    ap.add_argument("--name", action="append", default=None,
                    help="an agent name to inspect (repeatable); defaults to DEFAULT_NAMES")
    ap.add_argument("--show", type=int, default=DEFAULT_SHOW)
    args = ap.parse_args()
    inspect = tuple(args.name) if args.name else DEFAULT_NAMES

    _rule("0. INPUTS: the dictionary the rebuilt labels were resolved with")
    try:
        block = check_same_unii(args.labels_dir, args.unii_dir)
    except ValueError as exc:
        raise SystemExit(f"!! {exc}")
    if block is None:
        raise SystemExit(f"!! {args.labels_dir} was resolved without UNII data")
    d, unii, name_of = build_unii_dictionary(args.dc_dir, args.fda_dir, args.purplebook,
                                             args.unii_dir)

    def names(drugs: str) -> str:
        return " + ".join(sorted(str(name_of.get(int(x), x)) for x in drugs.split(DRUG_SEP)
                                 if x.strip())) or "-"

    agents = read_csv(args.labels_dir / OUT_AGENTS)
    identities = read_csv(args.labels_dir / OUT_UNII)
    new = {r["nct_id"]: r for r in read_csv(args.labels_dir / OUT_TARGETS)}
    old = {r["nct_id"]: r for r in read_csv(args.frozen_dir / OUT_TARGETS)}
    approvals = {(r["nct_id"], r["intervention_id"]): r
                 for r in read_csv(args.labels_dir / OUT_APPROVALS)}
    index = A.name_index(identities, unii.names, DRUG_SEP)
    _vc, rc, lc = market_columns(MARKET_HEADLINE_WINDOW_YEARS)

    cache = {}

    def decide(comp):
        if comp not in cache:
            cache[comp] = (None, None)
            for idx, v in ((A.EXACT, Variant(STEP_EXACT, comp, INDEX_EXACT)),
                           (A.COMPACT, Variant(STEP_COMPACT, compact(comp), INDEX_COMPACT))):
                hit = d.lookup(v, SOURCES)
                if hit.status != HIT_NONE:
                    cache[comp] = (hit.source, idx)
                    break
        return cache[comp]

    hits, matched = {}, {}
    for r in agents:
        if r["agent_status"] != AGENT_RESOLVED or SRC_UNII not in r["source"].split(STEP_SEP):
            continue
        drugs = frozenset(int(x) for x in r["drugs"].split(DRUG_SEP) if x.strip())
        ms = A.unii_matches(r["matched_key"], drugs, decide, index, SRC_UNII)
        k = (r["nct_id"], r["intervention_id"])
        matched[k] = ms
        hits[k] = A.rules_hit(ms)
    print(f"  UNII files {json.dumps(block)}")
    print(f"  resolved agents through a UNII name {len(matched)}; with a UNII-decided "
          f"component found {sum(1 for v in matched.values() if v)}")

    _rule("1. AGENTS each guard would stop")
    for rs in A.rule_sets():
        n = sum(1 for h in hits.values() if h & set(rs))
        print(f"  {' + '.join(x.split()[0] for x in rs):10s} {n:7d}  " + " | ".join(rs))

    _rule(f"2. TRIALS each guard set touches, by rebuilt market W={MARKET_HEADLINE_WINDOW_YEARS} "
          "state (a tested agent stopped)")
    touched_by = {}
    for rs in A.rule_sets():
        trials = {n for (n, _i), h in hits.items() if h & set(rs)}
        touched_by[rs] = trials
        states = Counter(C.state(new.get(n), lc, rc) for n in trials)
        print(f"\n  {' + '.join(x.split()[0] for x in rs)}: {len(trials)} trials")
        for s, k in sorted(states.items(), key=lambda kv: (-kv[1], kv[0]))[:8]:
            print(f"    {k:6d}  {s}")

    _rule(f"3. TOP {args.show} names each guard stops (agents | name used | matched | UNII name "
          "[type] | identity)")
    for rule in A.RULES:
        top = Counter()
        for k, h in hits.items():
            if rule not in h:
                continue
            for mt in matched[k]:
                n0 = mt.names[0]
                top[(mt.component[:28], f"{n0.name[:34]} [{n0.kind}]",
                     names(DRUG_SEP.join(str(x) for x in sorted(n0.drugs)))[:34])] += 1
        print(f"\n  {rule}: {sum(top.values())} component matches")
        for (comp, nm, ident), k in sorted(top.items(), key=lambda kv: (-kv[1], kv[0]))[:args.show]:
            print(f"    {k:5d}  {comp:28s} {nm:42s} {ident}")

    _rule("4. NEWLY LABELLED 0s through a new UNII identity that NO guard stops: top names")
    created = {int(x) for r in identities if r["kind"] == UNII_KIND_CREATED
               for x in r["drugs"].split(DRUG_SEP)}
    newly0 = {n for n, r in new.items() if C.state(r, lc, rc) == C.LABELS[1]
              and C.state(old.get(n), lc, rc) not in C.LABELS}
    top = Counter()
    for r in agents:
        k = (r["nct_id"], r["intervention_id"])
        drugs = {int(x) for x in r["drugs"].split(DRUG_SEP) if x.strip()}
        if r["nct_id"] in newly0 and drugs & created and not hits.get(k):
            top[(key(r["name_used"])[:44], names(r["drugs"])[:40])] += 1
    print(f"  agents {sum(top.values())}")
    for (nm, dr), k in sorted(top.items(), key=lambda kv: (-kv[1], kv[0]))[:args.show]:
        print(f"    {k:5d}  {nm:44s} {dr}")

    _rule("5. INSPECTIONS: every agent of these names (trial | phase | readout | drugs | "
          "strict dates | loose dates | gap | W=5 old -> new)")
    for want in inspect:
        rows = [r for r in agents if key(r["name_used"]) == key(want)]
        print(f"\n  '{want}': {len(rows)} agents")
        for r in sorted(rows, key=lambda x: (x["nct_id"], x["intervention_id"]))[:args.show]:
            t = new.get(r["nct_id"], {})
            a = approvals.get((r["nct_id"], r["intervention_id"]), {})
            print(f"    {r['nct_id']} {t.get('phase_class', '')[:8]:8s} "
                  f"{t.get('readout_date', ''):10s} {r['agent_status']:10s} "
                  f"{names(r['drugs'])[:32]:32s} s[{a.get('strict_dates', '')[:23]}] "
                  f"l[{a.get('loose_dates', '')[:23]}] gap {a.get('source_gap', '')} | "
                  f"{C.state(old.get(r['nct_id']), lc, rc)[:24]} -> "
                  f"{C.state(t or None, lc, rc)[:24]}")

    _rule("6. MARKET LABELS that flipped between 0 and 1")
    for w in (MARKET_HEADLINE_WINDOW_YEARS, MARKET_SENSITIVITY_WINDOW_YEARS):
        _v, rcw, lcw = market_columns(w)
        flips = [n for n in sorted(set(old) & set(new))
                 if {C.state(old[n], lcw, rcw), C.state(new[n], lcw, rcw)} == set(C.LABELS)]
        print(f"\n  W={w}: {len(flips)} trials")
        for n in flips:
            used = "; ".join(f"{key(r['name_used'])[:24]} -> {names(r['drugs'])[:24]}"
                             for r in agents if r["nct_id"] == n
                             and r["agent_status"] == AGENT_RESOLVED)
            print(f"    {n} {C.state(old[n], lcw, rcw)} -> {C.state(new[n], lcw, rcw)}  {used}")

    _rule(f"7. D-24's FLOOR at W={MARKET_HEADLINE_WINDOW_YEARS}: 'full' trials with a tested "
          "agent NOT resolved (the label reads resolved agents only)")
    counts = A.trial_unresolved(agents, AGENT_RESOLVED)
    groups = defaultdict(Counter)
    for n, (res, unres) in counts.items():
        s = C.state(new.get(n), lc, rc)
        if res and unres and (s in C.LABELS or s.endswith(
                "every_tested_agent_approved_before_readout")):
            groups[s][C.band_of(_parse(new[n].get("readout_date")), ERA_BAND_YEARS)] += 1
    for s in sorted(groups):
        total = sum(groups[s].values())
        all_s = sum(1 for r in new.values() if C.state(r, lc, rc) == s)
        print(f"\n  {s}: {total} of {all_s} ({_pct(total, all_s)})")
        for b, k in sorted(groups[s].items(), key=lambda kv: (kv[0] is None, kv[0] or 0)):
            print(f"    {('-' if b is None else f'{b}-{b + ERA_BAND_YEARS - 1}'):9s} {k:6d}")

    _rule("8. D-105: guard L1 on rule-2 links (" + A.LINK_GUARD + ")")
    by_unii = {r["unii"]: r for r in identities}
    rule2 = [r for r in identities if r["kind"] == UNII_KIND_NAME]
    refused = {r["unii"] for r in rule2 if A.link_guard_refuses(r, DRUG_SEP)}
    print(f"  rule-2 links {len(rule2)}; L1 would refuse {len(refused)} "
          f"({_pct(len(refused), len(rule2))}); by how they linked:")
    for hows, k in Counter(by_unii[u]["link_hows"] for u in refused).most_common(8):
        print(f"    {k:6d}  {hows}")
    stopped = Counter()
    touched = set()
    for (n, _i), ms in matched.items():
        for mt in ms:
            r2 = [x for x in mt.names if x.identity_kind == UNII_KIND_NAME]
            if r2 and all(x.unii in refused for x in r2):
                touched.add(n)
                x = r2[0]
                stopped[(by_unii[x.unii]["display_name"][:34],
                         names(DRUG_SEP.join(str(y) for y in sorted(x.drugs)))[:30],
                         by_unii[x.unii]["link_name_types"])] += 1
    states = Counter(C.state(new.get(n), lc, rc) for n in touched)
    print(f"\n  trials touched {len(touched)}, by rebuilt market W={MARKET_HEADLINE_WINDOW_YEARS} "
          "state:")
    for st, k in sorted(states.items(), key=lambda kv: (-kv[1], kv[0]))[:8]:
        print(f"    {k:6d}  {st}")
    print(f"\n  top {args.show} links L1 would refuse (agents | UNII record | joined drug | "
          "linking name types): right or wrong, judge each")
    for (rec, drug, types), k in sorted(stopped.items(), key=lambda kv: (-kv[1], kv[0]))[
            :args.show]:
        print(f"    {k:5d}  {rec:34s} -> {drug:30s} [{types}]")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
