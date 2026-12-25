"""D-211 (2026-12-24, the owner: "we can paper trade even further back as well if needed"): D-210's six FROZEN rules on 2009-16,
a period no financing study has read. Pre-registered here before it runs: R5 HOLDS in 2009-16 when its placebo p is under
0.05 (one-sided) and its mean trade after 1% and 50% borrow is above 0; Holm over the six at 2.5% is printed beside.

The same machinery as the confirmation (audit/confirm_financing.py), with three history settings: filings 2009-01-01 to
2016-12-31 from SEC's form indexes on disk (the same 7-day rule over shelf filings as D-208); the universe as it stood that
day from BOTH mapped files (a mapped phase 2+ trial completed between 2009-01-01 and the filing date); and only DATED
symbols (universe_tickers.csv's company-year symbol, D-197's chain; no current-ticker fallback, so no reused ticker).
Prices are read to 2017-04-30 only.

  .venv\\Scripts\\python.exe audit\\history_financing.py --mapped <2017-25 mapped> <2009-16 mapped> --census <census>
      --tickers <universe_tickers.csv> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import confirm_financing as CF  # noqa: E402
import financing_paths as FPA  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services import sec_events as SE  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

FIRST, LAST, PRICES_TO = "2009-01-01", "2016-12-31", "2017-04-30"
MEMBER_FROM = date(2009, 1, 1)
R5_ALPHA = 0.05


def index_rows(first=(2008, 4), last=(2017, 1)) -> list:
    from trial_pos.services import sec_filings as SEC
    out, missing = [], []
    for y, q in SEC.quarters(first, last):
        path = next((ROOT / SEC.index_local(y, q, n) for n in SEC.INDEX_NAMES if (ROOT / SEC.index_local(y, q, n)).exists()), None)
        if path is None:
            missing.append(f"{y}Q{q}")
            continue
        out += SE.parse_index(SEC.decode_index(path.read_bytes()).splitlines(), SE.SHELF | SE.OFFERING)[0]
    if missing:
        print(f"  note: form indexes not on disk for {', '.join(missing)}")
    return out


def events_from(rows, ciks) -> list:
    """D-208's company-level events from index rows: SHELF and the offerings, one a company and kind within 7 days."""
    fil = SE.filings(rows, ciks, lambda c, d: False)
    kept = SE.dedupe(fil, key=lambda f: (f.cik, "SHELF" if f.kind == "SHELF" else "FIN"), day=lambda f: f.day0)
    return [dict(kind=f.kind, cik=f.cik, day0=f.day0, detail=f.detail, period="history") for f in kept]


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    banner("D-211: THE FROZEN D-210 RULES ON 2009-16 (out of sample; pre-registered; prices to 2017-04-30)")
    print(f"  rules digest {FR.digest()}")
    comp = defaultdict(list)
    for m in args.mapped:
        for c, ds in FPA.read_mapped(m).items():
            comp[c] += ds
    ev = events_from(index_rows(), set(comp))
    pricing, fin = defaultdict(list), defaultdict(list)
    for r in ev:
        fin[r["cik"]].append(r["day0"])
        if r["kind"] != "SHELF":
            pricing[r["cik"]].append(r["day0"])
    for v in list(pricing.values()) + list(fin.values()):
        v.sort()
    dated = set()
    for f in args.tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            dated |= {(int(r["cik"]), int(r["year"])) for r in csv.DictReader(h) if r.get("symbol") and not r.get("why")}
    bars, _o, xbi, _c = FPA.price_sources(args.census, args.tickers)
    strict = lambda cik, year: bars(cik, year) if (cik, year) in dated else None          # noqa: E731
    s1 = [r for r in ev if r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1") and date.fromisoformat(FIRST) <= r["day0"] <= date.fromisoformat(LAST)]
    print(f"  companies {len(comp)}; S-1/F-1 events 2009-16 {len(s1)}; of those with a dated symbol that year "
          f"{sum((r['cik'], r['day0'].year) in dated for r in s1)}")
    rows = CF.prepare(ev, comp, pricing, fin, strict, xbi, FIRST, LAST, PRICES_TO, np.random.default_rng(20261226), MEMBER_FROM)
    print(f"  in the universe on the day and priced: {len(rows)}")
    res = CF.look("HISTORY 2009-16: the six frozen rules (Holm over six at 2.5% beside the pre-registered R5 test)", rows, FR.RULES,
                  xbi, FIRST, LAST, PRICES_TO, FR.ALPHA, True)
    r5 = res.get("R5", {})
    holds = bool(r5.get("n", 0) >= 5 and r5.get("p", 1.0) < R5_ALPHA and r5.get("net", -1.0) > 0)
    print(f"\n  PRE-REGISTERED: R5 {'HOLDS' if holds else 'DOES NOT HOLD'} in 2009-16 (p {r5.get('p', float('nan')):.3f}, "
          f"net {r5.get('net', float('nan')) * 100:+.1f}% on {r5.get('n', 0)} trades)")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "history.json").write_text(json.dumps(dict(r5_holds=holds, rules={n: {k: v for k, v in r.items()
                                                    if k not in ("draws", "trades")} for n, r in res.items()}), indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
