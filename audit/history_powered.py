"""D-212 (2026-12-24): the POWERED 2009-16 test of D-210's frozen rules. D-211's history test had 18 R5 trades (44 of 516
filings had a dated ticker): too few to judge, and its result (DOES NOT HOLD) stays on the record. This test dates the other
filers' tickers from their own registration statements, prices them, and SIZES before it reads any return.

  1. each 2009-16 S-1/F-1 filer's symbol: D-197's dated symbol if it has one, else the symbol the filing itself gives for
     the company's listed common stock (services/stated_symbol.py; the filing's first 400 kB, cached in data\\sec\\reg_heads)
  2. its prices: the caches, else Yahoo, else Tiingo (TIINGO_TOKEN); a vendor's series is used only when the vendor's
     company name matches the filer's (market_prices.same_company, failing closed) and it trades by the filing date
  3. the GATE: R5's trades counted from dates and prices up to day 0 only; under MIN_TRADES the test does NOT run
  4. at MIN_TRADES or more, pre-registered: R5 HOLDS when its placebo p is under 0.05 and its mean after 1% and 50% borrow is
     above 0 (Holm over the six beside); then the three hedges (services/hedges.py) on the same trades, 2009 included
Prices are read to 2017-04-30 only.

  .venv\\Scripts\\python.exe audit\\history_powered.py --mapped <2017-25 mapped> <2009-16 mapped> --census <census>
      --tickers <universe_tickers.csv> --contact you@example.com --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import confirm_financing as CF  # noqa: E402
import financing_paths as FPA  # noqa: E402
import hedge_study as HS  # noqa: E402
import history_financing as HF  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services import hedges as HG  # noqa: E402
from trial_pos.services import sec_events as SE  # noqa: E402
from trial_pos.services import stated_symbol as SS  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

MIN_TRADES = 50
HEAD_BYTES = 400_000
HEADS = ROOT / "data" / "sec" / "reg_heads"
CUT = date.fromisoformat(HF.PRICES_TO)


class Sec:
    def __init__(self, contact: str):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"trial_pos market-reaction research {contact}", "Accept-Encoding": "gzip"})

    def head(self, cik: int, accession: str) -> str:
        """The filing's first HEAD_BYTES (cached); '' when SEC has none."""
        HEADS.mkdir(parents=True, exist_ok=True)
        path = HEADS / f"{accession}.txt"
        if path.exists():
            return path.read_text(encoding="latin-1")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}.txt"
        for wait in (0, 2, 10, 30):
            time.sleep(0.15 + wait)
            try:
                r = self.s.get(url, timeout=60, stream=True)
            except Exception:  # noqa: BLE001
                continue
            if r.status_code == 404:
                path.write_text("", encoding="latin-1")
                return ""
            if r.status_code != 200:
                continue
            buf = b""
            for chunk in r.iter_content(65536):
                buf += chunk
                if len(buf) >= HEAD_BYTES:
                    break
            r.close()
            text = buf.decode("latin-1")
            path.write_text(text, encoding="latin-1")
            return text
        raise SystemExit(f"!! SEC refused {url} after every wait. Stopped; the cache keeps what was read, so a rerun resumes.")


class Vendors:
    """Bars for a symbol, with the vendor's company name for the guard. Every cached copy is considered and the one that
    covers the filing date wins (the earliest start first: a cache of 2015 on cannot price a 2012 filing; D-212's fix);
    the network (Yahoo, then Tiingo) only when no cached copy covers it, and never with offline=True."""

    def __init__(self, offline: bool = False, caches=None):
        if caches is None:
            import price_cache_census as PCC
            caches = list(PCC.caches())
        self.caches, self.offline, self.q, self.memo = caches, offline, None, {}

    def _queue(self):
        if self.q is None:
            import price_history_queue as PQ
            self.q = PQ.Prices(os.environ.get("TIINGO_TOKEN", "").strip())
        return self.q

    @staticmethod
    def _name(kind: str, path: Path, body: bytes, sym: str) -> str:
        from trial_pos.services import market_prices as MP
        try:
            if kind == "y":
                m = (json.loads(body)["chart"]["result"][0].get("meta") or {})
                return m.get("longName") or m.get("shortName") or ""
            meta = path.with_name(f"{sym}.meta.json")
            return MP.parse_tiingo_meta(meta.read_bytes())[0] or "" if meta.exists() else ""
        except (ValueError, KeyError, TypeError, IndexError, OSError, MP.NoData):
            return ""

    def _cached(self, sym: str) -> list:
        if sym not in self.memo:
            out = []
            for lab, kind, pf in self.caches:
                path = Path(pf(sym))
                try:
                    body = path.read_bytes()
                except OSError:
                    continue
                bars = FPS.ohlcv_yahoo(body) if kind == "y" else FPS.ohlcv_tiingo(body)
                if bars:
                    out.append((min(bars), bars, self._name(kind, path, body, sym), f"cache {lab}"))
            self.memo[sym] = sorted(out, key=lambda c: c[0])
        return self.memo[sym]

    def get(self, sym: str, day0: date) -> tuple:
        """(bars, vendor name, source) covering day0, or ({}, '', why not)."""
        from trial_pos.services import market_prices as MP
        covers = lambda bars: any(d <= day0 and (day0 - d).days <= 5 for d in bars)          # noqa: E731
        for _first, bars, name, src in self._cached(sym):
            if covers(bars):
                return bars, name, src
        if self.offline:
            return {}, "", "not in the caches (offline)"
        q = self._queue()
        rec = q.record(sym, "yahoo")
        if rec:
            bars = FPS.ohlcv_yahoo(q.y.body(MP.yahoo_symbol(sym)))
            if bars and covers(bars):
                return bars, rec.name, "yahoo (fetched)"
        if q.t is not None:
            rec = q.record(sym, "tiingo")
            if rec:
                b = q.t.tiingo_prices(sym)
                bars = FPS.ohlcv_tiingo(b) if isinstance(b, (bytes, bytearray)) else {}
                if bars and covers(bars):
                    return bars, rec.name, "tiingo (fetched)"
        return {}, "", "no vendor covers the filing date" + ("" if q.t is not None else " (no TIINGO_TOKEN: Tiingo not asked)")


def main(sec_factory=Sec, vendor_factory=Vendors) -> int:  # noqa: C901
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--contact", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--offline", action="store_true", help="prices from the caches only: no Yahoo or Tiingo request")
    args = ap.parse_args()
    from trial_pos.services import market_prices as MP
    banner("D-212: THE POWERED 2009-16 TEST OF THE FROZEN D-210 RULES (sized first; prices to 2017-04-30)")
    print(f"  rules digest {FR.digest()}; the gate: {MIN_TRADES} R5 trades")
    comp = defaultdict(list)
    for m in args.mapped:
        for c, ds in FPA.read_mapped(m).items():
            comp[c] += ds
    rows = HF.index_rows()
    ev = HF.events_from(rows, set(comp))
    acc = {(r.cik, r.filed, r.form): (r.accession, r.company) for r in rows if r.form in ("S-1", "F-1")}
    pricing, fin = defaultdict(list), defaultdict(list)
    for r in ev:
        fin[r["cik"]].append(r["day0"])
        if r["kind"] != "SHELF":
            pricing[r["cik"]].append(r["day0"])
    for v in list(pricing.values()) + list(fin.values()):
        v.sort()
    dated = {}
    for f in args.tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and not r.get("why"):
                    dated[(int(r["cik"]), int(r["year"]))] = r["symbol"]
    first, last = date.fromisoformat(HF.FIRST), date.fromisoformat(HF.LAST)
    s1 = [r for r in ev if r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1") and first <= r["day0"] <= last
          and FPA.member_known(comp.get(r["cik"], []), r["day0"], HF.MEMBER_FROM)]
    print(f"  2009-16 S-1/F-1 events of companies in the universe on the day: {len(s1)}")
    sec = sec_factory(args.contact)
    vend = vendor_factory(args.offline)
    print("  prices: " + ("the caches ONLY (offline): no Yahoo or Tiingo request" if args.offline else
                          "the caches first, the network only for what they lack"))
    sym_of, why = {}, defaultdict(int)
    xbi_all = None
    for r in s1:
        key = (r["cik"], r["day0"].year)
        a = acc.get((r["cik"], r["day0"], r["detail"]))
        name = a[1] if a else ""
        sym = dated.get(key)
        src = "dated"
        if not sym:
            sym = SS.own_symbol(sec.head(r["cik"], a[0])) if a else None
            src = "stated"
        if not sym:
            why["no symbol (dated or stated)"] += 1
            continue
        bars, vname, how = vend.get(sym, r["day0"])
        if not bars:
            why[f"no prices: {how}"] += 1
            continue
        if src == "stated" and not vname:
            why["no vendor name to check against the filer (refused)"] += 1
            continue
        if src == "stated" and not MP.same_company(vname, name):
            why["the vendor's name is another company's (refused)"] += 1
            continue
        sym_of[key] = (sym, bars)
        why[f"priced ({src} symbol; {how})"] += 1
    print("  symbols and prices: " + "; ".join(f"{k} {v}" for k, v in sorted(why.items())))
    bars_fn = lambda cik, year: ("history", sym_of[(cik, year)][1]) if (cik, year) in sym_of else None   # noqa: E731
    _b, _o, xbi_all, _c = FPA.price_sources(args.census, args.tickers)
    rows_p = CF.prepare(ev, comp, pricing, fin, bars_fn, xbi_all, HF.FIRST, HF.LAST, HF.PRICES_TO, np.random.default_rng(20261227),
                        HF.MEMBER_FROM)
    r5 = next(r for r in FR.RULES if r.name == "R5")
    n_r5 = 0
    for r in rows_p:
        e = r["e"][r5.mode]
        if e and r["prior"] is not None and r["prior"] > r5.prior_floor and (e[0] + r5.hold < len(r["px"].days) or r["px"].ended):
            n_r5 += 1
    print(f"  THE GATE: R5 trades possible {n_r5} (dates and prices up to day 0 only); needs {MIN_TRADES}")
    out = dict(gate=n_r5, min_trades=MIN_TRADES, powered=n_r5 >= MIN_TRADES, symbols=dict(why))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if n_r5 < MIN_TRADES:
        lacking = sum(v for k, v in why.items() if k.startswith("no prices"))
        print(f"  NOT POWERED: {n_r5} R5 trades. No return was read; D-211's result stands alone."
              + (f" {lacking} filings lack cached prices: run without --offline to ask Yahoo, then Tiingo, for them." if args.offline and lacking else ""))
        (args.out_dir / "history_powered.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        return 0
    res = CF.look("POWERED HISTORY 2009-16: the six frozen rules (Holm over six at 2.5%; R5's pre-registered test)", rows_p,
                  FR.RULES, xbi_all, HF.FIRST, HF.LAST, HF.PRICES_TO, FR.ALPHA, True)
    p5 = res.get("R5", {})
    holds = bool(p5.get("p", 1.0) < HF.R5_ALPHA and p5.get("net", -1.0) > 0)
    print(f"\n  PRE-REGISTERED: R5 {'HOLDS' if holds else 'DOES NOT HOLD'} in 2009-16 (p {p5.get('p', float('nan')):.3f}, "
          f"net {p5.get('net', float('nan')) * 100:+.1f}% on {p5.get('n', 0)} trades)")
    iwc = {k: v for k, v in HS.iwc_closes().items() if k <= CUT}
    legs = HS.r5_legs(rows_p, {k: v for k, v in xbi_all.items() if k <= CUT}, iwc)
    print(f"\n  R5's hedges on the same {len(legs)} trades (gross, before costs):")
    for h in HG.NAMES:
        s = HS.summary(legs, h)
        print(f"    {h}: mean {HS.fmt(s['mean'])} [{HS.fmt(s['lo'])}, {HS.fmt(s['hi'])}], sd {HS.fmt(s['sd'])}, worst {HS.fmt(s['worst'])}; "
              + "; ".join(f"{y} {HS.fmt(x)}" for y, x in s["years"].items()))
    out.update(r5_holds=holds, rules={n: {k: v for k, v in r.items() if k not in ("draws", "trades")} for n, r in res.items()})
    (args.out_dir / "history_powered.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
