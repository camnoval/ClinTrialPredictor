#!/usr/bin/env python3
"""D-180 (2026-12-20): SEC's company facts (XBRL, free) for every company with a priced readout event in
this run's market_reaction_returns.csv, cached in data\\market\\companyfacts\\ and pinned by SHA-256
(companyfacts.manifest.jsonl). A positive control first: Vertex's facts must parse to share counts,
else the run stops (exit 2). At most 5 requests a second (SEC's fair-access limit is 10); the contact
email goes in the User-Agent only (D-142), never into a file.

  .venv\\Scripts\\python.exe audit\\fetch_company_facts.py --run-dir <run folder> --contact you@yourdomain
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fetch_prices as FP  # noqa: E402
import find_announcements as FA  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

CACHE = ROOT / "data" / "market" / "companyfacts"
MANIFEST = ROOT / "data" / "market" / "companyfacts.manifest.jsonl"
MIN_INTERVAL = 0.2
BACKOFF = (5, 15, 60, 120, 300)
TIMEOUT = 60
CONTROL_CIK = 875320            # Vertex Pharmaceuticals: listed and XBRL-reporting throughout
USER_AGENT = "trial_pos market-reaction research"


def cache_path(cik: int) -> Path:
    return CACHE / f"CIK{cik:010d}.json"


class Facts:
    def __init__(self, contact: str):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"{USER_AGENT} {contact}", "Accept-Encoding": "gzip"})
        self.last, self.fetched, self.cached = 0.0, 0, 0
        CACHE.mkdir(parents=True, exist_ok=True)

    def body(self, cik: int) -> bytes:
        import requests
        path = cache_path(cik)
        if path.exists():
            self.cached += 1
            return path.read_bytes()
        soft, net = list(BACKOFF), list(FA.NETWORK_WAITS)
        while True:
            gap = time.monotonic() - self.last
            if gap < MIN_INTERVAL:
                time.sleep(MIN_INTERVAL - gap)
            self.last = time.monotonic()
            try:
                r = self.s.get(MS.COMPANY_FACTS_URL.format(cik=cik), timeout=TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if not net:
                    raise SystemExit(f"!! data.sec.gov stayed unreachable ({type(e).__name__}). Stopped; the cache "
                                     "keeps what was fetched, so a rerun resumes.")
                time.sleep(net.pop(0))
                continue
            if r.status_code == 404:
                content = json.dumps({"cik": cik, "nofacts": True, "http": 404}).encode()   # SEC's own answer
            elif r.status_code == 200:
                try:
                    MS.parse_facts(r.content, MS.CONCEPTS[0], "shares")
                except MS.NoFacts:
                    pass
                except ValueError:
                    if soft:
                        time.sleep(soft.pop(0))
                        continue
                    raise SystemExit(f"!! data.sec.gov answered a page that is not company facts for CIK {cik}. "
                                     "Stopped; a rerun resumes.")
                content = r.content
            elif r.status_code in (429, 500, 502, 503, 504) and soft:
                time.sleep(soft.pop(0))
                continue
            else:
                head = " ".join(r.content[:300].decode("utf-8", "replace").split())[:200]
                raise SystemExit(f"!! data.sec.gov answered HTTP {r.status_code} for CIK {cik}: {head}. Stopped; "
                                 "the cache keeps what was fetched, so a rerun resumes.")
            tmp = path.with_suffix(".partial")
            tmp.write_bytes(content)
            tmp.replace(path)
            with MANIFEST.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"cik": cik, "file": path.name, "bytes": len(content),
                                     "sha256": hashlib.sha256(content).hexdigest(), "http": r.status_code,
                                     "fetched": datetime.now().isoformat(timespec="seconds")}) + "\n")
            self.fetched += 1
            if self.fetched % 50 == 0:
                print(f"    ... {self.fetched:,} fetched, {self.cached:,} from the cache", flush=True)
            return content


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, default=None)
    ap.add_argument("--ciks-from", type=Path, nargs="*", default=None,
                    help="D-206: CSV files with a cik column (the breadth universe); instead of --run-dir's priced events")
    ap.add_argument("--contact", default="")
    args = ap.parse_args()
    why = S.contact_problem(args.contact)
    if why:
        sys.exit(f"!! --contact: {why}. SEC asks for a contact email in the User-Agent.")
    if args.ciks_from:
        for fp_ in args.ciks_from:
            if not fp_.exists():
                raise I.MissingInput(f"{fp_} not found")
    elif args.run_dir is None or not (args.run_dir / FP.RETURNS_FILE).exists():
        raise I.MissingInput("--run-dir with market_reaction_returns.csv, or --ciks-from")
    rule("D-180, SEC COMPANY FACTS (shares outstanding and public float, for each company with a priced event)")
    if args.ciks_from:
        ciks = sorted({int(r["cik"]) for fp_ in args.ciks_from for r in csv.DictReader(fp_.open(encoding="utf-8-sig"))
                       if (r.get("cik") or "").strip().isdigit()})
    else:
        ret = args.run_dir / FP.RETURNS_FILE
        ciks = sorted({int(r["cik"]) for r in csv.DictReader(ret.open(encoding="utf-8")) if r["status"] == FP.OK
                       and r["cik"].strip().isdigit()})
    f = Facts(args.contact.strip())
    try:
        ctl = MS.shares(f.body(CONTROL_CIK))
    except (MS.NoFacts, ValueError) as e:
        ctl, why = [], str(e)
    if not ctl:
        print(f"  positive control CIK {CONTROL_CIK} (Vertex): no share counts. Stopped before the companies.")
        return 2
    print(f"  positive control CIK {CONTROL_CIK} (Vertex): {len(ctl):,} share counts, {ctl[0].end} to {ctl[-1].end}")
    have, none = 0, 0
    for cik in ciks:
        try:
            got = bool(MS.shares(f.body(cik)))
        except MS.NoFacts:
            got = False
        have, none = have + got, none + (not got)
    print(f"  companies {len(ciks):,}: with share counts {have:,}, without {none:,}; fetched {f.fetched:,}, "
          f"from the cache {f.cached:,}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing fetched.")
