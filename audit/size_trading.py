#!/usr/bin/env python3
"""D-178 (2026-12-20): sizing the ways of dividing the trades and the holding lengths, before any
price after the snapshot (2026-10-01) is read and without any trade's return. For each split
(services/market_trading.SPLITS) and each holding length (HOLDS): the edge a market ignoring the
model would leave (on endpoint met's scored test side), the spread of a hold that long (placebo
windows on the trade universe's stocks, every quarter's first day, prices before the snapshot only,
from the cache: no network), and the trades and years a test at 97.5% with 80% power would need at
D-177's pace. It also measures the owner's posting entry: how many stocks were listed when their
trial was posted, and how long the hold from posting to completion runs.

  .venv\\Scripts\\python.exe audit\\size_trading.py --trades-from <a *_trading folder> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_prices as FP  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
import trade_backtest as TB  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
SUBMITTED = output_name("studies", "study_first_submitted_date")
CONFIRMATION_YEARS = (date(2025, 9, 30) - T.SPLIT_DATE).days / 365.25


def cached_series(sym: str, source: str):
    """Closes from the cache only (no network): Yahoo's response, or Tiingo's for symbols it supplied."""
    try:
        if source == FP.YAHOO:
            return MP.parse_chart(FP.cache_path(sym).read_bytes()).closes
        if source == "tiingo":
            return MP.parse_tiingo_prices((FP.SECOND["tiingo"] / f"{sym}.json").read_bytes())
    except (OSError, MP.NoData, ValueError):
        return None
    return None


def before(m: dict, cut: date) -> dict:
    return {d: v for d, v in m.items() if d < cut}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trades-from", type=Path, required=True,
                    help="the *_trading folder holding trading_trades.csv and trading_predictions.csv (D-177)")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    for f in (TB.TRADES_FILE, TB.PREDICTIONS_FILE):
        if not (args.trades_from / f).exists():
            raise I.MissingInput(f"{args.trades_from / f} not found")
    rule("D-178, SIZING THE SPLITS AND THE HOLDS (no trade's return is read; no price after "
         f"{T.FORWARD_FROM})")
    fit = RMR.registration_only_fit()
    print(fit.line)
    met = np.asarray(fit.test_label, dtype=float)
    t_raw = np.asarray(fit.test_prediction, dtype=float)
    t_score = t_raw - np.asarray(fit.test_phase_rate, dtype=float)
    t_q = T.rank_fractions(t_score, fit.test_ids)
    base = float(met.mean())

    trades = list(csv.DictReader((args.trades_from / TB.TRADES_FILE).open(encoding="utf-8")))
    preds = {r["nct_id"]: r for r in csv.DictReader((args.trades_from / TB.PREDICTIONS_FILE).open(encoding="utf-8"))}
    sets = {}
    for v in T.VERSIONS:
        floor = T.MIN_DOLLAR_VOLUME[v]
        sets[v] = [t for t in trades if t["dollar_volume"] and float(t["dollar_volume"]) >= floor]
        per_year = sum(1 for t in sets[v] if t["half"] == T.CONFIRMATION) / CONFIRMATION_YEARS
        print(f"  {v:13s} trade universe (D-177's run): {len(sets[v]):,} trades; about {per_year:.0f} a year from 2022")

    # ---- the spread of each hold ----------------------------------------------------------------------
    rule("1. THE SPREAD OF A HOLD (placebo windows, the same stocks, prices before the snapshot only)")
    xbi = None
    try:
        xbi = MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes
    except (OSError, MP.NoData, ValueError) as e:
        raise SystemExit(f"!! the benchmark {MP.BENCHMARK} is not in the cache ({e}). Nothing concluded.")
    bench = before(xbi, T.FORWARD_FROM)
    cal = MP.Calendar(bench)
    starts = T.quarter_starts(2017, T.FORWARD_FROM - timedelta(days=1))
    series, missing = {}, 0
    for t in trades:
        if t["symbol"] not in series:
            s = cached_series(t["symbol"], t["source"])
            if s is None:
                missing += 1
            series[t["symbol"]] = before(s, T.FORWARD_FROM) if s else None
    dv = {s_: TB.dollar_volume(s_, next(t["source"] for t in trades if t["symbol"] == s_)) for s_ in series}
    print(f"  symbols {len(series):,}; not in the cache {missing:,}")
    spread = {}
    for v in T.VERSIONS:
        syms = sorted({t["symbol"] for t in sets[v] if series.get(t["symbol"])})
        for label, hold in T.HOLDS:
            rs = []
            for s_ in syms:
                for d in starts:
                    lg = T.leg(series[s_], bench, cal, d - timedelta(days=1), None, T.EXIT_FIXED, hold_days=hold)
                    i0 = cal.on_or_after(d)
                    if lg.status == T.OK and i0 is not None:
                        m_ = T.mean_dollar_volume(dv[s_], cal, i0)
                        if m_ is not None and m_ >= T.MIN_DOLLAR_VOLUME[v]:
                            rs.append(lg.r)
            sd = float(np.std(rs, ddof=1)) if len(rs) > 1 else float("nan")
            spread[(v, label)] = T.trade_spread(sd, base)
            print(f"  {v:13s} {label:32s} windows {len(rs):6,}: the stock's own {TB.fmt(sd)} points; with the readout's "
                  f"jump {TB.fmt(spread[(v, label)])}")

    # ---- the posting entry ----------------------------------------------------------------------------
    rule("2. BUYING WHEN THE TRIAL IS POSTED (the owner's idea): listed then, and how long the hold runs")
    reg = {r[I.NCT]: parse_date(r[SUBMITTED]) for r in I.read_rows(FIELDS, (I.NCT, SUBMITTED))}
    for v in T.VERSIONS:
        listed, holds = 0, []
        for t in sets[v]:
            d, s_ = reg.get(t["nct_id"]), series.get(t["symbol"])
            entry = date.fromisoformat(t["entry"])
            if d is None or not s_:
                continue
            holds.append((entry - d).days)
            if min(s_) <= d:
                listed += 1
        holds.sort()
        if holds:
            print(f"  {v:13s} listed when the trial was posted: {listed:,} of {len(sets[v]):,} ({pct(listed, len(sets[v]))}); "
                  f"posting to completion: median {holds[len(holds) // 2] / 365.25:.1f} years, 90th percentile "
                  f"{holds[(9 * len(holds)) // 10] / 365.25:.1f}; the readout comes about 60 days after that")

    # ---- the splits -----------------------------------------------------------------------------------
    rule("3. EACH WAY OF DIVIDING THE TRADES, AT EACH HOLD: the years a test would need at today's pace")
    print("  ceiling: the edge per trade (or per long-short pair) a market ignoring the model would leave; "
          "factor: the variance per trade the split's books carry; years: trades needed / trades a year")
    for v in T.VERSIONS:
        tt = sets[v]
        ids = [t["nct_id"] for t in tt]
        raw = np.array([float(preds[n]["registration_only_prediction"]) for n in ids])
        sc = np.array([float(preds[n]["score"]) for n in ids])
        q = np.array([float(t["q_score"]) for t in tt])
        per_year = sum(1 for t in tt if t["half"] == T.CONFIRMATION) / CONFIRMATION_YEARS
        print(f"\n  {v} ({len(tt):,} trades, about {per_year:.0f} a year)")
        head = "".join(f"{lab[:14]:>16s}" for lab, _h in T.HOLDS)
        print(f"    {'split':62s} {'ceiling':>8s} {'factor':>7s}{head}")
        best = None
        for sp in (s for s in T.SPLITS if s.version == v):
            wl, ws = (T.rule_weights(rl, q, raw, sc) for rl in (sp.long, sp.short))
            twl, tws = (T.rule_weights(rl, t_q, t_raw, t_score) for rl in (sp.long, sp.short))
            ceil = T.split_ceiling(v, twl, tws, met)
            fac = T.variance_factor(v, wl, ws)
            cells = []
            for lab, _h in T.HOLDS:
                need = T.trades_needed(fac, spread[(v, lab)], ceil)
                yrs = need / per_year if per_year and need == need else float("nan")
                cells.append(f"{yrs:16,.0f}" if yrs == yrs else f"{'n/a':>16s}")
                if lab == T.HOLDS[0][0] and yrs == yrs and (best is None or yrs < best[1]):
                    best = (sp.key, yrs)
            name = f"{sp.key} {sp.long}" + (f" / short {sp.short}" if sp.short else "")
            shares = f"long {int((wl > 0).sum())}" + (f", short {int((ws > 0).sum())}" if sp.short else "")
            print(f"    {name[:48]:48s} {shares:>13s} {TB.fmt(ceil):>8s} {fac:7.1f}" + "".join(cells))
        if best:
            print(f"    fewest years, a few days around the readout: {best[0]}, about {best[1]:,.0f} years")
    print("\n  the few-days hold needs each readout's date known beforehand: forward, from a dated calendar of the "
          "companies' guidance (not built); the six-month hold needs only the completion date")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
