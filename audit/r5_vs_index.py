"""D-214 (2026-12-24, the owner: "how would this ~16% compare to like the s&p and other etfs? is it better historically to just
keep it in there or is this useful"; then "yes do it"): R5 as it would have been traded in 2024-26, beside the S&P 500 (SPY,
dividends in) and XBI on the same days. A description of what happened, not a test.

R5's book: the 2022-25 and 2026 R5 trades (D-210's confirmation rows) with an IBKR fee on the entry day (D-213's run) of at
most 100% (the rest skipped, as live); each day charged that stock's own IBKR fee then (the history cached by D-213, a
fraction converted to %); equity / 10 a position, never above 10% of the 20-day median dollar volume, none under $2,000; an
XBI hedge of equal value; 1% a round trip; cash earns nothing (conservative). Then each one's yearly return, volatility,
Sharpe (no risk-free rate), worst drawdown; the correlation of daily returns; mixes rebalanced daily (90/10, 80/20 SPY/R5).

  .venv\\Scripts\\python.exe audit\\r5_vs_index.py --events <D-208 registry_events.csv> --mapped <mapped> --census <census>
      --tickers <tickers> --borrow <a *_borrow_history run folder> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import borrow_history as BH  # noqa: E402
import confirm_financing as CF  # noqa: E402
import financing_paths as FPA  # noqa: E402
from trial_pos.services import borrow as BW  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

START, END = date(2024, 1, 2), date(2026, 12, 15)
EQUITIES = (100_000.0, 250_000.0)
MIXES = (0.9, 0.8)
R5 = next(r for r in FR.RULES if r.name == "R5")


def spy_closes() -> dict:
    import fetch_prices as FP
    import price_history_queue as PQ
    from trial_pos.services import market_prices as MP
    return MP.parse_chart(FP.Yahoo(PQ.PRICES_2008, PQ.START).body("SPY")).closes


def stats(curve: np.ndarray, days) -> dict:
    r = curve[1:] / curve[:-1] - 1
    yrs = (days[-1] - days[0]).days / 365.25
    peak = np.maximum.accumulate(curve)
    by = {}
    for y in sorted({d.year for d in days}):
        ix = [i for i, d in enumerate(days) if d.year == y]
        by[y] = float(curve[ix[-1]] / curve[max(ix[0] - 1, 0)] - 1)
    return dict(annual=float((curve[-1] / curve[0]) ** (1 / yrs) - 1), vol=float(r.std() * math.sqrt(252)),
                sharpe=float(r.mean() / r.std() * math.sqrt(252)) if r.std() > 0 else float("nan"),
                max_dd=float((curve / peak - 1).min()), years=by, total=float(curve[-1] / curve[0] - 1))


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


def main(spy_loader=spy_closes, fees_factory=BH.IBFees) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--borrow", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    banner("D-214: R5 AS TRADED IN 2024-26 (IBKR's real fees, the 100% cap) BESIDE THE S&P 500 AND XBI")
    events = FPA.read_events(args.events)
    comp = FPA.read_mapped(args.mapped)
    pricing, fin = defaultdict(list), defaultdict(list)
    for r in events:
        if r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER"):
            fin[r["cik"]].append(r["day0"])
        if r["kind"] in ("FINANCING_PRE", "FINANCING_OTHER"):
            pricing[r["cik"]].append(r["day0"])
    bars, _o, xbi, _c = FPA.price_sources(args.census, args.tickers)
    with (args.borrow / "borrow_history_trades.csv").open(encoding="utf-8-sig", newline="") as h:
        bt = {(int(r["cik"]), r["day0"]): r for r in csv.DictReader(h)}
    src = fees_factory("127.0.0.1", 1, 1)                               # the cache only: no connection is made
    rows = []
    for first, last, to in ((FR.CONFIRM_FIRST, FR.CONFIRM_LAST, FR.CONFIRM_PRICES_TO), (FR.FORWARD_FIRST, FR.FORWARD_LAST, FR.FORWARD_PRICES_TO)):
        rows += CF.prepare(events, comp, pricing, fin, bars, xbi, first, last, to, np.random.default_rng(1))
    cal = sorted(d for d in xbi if START <= d <= END)
    cix = {d: i for i, d in enumerate(cal)}
    trades, why = [], defaultdict(int)
    for g, n, r, how, e in CF.trades(R5, rows):
        b = bt.get((r["cik"], r["day0"].isoformat()))
        if not b or b.get("fee") in ("", None):
            why["no IBKR fee on the entry day (not traded here)"] += 1
            continue
        if float(b["fee"]) > BW.FEE_CAP:
            why["fee over 100%: skipped, as live"] += 1
            continue
        series, _name = src.get(b["symbol"].replace("-", " "))
        p, (i0, s0, b0) = r["px"], e
        if p.days[i0] not in cix:
            why["entry outside the 2024-26 calendar"] += 1
            continue
        j = min(i0 + n, len(p.days) - 1)
        ds = p.days[i0:j + 1]
        fees = [BW.fee_on(series, d) if series else None for d in ds]
        fees = [f if f is not None else float(b["fee"]) for f in fees]
        trades.append(dict(start=cix[p.days[i0]], stock=np.concatenate([[s0], p.close[i0 + 1:j + 1]]),
                           bench=np.concatenate([[b0], p.bench[i0 + 1:j + 1]]), sign=-1, vanished=how == "vanished",
                           cap=FR.ADV_SHARE * (r["adv"] or 0.0), fees=fees, gaps=[0] + [(b_ - a).days for a, b_ in zip(ds, ds[1:])]))
        why["traded"] += 1
    print("  R5 trades: " + "; ".join(f"{k} {v}" for k, v in sorted(why.items())))
    spy = spy_loader()
    from trial_pos.services import hedges as HG
    days = [d for d in cal if HG.at_or_before(spy, d, 3)]
    sp = np.array([HG.at_or_before(spy, d, 3) for d in days])
    xb = np.array([xbi[d] for d in days])
    out = dict(trades=dict(why))
    print(f"\n  {'':<34}{'a year':>9}{'volatility':>12}{'Sharpe':>8}{'worst drawdown':>16}{'2024-26 in all':>16}  each year")
    lines = {}
    spy_s, xbi_s = stats(sp, days), stats(xb, days)
    for eq in EQUITIES:
        bk = FPS.book(trades, cal, slots=FR.SLOTS, borrow=FR.BORROW, round_trip=FR.ROUND_TRIP, equity0=eq, min_position=FR.MIN_POSITION)
        curve = np.array([1.0] + list(bk.curve))
        cd = {d: curve[i + 1] for i, d in enumerate(cal)}
        c = np.array([cd[d] for d in days])
        lines[f"R5 book ${eq:,.0f}"] = (stats(c, days), c)
        dep = FPS.deployed(trades, cal, FR.SLOTS, eq)
        out[f"r5_{int(eq)}"] = dict(stats(c, days), taken=bk.taken, skipped=bk.skipped, deployed=dep)
    lines["S&P 500 (SPY)"] = (spy_s, sp)
    lines["XBI (biotech)"] = (xbi_s, xb)
    r5c = lines[f"R5 book ${EQUITIES[0]:,.0f}"][1]
    for w in MIXES:
        rr = w * (sp[1:] / sp[:-1] - 1) + (1 - w) * (r5c[1:] / r5c[:-1] - 1)
        m = np.concatenate([[1.0], np.cumprod(1 + rr)])
        lines[f"{w:.0%} SPY + {1 - w:.0%} R5"] = (stats(m, days), m)
    for name, (s, _c) in lines.items():
        print(f"  {name:<34}{fmt(s['annual']):>9}{fmt(s['vol']):>12}{s['sharpe']:>8.2f}{fmt(s['max_dd']):>16}{fmt(s['total']):>16}  "
              + "; ".join(f"{y} {fmt(v)}" for y, v in s["years"].items()))
        out[name] = s
    rd = lambda c: c[1:] / c[:-1] - 1                                    # noqa: E731
    corr_spy = float(np.corrcoef(rd(r5c), rd(sp))[0, 1])
    corr_xbi = float(np.corrcoef(rd(r5c), rd(xb))[0, 1])
    print(f"\n  correlation of daily returns: R5 with the S&P 500 {corr_spy:+.2f}; R5 with XBI {corr_xbi:+.2f} (0: unrelated)")
    for eq in EQUITIES:
        o = out[f"r5_{int(eq)}"]
        print(f"  R5 at ${eq:,.0f}: trades taken {o['taken']}, skipped {o['skipped']} (book full or under the $2,000 minimum); "
              f"dollars at work ${o['deployed']:,.0f} on average")
    print("  (R5's cash earns nothing here; a broker pays some interest on short proceeds and idle cash, so this is conservative."
          " Taxes are not counted: short-sale gains are generally short-term.)")
    out.update(corr_spy=corr_spy, corr_xbi=corr_xbi)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "r5_vs_index.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
