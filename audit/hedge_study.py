"""D-212 (2026-12-24): which hedge for R5's short (services/hedges.py: H0 XBI one for one, H1 XBI beta-scaled, H2 XBI plus a
micro-cap index), every weight from prices up to day 0. The CHOICE is fixed here before any return is read: on 2017-21 (D-209's
discovery, prices to 2021-12-31) the hedge of lowest standard deviation of R5's hedged trade returns whose mean is no more
than GIVE below H0's. The CHECK, out of sample on 2022-26 (the confirmation and forward periods, already read for R5's mean,
so this is a look at RISK, not at the edge): the chosen hedge's standard deviation against H0's, a 95% interval resampling
companies; the hedge goes live (data\\live\\hedge_D-212.json, read by the monitor) only when that interval lies below 1 and
its mean is no more than GIVE below H0's. Otherwise H0 stays.

  .venv\\Scripts\\python.exe audit\\hedge_study.py --events <D-208 registry_events.csv> --mapped <mapped csv> --census <census>
      --tickers <universe_tickers.csv> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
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
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services import hedges as HG  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

GIVE = 0.02
EXTRA_LEG_COST = 0.001           # a round trip in a liquid ETF, for H2's second leg
LIVE = ROOT / "data" / "live"
PERIODS = (("discovery 2017-21", "2017-01-01", "2021-12-31", "2021-12-31"),
           ("confirmation 2022-25", FR.CONFIRM_FIRST, FR.CONFIRM_LAST, FR.CONFIRM_PRICES_TO),
           ("forward 2026", FR.FORWARD_FIRST, FR.FORWARD_LAST, FR.FORWARD_PRICES_TO))
R5 = next(r for r in FR.RULES if r.name == "R5")


def iwc_closes() -> dict:
    """IWC's adjusted closes from the 2008 cache (one Yahoo request the first time)."""
    import fetch_prices as FP
    import price_history_queue as PQ
    from trial_pos.services import market_prices as MP
    return MP.parse_chart(FP.Yahoo(PQ.PRICES_2008, PQ.START).body("IWC")).closes


def r5_legs(rows, xbi: dict, iwc: dict) -> list:
    """Each R5 trade: its company, year, stock, XBI and IWC returns over the hold, the three hedges' weights, vanished?"""
    out = []
    for r in rows:
        if not (r["prior"] is not None and r["prior"] > R5.prior_floor):
            continue
        p, e = r["px"], r["e"][R5.mode]
        if e is None:
            continue
        pth, gone = FPS.path(p, e)
        g, n, why = FPS.trade(pth, gone, R5.hold)
        if g is None:
            continue
        i0, s0, b0 = e
        j = i0 + n
        w = HG.weights(p.days, p.close, xbi, iwc, r["day0"])
        if why == "vanished":
            out.append(dict(cik=r["cik"], year=r["day0"].year, gone=True, w=w, s=0.0, x=0.0, v=0.0, n=n))
            continue
        v0, v1 = HG.at_or_before(iwc, p.days[i0]), HG.at_or_before(iwc, p.days[j])
        out.append(dict(cik=r["cik"], year=r["day0"].year, gone=False, w=w, n=n, s=float(p.close[j] / s0 - 1),
                        x=float(p.bench[j] / b0 - 1), v=float(v1 / v0 - 1) if v0 and v1 else 0.0))
    return out


def returns(legs, h: str) -> np.ndarray:
    return np.array([0.0 if t["gone"] else HG.hedged(t["s"], t["x"], t["v"], t["w"][h]) - (EXTRA_LEG_COST if t["w"][h][1] else 0.0)
                     for t in legs])


def summary(legs, h: str) -> dict:
    if len(legs) < 3:
        return dict(n=len(legs), mean=float("nan"), sd=float("nan"), lo=float("nan"), hi=float("nan"), worst5=float("nan"),
                    worst=float("nan"), years={})
    v = returns(legs, h)
    cik = [t["cik"] for t in legs]
    lo, hi = FPS.cluster_interval(v, cik)
    by = defaultdict(list)
    for x, t in zip(v, legs):
        by[t["year"]].append(x)
    return dict(n=len(v), mean=float(v.mean()), sd=float(v.std(ddof=1)), lo=lo, hi=hi, worst5=float(np.quantile(v, 0.05)),
                worst=float(v.min()), years={y: float(np.mean(x)) for y, x in sorted(by.items())})


def sd_ratio(legs, h: str, reps: int = 2000, seed: int = 20261227) -> tuple:
    a, b = returns(legs, h), returns(legs, "H0")
    keys = sorted({t["cik"] for t in legs})
    idx = {k: [i for i, t in enumerate(legs) if t["cik"] == k] for k in keys}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reps):
        pick = [i for k in rng.choice(keys, len(keys)) for i in idx[k]]
        if len(pick) > 2:
            out.append(a[pick].std(ddof=1) / b[pick].std(ddof=1))
    return float(a.std(ddof=1) / b.std(ddof=1)), float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--live-dir", type=Path, default=LIVE)
    args = ap.parse_args()
    banner("D-212: R5'S HEDGE (H0 XBI 1:1, H1 XBI beta-scaled, H2 XBI + micro caps); chosen on 2017-21, checked on 2022-26")
    events = FPA.read_events(args.events)
    comp = FPA.read_mapped(args.mapped)
    pricing, fin = defaultdict(list), defaultdict(list)
    for r in events:
        if r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER"):
            fin[r["cik"]].append(r["day0"])
        if r["kind"] in ("FINANCING_PRE", "FINANCING_OTHER"):
            pricing[r["cik"]].append(r["day0"])
    for v in list(pricing.values()) + list(fin.values()):
        v.sort()
    bars, _o, xbi, _c = FPA.price_sources(args.census, args.tickers)
    iwc = iwc_closes()
    legs = {}
    for name, first, last, to in PERIODS:
        rows = CF.prepare(events, comp, pricing, fin, bars, xbi, first, last, to, np.random.default_rng(1))
        cut = date.fromisoformat(to)
        legs[name] = r5_legs(rows, {k: v for k, v in xbi.items() if k <= cut}, {k: v for k, v in iwc.items() if k <= cut})
    print(f"  R5 trades: " + "; ".join(f"{k} {len(v)}" for k, v in legs.items()))
    stats = {}
    for name, lg in legs.items():
        stats[name] = {h: summary(lg, h) for h in HG.NAMES}
        if lg:
            w = np.array([t["w"]["H1"][0] for t in lg])
            w2 = np.array([t["w"]["H2"] for t in lg])
            print(f"\n  {name}: median H1 weight {np.median(w):.2f}; median H2 weights XBI {np.median(w2[:, 0]):.2f}, IWC {np.median(w2[:, 1]):.2f}")
        else:
            print(f"\n  {name}: no R5 trades")
        print(f"    {'hedge':<6}{'n':>5}{'mean':>9}{'95% interval':>20}{'sd':>9}{'worst 5%':>10}{'worst':>9}  each year")
        for h in HG.NAMES:
            s = stats[name][h]
            print(f"    {h:<6}{s['n']:>5}{fmt(s['mean']):>9}  [{fmt(s['lo'])},{fmt(s['hi'])}]{fmt(s['sd']):>9}{fmt(s['worst5']):>10}"
                  f"{fmt(s['worst']):>9}  " + "; ".join(f"{y} {fmt(x)}" for y, x in s["years"].items()))
    if stats["discovery 2017-21"]["H0"]["n"] < 10:
        print("\n  too few discovery trades to choose: H0 stays")
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / "hedge_study.json").write_text(json.dumps(dict(chosen="H0", live=False, stats=stats), indent=1, default=str), encoding="utf-8")
        return 0
    chosen = HG.choose(stats["discovery 2017-21"], GIVE)
    print(f"\n  CHOSEN on 2017-21 (lowest sd, mean within {GIVE:.0%} of H0's): {chosen}")
    out = dict(chosen=chosen, stats={k: v for k, v in stats.items()}, live=False)
    oos = legs["confirmation 2022-25"] + legs["forward 2026"]
    if chosen != "H0" and len(oos) > 10:
        r, lo, hi = sd_ratio(oos, chosen)
        m_c, m_0 = returns(oos, chosen).mean(), returns(oos, "H0").mean()
        live = hi < 1.0 and m_c >= m_0 - GIVE
        out.update(sd_ratio=[r, lo, hi], live=live)
        print(f"  CHECK on 2022-26 ({len(oos)} trades): sd {chosen} / H0 = {r:.2f} [{lo:.2f}, {hi:.2f}]; mean {fmt(m_c)} against "
              f"{fmt(m_0)}  ->  " + (f"{chosen} GOES LIVE" if live else "H0 stays (the risk cut is not shown out of sample)"))
        if live:
            args.live_dir.mkdir(parents=True, exist_ok=True)
            (args.live_dir / "hedge_D-212.json").write_text(json.dumps(dict(hedge=chosen, checked=[r, lo, hi]), indent=1), encoding="utf-8")
    else:
        print("  H0 chosen: nothing to check; H0 stays")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "hedge_study.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
