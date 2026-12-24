"""D-207 (2026-12-24): the breadth trade, step 2: the primary and eight variations, one look each, rules in
services/breadth_trade.py fixed before any return is read. Reads no outcome label anywhere: scores and returns only.

  PANEL: each month-end t from April 2017: the latest AACT slice on or before t for every universe trial (gaps
         carried forward), its window, its lead sponsor then (a changed sponsor must be the mapped company),
         its company's price and size at t; coverage printed before any return.
  LOOKS: primary (frozen model score, window -3/+6 months, all sizes) at one-sided 97.5%; V1-V8 at 1 - 0.025/8.
Writes breadth_trade_months.csv (month, look, return) and breadth_trade.json.

  .venv\\Scripts\\python.exe audit\\breadth_trade.py --mapped <2017-25 mapped> --census <price_cache_census.csv>
      [--tickers universe_tickers.csv ...] --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_company_facts as FC  # noqa: E402
import price_cache_census as PCC  # noqa: E402
import price_history_queue as PQ  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
from trial_pos.services import breadth_names as BN  # noqa: E402
from trial_pos.services import breadth_trade as BT  # noqa: E402
from trial_pos.services import market_dated_ticker as DT  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.advancement_label import PHASE_RANK  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

SLICES = ROOT / "data" / "aact_slices"
FIRST_MONTH, LAST_MONTH = date(2017, 4, 30), date(2025, 12, 31)
NEAR_DAYS = 5                      # a month-end price must be within this many days before the month's end


def pday(s):
    s = (s or "").strip()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def month_ends(first: date, last: date) -> list:
    out, d = [], date(first.year, first.month, 1)
    while d <= last:
        nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        out.append(nxt - timedelta(days=1))
        d = nxt
    return out


def at_or_before(closes: dict, days: list, t: date):
    """The close on the last trading day within NEAR_DAYS before or on t."""
    for k in range(NEAR_DAYS + 1):
        d = t - timedelta(days=k)
        if d in closes and closes[d]:
            return closes[d]
    return None


def load_series(sym: str, label: str):
    """(adjusted closes, actual closes) from the cache the census named; actual for market value (D-180)."""
    for lab, kind, pathf in PCC.caches():
        if lab != label:
            continue
        try:
            b = pathf(sym).read_bytes()
        except OSError:
            return {}, {}
        try:
            if kind == "y":
                return MP.parse_chart(b).closes, MS.yahoo_actual_closes(b)
            rows = json.loads(b)
            adj = MP.parse_tiingo_prices(b)
            act = {pday(r.get("date")): float(r["close"]) for r in rows if r.get("close") and pday(r.get("date"))}
            return adj, act
        except (ValueError, KeyError, MP.NoData):
            return {}, {}
    return {}, {}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--diagnose", type=Path, default=None,
                    help="D-207 diagnosis: D-199's backtest_events.csv; prints D1-D5 for the primary (no new verdict)")
    args = ap.parse_args()
    rule("D-207, THE BREADTH TRADE: THE PRIMARY AND EIGHT VARIATIONS (rules fixed before; no outcome label read)")

    # ---- the universe and its scores ----------------------------------------------------------------------
    with args.mapped.open(encoding="utf-8-sig", newline="") as h:
        uni = {r["nct_id"]: r for r in csv.DictReader(h) if (r.get("cik") or "").strip().isdigit()}
    frozen = RMR.registration_only_fit()
    print(frozen.line)
    _l, features_dir, _m = I.target_dirs(RMR.TARGET)
    feats = {r[I.NCT]: r for r in I.read_rows(features_dir / RF.FEATURES, (I.NCT,))}
    ids = sorted(n for n in uni if n in feats and (PHASE_RANK.get(feats[n].get("phase", "")) or -1) >= 2)
    rows = [feats[n] for n in ids]
    score = dict(zip(ids, np.asarray(frozen.predict(rows), dtype=float) - np.asarray(frozen.phase_rate(rows), dtype=float)))
    phase = {n: PHASE_RANK.get(feats[n].get("phase", "")) for n in ids}
    cik_of = {n: int(uni[n]["cik"]) for n in ids}
    print(f"  universe: {len(uni):,} mapped trials with an SEC company; phase 1/2 or later with features {len(ids):,}; "
          f"companies {len(set(cik_of.values())):,}")

    # ---- the slices: each trial's as-of history -----------------------------------------------------------
    hist = defaultdict(list)            # nct -> [(slice date, completion, is_actual, sponsor)]
    snaps = []
    for f in sorted(SLICES.glob("*.csv.gz")):
        d = date(int(f.name[:4]), int(f.name[4:6]), int(f.name[6:8]))
        snaps.append(d)
        with gzip.open(f, "rt", encoding="utf-8", newline="") as h:
            for r in csv.DictReader(h):
                n = r["nct_id"]
                if n not in score:
                    continue
                c = pday(r.get("primary_completion_date"))
                t = (r.get("primary_completion_date_type") or "").upper()
                is_act = t == "ACTUAL" if t else (c is not None and c <= d)
                hist[n].append((d, c, is_act, (r.get("lead_sponsor_name") or "").strip()))
    print(f"  slices {len(snaps)} ({snaps[0]} to {snaps[-1]}); universe trials seen in a slice {len(hist):,} of {len(ids):,}")
    latest_sponsor = {n: h[-1][3] for n, h in hist.items()}

    # ---- SEC names (the sponsor check), tickers, prices, sizes -----------------------------------------------
    ciks = set(cik_of.values())
    names = DT.dated_names(PQ.index_rows(2015, 2026, ciks), ciks)
    sym_of = {}
    with args.census.open(encoding="utf-8-sig", newline="") as h:
        for r in csv.DictReader(h):
            if r.get("symbol") and r.get("cache") and r["cik"].isdigit():
                sym_of.setdefault(int(r["cik"]), (r["symbol"], r["cache"]))
    year_sym = {}
    for f in args.tickers:
        with f.open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and not r.get("why"):
                    lab = "tiingo 2008-" if r.get("source") == "tiingo" else "yahoo 2008-"
                    year_sym[(int(r["cik"]), int(r["year"]))] = (r["symbol"], lab)
    series = {}

    def prices(cik: int, year: int):
        key = year_sym.get((cik, year)) or year_sym.get((cik, year - 1)) or sym_of.get(cik)
        if not key:
            return None
        if key not in series:
            series[key] = load_series(*key)
        return series[key]

    xbi = MP.parse_chart((PQ.PRICES_2008 / "XBI.json").read_bytes()).closes
    facts = {}

    def cap_at(cik: int, t: date, actual: dict):
        if cik not in facts:
            try:
                facts[cik] = MS.shares(FC.cache_path(cik).read_bytes())
            except OSError:
                facts[cik] = []
        v, _f = MS.value_as_of(facts[cik], t)
        px = at_or_before(actual, [], t) if actual else None
        return v * px if v and px else None

    # ---- the panel: one record per month -----------------------------------------------------------------------
    months = month_ends(FIRST_MONTH, LAST_MONTH)
    sponsor_ok = {}
    cover = Counter()
    panel = []                          # per month: dict(trials=[...], ret={cik: next month's abnormal return or None})
    for k, t in enumerate(months[:-1]):
        t1 = months[k + 1]
        recs = []
        for n in ids:
            h = hist.get(n)
            if not h or h[0][0] > t:
                continue
            last = None
            for rec in h:                               # the latest slice on or before t (a gap carries forward)
                if rec[0] <= t:
                    last = rec
                else:
                    break
            d, comp, is_act, sp = last
            if not any(BT.active(t, comp, is_act, h[0][0], w) for w in (BT.WINDOW,) + tuple(BT.WINDOWS.values())):
                continue
            cik = cik_of[n]
            key = (n, sp)
            if key not in sponsor_ok:
                same_now = BN.normal(sp) == BN.normal(latest_sponsor.get(n, ""))
                sponsor_ok[key] = same_now or BN.same_entity(sp, [x for _d, x in names.get(cik, [])])
            if not sponsor_ok[key]:
                cover["sponsor then is not the mapped company"] += 1
                continue
            px = prices(cik, t.year)
            if not px or at_or_before(px[0], [], t) is None:
                cover["no price at entry"] += 1
                continue
            cap = cap_at(cik, t, px[1])
            slp = BT.slips([(r[0], r[1]) for r in h], t)
            recs.append(dict(n=n, cik=cik, comp=comp, act=is_act, first=h[0][0], score=score[n], slips=slp, phase=phase[n], cap=cap))
            cover["active and priced"] += 1
        ret = {}
        for cik in {r["cik"] for r in recs}:
            px = prices(cik, t.year)
            a0, a1 = at_or_before(px[0], [], t), at_or_before(px[0], [], t1)
            x0, x1 = at_or_before(xbi, [], t), at_or_before(xbi, [], t1)
            ret[cik] = None if (a1 is None or x0 is None or x1 is None) else (a1 / a0 - 1) - (x1 / x0 - 1)
        panel.append(dict(t=t, t1=t1, recs=recs, ret=ret))
    rule("THE PANEL (coverage only: no return grouped by any signal)")
    print("  trial-months: " + "; ".join(f"{k} {v:,}" for k, v in cover.most_common()))
    act = [len(p["recs"]) for p in panel]
    print(f"  months {len(panel)}; active trials per month median {int(np.median(act))}, min {min(act)}, max {max(act)}; "
          f"companies per month median {int(np.median([len(p['ret']) for p in panel]))}")
    vanished = sum(1 for p in panel for v in p["ret"].values() if v is None)
    print(f"  company-months whose next month is missing (worst case applied): {vanished:,}")

    # ---- the looks ---------------------------------------------------------------------------------------------
    def configure(name):
        c = dict(window=BT.WINDOW, signal="model", conc=False, cap_max=None, phase_max=None, long_only=False)
        c.update({"V1": dict(signal="slips"), "V2": dict(signal="both"), "V3": dict(conc=True), "V4": dict(window=BT.WINDOWS["V4"]),
                  "V5": dict(window=BT.WINDOWS["V5"]), "V6": dict(cap_max=BT.SMALL_CAP), "V7": dict(phase_max=BT.PHASE_MAX_V7),
                  "V8": dict(long_only=True)}.get(name, {}))
        return c

    def month_arrays(p, c):
        rs = [r for r in p["recs"] if BT.active(p["t"], r["comp"], r["act"], r["first"], c["window"])
              and (c["cap_max"] is None or (r["cap"] is not None and r["cap"] < c["cap_max"]))
              and (c["phase_max"] is None or (r["phase"] is not None and r["phase"] <= c["phase_max"]))]
        if len(rs) < 10:
            return None
        keys = [r["n"] for r in rs]
        if c["signal"] == "model":
            s = [r["score"] for r in rs]
        elif c["signal"] == "slips":
            s = [-r["slips"] for r in rs]
        else:
            a = BT.rank_weights([r["score"] for r in rs], keys)
            b = BT.rank_weights([-r["slips"] for r in rs], keys)
            s = list((a + b) / 2)
        w = BT.rank_weights(s, keys)
        bw = np.array([BT.band_weight(r["cap"])[1] for r in rs])
        if c["conc"]:
            per = Counter(r["cik"] for r in rs)
            bw = bw / np.array([per[r["cik"]] for r in rs])
        comp = sorted({r["cik"] for r in rs})
        ix = {x: i for i, x in enumerate(comp)}
        return dict(w=w, bw=bw, ci=np.array([ix[r["cik"]] for r in rs]), comp=comp, ret=[p["ret"].get(x) for x in comp])

    def run(arrs, c, rng=None):
        series, contribs = [], []
        for a in arrs:
            if a is None:
                continue
            w = a["w"] if rng is None else rng.permutation(a["w"])
            net = np.bincount(a["ci"], weights=w * a["bw"], minlength=len(a["comp"]))
            lo, sh = BT.books({a["comp"][i]: net[i] for i in range(len(net)) if net[i] != 0})
            r, cb = BT.month_return(lo, sh, dict(zip(a["comp"], a["ret"])), long_only=c["long_only"])
            series.append(r)
            contribs.append(cb)
        return series, contribs

    if args.diagnose:
        return diagnose(args, panel, configure, month_arrays, run, cik_of, prices, year_sym, sym_of)
    out, summary = [], {}
    for name in ("PRIMARY",) + BT.VARIANTS:
        c = configure(name)
        arrs = [month_arrays(p, c) for p in panel]
        series, contribs = run(arrs, c)
        rng = np.random.default_rng(BT.SEED)
        luck = [float(np.mean(run(arrs, c, rng)[0])) for _ in range(BT.LUCK)]
        lv = BT.LEVEL if name == "PRIMARY" else BT.LEVEL_VARIANT
        look = BT.verdict(series, contribs, luck, lv)
        summary[name] = dict(config={k: (list(v) if isinstance(v, tuple) else v) for k, v in c.items()}, **look._asdict())
        if name == "PRIMARY":
            rule(f"THE PRIMARY LOOK, one-sided {100 * BT.LEVEL:.1f}%")
        elif name == "V1":
            rule(f"THE EIGHT VARIATIONS, each one-sided {100 * BT.LEVEL_VARIANT:.2f}% (Bonferroni)")
        label = {"PRIMARY": "primary: model, -3/+6 months, all", "V1": "V1 slippage alone", "V2": "V2 model + slippage",
                 "V3": "V3 concentration-weighted", "V4": "V4 window -1/+3", "V5": "V5 window -6/+12", "V6": "V6 under $2 billion",
                 "V7": "V7 phase 1/2 and 2", "V8": "V8 long only"}[name]
        print(f"  {label:36s} months {look.months:3d}: mean {100 * look.mean:+.2f}% a month; lower {100 * look.lower:+.2f}%; "
              f"without the top {BT.TOP_K} {100 * look.without_top:+.2f}%; luck share {look.luck_share:.3f}  ->  {look.verdict}")
        out += [(p_t, name, f"{r:.6f}") for p_t, r in zip([p["t"] for p, a in zip(panel, arrs) if a is not None], series)]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "breadth_trade_months.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("month", "look", "return"))
        w.writerows(out)
    (args.out_dir / "breadth_trade.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    print("\n  written breadth_trade_months.csv and breadth_trade.json. Any EDGE goes to the forward test first.")
    return 0


def diagnose(args, panel, configure, month_arrays, run, cik_of, prices, year_sym, sym_of) -> int:
    """D-207's diagnosis (the looks are spent and stand): where the primary's return comes from. No verdict."""
    rule("DIAGNOSIS OF THE PRIMARY (the nine looks stand as recorded; this explains them, it decides nothing)")
    c = configure("PRIMARY")
    arrs = [month_arrays(p, c) for p in panel]
    series, contribs = run(arrs, c)
    months = [p for p, a in zip(panel, arrs) if a is not None]
    with args.diagnose.open(encoding="utf-8-sig", newline="") as h:
        ev = [r for r in csv.DictReader(h) if r["era"] == "2017 to 2025" and r["nct_id"] in cik_of]
    # D1: the panel's month against D-199's verified announcement return
    pairs, readout_cm = [], set()
    for e in ev:
        d0, cik = date.fromisoformat(e["day0_trading"]), cik_of[e["nct_id"]]
        for p in panel:
            if p["t"] < d0 <= p["t1"]:
                readout_cm.add((cik, p["t"]))
                r = p["ret"].get(cik)
                if r is None:
                    px = prices(cik, p["t"].year)
                    if px:
                        a0, a1 = at_or_before(px[0], [], p["t"]), at_or_before(px[0], [], p["t1"])
                        r = (a1 / a0 - 1) if a0 and a1 else None
                if r is not None:
                    pairs.append((float(e["return"]), r))
                break
    if pairs:
        a = np.array(pairs)
        print(f"  D1 positive control: {len(a)} of {len(ev)} D-199 readouts have a panel month; correlation of that month's return "
              f"with D-199's announcement return {np.corrcoef(a[:, 0], a[:, 1])[0, 1]:+.2f}; sign agreement {np.mean(np.sign(a[:, 0]) == np.sign(a[:, 1])):.0%} "
              f"(a working panel: strongly positive)")
    # D2: readout company-months against the rest
    inside = [sum(v for (ck, v) in cb.items() if (ck, p["t"]) in readout_cm) for p, cb in zip(months, contribs)]
    outside = [sum(v for (ck, v) in cb.items() if (ck, p["t"]) not in readout_cm) for p, cb in zip(months, contribs)]
    print(f"  D2 the primary's mean {100 * np.mean(series):+.2f}% a month = company-months holding a known readout "
          f"{100 * np.mean(inside):+.2f}% + all other company-months {100 * np.mean(outside):+.2f}%")
    # D3: book composition
    big, tot, by = 0.0, 0.0, Counter()
    for p, a in zip(panel, arrs):
        if a is None:
            continue
        net = np.bincount(a["ci"], weights=a["w"] * a["bw"], minlength=len(a["comp"]))
        lo, sh = BT.books({a["comp"][i]: net[i] for i in range(len(net)) if net[i] != 0})
        caps = {}
        for r in p["recs"]:
            caps[r["cik"]] = r["cap"]
        for book in (lo, sh):
            for ck, w in book.items():
                tot += w
                by[ck] += w
                if (caps.get(ck) or 0) >= 1e10:
                    big += w
    print(f"  D3 share of book weight in companies over $10 billion: {big / tot:.0%}; the ten heaviest companies hold "
          f"{sum(v for _c, v in by.most_common(10)) / tot:.0%} (ciks {', '.join(str(c) for c, _v in by.most_common(10))})")
    # D4: extreme company-months
    ext = [(p["t"], ck, r) for p in panel for ck, r in p["ret"].items() if r is not None and (r > 1.5 or r < -0.85)]
    print(f"  D4 company-months beyond +150% or -85%: {len(ext)}" + ("; first: " + "; ".join(
        f"{t:%Y-%m} cik {ck} {100 * r:+.0f}% ({(year_sym.get((ck, t.year)) or sym_of.get(ck) or ('?', ''))[0]})" for t, ck, r in ext[:8]) if ext else ""))
    # D5: style tilts of the books
    lc, sc_, lm, sm = [], [], [], []
    for k, (p, a) in enumerate(zip(panel, arrs)):
        if a is None or k < 12:
            continue
        net = np.bincount(a["ci"], weights=a["w"] * a["bw"], minlength=len(a["comp"]))
        caps = {r["cik"]: r["cap"] for r in p["recs"]}
        past = {}
        for ck in a["comp"]:
            rs = [panel[j]["ret"].get(ck) for j in range(k - 12, k)]
            rs = [x for x in rs if x is not None]
            past[ck] = float(np.prod([1 + x for x in rs]) - 1) if len(rs) >= 9 else None
        for i, ck in enumerate(a["comp"]):
            (lc if net[i] > 0 else sc_).append(caps.get(ck))
            (lm if net[i] > 0 else sm).append(past[ck])
    med = lambda v: float(np.median([x for x in v if x is not None])) if any(x is not None for x in v) else float("nan")  # noqa: E731
    print(f"  D5 long book against short book: median value ${med(lc) / 1e9:,.2f} B vs ${med(sc_) / 1e9:,.2f} B; median past-year abnormal "
          f"return {100 * med(lm):+.1f}% vs {100 * med(sm):+.1f}%")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
