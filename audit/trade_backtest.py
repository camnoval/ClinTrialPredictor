#!/usr/bin/env python3
"""D-177 (2026-12-20): the trading test of the frozen registration-only endpoint met model (D-176):
ten strategies for a retail and an institutional investor, sized, chosen on the earlier half and
confirmed once on the later half by services/market_trading.py's rules (fixed before any price was
read). Report-only; the backtest is indicative, the forward freeze (Part 4) is the verdict.

Order: the model refitted and reproduced; the universe (small sponsors' isolated phase 2 or later
trials with an actual primary completion); the predictions written and hashed BEFORE any price is
read; prices (Yahoo, then Tiingo under D-166's checks) with volume; the trades; the sizing; the
backtest; the luck line; the choice and the verdict.

  .venv\\Scripts\\python.exe audit\\trade_backtest.py --mapped-from <folder> --assign-from <folder> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_prices as FP  # noqa: E402
import find_announcements as FA  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reading as RD  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

PREDICTIONS_FILE = "trading_predictions.csv"
TRADES_FILE = "trading_trades.csv"
LINK_ASSIGNED = "link_assigned.csv"
STOPPED = {"TERMINATED", "SUSPENDED", "WITHDRAWN"}    # a stop date is itself news: read beside
ROUTES = ("match", "us")                               # OTC ADRs have no announcement days (D-159)
SMALL = "small"
NO_SYMBOL, NO_PRICES, OTHER_CO, THIN = ("no symbol", "no price data (Yahoo nor a second source)",
                                        "symbol now another company's", "under the liquidity floor")


def fmt(v: float, pts: bool = True) -> str:
    if v != v:
        return "n/a"
    return f"{100 * v:+.1f}" if pts else f"{v:+.3f}"


def iv(t: tuple) -> str:
    return f"[{fmt(t[0])}, {fmt(t[1])}]"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dollar_volume(sym: str, source: str) -> dict:
    """{date: dollar volume} from the cached response the closes came from; {} when none."""
    try:
        if source == FP.YAHOO:
            return MP.parse_chart_dollar_volume(FP.cache_path(sym).read_bytes())
        if source == "tiingo":
            return MP.parse_tiingo_dollar_volume((FP.SECOND["tiingo"] / f"{sym}.json").read_bytes())
    except (OSError, MP.NoData, ValueError, KeyError, IndexError):
        return {}
    return {}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped-from", type=Path, required=True,
                    help="the folder holding market_reaction_reachable_mapped.csv (step 1, widened)")
    ap.add_argument("--assign-from", type=Path, required=True,
                    help="the folder holding link_assigned.csv (the scorer's pairs: readout dates, for exits only)")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    tiingo_token = os.environ.get("TIINGO_TOKEN", "").strip()     # D-166: never an argument
    for p in (args.mapped_from / FA.MAPPED_FILE, args.assign_from / LINK_ASSIGNED, FA.AACT_LABELS):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")

    rule("D-177, THE TRADING TEST (D-176: the model frozen; rules fixed before any price was read; report-only)")
    fit = RMR.registration_only_fit()
    print(fit.line)
    test_label = np.asarray(fit.test_label, dtype=float)
    print(f"  scored test side for the sizing: {len(fit.test_ids):,} trials, met {test_label.mean():.1%}")

    # ---- the universe ----------------------------------------------------------------------------------
    rule("1. THE UNIVERSE (small sponsors, US route, phase 2 or later, actual primary completion; isolated)")
    mapped = list(csv.DictReader((args.mapped_from / FA.MAPPED_FILE).open(encoding="utf-8")))
    ids_all = {r["nct_id"] for r in mapped}
    aact = {r[I.NCT]: r for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase", "overall_status")) if r[I.NCT] in ids_all}
    feats = {r[I.NCT]: r for r in I.read_rows(fit.features_path, (I.NCT,)) if r[I.NCT] in ids_all}
    later = lambda n: FP.phase_group((aact.get(n) or {}).get("phase", "")) == FP.LATER     # noqa: E731
    by_cik = defaultdict(list)
    for r in mapped:
        d = parse_date(r["primary_completion"])
        if r["route"] in ROUTES and d is not None and later(r["nct_id"]):
            by_cik[r["cik"]].append((r["nct_id"], d))
    out = Counter()
    uni = []
    for r in sorted(mapped, key=lambda x: x["nct_id"]):
        n, d = r["nct_id"], parse_date(r["primary_completion"])
        why = ("not small" if r["group"] != SMALL else "not a US route" if r["route"] not in ROUTES
               else "no ticker" if not r["ticker"] else "phase 1 or none" if not later(n)
               else "no completion date" if d is None else "no features row" if n not in feats
               else "another phase 2+ trial of the company within 180 days"
               if not T.isolated(r["cik"], d, n, by_cik) else "")
        if why:
            out[why] += 1
        else:
            uni.append(r)
    print(f"  mapped trials {len(mapped):,}; in the universe {len(uni):,}; out, by first reason: "
          + "; ".join(f"{k} {v:,}" for k, v in out.most_common()))
    stopped = {r["nct_id"] for r in uni if (aact[r["nct_id"]].get("overall_status") or "").upper() in STOPPED}
    print(f"  companies {len(set(r['cik'] for r in uni)):,}; stopped early (terminated, suspended or withdrawn: "
          f"read beside) {len(stopped):,}")

    # ---- the predictions, frozen before any price -----------------------------------------------------
    rule("2. THE PREDICTIONS (written and hashed before any price is read)")
    ids = [r["nct_id"] for r in uni]
    rows = [feats[n] for n in ids]
    pred = np.asarray(fit.predict(rows), dtype=float)
    prate = np.asarray(fit.phase_rate(rows), dtype=float)
    score = pred - prate
    ppath = args.out_dir / PREDICTIONS_FILE
    with ppath.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "registration_only_prediction", "training_phase_rate", "score"))
        for n, a, b, c in zip(ids, pred, prate, score):
            w.writerow((n, f"{a:.6f}", f"{b:.6f}", f"{c:.6f}"))
    print(f"  {PREDICTIONS_FILE}: {len(ids):,} trials; SHA-256 {sha256(ppath)}")
    q_score, q_raw = T.rank_fractions(score, ids), T.rank_fractions(pred, ids)
    t_pred = np.asarray(fit.test_prediction, dtype=float)
    t_score = t_pred - np.asarray(fit.test_phase_rate, dtype=float)
    tq = {T.RANK_SCORE: T.rank_fractions(t_score, fit.test_ids), T.RANK_RAW: T.rank_fractions(t_pred, fit.test_ids)}

    # ---- readout dates, for the exit only -------------------------------------------------------------
    readout = {}
    for r in csv.DictReader((args.assign_from / LINK_ASSIGNED).open(encoding="utf-8")):
        try:
            prob, d = float(r["probability"]), date.fromisoformat(r["filed"])
        except (KeyError, ValueError):
            continue
        if prob >= T.READOUT_MIN_PROBABILITY and r["nct_id"] in feats:
            readout[r["nct_id"]] = min(d, readout.get(r["nct_id"], d))
    print(f"  readout dates (the scorer's pairs at {T.READOUT_MIN_PROBABILITY} or more, earliest; exits only): "
          f"{sum(1 for n in ids if n in readout):,} of {len(ids):,}")

    # ---- prices -----------------------------------------------------------------------------------------
    rule("3. PRICES (Yahoo's daily chart with volume; Tiingo for what Yahoo lacks, D-166's checks)")
    y = FP.Yahoo()
    bench = y.series(MP.BENCHMARK)
    if isinstance(bench, str) or not bench.closes:
        raise SystemExit(f"!! the positive control {MP.BENCHMARK} returned no data ({bench}). Nothing concluded.")
    cal = MP.Calendar(bench.closes)
    print(f"  positive control {MP.BENCHMARK}: {len(bench.closes):,} days, {min(bench.closes)} to {max(bench.closes)}")
    sym_of = {r["nct_id"]: MP.price_symbol(MP.yahoo_symbol(r["ticker"])) for r in uni}
    got, why_none = {}, {}
    for s_ in sorted(set(sym_of.values()) - {""}):
        ser = y.series(s_)
        (why_none if isinstance(ser, str) else got)[s_] = ser
    src = {s_: FP.YAHOO for s_ in got}
    print(f"  symbols {len(got) + len(why_none):,}; with data {len(got):,}; none {len(why_none):,}; "
          f"fetched {y.fetched:,}, from the cache {y.cached:,}")
    if why_none:
        ours = {sym_of[r["nct_id"]]: r["basis"] for r in uni}
        extra, extra_src, lines = FP.second_sources(y, why_none, ours, tiingo_token)
        print("\n".join(lines))
        for s_, ser in extra.items():
            got[s_], src[s_] = ser, extra_src[s_]
            why_none.pop(s_, None)
        print(f"  after the second sources: with data {len(got):,}; none {len(why_none):,}")
    dv = {s_: dollar_volume(s_, src[s_]) for s_ in got}
    print(f"  symbols with a volume series {sum(1 for v in dv.values() if v):,} of {len(got):,}")

    # ---- the trades -------------------------------------------------------------------------------------
    rule("4. THE TRADES (entry the close after completion; exits by D-177; returns against XBI)")
    trades, lost = [], Counter()
    for r, qs, qr in zip(uni, q_score, q_raw):
        n, s_ = r["nct_id"], sym_of[r["nct_id"]]
        fifth = min(4, int(qs * 5))
        ser = got.get(s_)
        if not s_:
            lost[(NO_SYMBOL, fifth)] += 1
            continue
        if ser is None:
            lost[(NO_PRICES, fifth)] += 1
            continue
        if r["route"] == "us" and src[s_] != "stooq" and not MP.same_company(ser.name, r["basis"]):
            lost[(OTHER_CO, fifth)] += 1
            continue
        d = parse_date(r["primary_completion"])
        legs = {k: T.leg(ser.closes, bench.closes, cal, d, readout.get(n), k) for k in (T.EXIT_READOUT, T.EXIT_FIXED)}
        bad = next((lg.status for lg in legs.values() if lg.status != T.OK), "")
        if bad:
            lost[(bad, fifth)] += 1
            continue
        i0 = cal.on_or_after(d + timedelta(days=1))
        trades.append({"nct_id": n, "cik": r["cik"], "symbol": s_, "source": src[s_], "phase": aact[n]["phase"],
                       "stopped": n in stopped, "q_score": qs, "q_raw": qr, "fifth": fifth,
                       "entry": legs[T.EXIT_READOUT].entry, "half": T.half(legs[T.EXIT_READOUT].entry),
                       "legs": legs, "readout_found": n in readout,
                       "dollar_volume": T.mean_dollar_volume(dv[s_], cal, i0), "vol": T.volatility(ser.closes, cal, i0)})
    print(f"  priced trades {len(trades):,} of {len(uni):,}; lost, by reason and fifth of the score (1 lowest):")
    for why in sorted({k[0] for k in lost}):
        print(f"    {why:40s} " + "  ".join(f"{f + 1}: {lost[(why, f)]:3d}" for f in range(5)))
    rx = Counter((t["legs"][T.EXIT_READOUT].exit < t["legs"][T.EXIT_FIXED].exit, t["legs"][T.EXIT_READOUT].ended_early)
                 for t in trades)
    print(f"  readout exits {sum(v for k, v in rx.items() if k[0]):,}; six-month exits {sum(v for k, v in rx.items() if not k[0]):,}; "
          f"series ended inside the hold {sum(v for k, v in rx.items() if k[1]):,} (exit at the last close)")
    entered_after = sum(1 for t in trades if t["readout_found"] and readout[t["nct_id"]] <= t["entry"])
    print(f"  trades whose found readout came on or before entry (a late trade by this rule): {entered_after:,}")

    sets = {}
    for v in T.VERSIONS:
        floor = T.MIN_DOLLAR_VOLUME[v]
        keep = [t for t in trades if t["dollar_volume"] is not None and t["dollar_volume"] >= floor]
        thin = Counter(t["fifth"] for t in trades if not (t["dollar_volume"] is not None and t["dollar_volume"] >= floor))
        sets[v] = keep
        print(f"  {v:13s} floor ${floor:,.0f} a day: trades {len(keep):,} (exploration "
              f"{sum(1 for t in keep if t['half'] == T.EXPLORATION):,}, confirmation "
              f"{sum(1 for t in keep if t['half'] == T.CONFIRMATION):,}; companies {len(set(t['cik'] for t in keep)):,}); "
              f"{THIN} by fifth " + " ".join(f"{f + 1}: {thin[f]}" for f in range(5)))

    def arrays(v: str, st: T.Strategy, part: str, qs=None, qr=None):
        tt = sets[v]
        qsv = np.array([t["q_score"] for t in tt]) if qs is None else qs
        qrv = np.array([t["q_raw"] for t in tt]) if qr is None else qr
        q = qsv if st.rank == T.RANK_SCORE else qrv
        vol = np.array([t["vol"] if t["vol"] is not None else np.nan for t in tt], dtype=float)
        wl, ws = T.book_weights(st.long, q, st.weights, vol), T.book_weights(st.short, q, st.weights, vol)
        r = np.array([t["legs"][st.exit].r for t in tt], dtype=float)
        days = np.array([t["legs"][st.exit].days for t in tt], dtype=float)
        m = np.array([part == T.WHOLE or t["half"] == part for t in tt])
        cl = [t["cik"] for t, k in zip(tt, m) if k]
        return r[m], days[m], wl[m], ws[m], cl, [t for t, k in zip(tt, m) if k]

    # ---- sizing -------------------------------------------------------------------------------------------
    rule("5. SIZING (D-177: on the confirmation half, before any trade's return is read)")
    base = float(test_label.mean())
    passes, scale = {}, {}
    for v in T.VERSIONS:
        syms = sorted({t["symbol"] for t in sets[v]})
        starts = T.quarter_starts(2017, date(2025, 9, 30))
        pl = []
        for s_ in syms:
            for d in starts:
                lg = T.leg(got[s_].closes, bench.closes, cal, d - timedelta(days=1), None, T.EXIT_FIXED)
                i0 = cal.on_or_after(d)
                if lg.status == T.OK and i0 is not None:
                    m_ = T.mean_dollar_volume(dv[s_], cal, i0)
                    if m_ is not None and m_ >= T.MIN_DOLLAR_VOLUME[v]:
                        pl.append(lg.r)
        sd = float(np.std(pl, ddof=1)) if len(pl) > 1 else float("nan")
        spread = T.trade_spread(sd, base)
        n_conf = sum(1 for t in sets[v] if t["half"] == T.CONFIRMATION)
        years = (date(2025, 9, 30) - T.SPLIT_DATE).days / 365.25
        print(f"  {v}: placebo windows {len(pl):,} (every quarter's first day, the same stocks, six months), spread "
              f"{fmt(sd)} points; with the readout's jump ({fmt(T.READOUT_JUMP_SMALL)}, base rate {base:.1%}) "
              f"{fmt(spread)}; confirmation trades {n_conf:,}, about {n_conf / years:.0f} a year")
        for st in (s for s in T.STRATEGIES if s.version == v):
            r, days, wl, ws, cl, _tt = arrays(v, st, T.CONFIRMATION)
            books = [b for b in (wl, ws) if b.sum() > 0] + ([np.ones(len(r))] if v == T.RETAIL else [])
            det = T.detectable_edge(spread, books)
            ign = T.ignoring_edge(st, tq[st.rank], test_label)
            passes[st.key] = T.sizing_passes(det, ign)
            scale[st.key] = T.needed_scale(det, ign)
            yrs = (scale[st.key] * n_conf) / (n_conf / years) if n_conf and scale[st.key] == scale[st.key] else float("nan")
            print(f"    {st.key} {st.name:56s} books {int((wl > 0).sum()):3d} long {int((ws > 0).sum()):3d} short: "
                  f"detectable {fmt(det)}, a market ignoring the model leaves {fmt(ign)}: "
                  f"{'PASSES' if passes[st.key] else 'FAILS'}" + ("" if passes[st.key] else
                  f" (needs about {scale[st.key]:.1f} times the trades; at today's pace about {yrs:.0f} years of "
                  "confirmation-era trades)"))

    # ---- the backtest -------------------------------------------------------------------------------------
    rule("6. THE BACKTEST (every strategy printed; a verdict only by section 8's rule)")
    print("  points are returns per trade against XBI after costs (round trip "
          f"{T.ROUND_TRIP_COST:.0%}; shorts' borrow {T.BORROW_DECIDING:.0%} a year unless named); intervals company-clustered")

    def stat_fns(st: T.Strategy, borrow: float = T.BORROW_DECIDING):
        if st.version == T.RETAIL:
            return [("edge over buying every trade", lambda r, d, wl, ws, wb: T.retail_edge(r, wl, wb)),
                    ("the book's own mean", lambda r, d, wl, ws, wb: T.retail_book(r, wl))]
        return [("profit, $1 a book", lambda r, d, wl, ws, wb: T.institutional_profit(r, d, wl, ws, borrow))]

    est, conf_iv = {}, {}
    for st in T.STRATEGIES:
        v = st.version
        print(f"\n  {st.key} {st.name} ({v}; {st.rank}; {st.exit}; {st.weights})")
        for part in (T.EXPLORATION, T.CONFIRMATION, T.WHOLE):
            r, days, wl, ws, cl, tt = arrays(v, st, part)
            wb = np.ones(len(r))
            cells = []
            for i, (label, fn) in enumerate(stat_fns(st)):
                val = fn(r, days, wl, ws, wb)
                ci = RD.cluster_bootstrap(fn, cl, (r, days, wl, ws, wb))
                cell = f"{label} {fmt(val)} {iv(ci)}"
                if part == T.CONFIRMATION:
                    ci2 = RD.cluster_bootstrap(fn, cl, (r, days, wl, ws, wb), level=T.VERDICT_LEVEL)
                    conf_iv.setdefault(st.key, []).append(ci2)
                    cell += f" (97.5%: {iv(ci2)})"
                if part == T.EXPLORATION and i == 0:
                    est[st.key] = val
                if part == T.WHOLE and i == 0:
                    est[st.key + ":whole"] = val
                cells.append(cell)
            pos = []
            for t, x, a, b in zip(tt, r, wl, ws):
                if a > 0:
                    pos.append((t["legs"][st.exit].exit, x - T.ROUND_TRIP_COST))
                if b > 0:
                    pos.append((t["legs"][st.exit].exit, -x - T.ROUND_TRIP_COST))
            losing = sum(1 for _d, x in pos if x < 0)
            dd = T.worst_drawdown([x for _d, x in sorted(pos, key=lambda z: z[0])])
            print(f"    {part:13s} long {int((wl > 0).sum()):3d} short {int((ws > 0).sum()):3d} companies {len(set(cl)):3d}: "
                  + "; ".join(cells) + f"; positions losing {pct(losing, len(pos))}; worst drawdown {dd:.1f} stakes")
        r, days, wl, ws, cl, tt = arrays(v, st, T.WHOLE)
        years = sorted({t["entry"].year for t in tt})
        by_year = []
        for yr in years:
            m = np.array([t["entry"].year == yr for t in tt])
            by_year.append(f"{yr} {fmt(stat_fns(st)[0][1](r[m], days[m], wl[m], ws[m], np.ones(int(m.sum()))))}")
        print("    by entry year: " + ", ".join(by_year))
        keep = np.array([not t["stopped"] for t in tt])
        side = [fmt(stat_fns(st)[0][1](r[keep], days[keep], wl[keep], ws[keep], np.ones(int(keep.sum()))))]
        line = f"    beside: without early-stopped trials {side[0]}"
        if v == T.INSTITUTIONAL:
            line += "; borrow " + ", ".join(f"{b:.0%} {fmt(T.institutional_profit(r, days, wl, ws, b))}"
                                            for b in T.BORROW_PER_YEAR)
        print(line)

    # ---- the luck line ------------------------------------------------------------------------------------
    rule("7. THE LUCK LINE (the best strategy of each version when predictions are shuffled among its trades)")
    rng = np.random.default_rng(T.SEED)
    for v in T.VERSIONS:
        strs = [s for s in T.STRATEGIES if s.version == v]
        actual = max(est[s.key + ":whole"] for s in strs)
        qs0 = np.array([t["q_score"] for t in sets[v]])
        qr0 = np.array([t["q_raw"] for t in sets[v]])
        best = []
        for _k in range(T.PERMUTATIONS):
            perm = rng.permutation(len(qs0))
            vals = []
            for st in strs:
                r, days, wl, ws, _cl, _tt = arrays(v, st, T.WHOLE, qs0[perm], qr0[perm])
                vals.append(stat_fns(st)[0][1](r, days, wl, ws, np.ones(len(r))))
            vals = [x for x in vals if x == x]
            if vals:
                best.append(max(vals))
        line = float(np.quantile(best, 0.95)) if best else float("nan")
        print(f"  {v:13s} best of its {len(strs)} strategies, whole period: {fmt(actual)}; with the predictions shuffled "
              f"({T.PERMUTATIONS} times) the best reaches {fmt(line)} one time in twenty: "
              + ("ABOVE the luck line" if actual > line else "inside what luck gives"))

    # ---- the choice and the verdict -----------------------------------------------------------------------
    rule("8. THE CHOICE (exploration) AND THE VERDICT (confirmation, once, at 97.5%)")
    for v in T.VERSIONS:
        keys = [s.key for s in T.STRATEGIES if s.version == v]
        eligible = [k for k in keys if passes[k]]
        if not eligible:
            print(f"  {v:13s} {T.NOT_SIZED}: no strategy passes sizing; the forward freeze (Part 4) decides")
            continue
        k = T.choose(est, eligible)
        if k is None:
            print(f"  {v:13s} no eligible strategy has an exploration estimate: {T.NO_EDGE}")
            continue
        st = next(s for s in T.STRATEGIES if s.key == k)
        print(f"  {v:13s} chosen {k} ({st.name}), exploration {fmt(est[k])}: confirmation "
              + "; ".join(iv(c) for c in conf_iv[k]) + f": {T.verdict(conf_iv[k])}")

    tpath = args.out_dir / TRADES_FILE
    with tpath.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "cik", "symbol", "source", "phase", "stopped_early", "q_score", "q_raw", "half", "entry",
                    "readout_found", "exit_readout_rule", "return_readout_rule", "exit_six_months", "return_six_months",
                    "ended_early", "dollar_volume", "volatility"))
        for t in trades:
            a, b = t["legs"][T.EXIT_READOUT], t["legs"][T.EXIT_FIXED]
            w.writerow((t["nct_id"], t["cik"], t["symbol"], t["source"], t["phase"], int(t["stopped"]),
                        f"{t['q_score']:.6f}", f"{t['q_raw']:.6f}", t["half"], t["entry"].isoformat(),
                        int(t["readout_found"]), a.exit.isoformat(), f"{a.r:.6f}", b.exit.isoformat(), f"{b.r:.6f}",
                        int(a.ended_early or b.ended_early),
                        "" if t["dollar_volume"] is None else f"{t['dollar_volume']:.0f}",
                        "" if t["vol"] is None else f"{t['vol']:.6f}"))
    print(f"\n  written: {PREDICTIONS_FILE}, {TRADES_FILE}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
