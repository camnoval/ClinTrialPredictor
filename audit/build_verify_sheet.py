#!/usr/bin/env python3
"""D-182 (2026-12-20): step 1 of D-181's plan, the verification sheet. Every priced phase 2 or later event
of D-180's run (the scorer's at 0.50) at a company under $10 billion or of unknown size, sized exactly as
D-180 sized it (audit/size_by_company.size_events; the band counts must reproduce D-180 RESULT's or
nothing is written), each shown as the trial's registration beside the release's opening and its
endpoint sentences, with two questions (services/market_verify.py). Local only: the cached documents,
prices and company facts; no network. BLIND: no return, price, prediction, ticker, size or registry
label is written to the sheet, and no label is read here at all.

  .venv\\Scripts\\python.exe audit\\build_verify_sheet.py --events-dir <*_company_size folder>
      --assign-dir <*_market_assign folder> --anyfiler-dir <*_overnight folder> --out-dir <this run>
      [--extra-docs data\\market\\biospace_docs.csv]

Writes, in --out-dir: verify_sheet.csv (one row per event, ordered by a hash of the pair) and
verify_sheet.json (counts, the sheet's and the inputs' SHA-256, the rules' constants, the time).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fetch_prices as FP  # noqa: E402
import find_announcements as FA  # noqa: E402
import size_by_company as SB  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_linking as L  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_scorer as SC  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
DOCS = ROOT / "data" / "market" / "docs"
MATCHED_FILE = "market_reaction_matched.csv"
ANYFILER_DOCS = "anyfiler_docs.csv"
OVER = MS.BANDS[-1][1]                                   # over $10 billion: out (D-180 RESULT: no move)
# D-180 RESULT (run 20261220_1748_company_size): the sheet's population must be D-180's, so its band
# counts are checked against the logged ones before anything is written
D180_PRICED = 745
D180_BANDS = {"under $300 million": 155, "$300 million to $2 billion": 162, "$2 billion to $10 billion": 99,
              "over $10 billion": 147, MS.UNKNOWN: 182}
SHEETS_DONE = (                                          # earlier yes/no answers on the same pairs
    ("handcheck_pairs_all.csv", None),                   # sheets 2 (owner), 3 and 4 (assistant)
    ("link_test_precision_assistant.csv", "D-169 sheet (assistant)"),
    ("link_test_precision_2_assistant.csv", "D-173 sheet (assistant)"),
    ("link_test_precision_2_at080_assistant.csv", "D-174 sheet at 0.80 (assistant)"),
)
SHEET_OWNER = {"2": "sheet 2 (owner)", "3": "sheet 3 (assistant, owner accepted)", "4": "sheet 4 (assistant)"}
ACRONYM = output_name("studies", "acronym")
TITLES = (output_name("studies", "brief_title"), output_name("studies", "official_title"))
COLUMNS = ("row", "key", "nct_id", "title", "acronym", "conditions", "phase", "drug_names", "primary_completion",
           "study_codes", "filed", "release_date", "filer_is_trial_company", "trials_sharing_release", "nct_named",
           "document_url", "opening", "result_sentences", "earlier_answer", "earlier_source", V.Q_LINK, V.Q_OUTCOME,
           "note")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def full_text(url: str, lead: str) -> str:
    """The cached document (link_assign's cache: gzip under the URL's SHA-256), else its lead."""
    path = DOCS / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
    if path.exists():
        try:
            return MC.clean_text(gzip.decompress(path.read_bytes()))
        except (OSError, EOFError):
            pass
    return lead


def read_docs(paths) -> dict:
    """{url: (cik, lead)} from the corpus and any further files in its columns; the first file holding
    a url wins; a missing extra file is said, not fatal (the corpus itself is required)."""
    out = {}
    for p in paths:
        p = Path(p)
        if not p.exists():
            print(f"  note: {p} not found; its documents are not read")
            continue
        for r in csv.DictReader(p.open(encoding="utf-8")):
            if r.get("url") and r["url"] not in out:
                out[r["url"]] = (int(r.get("cik") or 0), r.get("lead") or "")
    return out


def trial_cells(ids: set, mapped: dict) -> dict:
    """{nct_id: cells} as D-169's sheets show a trial (audit/link_assign.py's trial_cells)."""
    A = FA.AACT
    ivs = FA.rows_for(A / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = FA.rows_for(A / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = FA.rows_for(A / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = FA.rows_for(A / AR.file_name("design_group_interventions"), ("nct_id", "design_group_id", "intervention_id"), ids)
    cond = FA.rows_for(A / AR.file_name("conditions"), ("nct_id", "name"), ids)
    idinfo = FA.rows_for(A / AR.file_name("id_information"), ("nct_id", "id_type", "id_value"), ids)
    acr = {r[I.NCT]: (r[ACRONYM] or "") for r in I.read_rows(A / RF.REGISTRATION_FIELDS, (I.NCT, ACRONYM)) if r[I.NCT] in ids}
    tpath = A / RF.REGISTRATION_TEXT
    titles = ({r[I.NCT]: " | ".join(x for x in (r[TITLES[0]], r[TITLES[1]]) if x)
               for r in I.read_rows(tpath, (I.NCT,) + TITLES) if r[I.NCT] in ids} if tpath.exists() else {})
    out = {}
    for n in sorted(ids):
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        out[n] = dict(title=titles.get(n, "")[:300], acronym=acr.get(n, ""),
                      conditions=" | ".join(c["name"] for c in cond.get(n, ()))[:200],
                      drug_names=" | ".join(names)[:200], primary_completion=mapped[n]["primary_completion"],
                      study_codes=" | ".join(L.study_codes(idinfo.get(n, ()), n)))
    return out


def earlier(sheet_dir: Path) -> dict:
    rows = []
    for name, label in SHEETS_DONE:
        p = sheet_dir / name
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
        for r in csv.DictReader(p.open(encoding="utf-8")):
            src = label or SHEET_OWNER.get((r.get("sheet") or "").strip(), f"sheet {r.get('sheet')}")
            rows.append((src, r["nct_id"], r["document_url"], r["answer"]))
    return V.earlier_answers(rows)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events-dir", type=Path, required=True, help="D-180's run folder (market_reaction_returns.csv)")
    ap.add_argument("--assign-dir", type=Path, required=True, help="D-173's folder (market_reaction_matched.csv)")
    ap.add_argument("--anyfiler-dir", type=Path, required=True, help="the overnight folder (anyfiler_docs.csv)")
    ap.add_argument("--extra-docs", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    ret, matched_p = args.events_dir / FP.RETURNS_FILE, args.assign_dir / MATCHED_FILE
    mapped_p, anyf = args.assign_dir / FA.MAPPED_FILE, args.anyfiler_dir / ANYFILER_DOCS
    for p in (ret, matched_p, mapped_p, anyf, CORPUS, FP.cache_path(MP.BENCHMARK)):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("D-182, STEP 1: THE VERIFICATION SHEET (blind: no return, price, prediction, size or label written)")
    csv.field_size_limit(10 ** 8)

    # ---- the population: D-180's events and sizes, reproduced ------------------------------------
    ev = SB.priced_events(ret)
    cal = MP.Calendar(MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes)
    SB.size_events(ev, cal)
    by = Counter(r["size"] for r in ev)
    print(f"  priced events of phase 2 or later: {len(ev):,} (D-180 RESULT: {D180_PRICED:,})")
    print("  by band: " + "; ".join(f"{b} {by[b]:,} (D-180 {D180_BANDS[b]:,})" for b in MS.BAND_NAMES))
    if len(ev) != D180_PRICED or any(by[b] != D180_BANDS[b] for b in MS.BAND_NAMES):
        print("!! DIFFERS from D-180 RESULT: the sheet would not hold D-180's population. Nothing written.")
        return 3
    print("  REPRODUCED: the population is D-180's")
    keep = sorted((r for r in ev if r["size"] != OVER), key=lambda r: r["nct_id"])
    print(f"  on the sheet: {len(keep):,} (every band under $10 billion {sum(by[b] for b in D180_BANDS if b not in (OVER, MS.UNKNOWN)):,}"
          f", size unknown {by[MS.UNKNOWN]:,}); over $10 billion left out {by[OVER]:,}")

    # ---- each event's release ---------------------------------------------------------------------
    matched = {r["nct_id"]: r for r in csv.DictReader(matched_p.open(encoding="utf-8"))}
    mapped = {r["nct_id"]: r for r in csv.DictReader(mapped_p.open(encoding="utf-8"))}
    bad = sorted(r["nct_id"] for r in keep if r["nct_id"] not in matched or r["nct_id"] not in mapped
                 or matched[r["nct_id"]]["filed"] != r["filed"])
    if bad:
        raise SystemExit(f"!! {len(bad)} events lack their matched release, their mapped row, or the same filing "
                         f"date (first {bad[:5]}). Nothing written.")
    docs = read_docs([CORPUS, anyf] + list(args.extra_docs))
    urls = {r["nct_id"]: matched[r["nct_id"]]["document_url"] for r in keep}
    missing = sorted(n for n, u in urls.items() if u not in docs)
    if missing:
        raise SystemExit(f"!! {len(missing)} releases are not in the documents read (first {missing[:5]}). Nothing written.")
    shared = Counter(urls.values())
    cells = trial_cells(set(urls), mapped)
    done = earlier(ROOT / "docs" / "market_reaction")

    rows, cached, pre = [], 0, Counter()
    for r in keep:
        n, url = r["nct_id"], urls[r["nct_id"]]
        cik, lead = docs[url]
        full = full_text(url, lead)
        cached += full is not lead
        head = V.opening(SC.release_head(lead, full))
        ans, srcs = done.get((n, url), ("", ()))
        pre[ans or "none"] += 1
        rows.append(dict(cells[n], key=V.pair_key(n, url), nct_id=n, phase=r["phase"], filed=r["filed"],
                         release_date=r["day0"], filer_is_trial_company=V.YES if cik == int(mapped[n]["cik"]) else V.NO,
                         trials_sharing_release=shared[url], nct_named=V.YES if V.nct_named(full, n) else V.NO,
                         document_url=url, opening=head, result_sentences=" || ".join(V.result_sentences(full, head)),
                         earlier_answer=ans, earlier_source="; ".join(srcs)))
    rows.sort(key=lambda x: x["key"])
    out = args.out_dir / V.SHEET_FILE
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for i, x in enumerate(rows, 1):
            x["row"] = i
            w.writerow(tuple(x.get(c, "") for c in COLUMNS))
    print(f"  full text from the cache for {cached:,} of {len(rows):,} (the rest show the corpus's opening); "
          f"releases shared by two or more trials {sum(1 for x in rows if x['trials_sharing_release'] > 1):,}")
    print("  earlier answers on the same pair: " + "; ".join(f"{k} {v:,}" for k, v in sorted(pre.items())))
    meta = dict(decision="D-182", written=datetime.now().isoformat(timespec="seconds"), rows=len(rows),
                by_band={b: by[b] for b in MS.BAND_NAMES if b != OVER}, sheet_sha256=sha256(out),
                inputs={str(p): sha256(p) for p in (ret, matched_p, mapped_p)},
                rules=dict(spot_n=V.SPOT_N, spot_min_agree=V.SPOT_MIN_AGREE, outcome_min_agree=V.OUTCOME_MIN_AGREE,
                           spot_seed="SHA-256 of the finished answers (services/market_verify.answers_digest)"))
    (args.out_dir / V.SHEET_META).write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"  written: {out.name} ({len(rows):,} rows, SHA-256 {meta['sheet_sha256'][:16]}...) and {V.SHEET_META}")
    print("  next (D-182): the assistant labels every row from the release text only; the owner's blind spot check of "
          f"{V.SPOT_N} rows follows, drawn from the finished answers; the reading runs only after it")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
