"""D-209 (2026-12-24): the financing paths as TRADES, discovery only (no price after 2021-12-31 is read), from information
already on disk: the event dates of D-208's registry_events.csv, the price caches, the mapped universe. Rules and the
recommendation's criteria are fixed in this file and services/financing_paths.py before the run. Nothing here confirms.

  1. the events and the leak rules: day 0 is the EDGAR filing date; membership in the universe must be decided by day 0
  2. prices: opens, closes, actual closes and volume; a split-artefact flag; Yahoo against Tiingo where both are cached
  3. every path of D-208's filing events, exactly, entering the day after the filing date
  4. the S-1/F-1 short in every variant: hold, entry, stop, cover at the next pricing, day-0 filters
  5. the luck line over the variant family (the same stocks on random days away from any financing)
  6. daily books: returns, volatility, Sharpe, drawdown, the worst 20 days, each year; a placebo book
  7. the RECOMMENDATION under criteria fixed here, a draft of the rules for D-209 to log, and their confirmation sizing
  8. the live universe for the monitor (membership decided by today)

  .venv\\Scripts\\python.exe audit\\financing_paths.py --events <D-208 registry_events.csv> --mapped <mapped csv>
      --census <price_cache_census.csv> --tickers <universe_tickers.csv> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

CUTOFF = date(2021, 12, 31)                   # the wall: discovery only
FIRST = date(2017, 1, 1)
HOLDS = (5, 10, 20, 40, 60, 120)
PLACEBO_REPS = 200
PLACEBO_SPAN = 250                            # calendar days either side
PLACEBO_GAP = 20                              # trading days from any financing filing of the company
CROSS_DIFF = 0.15
LIVE = ROOT / "data" / "live"
# The recommendation's criteria, fixed before the run (D-209).
CRIT = dict(min_events=60, lower_main_above=0.0, family_p_below=0.05, top3_above=0.0, stress_above=0.0, years_positive=4,
            artefact_free_above=0.0, min_adv=250_000.0, min_price=1.0, tradable_share=0.75, max_recommend=3)


def pday(s):
    try:
        return date.fromisoformat((s or "").strip()[:10])
    except ValueError:
        return None


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


# ---- loaders (the smoke replaces these) -----------------------------------------------------------------------------
def read_events(path: Path) -> list:
    with path.open(encoding="utf-8-sig", newline="") as h:
        return [dict(r, day0=pday(r["day0"]), cik=int(r["cik"])) for r in csv.DictReader(h) if pday(r.get("day0"))]


def read_mapped(path: Path) -> dict:
    """{cik: sorted primary completion dates of its mapped trials} (the 2017-25 universe)."""
    out = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as h:
        for r in csv.DictReader(h):
            d = pday(r.get("primary_completion"))
            if (r.get("cik") or "").strip().isdigit() and d:
                out[int(r["cik"])].append(d)
    return {k: sorted(v) for k, v in out.items()}


def price_sources(census: Path, tickers):
    """-> (bars(cik, year) -> (label, {date: bar}) or None, other(cik, year) -> {date: bar} from the other vendor, XBI closes,
    {cik: current symbol})."""
    import breadth_trade  # noqa: F401  (the caches' layout)
    import price_cache_census as PCC
    import price_history_queue as PQ
    from trial_pos.services import market_prices as MP
    sym_of, year_sym, latest = {}, {}, {}
    with census.open(encoding="utf-8-sig", newline="") as h:
        for r in csv.DictReader(h):
            if r.get("symbol") and r.get("cache") and r["cik"].isdigit():
                sym_of.setdefault(int(r["cik"]), (r["symbol"], r["cache"]))
    for f in tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and not r.get("why"):
                    c, y = int(r["cik"]), int(r["year"])
                    year_sym[(c, y)] = (r["symbol"], "tiingo 2008-" if r.get("source") == "tiingo" else "yahoo 2008-")
                    if y >= latest.get(c, (0, ""))[0]:
                        latest[c] = (y, r["symbol"])
    caches = {lab: (kind, pf) for lab, kind, pf in PCC.caches()}
    memo = {}

    def read(sym, label):
        if (sym, label) not in memo:
            kind, pf = caches[label]
            try:
                b = pf(sym).read_bytes()
            except OSError:
                memo[(sym, label)] = {}
            else:
                memo[(sym, label)] = FPS.ohlcv_yahoo(b) if kind == "y" else FPS.ohlcv_tiingo(b)
        return memo[(sym, label)]

    def bars(cik, year):
        key = year_sym.get((cik, year)) or year_sym.get((cik, year - 1)) or sym_of.get(cik)
        if not key:
            return None
        got = read(*key)
        return (key[1], got) if got else None

    def other(cik, year):
        key = year_sym.get((cik, year)) or year_sym.get((cik, year - 1)) or sym_of.get(cik)
        if not key:
            return {}
        want = "t" if caches[key[1]][0] == "y" else "y"
        for lab, (kind, _pf) in caches.items():
            if kind == want:
                got = read(key[0], lab)
                if got:
                    return got
        return {}

    xbi = MP.parse_chart((PQ.PRICES_2008 / "XBI.json").read_bytes()).closes
    current = {c: (s, str(y)) for c, (y, s) in latest.items()}
    for c, (s, _lab) in sym_of.items():
        current.setdefault(c, (s, "census"))
    return bars, other, xbi, current


# ---- the study ------------------------------------------------------------------------------------------------------------
def member_known(comp: list, day0: date, first: date = FIRST) -> bool:
    """A mapped trial completed between `first` and day 0: the universe as it stood that day (D-211: 2009 for the history)."""
    return any(first <= d <= day0 for d in comp)


def stats(v, groups, years):
    v = np.asarray(v, float)
    lo, hi = FPS.cluster_interval(v, groups)
    by = defaultdict(list)
    for x, y in zip(v, years):
        by[y].append(x)
    return dict(n=len(v), companies=len(set(groups)), mean=float(v.mean()), median=float(np.median(v)), lo=lo, hi=hi,
                top3=FPS.without_top(v, groups), positive=float(np.mean(v > 0)), worst5=float(np.quantile(v, 0.05)),
                years={y: float(np.mean(x)) for y, x in sorted(by.items())},
                t=float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) if len(v) > 2 and v.std() > 0 else float("nan"))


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
    rng = np.random.default_rng(20261224)
    rule("D-209: THE FINANCING PATHS AS TRADES (discovery only, to 2021-12-31; known-on-the-day rules; nothing confirms)")

    # ---- 1. events ------------------------------------------------------------------------------------------------------
    ev = read_events(args.events)
    comp = read_mapped(args.mapped)
    fin = defaultdict(list)                 # cik -> dates of every financing filing (for cover rules and placebo gaps)
    pricing = defaultdict(list)
    for r in ev:
        if r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER"):
            fin[r["cik"]].append(r["day0"])
        if r["kind"] in ("FINANCING_PRE", "FINANCING_OTHER"):
            pricing[r["cik"]].append(r["day0"])
    for v in list(fin.values()) + list(pricing.values()):
        v.sort()
    s1 = [r for r in ev if r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1")]
    print(f"  events read {len(ev):,}; S-1/F-1 events {len(s1):,} (" + ", ".join(f"{p} {n}" for p, n in sorted(Counter(r['period'] for r in s1).items())) + ")")
    print("  leak rules: day 0 = the EDGAR filing date (public by 10 pm that day); entry the day AFTER; universe membership"
          " decided by day 0 (a mapped trial completed 2017..day 0); day-0 filters read prices up to day 0 only")

    # ---- 2. prices --------------------------------------------------------------------------------------------------------
    rule("2. PRICES: opens, closes, volume; split artefacts; Yahoo against Tiingo")
    bars, other, xbi, current = price_sources(args.census, args.tickers)
    xbi = {d: v for d, v in xbi.items() if d <= CUTOFF}
    memo = {}

    def px(cik, year):
        if (cik, year) not in memo:
            got = bars(cik, year)
            memo[(cik, year)] = FPS.build(got[1], xbi, CUTOFF) if got else None
        return memo[(cik, year)]

    paths_all = {}
    left = Counter()
    disc = [r for r in ev if r["day0"] <= CUTOFF and r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER", "SPECIALIST_STAKE", "LATE_FILING")]
    for r in disc:
        p = px(r["cik"], r["day0"].year)
        if p is None:
            left["no price series"] += 1
            continue
        e = {m: FPS.entry(p, r["day0"], m) for m in (FPS.CLOSE1, FPS.OPEN1, FPS.CLOSE2)}
        if e[FPS.CLOSE1] is None:
            left["no close the day after"] += 1
            continue
        r["px"] = p
        r["e"] = e
        r["path"] = {m: FPS.path(p, x) if x else None for m, x in e.items()}
        r["prior"] = FPS.prior(p, r["day0"])
        r["adv"] = FPS.adv(p, r["day0"])
        r["price"] = FPS.last_actual(p, r["day0"])
        i0 = e[FPS.CLOSE1][0]
        r["split"] = FPS.split_flag(p, i0 - 20, i0 + FPS.HORIZON)
        r["member"] = member_known(comp.get(r["cik"], []), r["day0"])
        nxt = [d for d in pricing[r["cik"]] if d > r["day0"]]
        r["cover"] = None
        if nxt:
            k = FPS.first_after(p, nxt[0])
            if k is not None and k > i0:
                r["cover"] = k - i0
        paths_all[id(r)] = r
    studied = [r for r in disc if id(r) in paths_all]
    print(f"  discovery filing events {len(disc):,}; with prices {len(studied):,}; left out: "
          + "; ".join(f"{k} {v:,}" for k, v in left.most_common()))
    s1d = [r for r in studied if r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1")]
    print(f"  S-1/F-1 with prices: {len(s1d)}; window holds a split-artefact day: {sum(r['split'] for r in s1d)}; membership "
          f"decided by day 0: {sum(r['member'] for r in s1d)}; with an open the day after: {sum(r['e'][FPS.OPEN1] is not None for r in s1d)}")
    diffs = []
    for r in s1d:
        o = other(r["cik"], r["day0"].year)
        if not o:
            continue
        q = FPS.build(o, xbi, CUTOFF)
        e2 = FPS.entry(q, r["day0"]) if q else None
        if not e2:
            continue
        a = FPS.trade(*r["path"][FPS.CLOSE1], 20)[0]
        b = FPS.trade(*FPS.path(q, e2), 20)[0]
        if a is not None and b is not None:
            diffs.append(abs(a - b))
    print(f"  Yahoo against Tiingo on the 20-day trade: {len(diffs)} events in both; differ by over {CROSS_DIFF:.0%}: "
          f"{sum(d > CROSS_DIFF for d in diffs)}" + (f"; median gap {np.median(diffs) * 100:.2f} points" if diffs else ""))
    tr_adv = [r["adv"] for r in s1d if r["adv"]]
    tr_px = [r["price"] for r in s1d if r["price"]]
    print(f"  liquidity on day 0: median dollar volume (20 days) ${np.median(tr_adv) / 1e6:.2f} million; under $250k: "
          f"{sum(a < 250e3 for a in tr_adv)} of {len(tr_adv)}; price under $1: {sum(p < 1 for p in tr_px)} of {len(tr_px)}" if tr_adv else "  no volume")

    # ---- 3. every path ------------------------------------------------------------------------------------------------------
    rule("3. EVERY FILING PATH, EXACTLY: entering at the close the day after the filing date, hedged with XBI, before costs")
    groups = {
        "A short after an S-1/F-1": (lambda r: r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1"), +1),
        "B short after an S-3/F-3 shelf": (lambda r: r["kind"] == "SHELF" and r["detail"] not in ("S-1", "F-1"), +1),
        "C long after a priced deal (424B4)": (lambda r: r["kind"].startswith("FINANCING") and r["detail"] == "424B4", -1),
        "D long after a 424B5, readout due": (lambda r: r["kind"] == "FINANCING_PRE" and r["detail"] == "424B5", -1),
        "E short after a 424B5, none due": (lambda r: r["kind"] == "FINANCING_OTHER" and r["detail"] == "424B5", +1),
        "F long after a specialist stake": (lambda r: r["kind"] == "SPECIALIST_STAKE", -1),
        "G short after a late-filing notice": (lambda r: r["kind"] == "LATE_FILING", +1),
    }
    for name, (sel, sign) in groups.items():
        rs = [r for r in studied if sel(r)]
        cells = []
        for h in (5, 20, 60, 120):
            got = [(FPS.trade(*r["path"][FPS.CLOSE1], h)[0], r["cik"], r["day0"].year) for r in rs]
            got = [(sign * g if g is not None else None, c, y) for g, c, y in got]
            got = [x for x in got if x[0] is not None]
            if len(got) < 15:
                cells.append(f"+{h}: n/a")
                continue
            s = stats([g for g, _c, _y in got], [c for _g, c, _y in got], [y for _g, _c, y in got])
            cells.append(f"+{h}: {fmt(s['mean'])} [{fmt(s['lo'])},{fmt(s['hi'])}] med {fmt(s['median'])}")
        print(f"  {name:<36} n {len(rs):>4} | " + " | ".join(cells))
    print("  (a short's figure is the short's return; a long's the long's; no cost; vanished names count 0 for a short, -100% for"
          " a long is not applied here: these are descriptions, section 4 trades)")

    # ---- 4. the variants ------------------------------------------------------------------------------------------------
    rule("4. THE S-1/F-1 SHORT, EVERY VARIANT (rules fixed in this file before the run)")
    terc = np.quantile([r["prior"] for r in s1d if r["prior"] is not None], [1 / 3, 2 / 3]) if s1d else (0, 0)
    print(f"  the prior-20-day thirds (stock less XBI, prices to day 0), fixed here for any later rule: {terc[0] * 100:+.1f}% and {terc[1] * 100:+.1f}%")
    cap_band = lambda r: r.get("band") or "size unknown"          # noqa: E731  (D-208's day-0 size)
    # Every eligible rule trades only the universe as it stood on day 0 (membership decided by then): the live rule can do no
    # more. DIAGNOSTIC variants (not eligible): membership decided at any time (the D-208 universe), and the split-artefact
    # filter (it reads prices after day 0).
    DIAGNOSTIC = ("membership decided any time (diagnostic)", "no split artefact (diagnostic)")
    filters = {
        "all": lambda r: True,
        "membership decided any time (diagnostic)": lambda r: True,
        "under $300 million": lambda r: cap_band(r) == "under $300 million",
        "under $2 billion": lambda r: cap_band(r) in ("under $300 million", "$300 million to $2 billion"),
        "price $1 or more": lambda r: (r["price"] or 0) >= 1,
        "dollar volume $250k or more": lambda r: (r["adv"] or 0) >= 250e3,
        "tradable (price $1+, volume $250k+)": lambda r: (r["price"] or 0) >= 1 and (r["adv"] or 0) >= 250e3,
        "rose before (top third)": lambda r: r["prior"] is not None and r["prior"] > terc[1],
        "not fallen before (top two thirds)": lambda r: r["prior"] is not None and r["prior"] > terc[0],
        "S-1 only": lambda r: r["detail"] == "S-1",
        "no split artefact (diagnostic)": lambda r: not r["split"],
    }
    variants = []
    for h in HOLDS:
        for m in (FPS.CLOSE1, FPS.OPEN1, FPS.CLOSE2):
            variants.append(dict(name=f"hold {h}, {m}", hold=h, mode=m, stop=None, cover=False, filt="all"))
    for h in (20, 60):
        for st in (0.25, 0.40):
            variants.append(dict(name=f"hold {h}, stop {st:.0%}", hold=h, mode=FPS.CLOSE1, stop=st, cover=False, filt="all"))
        variants.append(dict(name=f"hold {h}, cover at pricing", hold=h, mode=FPS.CLOSE1, stop=None, cover=True, filt="all"))
        for fk in filters:
            if fk != "all":
                variants.append(dict(name=f"hold {h}, {fk}", hold=h, mode=FPS.CLOSE1, stop=None, cover=False, filt=fk))
        variants.append(dict(name=f"hold {h}, tradable, stop 40%, cover at pricing", hold=h, mode=FPS.CLOSE1, stop=0.40, cover=True,
                             filt="tradable (price $1+, volume $250k+)"))

    def run(v, rs, use_path=None):
        out = []
        for r in rs:
            if not filters[v["filt"]](r) or (v["filt"] != DIAGNOSTIC[0] and not r["member"]):
                continue
            pth = use_path(r) if use_path else r["path"][v["mode"]]
            if pth is None:
                continue
            g, days, why = FPS.trade(pth[0], pth[1], v["hold"], v["stop"], r["cover"] if v["cover"] else None)
            if g is None:
                continue
            out.append((g, days, r, why))
        return out

    results = []
    for v in variants:
        got = run(v, s1d)
        if len(got) < 15:
            continue
        g = np.array([x[0] for x in got])
        days = np.array([x[1] for x in got])
        cik = [x[2]["cik"] for x in got]
        yrs = [x[2]["day0"].year for x in got]
        nets = {b: g - FPS.ROUND_TRIP - b * days / 252 for b in FPS.BORROWS}
        s = stats(nets[FPS.BORROW_MAIN], cik, yrs)
        art = np.array([n for n, x in zip(nets[FPS.BORROW_MAIN], got) if not x[2]["split"]])
        tradable = np.mean([(x[2]["price"] or 0) >= CRIT["min_price"] and (x[2]["adv"] or 0) >= CRIT["min_adv"] for x in got])
        results.append(dict(v=v, s=s, gross=float(g.mean()), t_gross=float(g.mean() / (g.std(ddof=1) / math.sqrt(len(g)))),
                            net={b: float(n.mean()) for b, n in nets.items()}, artefact_free=float(art.mean()) if len(art) else float("nan"),
                            tradable=float(tradable), days=float(days.mean()), events=got))

    # ---- 5. the luck line ---------------------------------------------------------------------------------------------------
    plac = {}
    for r in s1d:
        p = r["px"]
        lo = FPS.first_after(p, r["day0"] - timedelta(days=PLACEBO_SPAN)) or 0
        hi = FPS.first_after(p, r["day0"] + timedelta(days=PLACEBO_SPAN)) or len(p.days) - 1
        blocked = [FPS.first_after(p, d - timedelta(days=1)) for d in fin[r["cik"]] + [r["day0"]]]
        ok = [i for i in range(lo, hi) if all(b is None or abs(i - b) > PLACEBO_GAP for b in blocked)
              and i + 1 < len(p.days)]
        plac[id(r)] = [FPS.path(p, (i, float(p.close[i]), float(p.bench[i]))) for i in rng.choice(ok, size=PLACEBO_REPS)] if len(ok) >= 20 else None
    maxes = np.zeros(PLACEBO_REPS)
    pt = defaultdict(list)
    for rep in range(PLACEBO_REPS):
        best = -np.inf
        for k, res in enumerate(results):
            v = res["v"]
            got = run(v, s1d, use_path=lambda r, rep=rep: plac[id(r)][rep] if plac.get(id(r)) else None)
            if len(got) < 15:
                continue
            g = np.array([x[0] for x in got])
            t = g.mean() / (g.std(ddof=1) / math.sqrt(len(g))) if g.std() > 0 else 0.0
            pt[k].append(float(g.mean()))
            best = max(best, t)
        maxes[rep] = best
    line = float(np.quantile(maxes, 0.95))
    for k, res in enumerate(results):
        res["family_p"] = float(np.mean(maxes >= res["t_gross"]))
        res["placebo_mean"] = float(np.mean(pt[k])) if pt[k] else float("nan")
    print(f"  variants {len(results)}; the luck line (same stocks, random days {PLACEBO_GAP}+ trading days from any financing): "
          f"largest t over every variant reaches {line:.2f} at its 95th percentile")
    print(f"  {'variant':<44}{'n':>5}{'cos':>5}{'gross':>8}{'placebo':>9}{'net@50%':>9}{'95% interval':>20}{'no top3':>9}"
          f"{'net@100%':>9}{'median':>8}{'>0':>5}{'worst5%':>9}{'t':>6}{'fam p':>7}")
    for res in results:
        s = res["s"]
        print(f"  {res['v']['name']:<44}{s['n']:>5}{s['companies']:>5}{fmt(res['gross']):>8}{fmt(res['placebo_mean']):>9}"
              f"{fmt(s['mean']):>9}  [{fmt(s['lo'])},{fmt(s['hi'])}]{fmt(s['top3']):>9}{fmt(res['net'][1.0]):>9}"
              f"{fmt(s['median']):>8}{s['positive']:>5.0%}{fmt(s['worst5']):>9}{res['t_gross']:>6.2f}{res['family_p']:>7.3f}")

    # ---- 6. books ---------------------------------------------------------------------------------------------------------------
    rule(f"6. DAILY BOOKS: at most {FPS.SLOTS} positions, equity / {FPS.SLOTS} each, fixed shares, XBI hedge, 1% round trip")
    cal = sorted(d for d in xbi if FIRST <= d <= CUTOFF)
    cix = {d: i for i, d in enumerate(cal)}

    def book_of(res, borrow, use=None):
        trades = []
        for g, days, r, why in (use if use is not None else res["events"]):
            p, (i0, s0, b0) = r["px"], r["e"][res["v"]["mode"]]
            d0 = p.days[i0]
            if d0 not in cix:
                continue
            j = min(i0 + days, len(p.days) - 1)
            stock = np.concatenate([[s0], p.close[i0 + 1:j + 1]])
            bench = np.concatenate([[b0], p.bench[i0 + 1:j + 1]])
            trades.append(dict(start=cix[d0], stock=stock, bench=bench, sign=-1, vanished=why == "vanished"))
        return FPS.book(trades, cal, borrow=borrow)
    shown = [res for res in results if res["v"]["name"] in ("hold 20, close+1", "hold 60, close+1", "hold 20, cover at pricing",
                                                            "hold 20, tradable (price $1+, volume $250k+)", "hold 20, stop 40%",
                                                            "hold 20, membership decided any time (diagnostic)")]
    for res in shown:
        for b in (FPS.BORROW_MAIN, FPS.BORROW_STRESS):
            bk = book_of(res, b)
            res.setdefault("book", {})[b] = bk
            print(f"  {res['v']['name']:<34} borrow {b:.0%}: a year {fmt(bk.annual)}, volatility {fmt(bk.vol)}, Sharpe {bk.sharpe:5.2f}, "
                  f"max drawdown {fmt(bk.max_dd)}, worst 20 days {fmt(bk.worst_20d)}; trades {bk.taken} (skipped, book full: "
                  f"{bk.skipped}); positions open {bk.mean_open:.1f} on average, some open {bk.invested:.0%} of days")
        print("    each year: " + "; ".join(f"{y} {fmt(x)}" for y, x in res["book"][FPS.BORROW_MAIN].by_year.items()))
    base = next((res for res in results if res["v"]["name"] == "hold 20, close+1"), None)
    if base and base["v"]["name"] in [r["v"]["name"] for r in shown]:
        draws = []
        for rep_ in range(PLACEBO_REPS):
            g = [FPS.trade(plac[id(r)][rep_][0], plac[id(r)][rep_][1], 20)[0] for r in s1d if plac.get(id(r))]
            g = [x for x in g if x is not None]
            if g:
                draws.append(float(np.mean(g)) - FPS.ROUND_TRIP - FPS.BORROW_MAIN * 20 / 252)
        print(f"  placebo trades (the same stocks on random days, 20-day short, net at 50% borrow): mean {fmt(np.mean(draws))}, "
              f"95th percentile across {len(draws)} draws {fmt(np.quantile(draws, 0.95))}; the rule's {fmt(base['s']['mean'])}")

    # ---- 7. the recommendation ------------------------------------------------------------------------------------------------
    rule("7. RECOMMENDATION (criteria fixed in this file before the run; the owner logs the chosen rules as D-209 before 2022-25)")
    print("  criteria: " + ", ".join(f"{k} {v}" for k, v in CRIT.items()))
    passed = []
    for res in results:
        s = res["s"]
        why = []
        if s["n"] < CRIT["min_events"]:
            why.append("too few events")
        if not s["lo"] > CRIT["lower_main_above"]:
            why.append("interval reaches 0 at 50% borrow")
        if not res["family_p"] < CRIT["family_p_below"]:
            why.append("inside the luck line")
        if not s["top3"] > CRIT["top3_above"]:
            why.append("rests on 3 companies")
        if not res["net"][FPS.BORROW_STRESS] > CRIT["stress_above"]:
            why.append("loses at 100% borrow")
        if sum(x > 0 for x in s["years"].values()) < CRIT["years_positive"]:
            why.append("too few good years")
        if not res["artefact_free"] > CRIT["artefact_free_above"]:
            why.append("rests on artefact windows")
        if res["tradable"] < CRIT["tradable_share"] and "tradable" not in res["v"]["filt"]:
            why.append("too many untradable names")
        if res["v"]["filt"] in DIAGNOSTIC:
            why.append("a diagnostic (reads what is not known on day 0)")
        res["fails"] = why
        if not why:
            passed.append(res)
    print(f"  variants passing every criterion: {len(passed)} of {len(results)}")
    for res in passed:
        if FPS.BORROW_MAIN not in res.get("book", {}):
            res.setdefault("book", {})[FPS.BORROW_MAIN] = book_of(res, FPS.BORROW_MAIN)
    ranked = sorted(passed, key=lambda r: -r["book"][FPS.BORROW_MAIN].sharpe)
    pick, seen = [], set()
    for res in ranked:
        key = (res["v"]["hold"], res["v"]["cover"], res["v"]["stop"] is not None, res["v"]["mode"])
        if key in seen:
            continue
        seen.add(key)
        pick.append(res)
        if len(pick) >= CRIT["max_recommend"]:
            break
    for res in results:
        if res["fails"] and res["v"]["name"] in ("hold 20, close+1", "hold 60, close+1"):
            print(f"  {res['v']['name']}: fails on " + "; ".join(res["fails"]))
    drafts = []
    for i, res in enumerate(pick, 1):
        v = res["v"]
        spec = (f"R{i}: SHORT every S-1 or F-1 (original) filed by a company in the universe as it stood that day (a mapped"
                " phase 2 or later trial completed between 2017 and the filing date) "
                + ("" if v["filt"] == "all" else f"[{v['filt']}] ")
                + f"at the {'open' if v['mode'] == FPS.OPEN1 else 'close'} of the {'second' if v['mode'] == FPS.CLOSE2 else 'first'} "
                f"trading day after the EDGAR filing date, hedged long XBI of equal value; exit after {v['hold']} trading days"
                + (f" or at a {v['stop']:.0%} loss" if v["stop"] else "") + (" or the day after its next pricing (424B1/4/5)" if v["cover"] else "")
                + "; a vanished name counts 0; costs 1% a round trip plus borrow")
        drafts.append(dict(rule=f"R{i}", spec=spec, variant=v, discovery=dict(n=res["s"]["n"], mean_net_50=res["s"]["mean"],
                                                                         lo=res["s"]["lo"], net_100=res["net"][1.0])))
        print(f"  RECOMMENDED {spec}")
        bk = res["book"][FPS.BORROW_MAIN]
        print(f"    discovery: n {res['s']['n']}, net at 50% borrow {fmt(res['s']['mean'])} [{fmt(res['s']['lo'])}, {fmt(res['s']['hi'])}],"
              f" at 100% {fmt(res['net'][1.0])}, family p {res['family_p']:.3f}; book at 50% borrow: {fmt(bk.annual)} a year, Sharpe"
              f" {bk.sharpe:.2f}, max drawdown {fmt(bk.max_dd)}")
    if not pick:
        print("  NOTHING is recommended: no variant passes every criterion. The failures of the two baselines are above.")

    # ---- sizing for confirmation and the forward look (counts only) -------------------------------------------------------
    conf = [r for r in s1 if pday("2022-01-01") <= r["day0"] <= pday("2025-12-31")]
    fwd = [r for r in s1 if r["day0"] >= pday("2026-01-01")]
    for res in pick:
        sd = float(np.std([x[0] for x in res["events"]], ddof=1))
        n_c = sum(member_known(comp.get(r["cik"], []), r["day0"]) for r in conf)
        n_f = sum(member_known(comp.get(r["cik"], []), r["day0"]) for r in fwd)
        z = 2.2414 if len(pick) <= 2 else 2.3940             # one-sided 0.025 / k (Holm's first step)
        print(f"  {res['v']['name']}: 2022-25 events about {n_c} (before price filters), smallest detectable mean "
              f"{fmt((z + 0.8416) * sd / math.sqrt(max(n_c, 1)))}; 2026 to September about {n_f}")

    # ---- 8. the live universe -------------------------------------------------------------------------------------------------
    today = date.today()
    args.live_dir.mkdir(parents=True, exist_ok=True)
    live = [(c,) + current[c] for c, ds in comp.items() if member_known(ds, today) and c in current]
    with (args.live_dir / "live_universe.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["cik", "ticker", "ticker_seen"])          # a symbol as last seen: check it before trading
        w.writerows(sorted(live))
    print(f"\n  live universe written: {len(live)} companies with a mapped trial completed since 2017 and a symbol "
          f"({args.live_dir / 'live_universe.csv'}); the monitor reads it")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "recommended_rules.json").write_text(json.dumps(dict(drafts=drafts, prior_thirds=[float(x) for x in terc],
                                                                         luck_line=line), indent=1, default=str), encoding="utf-8")
    with (args.out_dir / "financing_variants.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["variant", "n", "companies", "gross", "placebo", "net_20", "net_50", "net_100", "net_150", "lo", "hi", "top3",
                    "median", "positive", "worst5", "t", "family_p", "artefact_free", "tradable", "fails"])
        for res in results:
            s = res["s"]
            w.writerow([res["v"]["name"], s["n"], s["companies"], res["gross"], res["placebo_mean"]] + [res["net"][b] for b in FPS.BORROWS]
                       + [s["lo"], s["hi"], s["top3"], s["median"], s["positive"], s["worst5"], res["t_gross"], res["family_p"],
                          res["artefact_free"], res["tradable"], "; ".join(res["fails"])])
    print("  written recommended_rules.json, financing_variants.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
