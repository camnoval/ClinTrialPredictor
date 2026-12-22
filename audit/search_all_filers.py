#!/usr/bin/env python3
"""D-168 (2026-12-18): the overnight any-filer search (services/market_anyfiler.py, part 1).

For every reachable trial of the widened population (D-167's step 1 output), SEC's full-text
search across ALL filers' 8-Ks and 6-Ks in a wide window (primary completion minus 120 days to
plus 540) for the trial's NCT number, study codes and drug codes; then the documents those hits
name, fetched from SEC's archive (at most 25 per trial, other filers first). Every response is
cached (data\\market\\efts and data\\market\\docs, as the corpus): a stopped run resumes where it
stopped, so the runner simply runs it again. No label is read; nothing is matched.

Order: phase 2 or later small sponsors first, then big, then the rest, so a run cut short still
holds the most useful trials. Writes, in the run folder:
  anyfiler_hits.csv     every hit (trial, query kind, value, filer CIK, filed, forms, url)
  anyfiler_docs.csv     the fetched documents (corpus columns, plus the trials that found them)
and prints the counts, and what it found for D-167's recall trials whose readout was missing.

  .venv\\Scripts\\python.exe audit\\search_all_filers.py --run-dir <a *_market_linking folder> --out-dir <this run> --contact you@example.com
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_readout_corpus as BC  # noqa: E402  (its archive fetcher)
import find_announcements as FA  # noqa: E402  (its search fetcher: pacing, waits, cache)
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_anyfiler as AF  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_linking as L  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

HITS_FILE = "anyfiler_hits.csv"
PAIRS_FILE = "link_pairs.csv"            # the linking run's pairs: the positive controls
DOCS_FILE = "anyfiler_docs.csv"
RECALL = ROOT / "docs" / "market_reaction" / "linking_recall_assistant.csv"
EARLY = {"EARLY_PHASE1", "PHASE1", "NA", ""}
PROGRESS_EVERY = 250


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True, help="a *_market_linking folder (step 1's mapped trials)")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--contact", required=True)
    args = ap.parse_args()
    for p in (args.run_dir / FA.MAPPED_FILE, FA.AACT_LABELS):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("THE ANY-FILER SEARCH (D-168: every filer's 8-Ks and 6-Ks; NCT number, study codes, drug codes)")
    mapped = [r for r in csv.DictReader((args.run_dir / FA.MAPPED_FILE).open(encoding="utf-8")) if r.get("primary_completion")]
    ids = {r["nct_id"] for r in mapped}
    phase = {r[I.NCT]: (r["phase"] or "") for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase")) if r[I.NCT] in ids}
    A = FA.AACT
    ivs = FA.rows_for(A / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = FA.rows_for(A / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = FA.rows_for(A / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = FA.rows_for(A / AR.file_name("design_group_interventions"), ("nct_id", "design_group_id", "intervention_id"), ids)
    idinfo = FA.rows_for(A / AR.file_name("id_information"), ("nct_id", "id_type", "id_value"), ids)

    def order(r):
        later = phase.get(r["nct_id"], "") not in EARLY
        return (0 if (later and r["group"] == MR.SMALL) else 1 if later else 2, r["nct_id"])
    mapped.sort(key=order)
    plan = []
    for r in mapped:
        n = r["nct_id"]
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        qs = AF.trial_queries(n, L.study_codes(idinfo.get(n, ()), n), names)
        plan.append((r, qs))
    kinds = Counter(q.kind for _r, qs in plan for q in qs)
    print(f"  trials {len(plan):,} (groups: " + ", ".join(f"{g} {k:,}" for g, k in sorted(Counter(r['group'] for r in mapped).items()))
          + f"); queries planned {sum(kinds.values()):,} (" + ", ".join(f"{k} {v:,}" for k, v in kinds.items()) + ")")
    print(f"  window: primary completion minus {AF.WIDE_BEFORE_DAYS} days to plus {AF.WIDE_AFTER_DAYS}; forms "
          f"{AF.EVENT_FORMS_NOTE}; SEC's forms filter not used (D-159 RESULT 3, D-168 RESULT)")

    f = FA.Fetcher(args.contact.strip())

    def query_hits(q: str, first, last):
        """Every 8-K or 6-K hit of one query (up to MAX_PAGES pages) -> (hits, truncated)."""
        out, offset = [], 0
        for _ in range(ME.MAX_PAGES):
            page, total, _bad, _path = f.page(AF.all_filer_params(q, first, last, offset))
            out += [h for h in page if ME.EVENT_FORMS & set(h.forms) and str(h.cik).strip().isdigit()]
            offset += len(page)
            if not page or offset >= total:
                return out, False
        return out, True

    rule("POSITIVE CONTROLS FIRST (D-168 RESULT: the search starts only after it finds what is known to exist)")
    pairs_path = args.run_dir / PAIRS_FILE
    if not pairs_path.exists():
        print(f"!! {pairs_path} not found: no controls, so no search (the linking run writes it).")
        return 2
    by_n = {r["nct_id"]: r for r, _q in plan}
    known = [(p["nct_id"], p["document_url"]) for p in csv.DictReader(pairs_path.open(encoding="utf-8"))
             if p["tier_name"] == L.TIER_NAMES[L.T_NCT] and p["nct_id"] in by_n]
    controls = AF.control_draw(known)
    found = 0
    for n, url in controls:
        first, last = AF.wide_window(parse_date(by_n[n]["primary_completion"]))
        try:
            hs, _tr = query_hits(f'"{n}"', first, last)
        except FA.QueryRefused:
            hs = []
        ok = any(ME.document_url(h) == url for h in hs)
        found += ok
        print(f"    {n}: {'found' if ok else 'NOT FOUND'} ({len(hs)} 8-K or 6-K hits)", flush=True)
    passes = AF.control_passes(found, len(controls))
    print(f"  controls found {found} of {len(controls)} (needs {AF.CONTROL_MIN_SHARE:.0%}): {'PASSES' if passes else 'FAILS'}", flush=True)
    if not passes:
        print("!! the search does not find documents known to hold the NCT number: stopped before the bulk run.")
        return 2
    hits_out, refused, truncated = [], [], 0
    hits_fh = (args.out_dir / HITS_FILE).open("w", newline="", encoding="utf-8")   # written as it goes:
    hits_w = csv.writer(hits_fh)                                                  # a cut-short run keeps its hits
    hits_w.writerow(("nct_id", "query_kind", "query_value", "filer_cik", "filed", "forms", "url", "sponsor_cik", "group"))
    per_trial = defaultdict(list)
    t0 = time.monotonic()
    for i, (r, qs) in enumerate(plan, 1):
        pc = parse_date(r["primary_completion"])
        first, last = AF.wide_window(pc)
        for q in qs:
            try:
                hs, tr = query_hits(q.q, first, last)
            except FA.QueryRefused:
                refused.append((r["nct_id"], q.kind, q.value))
                continue
            truncated += tr
            for h in hs:
                url = ME.document_url(h)
                row = (r["nct_id"], q.kind, q.value, h.cik, h.filed.isoformat(), " ".join(h.forms), url,
                       r["cik"], r["group"])
                hits_out.append(row)
                hits_w.writerow(row)
                per_trial[r["nct_id"]].append((h.filed, url, h.cik))
        if i % PROGRESS_EVERY == 0:
            hits_fh.flush()
            print(f"    {time.strftime('%H:%M:%S')} trials {i:,} of {len(plan):,}; hits {len(hits_out):,}; "
                  f"requests fetched {f.fetched:,}, cached {f.cached:,}; {(time.monotonic() - t0) / 60:.0f} min", flush=True)
    hits_fh.close()
    print(f"  search done: hits {len(hits_out):,} on {len(per_trial):,} trials; queries refused by SEC {len(refused):,} "
          f"(of them after server errors, D-190: {f.failed:,}); "
          f"truncated at {ME.MAX_PAGES} pages {truncated:,}; requests fetched {f.fetched:,}, cached {f.cached:,}")

    rule("THE DOCUMENTS (SEC's archive; at most 25 per trial, other filers first)")
    held = set()
    if BC.CORPUS.exists():
        held = {row["url"] for row in csv.DictReader(BC.CORPUS.open(encoding="utf-8"))}
    sponsor = {r["nct_id"]: int(r["cik"]) for r, _q in plan if r["cik"]}
    want = {}
    for n, hs in per_trial.items():
        for filed, url, cik in AF.keep_docs(hs, sponsor.get(n, 0), held):
            want.setdefault(url, (filed, cik, set()))[2].add(n)
    print(f"  documents to read: {len(want):,} (not already in the corpus)", flush=True)
    ar = BC.Archive(args.contact.strip())
    rows, kinds_c = [], Counter()
    for j, (url, (filed, cik, trials)) in enumerate(sorted(want.items(), key=lambda kv: (kv[1][0], kv[0])), 1):
        fname = url.rsplit("/", 1)[-1]
        raw, failed = ar.get_or_skip(url) if MC.is_text(fname) else (b"", "")      # D-189
        text = MC.clean_text(raw) if raw else ""
        ld = MC.lead(text) if text else ""
        kd = failed or (MC.kind(fname, ld) if raw or not MC.is_text(fname) else "not found (404)")
        kinds_c[kd] += 1
        adsh = url.rsplit("/", 2)[-2]
        rows.append((cik, adsh, fname, filed.isoformat(), "", kd, len(raw), url, ld, " ".join(sorted(trials))))
        if j % 1000 == 0:
            print(f"    {time.strftime('%H:%M:%S')} documents {j:,} of {len(want):,}", flush=True)
    with (args.out_dir / DOCS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(BC.CORPUS_COLUMNS + ("found_for",))
        w.writerows(rows)
    print(f"  documents: fetched {ar.fetched:,}, cached {ar.cached:,}; by kind: "
          + "; ".join(f"{k} {v:,}" for k, v in kinds_c.most_common()))

    rule("WHAT IT FOUND (counts; nothing matched yet)")
    other = Counter()
    for n, hs in per_trial.items():
        s = sponsor.get(n, 0)
        other["any hit"] += 1
        if any(int(c or 0) != s for _f, _u, c in hs):
            other["a hit from another filer"] += 1
    grp_n = Counter(r["group"] for r, _q in plan)
    print(f"  trials with any hit {other['any hit']:,} of {len(plan):,} ({pct(other['any hit'], len(plan))}); "
          f"with a hit from a filer other than the sponsor {other['a hit from another filer']:,}")
    for g in sorted(grp_n):
        k = sum(1 for r, _q in plan if r["group"] == g and r["nct_id"] in per_trial)
        print(f"    {g:6s} {k:,} of {grp_n[g]:,}")
    if RECALL.exists():
        rec = list(csv.DictReader(RECALL.open(encoding="utf-8")))
        print("  D-167's recall trials whose readout lay outside the corpus, and what this search holds for them:")
        for x in rec:
            if x["answer"] != "exists outside the list":
                continue
            hs = sorted(per_trial.get(x["nct_id"], []))
            s = sponsor.get(x["nct_id"], 0)
            desc = "; ".join(f"{fd} CIK {c}{'' if int(c or 0) == s else ' (another filer)'}" for fd, _u, c in hs[:4])
            print(f"    row {x['row']:>2} {x['nct_id']} ({x['why outside']}): {len(hs)} hits{': ' + desc if hs else ''}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
