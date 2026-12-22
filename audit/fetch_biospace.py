#!/usr/bin/env python3
"""D-172 (2026-12-20): BioSpace readout releases for our sponsors (services/market_biospace.py).
The sitemaps (cached by D-171's probe) give every address; the strict readout test, a sponsor's
unique name word and that sponsor's trial windows select the pages; each selected page is fetched
once (one a second, cached in data\\market\\news_sitemaps\\biospace, robots.txt honoured) and its
headline, body and publication date written in the corpus's columns to data\\market\\biospace_docs.csv,
the article's text also to data\\market\\docs (so the scorer and step 3 read it like any document).
No label is read; nothing is matched to a trial here.

  .venv\\Scripts\\python.exe audit\\fetch_biospace.py --assign-dir <a *_market_assign folder> --contact you@example.com
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_readout_corpus as BC  # noqa: E402
import find_announcements as FA  # noqa: E402
import probe_news_sites as PN  # noqa: E402
from trial_pos.services import market_anyfiler as AF  # noqa: E402
from trial_pos.services import market_biospace as BS  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_newsites as NS  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

HOME = "https://www.biospace.com"
OUT = ROOT / "data" / "market" / "biospace_docs.csv"
DOCS = ROOT / "data" / "market" / "docs"
PROGRESS_EVERY = 500


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--assign-dir", type=Path, required=True, help="a *_market_assign folder (its copy of the mapped trials)")
    ap.add_argument("--contact", required=True)
    ap.add_argument("--out", type=Path, default=OUT, help="D-188: where the releases are written")
    ap.add_argument("--first-year", type=int, default=NS.FIRST_YEAR)
    ap.add_argument("--last-year", type=int, default=NS.LAST_YEAR)
    args = ap.parse_args()
    out = Path(args.out)
    if out.resolve() == OUT.resolve() and args.first_year < NS.FIRST_YEAR:
        sys.exit(f"!! years from {args.first_year} would replace the 2017 to 2025 BioSpace file {OUT.relative_to(ROOT)}: "
                 "give --out (D-188). Nothing written.")
    mapped_p = args.assign_dir / FA.MAPPED_FILE
    if not mapped_p.exists():
        raise I.MissingInput(f"{mapped_p} not found")
    rule("BIOSPACE READOUT RELEASES (D-172: strict readout slugs, one sponsor named, inside its trials' windows)")
    names = PN.company_names(PN.TICKERS)
    rows_m = list(csv.DictReader(mapped_p.open(encoding="utf-8")))
    sec_names = {}
    if any(r.get("basis") == MR.NO_TICKER_BASIS for r in rows_m):
        # D-188: a company without a current ticker is named by SEC's CIK list (every name it filed under),
        # never by the mapped file's basis text
        idx, _m = LS.cik_index(ROOT)
        sec_names = {int(c): v for c, v in idx.names.items()}       # the list's CIKs are zero-padded text
    words_by_cik, windows = defaultdict(set), defaultdict(list)
    for r in rows_m:
        if not r["cik"] or not r["primary_completion"]:
            continue
        cik = int(r["cik"])
        if r.get("basis") == MR.NO_TICKER_BASIS:
            for nm in (names.get(cik, ""),) + tuple(sec_names.get(cik, ())):
                words_by_cik[cik] |= MP.name_words(nm)
        else:
            nm = names.get(cik, "") or r.get("basis", "")
            words_by_cik[cik] |= MP.name_words(nm)
        windows[cik].append(AF.wide_window(parse_date(r["primary_completion"])))
    words = BS.unique_words(words_by_cik)
    print(f"  sponsors {len(words_by_cik):,}; unique name words {len(words):,}")

    site = PN.Site("BioSpace", HOME, args.contact.strip())
    rb = site.get(HOME + "/robots.txt")
    site.robots = rb.decode("utf-8", "replace") if rb else ""
    queue, seen, addresses = (NS.robots_sitemaps(site.robots) or [HOME + "/sitemap.xml"]), set(), []
    while queue:
        u = queue.pop(0)
        if u in seen or NS.disallowed(site.robots, urlparse(u).path or "/"):
            continue
        seen.add(u)
        raw = site.get(u)
        if raw is None:
            continue
        index, locs = NS.parse_sitemap(NS.body_text(raw))
        if index:
            queue += [loc for loc, lm in locs if NS.in_years(loc, lm, args.first_year, args.last_year) and loc not in seen]
        else:
            addresses += locs
    print(f"  sitemaps read {len(seen):,}; addresses {len(addresses):,}; requests: "
          + "; ".join(f"{k} {v}" for k, v in site.status.most_common()))

    picked, why = [], Counter()
    for loc, lm in addresses:
        s = NS.slug(loc)
        d = NS.article_date(loc, lm)
        if d is None or not (args.first_year <= d.year <= args.last_year):
            why[f"outside {args.first_year} to {args.last_year}"] += 1
            continue
        if not BS.readout_slug(s):
            why["not a readout slug"] += 1
            continue
        cik = BS.company_of(s, words)
        if cik is None:
            why["no single sponsor named"] += 1
            continue
        if not BS.in_any_window(d, windows[cik]):
            why["outside the sponsor's trial windows"] += 1
            continue
        if NS.disallowed(site.robots, urlparse(loc).path or "/"):
            why["refused by robots.txt"] += 1
            continue
        picked.append((loc, d, cik, s))
    print(f"  selected {len(picked):,}; left out: " + "; ".join(f"{k} {v:,}" for k, v in why.most_common()))

    DOCS.mkdir(parents=True, exist_ok=True)
    rows, kinds, t0 = [], Counter(), time.monotonic()
    for i, (loc, d, cik, s) in enumerate(sorted(set(picked), key=lambda x: (x[1], x[0])), 1):
        raw = site.get(loc)
        if raw is None:
            kinds["not fetched"] += 1
            continue
        page = raw.decode("utf-8", "replace")
        head, body = BS.article(page, s)
        text = head + ". " + MC.clean_text(body.encode("utf-8"))
        when = BS.published(page) or d
        (DOCS / (hashlib.sha256(loc.encode()).hexdigest() + ".gz")).write_bytes(
            gzip.compress((head + ". " + body).encode("utf-8")))
        lead = MC.lead(text)
        kd = MC.kind(s + ".htm", lead)
        kinds[kd] += 1
        rows.append((cik, "", s, when.isoformat(), "BioSpace", kd, len(raw), loc, lead))
        if i % PROGRESS_EVERY == 0:
            print(f"    {time.strftime('%H:%M:%S')} pages {i:,} of {len(picked):,}; {(time.monotonic() - t0) / 60:.0f} min", flush=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(BC.CORPUS_COLUMNS)
        w.writerows(rows)
    by_year = Counter(r[3][:4] for r in rows)
    print(f"  written {out}: {len(rows):,} releases (" + "; ".join(f"{k} {v:,}" for k, v in kinds.most_common())
          + "); by year " + ", ".join(f"{y}: {by_year[y]:,}" for y in sorted(by_year)))
    print("  requests: " + "; ".join(f"{k} {v}" for k, v in site.status.most_common()))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
