#!/usr/bin/env python3
"""D-202 (2026-12-23): stage 1 of the readout-time route, coverage only (services/readout_time.py). For each
event the backtest traded: the company's 8-K and 6-K filings (both corpora) filed at least a week before day 0
that mention the trial, and in them a statement of when results are due, earlier data, or enrolment complete.
Reads from the backtest's events ONLY era, nct_id, from and day0_trading: no score, prediction or return.
The rule fixed before the run (D-202): the timing entry needs at least 591 events at worth (D-199's gate) carrying
a timing notice, since a longer hold adds noise and no signal at the best case; short of that it is CLOSED and no
price is read. Counts are candidates (an upper bound); the statements are written for a labelled sample.
  .venv\\Scripts\\python.exe audit\\coverage_readout_time.py --events-dir <backtest run> --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import readout_time as RT  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

LABELS = ROOT / "docs" / "market_reaction"
SHEETS = {"D-184": LABELS / "verify_sheet_assistant_d184.csv", "3(e)": LABELS / "verify_sheet_assistant_d184.csv",
          "history": LABELS / "verify_sheet_history_assistant.csv", "extension": LABELS / "verify_sheet_extension_assistant.csv"}
CORPORA = (ROOT / "data" / "market" / "readout_corpus.csv", ROOT / "data" / "market" / "readout_corpus_history.csv")
DOCS = ROOT / "data" / "market" / "docs"
EVENT_COLUMNS = ("era", "nct_id", "from", "day0_trading")      # nothing else of the events file is read
HISTORY_ERA, HISTORY_WORTH, NEED = "2009 to 2016", 0.88, 591     # D-199
Q_LINK = "is this release this trial's first main-result announcement? (yes/no)"
_EDGAR = re.compile(r"/edgar/data/0*(\d+)/", re.IGNORECASE)
csv.field_size_limit(10 ** 8)


def read_events(path: Path) -> list:
    with path.open(encoding="utf-8-sig") as fh:
        return [{k: r[k] for k in EVENT_COLUMNS} for r in csv.DictReader(fh)]


def yes_rows() -> dict:
    """{(source, nct): the sheet's yes row} for each sheet the events come from."""
    out = {}
    for src, path in SHEETS.items():
        for r in csv.DictReader(path.open(encoding="utf-8-sig")):
            if r[Q_LINK].strip().lower() == "yes":
                out.setdefault((src, r["nct_id"]), r)
    return out


def ciks(price_dir: Path, size_dir: Path) -> dict:
    """{nct: cik} from priced_queue (history, extension) and D-180's returns file (D-184's events); of the
    returns file only nct_id, look and cik are read."""
    out = {}
    for r in csv.DictReader((price_dir / "priced_queue.csv").open(encoding="utf-8")):
        if r.get("cik", "").strip().isdigit():
            out.setdefault(r["nct_id"], int(r["cik"]))
    with (size_dir / "market_reaction_returns.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            c = (r.get("cik") or "").strip()
            if r.get("look") == "matched" and c.isdigit():
                out.setdefault(r["nct_id"], int(c))
    return out


def corpus_by_cik(paths) -> dict:
    out = defaultdict(dict)
    for p in paths:
        if not p.exists():
            print(f"  note: {p} not found; its documents are not read")
            continue
        for r in csv.DictReader(p.open(encoding="utf-8")):
            c = (r.get("cik") or "").strip()
            if c.isdigit() and r.get("url") and r.get("filed"):
                out[int(c)].setdefault(r["url"], (date.fromisoformat(r["filed"][:10]), r.get("lead") or ""))
    return out


def text_of(url: str, lead: str, docs: Path) -> str:
    path = docs / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
    if path.exists():
        try:
            return MC.clean_text(gzip.decompress(path.read_bytes()))
        except (OSError, EOFError):
            pass
    return lead


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--events-dir", type=Path, required=True, help="the backtest run (backtest_events.csv)")
    ap.add_argument("--price-dir", type=Path, default=ROOT / "probe_results" / "20261222_1723_price_history")
    ap.add_argument("--size-dir", type=Path, default=ROOT / "probe_results" / "20261220_1748_company_size")
    ap.add_argument("--corpus", type=Path, action="append", help="corpus files (default: both corpora)")
    ap.add_argument("--docs", type=Path, default=DOCS)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rule("D-202, STAGE 1: WHAT EACH TRADED TRIAL'S COMPANY FILED BEFORE THE READOUT (coverage only)")
    events = read_events(args.events_dir / "backtest_events.csv")
    yes, cik_of = yes_rows(), ciks(args.price_dir, args.size_dir)
    corpus = corpus_by_cik(args.corpus or CORPORA)
    print(f"  events {len(events):,}; companies in the corpora {len(corpus):,}")
    rows, cand, tally = [], [], defaultdict(Counter)
    leads = defaultdict(list)
    texts = {}
    for e in events:
        era, n, src = e["era"], e["nct_id"], e["from"]
        d0 = date.fromisoformat(e["day0_trading"])
        y = yes.get((src, n))
        t = tally[era]
        t["events"] += 1
        if y is None:
            t["no yes row (a problem)"] += 1
            rows.append({"era": era, "nct_id": n, "from": src, "status": "no yes row"})
            continue
        m = _EDGAR.search(y["document_url"])
        cik = int(m.group(1)) if m else cik_of.get(n)
        if cik is None:
            t["no CIK"] += 1
            rows.append({"era": era, "nct_id": n, "from": src, "status": "no CIK"})
            continue
        docs = [(f, u, l) for u, (f, l) in corpus.get(cik, {}).items() if (d0 - f).days >= RT.MIN_LEAD_DAYS]
        t["CIK found"] += 1
        if docs:
            t["a filing a week or more before"] += 1
        full = []
        for f, u, l in docs:
            if u not in texts:
                texts[u] = text_of(u, l, args.docs)
            full.append((f, u, texts[u]))
        terms = RT.trial_terms(n, y.get("acronym", ""), y.get("drug_names", ""), y.get("study_codes", ""))
        found = RT.earliest(full, d0, terms)
        row = {"era": era, "nct_id": n, "from": src, "status": "scanned", "cik": cik, "filings_before": len(docs)}
        for k in RT.KINDS:
            if k in found:
                f, u, s = found[k]
                t[k] += 1
                row[k] = f"{f.isoformat()} ({(d0 - f).days} days)"
                if k == RT.KIND_TIMING:
                    leads[era].append((d0 - f).days)
                    cand.append({"era": era, "nct_id": n, "filed": f.isoformat(), "days_before_day0": (d0 - f).days,
                                 "url": u, "statement": s[:400], "is this a notice of when THIS trial's results are due? (yes/no)": ""})
        rows.append(row)
    cols = ["era", "nct_id", "from", "status", "cik", "filings_before", *RT.KINDS]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "coverage_by_event.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols, lineterminator="\r\n"); w.writeheader(); w.writerows(rows)
    with (args.out_dir / "timing_candidates.csv").open("w", newline="", encoding="utf-8") as fh:
        cc = ["era", "nct_id", "filed", "days_before_day0", "url", "statement",
              "is this a notice of when THIS trial's results are due? (yes/no)"]
        w = csv.DictWriter(fh, cc, lineterminator="\r\n"); w.writeheader()
        w.writerows(sorted(cand, key=lambda r: (r["era"], r["nct_id"])))
    rule("1. COVERAGE BY ERA (candidates: an upper bound)")
    for era in sorted(tally):
        t = tally[era]
        q = RT.quartiles(leads[era])
        print(f"  {era}: events {t['events']:,}; CIK found {t['CIK found']:,}; a filing a week or more before "
              f"{t['a filing a week or more before']:,}")
        for k in RT.KINDS:
            print(f"    {k}: {t[k]:,}" + (f"  (days before day 0: quartiles {q[0]}, {q[1]}, {q[2]})" if k == RT.KIND_TIMING and q else ""))
        for k in ("no CIK", "no yes row (a problem)"):
            if t[k]:
                print(f"    {k}: {t[k]:,}")
    rule("2. THE TIMING ENTRY'S RULE (fixed before the run, D-202)")
    have = {era: tally[era][RT.KIND_TIMING] for era in tally}
    wv = RT.worth(have, HISTORY_ERA, HISTORY_WORTH)
    print(f"  events with a timing notice, at worth: {wv:.1f} against {NEED} (D-199's best case at no added noise)")
    print("  " + ("goes to its priced sizing (placebo noise at the measured leads), still before any return"
                  if wv >= NEED else "CLOSED: even at no added noise it cannot reach the best case; no price is read"))
    bad = sum(t["no yes row (a problem)"] for t in tally.values())
    print(f"\n  written: coverage_by_event.csv ({len(rows):,}), timing_candidates.csv ({len(cand):,})")
    if bad:
        print(f"!! {bad:,} events without their sheet's yes row: the sheets and the backtest disagree. Nothing concluded.")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
