#!/usr/bin/env python3
"""Resolve every drug trial's tested agents to DrugCentral drugs. Reads only; writes its own
three files into --out-dir:

  trial_drug_agents.csv                one row per (trial, tested agent)
  trial_drug_resolution.csv            one row per drug trial
  trial_drug_resolution.manifest.json  inputs (with hashes), settings, counts

Logic lives in services/tested_agent.py, drug_names.py, drug_dictionary.py and
drug_resolution.py; this script reads files and prints the audit. Fails closed: a missing
input column, an unparseable id, or an arm link outside its trial stops the run before
anything is written (files go to .partial and are renamed at the end).

With --unii-dir (D-98, D-99) FDA's UNII names join the dictionary. That run must write into
its own folder (data\\labels_unii), never data\\labels, and adds two outputs:
  unii_identities.csv                  every UNII substance given an identity, and how
  the manifest's "unii" block          each UNII file's name and sha256; later scripts check it

Usage (PowerShell):
  python scripts\\resolve_trial_drugs.py | Out-File -Encoding utf8 resolve_trial_drugs_20261001.txt
  python scripts\\resolve_trial_drugs.py --unii-dir data\\UNII_DATA_20260804 --out-dir data\\labels_unii
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import repo_files as RF  # noqa: E402  (D-121: file names)
from trial_pos.services import label_fixes as LF  # noqa: E402  (D-124)
from trial_pos.services.aact_fields import MESH_LIST  # noqa: E402
from trial_pos.services.aact_rows import MANIFEST_FILE as ROWS_MANIFEST, file_name  # noqa: E402
from trial_pos.services.drug_dictionary import (  # noqa: E402
    HIT_NONE, SRC_LEARNED_CODE, UNII_CREATED, UNII_KINDS, UNII_KNOWN_ERROR, UNII_REFUSALS,
    UNII_SHORT_SKIPPED, UNII_WEAK_LINK, build_dictionary,
)
from trial_pos.services.unii import (  # noqa: E402
    FROZEN_LABELS_DIR, MANIFEST_UNII_KEY, RESOLUTION_MANIFEST, check_same_unii, load_unii_dir,
    name_class, refuse_frozen, unii_manifest,
)
from trial_pos.services.learned_codes import LEARNED_OUTCOMES, Evidence, learn_codes  # noqa: E402
from trial_pos.services.purplebook import read_purplebook  # noqa: E402
from trial_pos.services.drug_resolution import (  # noqa: E402
    AGENT_RESOLVED, ALIAS_REJECTIONS, DRUG_SEP,
    AGENT_AMBIGUOUS, AGENT_COLUMNS, AGENT_STATUSES, AGENT_UNRESOLVED, FORM_HANDLING_DOC,
    FORM_HANDLINGS, FORM_INFERRED, FORM_STRIPPED, HOW_WHOLE, MATCH_CLASSES, MATCH_FULL,
    MATCH_NONE, MATCH_PARTIAL_ONLY, MATCH_UNDETERMINABLE, MATCHING_STATUSES, TRIAL_COLUMNS,
    agent_rows, resolve_trial, tally, trial_row,
)
from trial_pos.services.drug_names import STEP_EXACT, key  # noqa: E402
from trial_pos.services.drugsatfda import decode, parse_tab, require_columns  # noqa: E402
from trial_pos.services.eligibility import phase_class  # noqa: E402
from trial_pos.services.population import tribool  # noqa: E402
from trial_pos.services.tested_agent import OUTCOMES, ROUTES, select_tested_agents  # noqa: E402

csv.field_size_limit(10 ** 9)

DEFAULT_AACT_DIR = Path("data") / "aact"
DEFAULT_DC_DIR = Path("data") / "drugcentral"
DEFAULT_FDA_DIR = Path("data") / "drugsatfda"
DEFAULT_OUT_DIR = Path("data") / "labels"
DEFAULT_SHOW = 25
DEFAULT_SHOW_PER_ROUTE = 12
LABELS_FILE = RF.TRIAL_LABELS
DC_MANIFEST = RF.DRUGCENTRAL_MANIFEST
FDA_PRODUCTS = "Products.txt"
FDA_APPLICATIONS = "Applications.txt"
OUT_AGENTS = RF.DRUG_AGENTS
PURPLEBOOK_FILE = RF.PURPLEBOOK_EXPORT
OUT_TRIALS = RF.DRUG_RESOLUTION
OUT_MANIFEST = RESOLUTION_MANIFEST                    # services/unii.py names it
OUT_LEARNED = RF.LEARNED_CODES
OUT_UNII = RF.UNII_IDENTITIES
UNII_COLUMNS = ("unii", "display_name", "drugs", "kind", "listed", "name_class",
                "substance_type", "link_name_types", "link_hows")  # D-105: what made a link
DC_IDENTIFIER_NEED = ("identifier", "id_type", "struct_id")
PARTIAL = ".partial"
HASH_CHUNK = 1 << 20
PIVOTAL = "pivotal"

# rev 10 section 15 refs 1-2, checked against the papers 2026-10-07. Context only: both
# resolve against DrugBank, which includes investigational drugs, and [1] counts MENTIONS
# (placebo included) where this run counts TRIALS. Neither is a like-for-like benchmark.
LITERATURE = (
    ("[1] Miftahutdinov 2021, intervention mentions mapped to DrugBank", 0.696),
    ("[1] Miftahutdinov 2021, intervention mentions covered by MeSH", 0.666),
    ("[2] Vasan 2023, drug trials matched on exact name", 0.706),
    ("[2] Vasan 2023, drug trials matched after every step incl. fuzzy", 0.876),
)

NEED = {
    "interventions": ("nct_id", "id", "intervention_type", "name"),
    "intervention_other_names": ("nct_id", "intervention_id", "name"),
    "design_groups": ("nct_id", "id", "group_type"),
    "design_group_interventions": ("nct_id", "design_group_id", "intervention_id"),
    "browse_interventions": ("nct_id", "mesh_term", "mesh_type"),
}
LABEL_NEED = ("nct_id", "is_drug_trial", "phase")
DC_NEED = {"synonyms": ("id", "lname"), "structures": ("id", "name"),
           "struct2parent": ("struct_id", "parent_id"),
           "ob_product": ("id", "ingredient", "trade_name", "appl_no", "product_no"),
           "struct2obprod": ("struct_id", "prod_id")}
FDA_NEED = {FDA_PRODUCTS: ("ApplNo", "ProductNo", "DrugName", "ActiveIngredient"),
            FDA_APPLICATIONS: ("ApplNo", "ApplType")}


def _rule(title: str) -> None:
    print("\n" + "=" * 78 + f"\n{title}\n" + "=" * 78)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(HASH_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def read_rows(path: Path, need: tuple):
    if not path.exists():
        raise SystemExit(f"!! {path} not found")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in need if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"!! {path} lacks {missing}; has {reader.fieldnames}")
        yield from reader


def as_int(raw, where: str) -> int:
    s = (raw or "").strip()
    if not s.isdigit():
        raise SystemExit(f"!! {where}: id {raw!r} is not an integer")
    return int(s)


def load_fda(folder: Path, name: str) -> list:
    path = folder / name
    if not path.exists():
        raise SystemExit(f"!! {path} not found")
    text, enc = decode(path.read_bytes())
    table = parse_tab(text)
    require_columns(table, FDA_NEED[name], name)
    print(f"  {name:20s} rows {len(table['rows']):8d}  malformed {table['malformed']}  {enc}")
    return table["rows"]


def load_unii_inputs(unii_dir, dc_dir: Path, dc_manifest: dict):
    """D-98: the UNII folder and DrugCentral's UNII identifiers -> unii.UniiData, or None
    without --unii-dir. Shared by every script that builds the dictionary. Stops on any
    reader refusal."""
    if unii_dir is None:
        return None
    meta = dc_manifest["tables"].get("identifier")
    if meta is None:
        raise SystemExit("!! DrugCentral manifest lacks identifier (needed for UNII links)")
    identifiers = list(read_rows(dc_dir / meta["file"], DC_IDENTIFIER_NEED))
    try:
        unii = load_unii_dir(unii_dir, identifiers)
    except ValueError as exc:
        raise SystemExit(f"!! UNII: {exc}. Nothing written.")
    print(f"  UNII {unii_dir}: records {len(unii.records)}, substances with names "
          f"{len(unii.names)}, legacy {len(unii.legacy)}, DrugCentral-linked "
          f"{len(unii.dc_links)}")
    for k, v in sorted(unii.audit.items()):
        print(f"    {k:62s} {v:8d}")
    print(f"    UNIIs whose names were dropped (no record, no legacy row): "
          f"{', '.join(unii.dropped) or '-'}")
    return unii


def unii_run_checks(unii_dir, labels_dir: Path, out_dir: Path, frozen: Path,
                    script: str):
    """D-99: a UNII run writes outside the frozen folder, and reads a labels folder resolved
    with exactly these UNII files (a run without UNII may not read one resolved with it).
    Returns the UNII block to record in this script's manifest, or None."""
    try:
        if unii_dir is not None:
            refuse_frozen(out_dir, frozen, script)
        return check_same_unii(labels_dir, unii_dir)
    except ValueError as exc:
        raise SystemExit(f"!! {exc}. Nothing written.")


def main() -> int:
    # Redirected output on Windows is cp1252, which cannot encode e.g. the Greek beta in
    # 'interleukin-1\u03b2'. Escape what the console cannot show rather than crash.
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=DEFAULT_AACT_DIR)
    ap.add_argument("--dc-dir", type=Path, default=DEFAULT_DC_DIR)
    ap.add_argument("--fda-dir", type=Path, default=DEFAULT_FDA_DIR)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE,
                    help="the Purple Book Advanced Search export (D-46)")
    ap.add_argument("--unii-dir", type=Path, default=None,
                    help="FDA's UNII records, names and legacy files (D-98); off by default")
    ap.add_argument("--label-fixes", default="none", choices=LF.FIX_SETS,
                    help="D-124: market's label fixes (UNII run only); off by default")
    ap.add_argument("--show", type=int, default=DEFAULT_SHOW)
    ap.add_argument("--show-per-route", type=int, default=DEFAULT_SHOW_PER_ROUTE,
                    help="name -> drug pairs printed for every route but plain exact")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    outs = {k: args.out_dir / k
            for k in (OUT_AGENTS, OUT_TRIALS, OUT_MANIFEST, OUT_LEARNED)
            + ((OUT_UNII,) if args.unii_dir else ())}
    if args.unii_dir:
        try:
            refuse_frozen(args.out_dir, FROZEN_LABELS_DIR, "resolve_trial_drugs.py")
        except ValueError as exc:
            raise SystemExit(f"!! {exc}. Nothing written.")
    if any(p.exists() for p in outs.values()) and not args.overwrite:
        raise SystemExit("!! outputs exist; pass --overwrite: "
                         + ", ".join(str(p) for p in outs.values() if p.exists()))
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")

    _rule("SETTINGS")
    print(f"  aact {args.aact_dir} | drugcentral {args.dc_dir} | drugs@fda {args.fda_dir} | "
          f"out {args.out_dir} | show {args.show} | per route {args.show_per_route} | "
          f"mesh token {MESH_LIST!r}")

    _rule("INPUTS")
    drug, phase = set(), {}
    for r in read_rows(args.aact_dir / LABELS_FILE, LABEL_NEED):
        if tribool(r["is_drug_trial"]) is True:
            drug.add(r["nct_id"])
            phase[r["nct_id"]] = phase_class(r["phase"])
    print(f"  drug trials in {LABELS_FILE}: {len(drug)}")
    rows_path = {t: args.aact_dir / file_name(t) for t in NEED}
    ivs, names = defaultdict(list), defaultdict(dict)
    for r in read_rows(rows_path["interventions"], NEED["interventions"]):
        if r["nct_id"] in drug:
            iid = as_int(r["id"], "interventions")
            ivs[r["nct_id"]].append((iid, r["intervention_type"], r["name"]))
            names[r["nct_id"]][iid] = r["name"]
    groups = defaultdict(dict)
    for r in read_rows(rows_path["design_groups"], NEED["design_groups"]):
        if r["nct_id"] in drug:
            groups[r["nct_id"]][as_int(r["id"], "design_groups")] = r["group_type"]
    links = defaultdict(list)
    for r in read_rows(rows_path["design_group_interventions"],
                       NEED["design_group_interventions"]):
        if r["nct_id"] in drug:
            links[r["nct_id"]].append((as_int(r["design_group_id"], "links"),
                                       as_int(r["intervention_id"], "links")))
    others = defaultdict(lambda: defaultdict(list))
    for r in read_rows(rows_path["intervention_other_names"],
                       NEED["intervention_other_names"]):
        if r["nct_id"] in drug:
            others[r["nct_id"]][as_int(r["intervention_id"], "other names")].append(r["name"])
    mesh, mesh_types = defaultdict(list), Counter()
    for r in read_rows(rows_path["browse_interventions"], NEED["browse_interventions"]):
        if r["nct_id"] in drug:
            mesh_types[r["mesh_type"]] += 1
            if (r["mesh_type"] or "").strip().lower() == MESH_LIST:
                mesh[r["nct_id"]].append(r["mesh_term"])
    print(f"  drug trials with interventions {len(ivs)}, arms {len(groups)}, links "
          f"{len(links)}, other names {len(others)}, indexed MeSH {len(mesh)}")
    print(f"  intervention MeSH rows by mesh_type: {dict(sorted(mesh_types.items()))}")

    manifest_path = args.dc_dir / DC_MANIFEST
    if not manifest_path.exists():
        raise SystemExit(f"!! {manifest_path} not found")
    dc_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dc = {}
    for table, need in DC_NEED.items():
        meta = dc_manifest["tables"].get(table)
        if meta is None:
            raise SystemExit(f"!! DrugCentral manifest lacks {table}")
        dc[table] = list(read_rows(args.dc_dir / meta["file"], need))
        print(f"  dc {table:20s} rows {len(dc[table]):8d}")
    fda_products = load_fda(args.fda_dir, FDA_PRODUCTS)
    fda_applications = load_fda(args.fda_dir, FDA_APPLICATIONS)

    if not args.purplebook.exists():
        raise SystemExit(f"!! {args.purplebook} not found: the Purple Book Advanced Search "
                         "export (D-46). Nothing written.")
    with args.purplebook.open(encoding="utf-8", newline="") as f:
        pb_rows, _pb_audit = read_purplebook(csv.DictReader(f))
    print(f"  Purple Book {args.purplebook.name:13s} rows {len(pb_rows):8d}")
    unii = load_unii_inputs(args.unii_dir, args.dc_dir, dc_manifest)

    _rule("DICTIONARY")
    d = build_dictionary(dc["synonyms"], dc["structures"], dc["struct2parent"],
                         dc["ob_product"], dc["struct2obprod"], fda_products,
                         fda_applications, pb_rows, unii=unii)
    if args.label_fixes != "none" and unii is None:
        raise SystemExit("!! --label-fixes is for the UNII run (D-124); pass --unii-dir. "
                         "Nothing written.")
    d.label_fix_set = args.label_fixes
    print(f"  label fixes: {args.label_fixes}")
    for k, v in sorted(d.audit.items()):
        print(f"  {k:60s} {v:8d}")
    if unii is not None:
        _rule("UNII (D-98, D-100): identities, refusals, listed today")
        kinds = Counter(kind for _drugs, kind in d.unii_identity.values())
        for k in UNII_KINDS:                         # zero printed, never omitted
            print(f"  substances given an identity by {k:30s} {kinds[k]:8d}")
        for k in UNII_REFUSALS + (UNII_KNOWN_ERROR, UNII_WEAK_LINK, UNII_CREATED,
                                  UNII_SHORT_SKIPPED):
            print(f"  {k:66s} {d.audit[k]:8d}")
        print(f"  new identities with a DailyMed listing today (D-100: never 'not approved' "
              f"without a product): {len(d.unii_listed)}")

    selections = {}
    for nct in sorted(drug, key=lambda s: s.encode("utf-8")):
        try:
            selections[nct] = select_tested_agents(ivs.get(nct, ()), groups.get(nct, {}),
                                                   links.get(nct, ()))
        except ValueError as exc:
            raise SystemExit(f"!! {nct}: {exc}. Nothing written.")

    def resolve_all(audit):
        return [resolve_trial(d, nct, sel, names.get(nct, {}), others.get(nct, {}),
                              mesh.get(nct, ()), audit) for nct, sel in selections.items()]

    # Pass 1 (guarded, D-44), then codes learned from it (D-47), then pass 2 with them.
    first = resolve_all(Counter())
    evidence = [Evidence(t.nct_id, a.name_kind,
                         names.get(t.nct_id, {}).get(a.intervention_id, ""),
                         tuple(others.get(t.nct_id, {}).get(a.intervention_id, ())), a.drugs)
                for t in first for a in t.agents if a.status == AGENT_RESOLVED]
    learned, learned_trials, learned_audit = learn_codes(
        evidence, lambda c: d.resolve(c)[0].status != HIT_NONE)
    for code in sorted(learned):
        d.add(SRC_LEARNED_CODE, code, learned[code])
    alias_audit = Counter()
    results = resolve_all(alias_audit)
    counts = tally(results)

    _rule("LEARNED CODES (D-47): from pass 1's guarded resolutions, applied in pass 2")
    for k in LEARNED_OUTCOMES:                       # zero printed, never omitted
        print(f"  {k:66s} {learned_audit[k]:8d}")
    gained = sum(1 for t in results for a in t.agents
                 if a.status == AGENT_RESOLVED and SRC_LEARNED_CODE in a.source.split("+"))
    print(f"  agents resolved through a learned code in pass 2: {gained}; every kept code is "
          f"written to {OUT_LEARNED}")

    _rule("OTHER-NAME ALIAS GUARD (D-44): resolved other names NOT used")
    for k in ALIAS_REJECTIONS:                       # zero printed, never omitted
        print(f"  {k:66s} {alias_audit[k]:8d}")

    _rule("TESTED-AGENT SELECTION (drug trials)")
    classes = sorted({phase[t.nct_id] for t in results})
    print(f"  {'outcome':52s} {'trials':>8s}" + "".join(f"{c:>14s}" for c in classes))
    by = defaultdict(Counter)
    for t in results:
        by[t.selection.outcome][phase[t.nct_id]] += 1
    for o in OUTCOMES:
        print(f"  {o:52s} {counts['outcomes'][o]:8d}"
              + "".join(f"{by[o][c]:14d}" for c in classes))
    print(f"  placebo-type interventions dropped from candidates: "
          f"{sum(len(t.selection.dropped_placebo) for t in results)}")

    if args.label_fixes != "none":                    # D-124: counted during resolution
        _rule(f"LABEL FIXES ({args.label_fixes}): LOOKUPS each fix decided (an agent can be "
              "looked up more than once: its components, its other names)")
        fired = sorted((k, v) for k, v in d.audit.items() if k.startswith("label fix"))
        for k, v in fired:
            print(f"  {v:8d}  {k}")
        print(f"  total {sum(v for _k, v in fired)}")

    _rule("AGENT STATUS (tested agents)")
    n_agents = sum(counts["statuses"].values())
    for s in AGENT_STATUSES:
        print(f"  {s:20s} {counts['statuses'][s]:8d}  {_pct(counts['statuses'][s], n_agents)}")
    print("\n  matching agents by (name kind, how, step):")
    for (kind, how, step), n in sorted(counts["routes"].items(), key=lambda kv: (-kv[1],
                                                                                 kv[0])):
        print(f"    {kind:18s} {how:12s} {step:40s} {n:8d}")
    print("\n  matching agents by deciding source:")
    for src, n in sorted(counts["sources"].items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"    {src:40s} {n:8d}")

    _rule("FORM (D-12 to D-15): how each match treated the form its name states")
    n_match = sum(counts["form_handling"].values())
    for h in FORM_HANDLINGS:
        print(f"  {h:24s} {counts['form_handling'][h]:8d}  {_pct(counts['form_handling'][h], n_match)}"
              f"   {FORM_HANDLING_DOC[h]}")
    print(f"\n  agents stating more than one salt across their names: {counts['salt_conflicts']}")
    print("  formulation/route classes stated (agents; an agent may state several):")
    for c, n in sorted(counts["form_classes"].items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"    {c:24s} {n:8d}")
    c = counts["tested_moiety_in_comparator"]
    print(f"\n  trials whose tested moiety is also a comparator moiety: {c[True]}; not {c[False]}; "
          f"cannot tell {c[None]}")
    by_phase_cmp = Counter(phase[t.nct_id] for t in results if t.tested_moiety_in_comparator)
    print(f"    by phase class: {dict(sorted(by_phase_cmp.items()))}")

    _rule("POPULATION-LEVEL RATE: trials with at least one tested agent resolved")
    print("  matched = at least one tested agent FULLY resolved (D-24). Partial-only trials")
    print("  are neither matched nor unmatched: excluded from the market label.")
    def rate(members, label):
        m = [t for t in members]
        c = Counter(t.match_class for t in m)
        det = len(m) - c[MATCH_UNDETERMINABLE]
        hit = c[MATCH_FULL]
        print(f"  {label:40s} full {hit:7d} of determinable {det:7d} ({_pct(hit, det)}); "
              f"partial-only {c[MATCH_PARTIAL_ONLY]:6d} ({_pct(c[MATCH_PARTIAL_ONLY], det)}); "
              f"none {c[MATCH_NONE]:7d}; of all {len(m):7d}")
    rate(results, "all drug trials")
    rate([t for t in results if phase[t.nct_id] == PIVOTAL], "pivotal drug trials")
    for route in ROUTES:
        rate([t for t in results if t.selection.outcome == route], f"route {route}")
    c = counts["corroborated"]
    print(f"\n  matched trials with indexed MeSH: corroborated {c[True]}, not {c[False]} "
          f"({_pct(c[True], c[True] + c[False])} corroborated)")
    print(f"  unmatched trials whose indexed MeSH names a drug: "
          f"{counts['unmatched_with_mesh_drug']}  (MeSH never creates a match)")
    print("\n  literature, for context only (different denominators, DrugBank not "
          "DrugCentral):")
    for label, value in LITERATURE:
        print(f"    {label:66s} {100.0 * value:.1f}%")

    _rule(f"ROUTE REVIEW: top {args.show_per_route} name -> drug pairs per route "
          "(plain exact whole-name matches omitted)")
    # Drugs are parent ids already; name each by its OWN structure row, never a salt's.
    name_of = {int(r["id"]): r["name"] for r in dc["structures"]}
    name_of.update({k: f"{v} [UNII]" for k, v in d.unii_names.items()})   # empty without UNII
    pairs = defaultdict(Counter)
    for t in results:
        for a in t.agents:
            if a.status in MATCHING_STATUSES:
                route = (a.name_kind, a.how, a.step, a.source)
                if a.how == HOW_WHOLE and a.step == STEP_EXACT:
                    continue
                drug = " + ".join(sorted(name_of.get(x, str(x)) for x in a.drugs))
                pairs[route][(key(a.name_used), drug)] += 1
    for route in sorted(pairs, key=lambda r: (-sum(pairs[r].values()), r)):
        print(f"\n  {' / '.join(route)}: {sum(pairs[route].values())} agents")
        for (name, drug), n in sorted(pairs[route].items(),
                                      key=lambda kv: (-kv[1], kv[0]))[:args.show_per_route]:
            print(f"    {n:6d}  {name}  ->  {drug}")

    _rule(f"FORM REVIEW: top {args.show_per_route} name -> drug pairs where the stated form "
          "was stripped or a salt inferred")
    form_pairs = defaultdict(Counter)
    for t in results:
        for a in t.agents:
            if a.form_handling in (FORM_STRIPPED, FORM_INFERRED):
                drug = " + ".join(sorted(name_of.get(x, str(x)) for x in a.drugs))
                form_pairs[a.form_handling][(key(a.name_used), a.matched_key, drug)] += 1
    for h in (FORM_STRIPPED, FORM_INFERRED):
        print(f"\n  {h}: {sum(form_pairs[h].values())} agents")
        for (name, mk, drug), n in sorted(form_pairs[h].items(),
                                          key=lambda kv: (-kv[1], kv[0]))[:args.show_per_route]:
            print(f"    {n:6d}  {name}  [matched '{mk}']  ->  {drug}")

    _rule(f"MOST FREQUENT UNMATCHED AGENT NAMES (top {args.show}, for debugging)")
    for status in (AGENT_UNRESOLVED, AGENT_AMBIGUOUS):
        freq = Counter(key(a.name_used) for t in results for a in t.agents if a.status == status)
        print(f"  {status}: {len(freq)} distinct names")
        for name, n in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:args.show]:
            print(f"    {n:6d}  {name}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    partial = {k: p.with_name(p.name + PARTIAL) for k, p in outs.items()}
    try:
        with partial[OUT_AGENTS].open("w", newline="", encoding="utf-8") as fa, \
                partial[OUT_TRIALS].open("w", newline="", encoding="utf-8") as ft:
            wa = csv.DictWriter(fa, fieldnames=AGENT_COLUMNS)
            wt = csv.DictWriter(ft, fieldnames=TRIAL_COLUMNS)
            wa.writeheader()
            wt.writeheader()
            for t in results:
                wt.writerow(trial_row(t))
                wa.writerows(agent_rows(t))
        if unii is not None:
            with partial[OUT_UNII].open("w", newline="", encoding="utf-8") as fu:
                wu = csv.DictWriter(fu, fieldnames=UNII_COLUMNS)
                wu.writeheader()
                for code in sorted(d.unii_identity):
                    drugs, kind = d.unii_identity[code]
                    rec = unii.records[code]
                    wu.writerow({"unii": code, "display_name": rec.name,
                                 "drugs": DRUG_SEP.join(str(x) for x in sorted(drugs)),
                                 "kind": kind, "listed": rec.listed,
                                 "name_class": name_class(rec, unii.names.get(code, ())),
                                 "substance_type": rec.substance_type,
                                 "link_name_types": DRUG_SEP.join(
                                     d.unii_link.get(code, ((), ()))[0]),
                                 "link_hows": DRUG_SEP.join(
                                     d.unii_link.get(code, ((), ()))[1])})
        with partial[OUT_LEARNED].open("w", newline="", encoding="utf-8") as fl:
            wl = csv.writer(fl)
            wl.writerow(("code", "drugs", "trials"))
            for code in sorted(learned):
                wl.writerow((code, DRUG_SEP.join(str(x) for x in sorted(learned[code])),
                             learned_trials[code]))
        inputs = {str(p): sha256_of(p) for p in
                  [args.aact_dir / LABELS_FILE, args.aact_dir / ROWS_MANIFEST, manifest_path,
                   args.fda_dir / FDA_PRODUCTS, args.fda_dir / FDA_APPLICATIONS]
                  if p.exists()}
        manifest = {
            "script": "resolve_trial_drugs.py", "started_utc": started,
            "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "label_fixes": args.label_fixes,                              # D-124
            "inputs_sha256": inputs, "drug_trials": len(results),
            "selection": dict(counts["outcomes"]), "agent_status": dict(counts["statuses"]),
            "matched": {str(k): v for k, v in counts["matched"].items()},
            "match_classes": {k: counts["match_classes"][k] for k in MATCH_CLASSES},
            "outputs": {k: {"rows": None} for k in (OUT_AGENTS, OUT_TRIALS)},
        }
        manifest["learned_codes"] = {k: learned_audit[k] for k in LEARNED_OUTCOMES}
        if unii is not None:
            manifest[MANIFEST_UNII_KEY] = unii_manifest(args.unii_dir)
        for k in (OUT_AGENTS, OUT_TRIALS, OUT_LEARNED) + ((OUT_UNII,) if unii else ()):
            manifest["outputs"][k] = {"bytes": partial[k].stat().st_size,
                                      "sha256": sha256_of(partial[k])}
        partial[OUT_MANIFEST].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        for k, p in outs.items():
            os.replace(partial[k], p)
    except BaseException:
        for p in partial.values():
            if p.exists():
                p.unlink()
        raise
    _rule("WRITTEN")
    for k, p in outs.items():
        print(f"  {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
