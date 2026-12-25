"""D-210 (2026-12-24): four more MECHANICS ideas, discovery only (no price after 2021-12-31), from data already on disk. Each is a
SHORT hedged with XBI, the universe as it stood on the day, entry no earlier than the information was public, costs 1% a
round trip and 50% a year of borrow (100% beside), a luck line from the same stocks on random days. Nothing here confirms;
a pass lists the idea for its own logged rules (D-211), the S-1/F-1 way.

  REVERSE_SPLIT   the day a reverse split takes effect (the actual close jumps 1.8x or more against the adjusted close;
                  the split is announced before it takes effect); entry at that day's close; holds 20, 60, 120
  LOCKUP          180 days after the listing (the first day of the company's price series, 2010 on); entry 5 trading days
                  before; holds 10 and 25 (out 5 and 20 days after); the date is known from the listing day on
  S1_AMENDMENT    the first S-1/A or F-1/A within 120 days of the company's S-1/F-1 (the deal moving toward pricing);
                  entry the day after its filing date; holds 10, 20, 60
  REPEAT_ISSUER   a 424B5 by a company with 2 or more other offerings (424B1/4/5) in the 730 days before; entry the day after;
                  holds 5, 20, 60

  .venv\\Scripts\\python.exe audit\\mechanics_probe.py --events <D-208 registry_events.csv> --mapped <mapped csv>
      --census <price_cache_census.csv> --tickers <universe_tickers.csv> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import financing_paths as FPA  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import sec_events as SE  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

CUTOFF = date(2021, 12, 31)
FIRST = date(2017, 1, 1)
HOLDS = {"REVERSE_SPLIT": (20, 60, 120), "LOCKUP": (10, 25), "S1_AMENDMENT": (10, 20, 60), "REPEAT_ISSUER": (5, 20, 60)}
PLACEBOS, SPAN, GAP = 200, 250, 20
BORROW, STRESS, ROUND = 0.50, 1.00, 0.01
AMEND_FORMS = frozenset({"S-1", "F-1", "S-1/A", "F-1/A"})


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


def amendment_rows(first=(2016, 4), last=(2021, 4)) -> list:
    from trial_pos.services import sec_filings as SEC
    out = []
    for y, q in SEC.quarters(first, last):
        path = next((ROOT / SEC.index_local(y, q, n) for n in SEC.INDEX_NAMES if (ROOT / SEC.index_local(y, q, n)).exists()), None)
        if path is not None:
            out += SE.parse_index(SEC.decode_index(path.read_bytes()).splitlines(), AMEND_FORMS)[0]
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rng = np.random.default_rng(20261225)
    banner("D-210: FOUR MECHANICS IDEAS, DISCOVERY ONLY (to 2021-12-31; the universe on the day; nothing confirms)")
    events = FPA.read_events(args.events)
    comp = FPA.read_mapped(args.mapped)
    bars, _o, xbi, _c = FPA.price_sources(args.census, args.tickers)
    xbi = {k: v for k, v in xbi.items() if k <= CUTOFF}
    memo = {}

    def px(cik, year):
        if (cik, year) not in memo:
            got = bars(cik, year)
            memo[(cik, year)] = FPS.build(got[1], xbi, CUTOFF) if got else None
        return memo[(cik, year)]

    fin = defaultdict(list)
    offers = defaultdict(list)
    for r in events:
        if r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER"):
            fin[r["cik"]].append(r["day0"])
        if r["kind"] in ("FINANCING_PRE", "FINANCING_OTHER"):
            offers[r["cik"]].append((r["day0"], r["detail"]))
    member = lambda c, d0: FPA.member_known(comp.get(c, []), d0)          # noqa: E731
    items = defaultdict(list)                                         # kind -> [(cik, px, entry index, day0)]
    for c in comp:
        seen_split, listed = set(), None
        for y in range(2016, 2022):
            p = px(c, y)
            if p is None:
                continue
            for t in FPS.reverse_splits(p):
                d0 = p.days[t]
                if d0.year == y and FIRST <= d0 <= CUTOFF and d0 not in seen_split:
                    seen_split.add(d0)
                    items["REVERSE_SPLIT"].append((c, p, t, d0))
            if listed is None and p.days[0] >= date(2010, 1, 1) and p.days[0].year <= y:
                listed = (p.days[0], p)
        if listed:
            first_day, p = listed
            j = FPS.lockup_entry(p, first_day)
            if j is not None and FIRST <= p.days[j] <= CUTOFF:
                items["LOCKUP"].append((c, p, j, p.days[j]))
    rows = amendment_rows()
    orig = defaultdict(list)
    for r in rows:
        if r.form in ("S-1", "F-1"):
            orig[r.cik].append(r.filed)
    done = set()
    for r in sorted(rows, key=lambda r: r.filed):
        if r.form in ("S-1/A", "F-1/A") and r.cik in comp and FIRST <= r.filed <= CUTOFF:
            base = [o for o in orig[r.cik] if 0 <= (r.filed - o).days <= 120]
            if base and (r.cik, base[-1]) not in done:
                done.add((r.cik, base[-1]))
                p = px(r.cik, r.filed.year)
                i = FPS.first_after(p, r.filed) if p else None
                if i is not None:
                    items["S1_AMENDMENT"].append((r.cik, p, i, r.filed))
    for c, lst in offers.items():
        for d0, form in lst:
            if form == "424B5" and FIRST <= d0 <= CUTOFF and sum(1 for x, _f in lst if 0 < (d0 - x).days <= 730) >= 2:
                p = px(c, d0.year)
                i = FPS.first_after(p, d0) if p else None
                if i is not None:
                    items["REPEAT_ISSUER"].append((c, p, i, d0))
    print("  events found: " + "; ".join(f"{k} {len(v)}" for k, v in items.items()))

    cells = []
    for kind, lst in items.items():
        keep = [(c, p, i, d0) for c, p, i, d0 in lst if member(c, d0)]
        print(f"\n  {kind}: {len(lst)} events, {len(keep)} with the company in the universe on the day")
        plac = []
        for c, p, i, d0 in keep:
            lo = FPS.first_after(p, d0 - timedelta(days=SPAN)) or 0
            hi = FPS.first_after(p, d0 + timedelta(days=SPAN)) or len(p.days) - 1
            blocked = [i] + [FPS.first_after(p, x) for x in fin[c]]
            ok = [k for k in range(lo, hi) if k + 1 < len(p.days) and all(b is None or abs(k - b) > GAP for b in blocked)]
            plac.append(rng.choice(ok, size=PLACEBOS) if len(ok) >= 20 else None)
        for h in HOLDS[kind]:
            got, cik, yrs = [], [], []
            for (c, p, i, d0), pl in zip(keep, plac):
                pth, gone = FPS.path(p, (i, float(p.close[i]), float(p.bench[i])))
                g, n, _w = FPS.trade(pth, gone, h)
                if g is not None:
                    got.append((g, n, pl, p))
                    cik.append(c)
                    yrs.append(d0.year)
            if len(got) < 15:
                print(f"    hold {h}: {len(got)} trades: too few")
                continue
            g = np.array([x[0] for x in got])
            n = np.array([x[1] for x in got])
            net = g - ROUND - BORROW * n / 252
            t = g.mean() / (g.std(ddof=1) / math.sqrt(len(g)))
            draws = []
            for k in range(PLACEBOS):
                pg = []
                for _g, _n, pl, p in got:
                    if pl is None:
                        continue
                    i = int(pl[k])
                    a, gone = FPS.path(p, (i, float(p.close[i]), float(p.bench[i])))
                    x = FPS.trade(a, gone, h)[0]
                    if x is not None:
                        pg.append(x)
                pg = np.array(pg)
                draws.append(pg.mean() / (pg.std(ddof=1) / math.sqrt(len(pg))) if len(pg) > 2 and pg.std() > 0 else 0.0)
            lo, hi = FPS.cluster_interval(net, cik)
            by = defaultdict(list)
            for x, y in zip(net, yrs):
                by[y].append(x)
            c_ = dict(kind=kind, hold=h, n=len(g), companies=len(set(cik)), gross=float(g.mean()), net=float(net.mean()), lo=lo, hi=hi,
                      stress=float((g - ROUND - STRESS * n / 252).mean()), top3=FPS.without_top(net, cik), median=float(np.median(net)),
                      t=float(t), draws=np.array(draws), years={y: float(np.mean(v)) for y, v in sorted(by.items())})
            cells.append(c_)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    fam = np.max(np.vstack([c["draws"] for c in cells]), axis=0) if cells else np.array([0.0])
    banner("THE CELLS (short trades, net of 1% and 50% borrow; luck line over every cell here)")
    print(f"  family luck line: the largest t over {len(cells)} cells reaches {np.quantile(fam, 0.95):.2f} at its 95th percentile")
    print(f"  {'kind':<15}{'hold':>5}{'n':>6}{'cos':>5}{'gross':>8}{'net@50%':>9}{'95% interval':>20}{'no top3':>9}{'net@100%':>9}"
          f"{'median':>8}{'t':>7}{'fam p':>7}  verdict")
    with (args.out_dir / "mechanics_cells.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["kind", "hold", "n", "companies", "gross", "net_50", "lo", "hi", "net_100", "top3", "median", "t", "family_p", "years"])
        for c in cells:
            c["family_p"] = float(np.mean(fam >= c["t"]))
            ok = (c["n"] >= 40 and c["lo"] > 0 and c["family_p"] < 0.05 and c["top3"] > 0 and c["stress"] > 0
                  and sum(v > 0 for v in c["years"].values()) >= 4)
            print(f"  {c['kind']:<15}{c['hold']:>5}{c['n']:>6}{c['companies']:>5}{fmt(c['gross']):>8}{fmt(c['net']):>9}"
                  f"  [{fmt(c['lo'])},{fmt(c['hi'])}]{fmt(c['top3']):>9}{fmt(c['stress']):>9}{fmt(c['median']):>8}{c['t']:>7.2f}"
                  f"{c['family_p']:>7.3f}  {'a CANDIDATE for its own logged rules (D-211)' if ok else ''}")
            print(f"       each year: " + "; ".join(f"{y} {fmt(v)}" for y, v in c["years"].items()))
            w.writerow([c[k] for k in ("kind", "hold", "n", "companies", "gross", "net", "lo", "hi", "stress", "top3", "median", "t",
                                       "family_p")] + [c["years"]])
    print("\n  written mechanics_cells.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
