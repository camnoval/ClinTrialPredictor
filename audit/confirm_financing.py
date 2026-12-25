"""D-210 (2026-12-24): the ONE confirmation of the six S-1/F-1 rules (services/financing_rules.py, fixed and hashed before this
file existed) on filings of 2022-01-01 to 2025-12-31; then, only for rules that pass, the 2026 forward look (filings to
2026-09-30, prices to 2026-12-15). It runs once: the first run writes data\\live\\confirmation_D-210.json; another run refuses
unless --rerun-reason is given, and that reason is printed into the record.

A rule CONFIRMS when Holm's step-down over the six, at one-sided 2.5%, rejects its placebo null AND its mean trade after 1%
and 50% borrow is above 0. The placebo null: the same stocks entered on random days of 2022-25, 20 or more trading days from
any of the company's financing filings. Beside it, the family test: the largest t over the six against the same draws.

  .venv\\Scripts\\python.exe audit\\confirm_financing.py --events <D-208 registry_events.csv> --mapped <mapped csv>
      --census <price_cache_census.csv> --tickers <universe_tickers.csv> --out-dir <run folder> [--rerun-reason "..."]
"""
from __future__ import annotations

import argparse
import csv
import json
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
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

LIVE = ROOT / "data" / "live"
MARKER = "confirmation_D-210.json"
PLACEBOS = 500
SPAN, GAP = 250, 20
EQUITIES = (100_000.0, 1_000_000.0)


def d(s):
    return date.fromisoformat(s)


def fmt(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{100 * x:+6.1f}%"


def prepare(events, comp, pricing, fin, bars, xbi, first, last, prices_to, rng, member_from=FPA.FIRST):
    """The period's S-1/F-1 events of companies in the universe on the day, with prices to prices_to and placebo entries."""
    cut = d(prices_to)
    xb = {k: v for k, v in xbi.items() if k <= cut}
    memo, out = {}, []
    for r in events:
        if not (r["kind"] == "SHELF" and r["detail"] in ("S-1", "F-1") and d(first) <= r["day0"] <= d(last)):
            continue
        if not FPA.member_known(comp.get(r["cik"], []), r["day0"], member_from):
            continue
        key = (r["cik"], r["day0"].year)
        if key not in memo:
            got = bars(*key)
            memo[key] = FPS.build(got[1], xb, cut) if got else None
        p = memo[key]
        if p is None:
            continue
        e = {m: FPS.entry(p, r["day0"], m) for m in (FPS.CLOSE1, FPS.OPEN1)}
        if e[FPS.CLOSE1] is None:
            continue
        i0 = e[FPS.CLOSE1][0]
        nxt = [x for x in pricing[r["cik"]] if x > r["day0"]]
        k = FPS.first_after(p, nxt[0]) if nxt else None
        lo = FPS.first_after(p, max(r["day0"] - timedelta(days=SPAN), d(first)) - timedelta(days=1)) or 0
        hi = FPS.first_after(p, min(r["day0"] + timedelta(days=SPAN), d(last)))
        hi = len(p.days) - 1 if hi is None else hi
        blocked = [FPS.first_after(p, x - timedelta(days=1)) for x in fin[r["cik"]] + [r["day0"]]]
        ok = [i for i in range(lo, hi) if i + 1 < len(p.days) and all(b is None or abs(i - b) > GAP for b in blocked)]
        out.append(dict(r, px=p, e=e, cover=(k - i0) if k is not None and k > i0 else None, prior=FPS.prior(p, r["day0"]),
                        adv=FPS.adv(p, r["day0"]), plac=rng.choice(ok, size=PLACEBOS) if len(ok) >= 20 else None))
    return out


def trades(rule: FR.Rule, rows, placebo_draw=None):
    out = []
    for r in rows:
        if rule.prior_floor is not None and not (r["prior"] is not None and r["prior"] > rule.prior_floor):
            continue
        p = r["px"]
        if placebo_draw is None:
            e = r["e"][rule.mode]
        else:
            if r["plac"] is None:
                continue
            i = int(r["plac"][placebo_draw])
            s = p.open[i] if rule.mode == FPS.OPEN1 else p.close[i]
            if not (s > 0):
                continue
            e = (i, float(s), float(p.bench[i]))
        if e is None:
            continue
        pth, gone = FPS.path(p, e)
        g, n, why = FPS.trade(pth, gone, rule.hold, None, r["cover"] if rule.cover_at_pricing else None)
        if g is not None:
            out.append((g, n, r, why, e))
    return out


def tstat(v):
    v = np.asarray(v, float)
    return float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) if len(v) > 2 and v.std() > 0 else float("nan")


def book_for(tr, borrow, equity0, calendar):
    cix = {c: i for i, c in enumerate(calendar)}
    out = []
    for g, n, r, why, e in tr:
        i0, s0, b0 = e
        d0 = r["px"].days[i0]
        if d0 not in cix:
            continue
        j = min(i0 + n, len(r["px"].days) - 1)
        out.append(dict(start=cix[d0], stock=np.concatenate([[s0], r["px"].close[i0 + 1:j + 1]]),
                        bench=np.concatenate([[b0], r["px"].bench[i0 + 1:j + 1]]), sign=-1, vanished=why == "vanished",
                        cap=FR.ADV_SHARE * (r["adv"] or 0.0)))
    bk = FPS.book(out, calendar, slots=FR.SLOTS, borrow=borrow, round_trip=FR.ROUND_TRIP, equity0=equity0,
                  min_position=FR.MIN_POSITION)
    return bk, FPS.deployed(out, calendar, FR.SLOTS, equity0)


def look(title, rows, rules, xbi, first, last, prices_to, alpha, holm_):
    """One look: each rule's trades, its placebo p, (Holm), the family test, books. -> {rule: result}."""
    banner(title)
    res = {}
    for ru in rules:
        tr = trades(ru, rows)
        g = np.array([x[0] for x in tr])
        if len(g) < 5:
            res[ru.name] = dict(n=len(g), p=1.0, net=float("nan"))
            print(f"  {ru.name}: {len(g)} trades: too few")
            continue
        days = np.array([x[1] for x in tr])
        net = g - FR.ROUND_TRIP - FR.BORROW * days / 252
        stress = g - FR.ROUND_TRIP - FR.BORROW_STRESS * days / 252
        cik = [x[2]["cik"] for x in tr]
        lo, hi = FPS.cluster_interval(net, cik)
        draws = []
        for k in range(PLACEBOS):
            pg = np.array([x[0] for x in trades(ru, rows, k)])
            draws.append(tstat(pg) if len(pg) > 2 else 0.0)
        t = tstat(g)
        years = defaultdict(list)
        for x, rr in zip(net, [x[2] for x in tr]):
            years[rr["day0"].year].append(x)
        res[ru.name] = dict(n=len(g), companies=len(set(cik)), gross=float(g.mean()), net=float(net.mean()), lo=lo, hi=hi,
                            stress=float(stress.mean()), median=float(np.median(net)), top3=FPS.without_top(net, cik),
                            t=t, draws=np.array(draws), p=float(np.mean(np.array(draws) >= t)), trades=tr,
                            years={y: float(np.mean(v)) for y, v in sorted(years.items())})
    names = [n for n in res if "draws" in res[n]]
    fam = np.max(np.vstack([res[n]["draws"] for n in names]), axis=0) if names else np.array([0.0])
    rej = FR.holm({n: res[n]["p"] for n in res}, alpha) if holm_ else {n: res[n]["p"] <= alpha for n in res}
    cal = sorted(k for k in xbi if d(first) <= k <= d(prices_to))
    print(f"  {'rule':<5}{'n':>5}{'cos':>5}{'gross':>8}{'net@50%':>9}{'95% interval':>20}{'no top3':>9}{'net@100%':>9}"
          f"{'median':>8}{'t':>7}{'p':>7}{'family p':>9}  verdict")
    for ru in rules:
        r = res[ru.name]
        if "draws" not in r:
            continue
        r["family_p"] = float(np.mean(fam >= r["t"]))
        r["confirmed"] = bool(rej.get(ru.name)) and r["net"] > 0
        print(f"  {ru.name:<5}{r['n']:>5}{r['companies']:>5}{fmt(r['gross']):>8}{fmt(r['net']):>9}  [{fmt(r['lo'])},{fmt(r['hi'])}]"
              f"{fmt(r['top3']):>9}{fmt(r['stress']):>9}{fmt(r['median']):>8}{r['t']:>7.2f}{r['p']:>7.3f}{r['family_p']:>9.3f}  "
              + ("CONFIRMED" if r["confirmed"] else "not confirmed"))
        print(f"       each year at 50% borrow: " + "; ".join(f"{y} {fmt(v)}" for y, v in r["years"].items()))
    for ru in rules:
        r = res[ru.name]
        if "trades" not in r:
            continue
        for eq in EQUITIES:
            for b in (FR.BORROW, FR.BORROW_STRESS):
                bk, dep = book_for(r["trades"], b, eq, cal)
                print(f"  {ru.name} book ${eq:,.0f}, borrow {b:.0%}: " + ("RUINED (equity reached 0); " if bk.ruined else "")
                      + f"a year {fmt(bk.annual)}, Sharpe {bk.sharpe:5.2f}, max drawdown "
                      f"{fmt(bk.max_dd)}, worst 20 days {fmt(bk.worst_20d)}; trades {bk.taken}, skipped {bk.skipped}; dollars at work "
                      f"${dep:,.0f} on average ({dep / eq:.0%} of equity)")
    return res


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--live-dir", type=Path, default=LIVE)
    ap.add_argument("--rerun-reason", default="")
    args = ap.parse_args()
    banner("D-210: THE ONE CONFIRMATION OF THE S-1/F-1 RULES, 2022-25 (then 2026 for any that pass)")
    print(f"  rules digest {FR.digest()} (docs/Handoff.md records it; the gate checks it)")
    for ru in FR.RULES:
        print(f"    {ru.name}: hold {ru.hold}, entry {ru.mode}, cover at pricing {ru.cover_at_pricing}, prior floor {ru.prior_floor}")
    marker = args.live_dir / MARKER
    if marker.exists():
        if not args.rerun_reason:
            print(f"!! {marker} exists: the confirmation has run. It runs once; give --rerun-reason to run again (it is recorded).")
            return 2
        print(f"  RERUN, reason given: {args.rerun_reason} (the first run's record stays in {marker})")
    rng = np.random.default_rng(20261224)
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
    bars, _other, xbi, _cur = FPA.price_sources(args.census, args.tickers)
    rows = prepare(events, comp, pricing, fin, bars, xbi, FR.CONFIRM_FIRST, FR.CONFIRM_LAST, FR.CONFIRM_PRICES_TO, rng)
    print(f"  2022-25 S-1/F-1 events of companies in the universe on the day, priced: {len(rows)}")
    res = look("CONFIRMATION 2022-25 (Holm over the six at one-sided 2.5%; placebo nulls from the same stocks)", rows, FR.RULES,
               xbi, FR.CONFIRM_FIRST, FR.CONFIRM_LAST, FR.CONFIRM_PRICES_TO, FR.ALPHA, True)
    confirmed = [ru for ru in FR.RULES if res.get(ru.name, {}).get("confirmed")]
    print(f"\n  CONFIRMED: {', '.join(r.name for r in confirmed) or 'none'}")
    fwd = {}
    if confirmed:
        rows26 = prepare(events, comp, pricing, fin, bars, xbi, FR.FORWARD_FIRST, FR.FORWARD_LAST, FR.FORWARD_PRICES_TO, rng)
        print(f"  2026 events (to {FR.FORWARD_LAST}), priced: {len(rows26)}")
        fwd = look("THE 2026 LOOK, the confirmed rules only (one-sided 5% each)", rows26, confirmed, xbi, FR.FORWARD_FIRST,
                   FR.FORWARD_LAST, FR.FORWARD_PRICES_TO, FR.ALPHA_FORWARD, False)
    args.live_dir.mkdir(parents=True, exist_ok=True)
    summary = dict(digest=FR.digest(), rerun_reason=args.rerun_reason, confirmed=[r.name for r in confirmed],
                   confirmation={n: {k: v for k, v in r.items() if k not in ("draws", "trades")} for n, r in res.items()},
                   forward={n: {k: v for k, v in r.items() if k not in ("draws", "trades")} for n, r in fwd.items()})
    if not marker.exists():
        marker.write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "confirmation.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    with (args.out_dir / "confirmation_trades.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["look", "rule", "cik", "day0", "gross", "days", "why"])
        for look_name, rr in (("2022-25", res), ("2026", fwd)):
            for n, r in rr.items():
                for g, days, row, why, _e in r.get("trades", []):
                    w.writerow([look_name, n, row["cik"], row["day0"].isoformat(), f"{g:.6f}", days, why])
    print(f"  written {marker.name} (the record), confirmation.json, confirmation_trades.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
