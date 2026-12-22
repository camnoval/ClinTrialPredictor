#!/usr/bin/env python3
"""D-167 (2026-12-18): the linking diagnostic. Every readout-looking release in the corpus against
every trial of its company whose window holds it, on the widened population (step 1 run with
--population widened). Counts only: no label is read, no price, nothing assigned. Writes:

  link_pairs.csv               every release-trial pair with its evidence (no labels)
  link_sheet_training.csv      releases drawn across the evidence tiers, each with up to three
                               candidate trials: which one, if any, does it announce? (for hand
                               labels: the training set of the scorer, D-167)
  link_sheet_recall.csv        trials drawn at random (phase 2 or later): every readout-looking
                               release of their company in their window: which one, if any, is
                               this trial's readout? (the share of trials with an announcement at
                               all, and how many a rule catches)

  .venv\\Scripts\\python.exe audit\\link_diagnostic.py --run-dir <the step 1 run folder>
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import random
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_linking as L  # noqa: E402
from trial_pos.services import market_match as MM  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import MESH_LIST, output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
DOCS = ROOT / "data" / "market" / "docs"
PAIRS_FILE = "link_pairs.csv"
TRAINING_FILE = "link_sheet_training.csv"
RECALL_FILE = "link_sheet_recall.csv"
TRAINING_PER_TIER = 20            # releases per top tier on the training sheet (7 tiers: at most 140)
TRAINING_CANDIDATES = 3
RECALL_SMALL, RECALL_BIG = 35, 15
RECALL_MAX_DOCS = 20
TRAINING_SEED, RECALL_SEED = 20261221, 20261222
HEAD_CHARS = 600
ACRONYM = output_name("studies", "acronym")
TITLES = (output_name("studies", "brief_title"), output_name("studies", "official_title"))
LATER, EARLY = "phase 2 or later", "phase 1 or none"
EARLY_PHASES = {"EARLY_PHASE1", "PHASE1", "NA", ""}
PAIR_COLUMNS = ("document_url", "filed", "cik", "nct_id", "population", "group", "phase", "tier", "tier_name",
                "code_found", "condition_how", "phase_conflict", "other_nct", "extension_mismatch", "age_mismatch",
                "days_from_primary_completion", "v19_reason", "v19_pick")


def full_text(url: str, lead: str, stats: Counter) -> str:
    path = DOCS / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
    if path.exists():
        try:
            stats["full text"] += 1
            return MC.clean_text(gzip.decompress(path.read_bytes()))
        except (OSError, EOFError):
            stats["cache unreadable"] += 1
    stats["opening only"] += 1
    return lead


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, default=CORPUS, help="D-188: the corpus to read (the history one for 2009 to 2016)")
    args = ap.parse_args()
    corpus = Path(args.corpus)
    for p in (args.run_dir / FA.MAPPED_FILE, corpus, FA.AACT_LABELS):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("THE LINKING DIAGNOSTIC (D-167: document first; counts only, no label read, nothing assigned)")
    csv.field_size_limit(10 ** 8)
    mapped = [r for r in csv.DictReader((args.run_dir / FA.MAPPED_FILE).open(encoding="utf-8"))
              if r["group"] in (MR.SMALL, MR.BIG) and r["cik"]]
    ids = {r["nct_id"] for r in mapped}
    aact = {r[I.NCT]: r for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase") + MR.POPULATION_COLUMNS) if r[I.NCT] in ids}
    A = FA.AACT
    ivs = FA.rows_for(A / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = FA.rows_for(A / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = FA.rows_for(A / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = FA.rows_for(A / AR.file_name("design_group_interventions"), ("nct_id", "design_group_id", "intervention_id"), ids)
    cond = FA.rows_for(A / AR.file_name("conditions"), ("nct_id", "name"), ids)
    mesh = FA.rows_for(A / AR.file_name("browse_conditions"), ("nct_id", "mesh_term", "mesh_type"), ids)
    idinfo = FA.rows_for(A / AR.file_name("id_information"), ("nct_id", "id_type", "id_value"), ids)
    acr = {r[I.NCT]: (r[ACRONYM] or "") for r in I.read_rows(A / RF.REGISTRATION_FIELDS, (I.NCT, ACRONYM)) if r[I.NCT] in ids}
    tpath = A / RF.REGISTRATION_TEXT
    titles = ({r[I.NCT]: " | ".join(x for x in (r[TITLES[0]], r[TITLES[1]]) if x)
               for r in I.read_rows(tpath, (I.NCT,) + TITLES) if r[I.NCT] in ids} if tpath.exists() else {})

    infos, row_of = {}, {}
    for r in sorted(mapped, key=lambda x: x["nct_id"]):
        n = r["nct_id"]
        pc = parse_date(r["primary_completion"])
        first, last = MR.search_window(pc)
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        t = MM.Trial(n, int(r["cik"]), first, last, (aact.get(n, {}).get("phase") or ""), names,
                     tuple(c["name"] for c in cond.get(n, ())), acr.get(n, ""))
        infos[n] = L.TrialInfo(t, L.study_codes(idinfo.get(n, ()), n),
                               tuple(m["mesh_term"] for m in mesh.get(n, ()) if m.get("mesh_type") == MESH_LIST),
                               titles.get(n, ""))
        row_of[n] = dict(r, pc=pc, population=(MR.POPULATION_BASE if MR.in_base_population(aact.get(n, {}))
                                               else MR.POPULATION_WIDENED),
                         phase_group=(EARLY if (aact.get(n, {}).get("phase") or "") in EARLY_PHASES else LATER))
    by_cik = defaultdict(list)
    for n, inf in infos.items():
        by_cik[inf.trial.cik].append(n)
    pop_c = Counter((row_of[n]["population"], row_of[n]["group"], row_of[n]["phase_group"]) for n in infos)
    print("  trials on a US route: " + "; ".join(f"{p} {g} {ph} {k:,}" for (p, g, ph), k in sorted(pop_c.items())))
    print(f"  with a usable study code {sum(1 for i in infos.values() if i.codes):,}; with an acronym "
          f"{sum(1 for i in infos.values() if MM.has_acronym(i.trial.acronym)):,}; with MeSH condition terms "
          f"{sum(1 for i in infos.values() if i.mesh):,}")

    docs = defaultdict(list)
    for r in csv.DictReader(corpus.open(encoding="utf-8")):
        docs[int(r["cik"])].append(MM.Doc(int(r["cik"]), date.fromisoformat(r["filed"]), r["kind"], r["lead"],
                                          r["url"], r.get("forms", "")))
    readout = [d for c in sorted(docs) for d in sorted(docs[c], key=lambda x: (x.filed, x.url))
               if "/A" not in d.forms and MM.readout_headline(d.kind == MC.KIND_OTHER, d.lead)]
    print(f"  corpus: {sum(len(v) for v in docs.values()):,} documents; readout-looking (v19's headline rules, "
          f"amendments skipped): {len(readout):,}")

    rule("v19'S RULES ON THE SAME TRIALS (the comparison)")
    v19 = MM.match([i.trial for i in infos.values()], docs, MC.KIND_OTHER)
    v19_base = MM.match([i.trial for n, i in infos.items() if row_of[n]["population"] == MR.POPULATION_BASE],
                        docs, MC.KIND_OTHER)
    v19_doc = {d.url for d, _h in v19.values()}
    print(f"  v19's rules match {len(v19):,} trials here ({len(v19_base):,} of the base population alone; "
          "D-163 RESULT: 369 on the corpus before this run's top-up)")

    stats, pairs, top_of, placebo_tier = Counter(), [], {}, Counter()
    ciks_with_trials = sorted(by_cik)
    for d in readout:
        cands = [n for n in by_cik.get(d.cik, ()) if infos[n].trial.first <= d.filed <= infos[n].trial.last]
        if not cands:
            stats["no candidate trial in window"] += 1
            continue
        full = full_text(d.url, d.lead, stats)
        abbr_doc = L.defined_abbreviations(full)
        evs = {}
        for n in cands:
            inf = infos[n]
            abbr = dict(L.defined_abbreviations(inf.title))
            abbr.update(abbr_doc)
            e = L.evidence(inf, d.lead, full, abbr)
            evs[n] = e
            pairs.append((d.url, d.filed.isoformat(), d.cik, n, row_of[n]["population"], row_of[n]["group"],
                          inf.trial.phase, e.tier, L.TIER_NAMES[e.tier], e.code, e.condition_head, int(e.phase_conflict),
                          int(e.other_nct), int(e.extension_mismatch), int(e.age_mismatch),
                          (d.filed - row_of[n]["pc"]).days, L.v19_reason(inf.trial, d.lead),
                          int(n in v19 and v19[n][0].url == d.url)))
        top_of[d.url] = (d, L.strongest(evs), evs, full)
        pc_cik = L.placebo_company(ciks_with_trials, d.cik)
        if pc_cik is not None:
            pevs = {n: L.evidence(infos[n], d.lead, full, abbr_doc) for n in by_cik[pc_cik]
                    if infos[n].trial.first <= d.filed <= infos[n].trial.last}
            placebo_tier[L.strongest(pevs)[0] if pevs else L.T_NONE] += 1
    print(f"  readout-looking releases with a candidate trial: {len(top_of):,}; without: "
          f"{stats['no candidate trial in window']:,}; full text read {stats['full text']:,}, opening only "
          f"{stats['opening only']:,}" + (f", unreadable cache {stats['cache unreadable']:,}" if stats["cache unreadable"] else ""))

    rule("RELEASES BY THE STRONGEST EVIDENCE FOR ANY CANDIDATE (with the placebo: another company's trials)")
    by_tier = Counter(tp[0] for _d, tp, _e, _f in top_of.values())
    uniq = Counter(tp[0] for _d, tp, _e, _f in top_of.values() if len(tp[1]) == 1)
    n_pl = sum(placebo_tier.values())
    for t in L.TIERS_STRONG_FIRST:
        print(f"  {L.TIER_NAMES[t]:38s} releases {by_tier[t]:5,} (one candidate at that level {uniq[t]:5,}); "
              f"placebo {placebo_tier[t]:4,} of {n_pl:,} ({pct(placebo_tier[t], n_pl)})")

    rule("THE EVENTS THIS EVIDENCE WOULD GIVE (each trial's earliest release where it is the only top candidate)")
    first_doc = {}
    for url, (d, (tier, tops), _evs, _f) in sorted(top_of.items(), key=lambda kv: (kv[1][0].filed, kv[0])):
        if len(tops) == 1 and tops[0] not in first_doc:
            first_doc[tops[0]] = (d, tier)
    for floor in (L.T_NCT, L.T_CODE, L.T_ACRONYM, L.T_DRUG_COND, L.T_DRUG):
        got = [n for n, (_d, t) in first_doc.items() if t >= floor]
        c = Counter((row_of[n]["population"], row_of[n]["group"], row_of[n]["phase_group"]) for n in got)
        print(f"  at '{L.TIER_NAMES[floor]}' or stronger: {len(got):,} trials ("
              + "; ".join(f"{p} {g} {ph} {k:,}" for (p, g, ph), k in sorted(c.items())) + ")")
    print("  (an upper view: the scorer, its margin rule and the hand labels decide what counts; v19 matched "
          f"{len(v19):,} here)")

    rule("WHAT v19 MISSED: releases v19 used for no trial whose single top candidate is drug and condition or stronger")
    why = Counter()
    for url, (d, (tier, tops), evs, _f) in top_of.items():
        if url in v19_doc or len(tops) != 1 or tier < L.T_DRUG_COND:
            continue
        n = tops[0]
        r = L.v19_reason(infos[n].trial, d.lead)
        if not r:
            r = "v19 took an earlier release for this trial" if n in v19 else "portfolio rule (over 3 trials)"
        why[(row_of[n]["population"], r)] += 1
    for (popn, r), k in sorted(why.items(), key=lambda kv: -kv[1]):
        print(f"  {popn:8s} {r:55s} {k:5,}")
    nct_trials = {n for _d, _tp, evs, _f in top_of.values() for n, e in evs.items() if e.nct_full}
    print(f"\n  trials whose NCT number a readout-looking release cites anywhere in its text: {len(nct_trials):,} "
          f"(v19 matched {sum(1 for n in nct_trials if n in v19):,} of them)")

    with (args.run_dir / PAIRS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(PAIR_COLUMNS)
        w.writerows(pairs)

    def trial_cells(n: str, e) -> tuple:
        inf, r = infos[n], row_of[n]
        return (n, inf.title[:300], inf.trial.acronym, " | ".join(inf.trial.conditions)[:200], inf.trial.phase,
                " | ".join(inf.trial.names)[:200], r["pc"].isoformat(), " | ".join(inf.codes), r["group"],
                r["population"], (L.TIER_NAMES[e.tier] if e is not None else ""))

    tcols = ("nct_id", "title", "acronym", "conditions", "phase", "drug_names", "primary_completion",
             "study_codes", "group", "population", "evidence")
    rng = random.Random(TRAINING_SEED)
    strata = defaultdict(list)
    for url, (_d, (tier, _tops), _e, _f) in top_of.items():
        strata[tier].append(url)
    picks = L.stratified(strata, TRAINING_PER_TIER, rng)
    with (args.run_dir / TRAINING_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row", "document_url", "filed", "cik", "headline", "nct_snippet", "code_snippet")
                   + tuple(f"candidate_{k}_{c}" for k in range(1, TRAINING_CANDIDATES + 1) for c in tcols)
                   + ("which candidate does it announce the main result of? (nct_id, or none)", "note"))
        for i, (_s, url) in enumerate(picks, 1):
            d, (_tier, _tops), evs, full = top_of[url]
            order = sorted(evs, key=lambda n: (-evs[n].tier, n))[:TRAINING_CANDIDATES]
            cells = []
            for k in range(TRAINING_CANDIDATES):
                cells += list(trial_cells(order[k], evs[order[k]])) if k < len(order) else [""] * len(tcols)
            n0 = order[0]
            e0 = evs[n0]
            w.writerow((i, url, d.filed.isoformat(), d.cik, " ".join(d.lead[:HEAD_CHARS].split()),
                        L.snippet(full, MM._word(n0) if e0.nct_full else None),
                        L.snippet(full, L.code_pattern(e0.code) if e0.code else None)) + tuple(cells) + ("", ""))
    print(f"\n  training sheet: {len(picks)} releases ({TRAINING_PER_TIER} at most per evidence level), seed "
          f"{TRAINING_SEED}, written to {TRAINING_FILE}")

    rng = random.Random(RECALL_SEED)
    pool = {g: sorted(n for n in infos if row_of[n]["group"] == g and row_of[n]["phase_group"] == LATER)
            for g in (MR.SMALL, MR.BIG)}
    chosen = []
    for g, k in ((MR.SMALL, RECALL_SMALL), (MR.BIG, RECALL_BIG)):
        rng.shuffle(pool[g])
        chosen += pool[g][:k]
    with (args.run_dir / RECALL_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row",) + tcols + ("releases_in_window", "releases (filed | headline | url)",
                                       "which release is this trial's readout? (url, 'none in the list', or 'none found')",
                                       "note"))
        for i, n in enumerate(chosen, 1):
            t = infos[n].trial
            mine = [d for d in readout if d.cik == t.cik and t.first <= d.filed <= t.last]
            listed = " || ".join(f"{d.filed} | {' '.join(d.lead[:160].split())} | {d.url}" for d in mine[:RECALL_MAX_DOCS])
            w.writerow((i,) + trial_cells(n, None) + (len(mine), listed, "", ""))
    print(f"  recall sheet: {len(chosen)} trials, phase 2 or later ({RECALL_SMALL} small, {RECALL_BIG} big), seed "
          f"{RECALL_SEED}, written to {RECALL_FILE}")
    print(f"  pairs written to {PAIRS_FILE} ({len(pairs):,}; no labels)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
