#!/usr/bin/env python3
"""D-161 (2026-12-17): step 2's matcher. Pairs each US-route trial with its readout press release
in the corpus (data\\market\\readout_corpus.csv, D-160) under services/market_match.py's rules;
local, no network. Controls first (a made-up drug matches nothing, else it stops; the earlier NCT-
found events matched again); then step 2's rule (D-154, 10 points, met against not met) on phase 2
and later trials, phase 1 (and no phase) measured apart; writes the matches and the owner's new
hand-check sheet (title, condition, phase beside the release's headline; no label).

  .venv\\Scripts\\python.exe audit\\match_announcements.py --run-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_match as MM  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
MATCHED_FILE = "market_reaction_matched.csv"
SHEET_FILE = "market_reaction_handcheck_4.csv"            # D-163: a fresh draw (sheets 2 and 3: seeds 20261218, 20261219)
SHEET_SEED = 20261220
DEV_SHEETS = (ROOT / "docs" / "market_reaction" / "handcheck_2_owner.csv",      # the owner's 50 calls (D-162)
              ROOT / "docs" / "market_reaction" / "handcheck_3_assistant.csv")  # the assistant's 50 (D-163)
TITLE = output_name("studies", "brief_title")
ACRONYM = output_name("studies", "acronym")


def any_day(s: str) -> date:
    """ISO, or the m/d/yyyy that Excel writes when it saves the owner's sheet."""
    try:
        return date.fromisoformat(s)
    except ValueError:
        return datetime.strptime(s, "%m/%d/%Y").date()
EARLY = {"EARLY_PHASE1", "PHASE1", "NA", ""}          # phase 1 and no phase: measured apart (D-160)
LATER, PHASE1_GROUP = "phase 2 or later", "phase 1 or none"


def phase_group(phase: str) -> str:
    return PHASE1_GROUP if (phase or "") in EARLY else LATER


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    args = ap.parse_args()
    for p in (args.run_dir / FA.MAPPED_FILE, CORPUS):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
    rule("STEP 2, MATCHED (D-161: trials paired with readout releases in the corpus, rules fixed before the run)")
    csv.field_size_limit(10 ** 8)
    docs = defaultdict(list)
    for r in csv.DictReader(CORPUS.open(encoding="utf-8")):
        docs[int(r["cik"])].append(MM.Doc(int(r["cik"]), date.fromisoformat(r["filed"]), r["kind"], r["lead"],
                                          r["url"], r.get("forms", "")))
    mapped = [r for r in csv.DictReader((args.run_dir / FA.MAPPED_FILE).open(encoding="utf-8"))
              if r["group"] in (MR.SMALL, MR.BIG) and r["cik"]]
    ids = {r["nct_id"] for r in mapped}
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    label = {r[I.NCT]: r["endpoint_met_label"] for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label"))}
    phase = {r[I.NCT]: (r["phase"] or "") for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase")) if r[I.NCT] in ids}
    aact = FA.AACT
    ivs = FA.rows_for(aact / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = FA.rows_for(aact / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = FA.rows_for(aact / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = FA.rows_for(aact / AR.file_name("design_group_interventions"), ("nct_id", "design_group_id", "intervention_id"), ids)
    cond = FA.rows_for(aact / AR.file_name("conditions"), ("nct_id", "name"), ids)
    acr = {r[I.NCT]: (r[ACRONYM] or "") for r in I.read_rows(aact / RF.REGISTRATION_FIELDS, (I.NCT, ACRONYM))
           if r[I.NCT] in ids}
    tpath = aact / RF.REGISTRATION_TEXT
    title = ({r[I.NCT]: r[TITLE] for r in I.read_rows(tpath, (I.NCT, TITLE)) if r[I.NCT] in ids}
             if tpath.exists() else {})
    trials, row_of = [], {}
    for r in sorted(mapped, key=lambda x: x["nct_id"]):
        n = r["nct_id"]
        first, last = MR.search_window(parse_date(r["primary_completion"]))
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        trials.append(MM.Trial(n, int(r["cik"]), first, last, phase.get(n, ""), names,
                               tuple(c["name"] for c in cond.get(n, ())), acr.get(n, "")))
        row_of[n] = r
    print(f"  corpus: {sum(len(v) for v in docs.values()):,} documents of {len(docs):,} companies; trials on a "
          f"US route {len(trials):,}")

    neg = MM.negative_control(trials, docs, MC.KIND_OTHER)
    print(f"  negative control (a made-up drug '{MM.NEGATIVE_NAME}', no NCT number): {neg} matches")
    if neg:
        sys.exit("!! the negative control matched: the rules let a document through without the trial. Nothing concluded.")
    got = MM.match(trials, docs, MC.KIND_OTHER)
    ev = args.run_dir / FA.EVENTS_FILE
    if ev.exists():
        ctl = [r for r in csv.DictReader(ev.open(encoding="utf-8")) if r["how"] == ME.HOW_NCT]
        same = sum(1 for r in ctl if r["nct_id"] in got and got[r["nct_id"]][0].url == r["document_url"])
        again = sum(1 for r in ctl if r["nct_id"] in got)
        print(f"  positive controls (the earlier NCT-found events, {len(ctl):,}): matched again {again:,}, to the "
              f"same document {same:,} (an earlier readout release, or a control that was never a readout, "
              "explains the rest)")

    # sheet 3's documents are the previous run's matches (its sheet has no links): read them before
    # this run overwrites the file
    prev = {}
    if (args.run_dir / MATCHED_FILE).exists():
        prev = {r["nct_id"]: r["document_url"] for r in csv.DictReader((args.run_dir / MATCHED_FILE).open(encoding="utf-8"))}
    dev = {}
    for sheet in DEV_SHEETS:
        if not sheet.exists():
            continue
        dr = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
        qcol = next(k for k in dr[0] if k.startswith("is this"))
        tally = Counter()
        for r in dr:
            call = r[qcol].strip().lower()
            dev[r["nct_id"]] = call
            url = r.get("document_url") or prev.get(r["nct_id"], "")
            now = got.get(r["nct_id"])
            state = ("same document" if now and url and now[0].url == url else
                     "another document" if now else "not matched")
            tally[(call, state)] += 1
        print(f"  development sample {sheet.name}: "
              + "; ".join(f"{c} -> {s} {tally[(c, s)]}" for c in ("yes", "no")
                          for s in ("same document", "another document", "not matched")))

    rule("STEP 2'S RULE (D-154: found share, met against not met; phase 2 or later decides)")
    group_of = {t.nct: MR.label_group(label.get(t.nct)) for t in trials}
    for pg in (LATER, PHASE1_GROUP):
        for g in (MR.COMBINED, MR.SMALL, MR.BIG):
            base_ids = [t.nct for t in trials if phase_group(t.phase) == pg
                        and (g == MR.COMBINED or row_of[t.nct]["group"] == g)]
            base = Counter(group_of[n] for n in base_ids)
            f = Counter(group_of[n] for n in base_ids if n in got)
            line = "; ".join(f"{k} {f[k]:,} of {base[k]:,} ({pct(f[k], base[k])})" for k in MR.LABEL_GROUPS)
            verdict = MR.gap_verdict(MR.label_gap(f, base)).replace("reaching a stock", "finding the day")
            print(f"  {pg:16s} {g:9s} found {sum(f.values()):,} of {len(base_ids):,}: {line}; {verdict}")
    print("  (phase 2 or later, combined, decides; the owner's hand-check is the rule's second half)")
    how = Counter(v[1] for v in got.values())
    print("  matched by: " + "; ".join(f"{k} {how[k]:,}" for k in (MM.HOW_NCT, MM.HOW_DRUG)))

    with (args.run_dir / MATCHED_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "group", "phase", "cik", "ticker", "filed", "how", "document_url", "headline"))
        for n in sorted(got):
            d, h = got[n]
            r = row_of[n]
            w.writerow((n, r["group"], phase.get(n, ""), r["cik"], r["ticker"], d.filed.isoformat(), h, d.url,
                        d.lead[:MM.HEADLINE_CHARS]))
    later = sorted(n for n in got if phase_group(phase.get(n, "")) == LATER and n not in dev)
    draw = sorted(random.Random(SHEET_SEED).sample(later, min(ME.HANDCHECK_ROWS, len(later))))
    t_of = {t.nct: t for t in trials}
    with (args.run_dir / SHEET_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row", "nct_id", "trial_title", "acronym", "conditions", "phase", "drug_names", "filed", "how",
                    "release_headline", "document_url", "trial_link", FA.QUESTION))
        for i, n in enumerate(draw, 1):
            d, h = got[n]
            t = t_of[n]
            w.writerow((i, n, title.get(n, ""), t.acronym, " | ".join(t.conditions), t.phase, " | ".join(t.names),
                        d.filed.isoformat(), h, d.lead[:300], d.url, f"https://clinicaltrials.gov/study/{n}", ""))
    print(f"\n  matches written to {MATCHED_FILE}; the hand-check sheet ({len(draw)} rows, phase 2 or later) to "
          f"{SHEET_FILE}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
