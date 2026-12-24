"""D-206 (2026-12-23): how much of the breadth universe Tiingo's free data covers, before any request is spent.

Tiingo's supported-tickers list (one free file, no key: every ticker with its exchange, asset type and first and
last trading day, delisted ones included) against each universe company's ticker and readout years. A ticker
whose dates span several separate listings may have been reused by another company (D-166's guard): flagged,
not trusted. Companies without a ticker (gone since, kept by D-188's rule) need their ticker at the time from
their releases first; counted here, not guessed.

  .venv\\Scripts\\python.exe audit\\tiingo_coverage.py --mapped <market_reaction_reachable_mapped.csv files> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services.report_format import rule  # noqa: E402

URL = "https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip"
CACHE = Path("data") / "market" / "tiingo_supported_tickers.zip"
OUT = "tiingo_coverage.csv"


def parse(blob: bytes) -> dict:
    """{TICKER: [(start, end, exchange, asset type)]} for stocks."""
    z = zipfile.ZipFile(io.BytesIO(blob))
    name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    out = defaultdict(list)
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8")):
        if (r.get("assetType") or "").lower() != "stock" or not r.get("startDate"):
            continue
        try:
            s = date.fromisoformat(r["startDate"][:10])
            e = date.fromisoformat(r["endDate"][:10]) if r.get("endDate") else date.max
        except ValueError:
            continue
        out[r["ticker"].upper()].append((s, e, r.get("exchange", ""), r.get("assetType", "")))
    return out


def cover(listings, lo: date, hi: date) -> str:
    if not listings:
        return "not listed by Tiingo"
    if len(listings) > 1:
        return "several listings (possible reuse: not trusted)"
    s, e, _x, _a = listings[0]
    if s <= lo and e >= hi:
        return "covers the readout years"
    if e < lo or s > hi:
        return "listed outside the readout years"
    return "covers part of them"


def main(fetch=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rule("D-206, TIINGO'S FREE COVERAGE OF THE BREADTH UNIVERSE (the ticker list only; no price request)")
    if not CACHE.exists():
        if fetch is None:
            import requests
            fetch = lambda u: requests.get(u, timeout=120).content  # noqa: E731
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(fetch(URL))
    lists = parse(CACHE.read_bytes())
    print(f"  Tiingo stock tickers: {len(lists):,} ({sum(len(v) for v in lists.values()):,} listings)")
    comp = {}
    for f in args.mapped:
        with f.open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if not r.get("primary_completion"):
                    continue
                d = date.fromisoformat(r["primary_completion"][:10])
                c = comp.setdefault((f.parent.name, r["cik"]), dict(ticker=r["ticker"], group=r["group"], lo=d, hi=d, n=0))
                c["lo"], c["hi"], c["n"] = min(c["lo"], d), max(c["hi"], d), c["n"] + 1
    rows, tally = [], defaultdict(Counter)
    for (run, cik), c in sorted(comp.items()):
        sym = (c["ticker"] or "").split(":")[0].strip().upper()
        lo, hi = date(c["lo"].year - 1, 1, 1), date(min(c["hi"].year + 1, 2026), 1, 1)
        v = "no ticker (gone since): its ticker at the time comes from its releases" if not sym else cover(lists.get(sym, []), lo, hi)
        tally[run][v] += 1
        tally[run + " (trials)"][v] += c["n"]
        rows.append((run, cik, c["group"], sym, c["lo"], c["hi"], c["n"], v))
    for run, t in tally.items():
        print(f"  {run}: " + "; ".join(f"{k} {n:,}" for k, n in t.most_common()))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("run", "cik", "group", "ticker", "first_readout", "last_readout", "trials", "coverage"))
        w.writerows(rows)
    print(f"  written {OUT} ({len(rows):,} companies)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
