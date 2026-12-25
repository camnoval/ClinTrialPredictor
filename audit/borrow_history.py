"""D-213 (2026-12-24, the owner: "interactive brokers is free so we're going with that"): R5's trades with the borrow fees
Interactive Brokers actually charged, from its historical FEE_RATE data (about 3 years back), instead of D-210's assumed 50%.
Pre-registered here before any fee is read:
  - the trades: R5's 2022-25 and 2026 trades (D-210's confirmation_trades.csv), entry the first trading day after the filing
    date, exit after the trade's own days held; a trade is COVERED when IB gives a fee on its entry day (5 days back at most)
  - EXECUTABLE: the entry-day fee is at most 100% a year (services/borrow.FEE_CAP); IB keeps no history of shares to lend,
    so availability is NOT tested (the live log records it from now on)
  - net with real fees: gross less 1% a round trip less each calendar day's fee / 360 (IBKR's convention)
  - R5 HOLDS ON REAL FEES when at least MIN_TRADES executable trades are covered, their mean net is above 0 and its 95%
    interval (companies resampled) lies above 0; with fewer, the result is DESCRIPTIVE ONLY
Survivorship: IB's history leaves out delisted stocks, which are often R5's best trades; the uncovered trades are counted
and their gross mean shown beside, so the direction of that bias is visible. A symbol's IB contract is used only when IB's
company name matches the filer's (market_prices.same_company, failing closed).

Needs TWS or IB Gateway running with its API enabled (read-only is enough) and ib_async installed in the project .venv
(then scripts\\lock_env.py --write, so the gate's environment lock knows it). Fees are cached in data\\live\\borrow_hist.

  .venv\\Scripts\\python.exe audit\\borrow_history.py --trades <confirmation_trades.csv> --tickers <universe_tickers.csv>
      --census <price_cache_census.csv> --out-dir <run folder> [--port 7497]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import borrow as BW  # noqa: E402
from trial_pos.services import edgar_live as EL  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

MIN_TRADES = 30
# D-213 RESULT: IB's historical FEE_RATE is a FRACTION (0.301 = 30.1% a year), while the public short-stock file is in
# percent; the owner's comparison of 63 symbols on 2026-12-24 put the two about 100 apart. The first run read fractions as
# percent and understated every fee 100 times; fees are now converted on every read (the cache keeps IB's raw values).
IB_SCALE = 100.0
CACHE = ROOT / "data" / "live" / "borrow_hist"
PACE = 11.0                      # IB: at most 60 historical requests in 10 minutes


class IBFees:
    """IB's daily FEE_RATE history for a symbol, with IB's company name; cached a symbol a file."""

    def __init__(self, host: str, port: int, client_id: int):
        self.where, self.ib, self.last = (host, port, client_id), None, 0.0

    def _connect(self):
        """Only when a fee is not cached: a rerun on the cache needs neither TWS nor ib_async."""
        if self.ib is not None:
            return
        host, port, client_id = self.where
        try:
            from ib_async import IB
        except ImportError:
            raise SystemExit("!! ib_async is not installed: .venv\\Scripts\\python.exe -m pip install ib_async, then "
                             ".venv\\Scripts\\python.exe scripts\\lock_env.py --write --note \"D-213: ib_async\"")
        self.ib = IB()
        try:
            self.ib.connect(host, port, clientId=client_id, readonly=True, timeout=20)
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"!! could not reach TWS / IB Gateway at {host}:{port} ({type(e).__name__}): start it, log in, enable "
                             "the API (Configure > API > Settings: Enable ActiveX and Socket Clients), and check the port")

    def get(self, symbol: str) -> tuple:
        """({date: fee in % a year}, IB's long name) or ({}, why). IB's raw fractions are kept in the cache, converted here."""
        CACHE.mkdir(parents=True, exist_ok=True)
        path = CACHE / f"{''.join(c if c.isalnum() else '_' for c in symbol)}.json"
        if path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            return {date.fromisoformat(k): v * IB_SCALE for k, v in d["fees"].items()}, d.get("name") or d.get("why", "")
        self._connect()
        from ib_async import Stock
        c = Stock(symbol, "SMART", "USD")
        det = self.ib.reqContractDetails(c)
        if not det:
            path.write_text(json.dumps(dict(fees={}, name="", why="IB knows no such stock (delisted?)")), encoding="utf-8")
            return {}, "IB knows no such stock (delisted?)"
        name = det[0].longName or ""
        wait = PACE - (time.monotonic() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.monotonic()
        bars = self.ib.reqHistoricalData(det[0].contract, endDateTime="", durationStr="3 Y", barSizeSetting="1 day",
                                         whatToShow="FEE_RATE", useRTH=True, formatDate=1)
        fees = {}
        for b in bars or []:
            d = b.date if isinstance(b.date, date) else b.date.date()
            if b.close is not None and b.close == b.close:
                fees[d] = float(b.close)
        path.write_text(json.dumps(dict(fees={k.isoformat(): v for k, v in fees.items()}, name=name)), encoding="utf-8")
        return {k: v * IB_SCALE for k, v in fees.items()}, name


def symbols(tickers, census) -> tuple:
    """({(cik, year): symbol}, {cik: symbol from the census}, {cik: SEC name})."""
    year_sym, cur, names = {}, {}, {}
    for f in tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and not r.get("why"):
                    year_sym[(int(r["cik"]), int(r["year"]))] = r["symbol"]
                    if r.get("sec_name"):
                        names[int(r["cik"])] = r["sec_name"]
    if census and Path(census).exists():
        with Path(census).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and r.get("cik", "").isdigit():
                    cur.setdefault(int(r["cik"]), r["symbol"])
                    if r.get("sec_name"):
                        names.setdefault(int(r["cik"]), r["sec_name"])
    return year_sym, cur, names


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


def main(fees_factory=IBFees) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trades", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--census", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7497)
    ap.add_argument("--client-id", type=int, default=213)
    args = ap.parse_args()
    from trial_pos.services import market_prices as MP
    banner("D-213: R5 ON THE BORROW FEES IBKR CHARGED (historical FEE_RATE; pre-registered)")
    with args.trades.open(encoding="utf-8-sig", newline="") as h:
        trades = [r for r in csv.DictReader(h) if r["rule"] == "R5"]
    year_sym, cur, names = symbols(args.tickers, args.census)
    src = fees_factory(args.host, args.port, args.client_id)
    rows, why = [], defaultdict(int)
    for t in trades:
        cik, d0, days, g = int(t["cik"]), date.fromisoformat(t["day0"]), int(t["days"]), float(t["gross"])
        entry = EL.next_trading(d0)
        exit_ = EL.next_trading(entry, days)
        sym = year_sym.get((cik, d0.year)) or year_sym.get((cik, d0.year - 1)) or cur.get(cik)
        row = dict(look=t["look"], cik=cik, day0=d0, entry=entry, exit=exit_, gross=g, symbol=sym or "", fee=None, cost=None)
        if not sym:
            why["no symbol"] += 1
        else:
            fees, name = src.get(MP.yahoo_symbol(sym).replace("-", " "))
            if not fees:
                why[f"no IB fee history ({name})" if name and not fees else "no IB fee history"] += 1
            elif names.get(cik) and not MP.same_company(name, names[cik]):
                why["IB's company is another (refused)"] += 1
            else:
                row["fee"] = BW.fee_on(fees, entry)
                row["cost"] = BW.accrued(fees, entry, exit_) if row["fee"] is not None else None
                why["covered" if row["fee"] is not None else "no fee on the entry day (before IB's history)"] += 1
        rows.append(row)
    print(f"  R5 trades {len(trades)}: " + "; ".join(f"{k} {v}" for k, v in sorted(why.items())))
    cov = [r for r in rows if r["fee"] is not None and r["cost"] is not None]
    unc = [r for r in rows if not (r["fee"] is not None and r["cost"] is not None)]
    fees = np.array([r["fee"] for r in cov]) if cov else np.array([])
    if len(fees):
        print(f"  entry-day fees (covered {len(cov)}): median {np.median(fees):.1f}%, 75th {np.quantile(fees, 0.75):.1f}%, "
              f"90th {np.quantile(fees, 0.9):.1f}%; over 50%: {np.mean(fees > 50):.0%}; over 100%: {np.mean(fees > 100):.0%}")
    ex = [r for r in cov if r["fee"] <= BW.FEE_CAP]
    nx = [r for r in cov if r["fee"] > BW.FEE_CAP]
    g = lambda rs: float(np.mean([r["gross"] for r in rs])) if rs else float("nan")          # noqa: E731
    print(f"  gross before costs: executable {fmt(g(ex))} ({len(ex)}); not executable {fmt(g(nx))} ({len(nx)}); uncovered "
          f"{fmt(g(unc))} ({len(unc)}: delisted or before IB's history, the survivorship side)")
    out = dict(trades=len(trades), covered=len(cov), executable=len(ex), why=dict(why))
    if ex:
        net = np.array([r["gross"] - FR.ROUND_TRIP - r["cost"] for r in ex])
        lo, hi = FPS.cluster_interval(net, [r["cik"] for r in ex])
        assumed = np.array([r["gross"] - FR.ROUND_TRIP - FR.BORROW * (r["exit"] - r["entry"]).days / 360 for r in ex])
        print(f"  executable trades, net of 1% and the fees charged: {fmt(net.mean())} [{fmt(lo)}, {fmt(hi)}], median {fmt(np.median(net))};"
              f" at the assumed 50%: {fmt(assumed.mean())}; mean fee paid over the hold {fmt(np.mean([r['cost'] for r in ex]))}")
        by = defaultdict(list)
        for x, r in zip(net, ex):
            by[r["entry"].year].append(x)
        print("    each year: " + "; ".join(f"{y} {fmt(np.mean(v))} ({len(v)})" for y, v in sorted(by.items())))
        holds = len(ex) >= MIN_TRADES and net.mean() > 0 and lo > 0
        verdict = ("HOLDS ON REAL FEES" if holds else "DOES NOT HOLD ON REAL FEES") if len(ex) >= MIN_TRADES else \
            f"DESCRIPTIVE ONLY ({len(ex)} executable trades, under {MIN_TRADES})"
        print(f"\n  PRE-REGISTERED: R5 {verdict}")
        out.update(net=float(net.mean()), lo=lo, hi=hi, assumed=float(assumed.mean()), verdict=verdict)
    else:
        print("\n  PRE-REGISTERED: no executable trade is covered: nothing to judge")
        out["verdict"] = "no executable trade covered"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "borrow_history.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    with (args.out_dir / "borrow_history_trades.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]) if rows else ["cik"])
        w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
