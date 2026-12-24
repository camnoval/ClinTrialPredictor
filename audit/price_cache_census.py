"""D-206 (2026-12-23): what the price caches already hold for the breadth universe, before any new request.

For each universe company: its candidate symbols (the universe's ticker, plus every symbol earlier runs dated
to it: priced_queue.csv's and the 2017-25 events' symbol and source, D-166/D-197) looked up in every cache
(Yahoo and Tiingo, 2015-on and 2008-on), and the span each cached series covers against the company's readout
years (a year either side). Tiingo's own record (name, first and last day) is printed beside, as D-197 checks.
Reads only the dates of the cached series: no return is computed. Writes price_cache_census.csv and
to_fetch.csv (companies not covered, with their candidates).

  .venv\\Scripts\\python.exe audit\\price_cache_census.py --mapped <mapped files> --symbols-from <run folders> --out-dir <run folder>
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
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fetch_prices as FP  # noqa: E402
import price_history_queue as PQ  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

SYMBOL_FILES = ("priced_queue.csv", "market_reaction_returns.csv", "universe_tickers.csv")   # only cik, symbol, source are read
FULL, PART, NONE, NO_SYMBOL = "covered", "partly covered", "not cached", "no symbol known"


def caches():
    """(label, kind, path of a symbol's file)."""
    return (("yahoo 2015-", "y", lambda s: FP.cache_path(MP.yahoo_symbol(s))),
            ("tiingo 2015-", "t", lambda s: FP.SECOND["tiingo"] / f"{s}.json"),
            ("yahoo 2008-", "y", lambda s: PQ.PRICES_2008 / FP.cache_path(MP.yahoo_symbol(s)).name),
            ("tiingo 2008-", "t", lambda s: PQ.TIINGO_2008 / f"{s}.json"))


def span(kind, path):
    try:
        b = path.read_bytes()
        closes = MP.parse_chart(b).closes if kind == "y" else MP.parse_tiingo_prices(b)
    except (OSError, ValueError, KeyError, MP.NoData):
        return None
    days = sorted(d for d, c in closes.items() if c)
    return (days[0], days[-1], len(days)) if days else None


def coverage(sp, lo: date, last_readout: date) -> str:
    """Covered: the series starts by a year before the first readout and runs past the last one (a company
    that delisted after its last readout is covered: the position closes with it). Partly: any overlap."""
    first, last, _n = sp
    if first <= lo and last > last_readout:
        return FULL
    if last >= lo and first <= last_readout:
        return PART
    return NONE


def tiingo_name(path):
    m = path.with_name(path.stem + ".meta.json")
    try:
        return json.loads(m.read_text(encoding="utf-8")).get("name", "")
    except (OSError, ValueError):
        return ""


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--symbols-from", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rule("D-206, THE PRICE CACHES AGAINST THE BREADTH UNIVERSE (dates of cached series only; nothing fetched)")
    cand = defaultdict(set)
    for d in args.symbols_from:
        for name in SYMBOL_FILES:
            f = d / name
            if not f.exists():
                continue
            with f.open(encoding="utf-8-sig", newline="") as h:
                for r in csv.DictReader(h):
                    c, s = (r.get("cik") or "").strip(), (r.get("symbol") or "").strip().upper()
                    if c.isdigit() and s:
                        cand[str(int(c))].add(s)
    print(f"  symbols dated by earlier runs: {sum(len(v) for v in cand.values()):,} for {len(cand):,} companies")
    comp = {}
    for f in args.mapped:
        era = f.parent.name
        with f.open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if not r.get("primary_completion") or not (r.get("cik") or "").strip().isdigit():
                    continue
                dd = date.fromisoformat(r["primary_completion"][:10])
                k = (era, str(int(r["cik"])))
                c = comp.setdefault(k, dict(group=r["group"], tick=(r.get("ticker") or "").split(":")[0].strip().upper(), lo=dd, hi=dd, n=0))
                c["lo"], c["hi"], c["n"] = min(c["lo"], dd), max(c["hi"], dd), c["n"] + 1
    rows, fetch, tally = [], [], defaultdict(Counter)
    cache_hits = Counter()
    for (era, cik), c in sorted(comp.items()):
        syms = sorted(({c["tick"]} if c["tick"] else set()) | cand.get(cik, set()))
        lo, hi = date(c["lo"].year - 1, 1, 1), date(min(c["hi"].year + 1, 2026), 12, 31)
        best, bestv = None, NO_SYMBOL if not syms else NONE
        for s in syms:
            for label, kind, pathf in caches():
                sp = span(kind, pathf(s))
                if sp is None:
                    continue
                cache_hits[label] += 1
                v = coverage(sp, lo, c["hi"])
                rank = {FULL: 0, PART: 1, NONE: 2}[v]
                if best is None or rank < best[0] or (rank == best[0] and sp[2] > best[3][2]):
                    best = (rank, s, label, sp, tiingo_name(pathf(s)) if kind == "t" else "")
                    bestv = v
        tally[era][bestv] += 1
        tally[era + ", trials"][bestv] += c["n"]
        tally[era + ", trials by group " + c["group"]][bestv] += c["n"]
        if best:
            _r, s, label, sp, nm = best
            rows.append((era, cik, c["group"], c["n"], c["lo"], c["hi"], s, label, sp[0], sp[1], nm, bestv))
        else:
            rows.append((era, cik, c["group"], c["n"], c["lo"], c["hi"], "", "", "", "", "", bestv))
        if bestv != FULL:
            fetch.append((era, cik, c["group"], c["n"], c["lo"], c["hi"], " ".join(syms), bestv))
    print("  series found in each cache: " + "; ".join(f"{k} {v:,}" for k, v in sorted(cache_hits.items())))
    for k in sorted(tally):
        print(f"  {k}: " + "; ".join(f"{v} {n:,}" for v, n in tally[k].most_common()))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "price_cache_census.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("era_run", "cik", "group", "trials", "first_readout", "last_readout", "symbol", "cache", "series_first",
                    "series_last", "tiingo_name", "coverage"))
        w.writerows(rows)
    with (args.out_dir / "to_fetch.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("era_run", "cik", "group", "trials", "first_readout", "last_readout", "candidate_symbols", "coverage"))
        w.writerows(fetch)
    print(f"  written price_cache_census.csv ({len(rows):,} companies) and to_fetch.csv ({len(fetch):,})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
