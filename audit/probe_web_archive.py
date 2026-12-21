#!/usr/bin/env python3
"""D-168 (2026-12-18): the web archive probe (services/market_anyfiler.py, part 2). A measurement
of a route, not a build: for D-167's 50 recall trials, does the Internet Archive's CDX index hold a
newswire release of the sponsor in the trial's window, with a readout-like address? Three wires
(Business Wire, GlobeNewswire, PR Newswire). One request a second at most; every answer cached in
data\\market\\cdx; a failed or slow request is recorded and the probe moves on (it never stops
the night's run). Hard time limit: PROBE_MINUTES.

  .venv\\Scripts\\python.exe audit\\probe_web_archive.py --run-dir <a *_market_linking folder> --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402
from trial_pos.services import market_anyfiler as AF  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

CACHE = ROOT / "data" / "market" / "cdx"
RECALL = ROOT / "docs" / "market_reaction" / "linking_recall_assistant.csv"
TICKERS = ROOT / MR.LOCAL_DIR / MR.TICKER_FILE
OUT_FILE = "web_archive_probe.csv"
MIN_INTERVAL = 1.0
TIMEOUT = 90
PROBE_MINUTES = 150
USER_AGENT = "trial_pos market-reaction research (probe of archived press-release addresses)"


def company_names(path: Path) -> dict:
    """{cik: name} from SEC's pinned ticker file (fields cik, name, ticker, exchange)."""
    if not path.exists():
        return {}
    doc = json.loads(path.read_bytes())
    f = doc.get("fields") or []
    if "cik" not in f or "name" not in f:
        return {}
    ci, ni = f.index("cik"), f.index("name")
    return {int(r[ci]): str(r[ni]) for r in doc.get("data") or [] if r and r[ci] is not None}


def main() -> int:
    import requests
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    if not RECALL.exists() or not (args.run_dir / FA.MAPPED_FILE).exists():
        raise I.MissingInput(f"{RECALL} or the mapped trials not found")
    rule("THE WEB ARCHIVE PROBE (D-168: a measurement of the newswire route; the Internet Archive's CDX index)")
    mapped = {r["nct_id"]: r for r in csv.DictReader((args.run_dir / FA.MAPPED_FILE).open(encoding="utf-8"))}
    names = company_names(TICKERS)
    rec = [x for x in csv.DictReader(RECALL.open(encoding="utf-8")) if x["nct_id"] in mapped]
    first_by = {"exists outside the list": 0, "in the list": 1, "unsure": 2, "none found": 3}
    rec.sort(key=lambda x: (first_by.get(x["answer"], 4), int(x["row"])))   # the informative rows first
    CACHE.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    last, t0, out, status = 0.0, time.monotonic(), [], Counter()
    for x in rec:
        m = mapped[x["nct_id"]]
        name = names.get(int(m["cik"] or 0), "") or m.get("basis", "")
        word = AF.slug_word(name)
        pc = parse_date(m["primary_completion"])
        first, last_d = MR.search_window(pc)          # the corpus's window: fewer months to ask about
        if not word:
            out.append((x["row"], x["nct_id"], x["answer"], name, "", "", "no name word", 0, 0, ""))
            continue
        for wire, pattern, dated in AF.WIRES:
            found, readout, first_hit, errs = 0, 0, "", 0
            prefixes = ([pattern.format(y=y, m=mo) for y, mo in AF.months(first, last_d)] if dated
                        else [pattern])
            for prefix in prefixes:
                if (time.monotonic() - t0) / 60 > PROBE_MINUTES:
                    break
                params = AF.cdx_params(prefix, word, None if dated else first, None if dated else last_d)
                key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest() + ".json"
                path = CACHE / key
                body = None
                if path.exists():
                    body = path.read_bytes()
                else:
                    gap = time.monotonic() - last
                    if gap < MIN_INTERVAL:
                        time.sleep(MIN_INTERVAL - gap)
                    last = time.monotonic()
                    try:
                        r = s.get(AF.CDX_URL, params=params, timeout=TIMEOUT)
                        status[f"HTTP {r.status_code}"] += 1
                        if r.status_code == 200:
                            AF.parse_cdx(r.content)          # raises on an error page: never cached
                            path.write_bytes(r.content)
                            body = r.content
                        else:
                            errs += 1
                    except (requests.exceptions.RequestException, ValueError) as e:
                        status[type(e).__name__] += 1
                        errs += 1
                if body is None:
                    continue
                for ts, addr in AF.parse_cdx(body):
                    d = AF.address_date(addr) if dated else None
                    if dated and d is not None and not (first <= d <= last_d):
                        continue
                    found += 1
                    if AF.readout_slug(addr):
                        readout += 1
                        if not first_hit:
                            first_hit = f"{d or ts[:8]} {addr}"
            out.append((x["row"], x["nct_id"], x["answer"], name, word, wire, "ok" if not errs else f"{errs} failed",
                        found, readout, first_hit[:300]))
        if (time.monotonic() - t0) / 60 > PROBE_MINUTES:
            print(f"  stopped at the time limit ({PROBE_MINUTES} min)")
            break
    with (args.out_dir / OUT_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row", "nct_id", "recall_answer", "company", "address_word", "wire", "requests",
                    "addresses_in_window", "readout_like", "first_readout_like"))
        w.writerows(out)
    print("  requests: " + "; ".join(f"{k} {v:,}" for k, v in status.most_common()) + f"; {(time.monotonic() - t0) / 60:.0f} min")
    for wire, _p, _d in AF.WIRES:
        rows = [o for o in out if o[5] == wire]
        print(f"  {wire:14s} trials probed {len(rows):2d}; with readout-like addresses {sum(1 for o in rows if o[8]):2d}; "
              f"with any address {sum(1 for o in rows if o[7]):2d}; with failed requests {sum(1 for o in rows if o[6] != 'ok'):2d}")
    by = Counter()
    for o in out:
        if o[8]:
            by[o[2]] += 1
    print("  readout-like addresses by D-167's recall answer (rows x wires): " + "; ".join(f"{k} {v}" for k, v in by.items()))
    print(f"  written to {OUT_FILE}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
