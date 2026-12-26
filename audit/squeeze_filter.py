"""D-215 (2026-12-24): R5's squeeze-risk filter (services/squeeze.py), explored on 2017-21 and decided ONCE on 2022-26 by the rule
fixed in squeeze.decide before the run: ADOPTED when, on 2022-26's R5 trades, the kept trades' mean after 1% and 50% borrow is
within 2 points of all trades', fewer of them lose more than 50%, and their worst 5% is better. A trade's trials and their
completion dates are as the monthly AACT slices showed them on the filing date (no later record). Adopted: the monitor
skips such signals (data\\live\\squeeze_D-215.json). Also: the stress test (services/stress.py) on all and on kept trades.

  .venv\\Scripts\\python.exe audit\\squeeze_filter.py --events <D-208 registry_events.csv> --mapped <mapped> --census <census>
      --tickers <tickers> --out-dir <run folder> [--slices data\\aact_slices_monthly]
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
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services import registry_events as RE  # noqa: E402
from trial_pos.services import squeeze as SQ  # noqa: E402
from trial_pos.services import stress as ST  # noqa: E402
from trial_pos.services.advancement_label import PHASE_RANK  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

LIVE = ROOT / "data" / "live"
SLICES = ROOT / "data" / "aact_slices_monthly"
R5 = next(r for r in FR.RULES if r.name == "R5")
PERIODS = (("discovery 2017-21", "2017-01-01", "2021-12-31", "2021-12-31"),
           ("test 2022-25", FR.CONFIRM_FIRST, FR.CONFIRM_LAST, FR.CONFIRM_PRICES_TO),
           ("test 2026", FR.FORWARD_FIRST, FR.FORWARD_LAST, FR.FORWARD_PRICES_TO))


def load_trials(slices: Path, mapped: dict) -> dict:
    """{cik: [(nct, [Rec], [seen_until])]} for the mapped trials of phase 2 or later (the latest record's phase)."""
    import registry_events as REA
    ids = set(mapped)
    hist, _snaps, _pairs, _flags = REA.read_slices(slices, ids)
    out = defaultdict(list)
    for n, (recs, until) in hist.items():
        if PHASE_RANK.get(recs[-1].phase, -1) >= 2:
            out[mapped[n]].append((n, recs, until))
    return out


def trials_on(by_cik: dict, cik: int, day0: date) -> list:
    out = []
    for n, recs, _u in by_cik.get(cik, []):
        r = RE.as_of(recs, day0)
        if r is not None:
            out.append((n, r.pc, r.status))
    return out


def summary(v) -> str:
    v = np.asarray(v, float)
    if not len(v):
        return "none"
    return (f"n {len(v):>3}, mean {v.mean() * 100:+6.1f}%, median {np.median(v) * 100:+6.1f}%, losing over 50% {np.mean(v < -0.5):5.1%}, "
            f"worst 5% {np.quantile(v, 0.05) * 100:+6.1f}%, worst {v.min() * 100:+5.0f}%")


def main(trials_loader=load_trials) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--slices", type=Path, default=SLICES)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--live-dir", type=Path, default=LIVE)
    args = ap.parse_args()
    banner(f"D-215: R5'S SQUEEZE-RISK FILTER (a phase 2+ completion {SQ.BEFORE} days before to {SQ.AFTER} after the filing); decided on 2022-26")
    events = FPA.read_events(args.events)
    comp = FPA.read_mapped(args.mapped)
    import csv
    with args.mapped.open(encoding="utf-8-sig", newline="") as h:
        mapped = {r["nct_id"]: int(r["cik"]) for r in csv.DictReader(h) if (r.get("cik") or "").strip().isdigit()}
    by_cik = trials_loader(args.slices, mapped)
    pricing, fin = defaultdict(list), defaultdict(list)
    for r in events:
        if r["kind"] in ("SHELF", "FINANCING_PRE", "FINANCING_OTHER"):
            fin[r["cik"]].append(r["day0"])
        if r["kind"] in ("FINANCING_PRE", "FINANCING_OTHER"):
            pricing[r["cik"]].append(r["day0"])
    bars, _o, xbi, _c = FPA.price_sources(args.census, args.tickers)
    res = {}
    for name, first, last, to in PERIODS:
        rows = CF.prepare(events, comp, pricing, fin, bars, xbi, first, last, to, np.random.default_rng(1))
        allv, kept, cut = [], [], []
        for g, n, r, _why, _e in CF.trades(R5, rows):
            net = g - FR.ROUND_TRIP - FR.BORROW * n / 252
            allv.append(net)
            hit = SQ.near_readout(trials_on(by_cik, r["cik"], r["day0"]), r["day0"])
            (cut if hit else kept).append(net)
        res[name] = (allv, kept, cut)
        print(f"\n  {name}:\n    all R5     {summary(allv)}\n    kept       {summary(kept)}\n    skipped    {summary(cut)}  (a readout likely in the hold)")
    a = res["test 2022-25"][0] + res["test 2026"][0]
    k = res["test 2022-25"][1] + res["test 2026"][1]
    adopted, checks = SQ.decide(a, k)
    print(f"\n  PRE-REGISTERED on 2022-26: the filter is {'ADOPTED' if adopted else 'NOT ADOPTED'}: kept mean {checks.get('mean_kept', float('nan')) * 100:+.1f}% "
          f"against {checks.get('mean_all', float('nan')) * 100:+.1f}%; losing over 50% {checks.get('lose50_kept', float('nan')):.1%} against "
          f"{checks.get('lose50_all', float('nan')):.1%}; worst 5% {checks.get('p5_kept', float('nan')) * 100:+.1f}% against {checks.get('p5_all', float('nan')) * 100:+.1f}%")
    per_year = len(a) / 4.75
    print("\n  stress test (2022-26 trades, 5 years, 3,000 paths; a tenth, a twentieth, a thirtieth a position): ruin / drawdown over 50%")
    for label, tp, tl in (("history only", 0, 0), ("1 in 100 a 5x squeeze", 0.01, -4.0), ("1 in 100 a 10x squeeze", 0.01, -9.0)):
        for set_name, v, rate in (("all R5", a, per_year), ("kept", k, per_year * len(k) / max(len(a), 1))):
            cells = []
            for f in (1 / 10, 1 / 20, 1 / 30):
                s = ST.simulate(v, rate, 5, f, tp, tl, 3000)
                cells.append(f"1/{round(1 / f)}: {s['ruin']:.1%} / {s['dd50']:.1%}")
            print(f"    {label:<24}{set_name:<8}" + "   ".join(cells))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "squeeze_filter.json").write_text(json.dumps(dict(adopted=adopted, checks=checks), indent=1), encoding="utf-8")
    if adopted:
        args.live_dir.mkdir(parents=True, exist_ok=True)
        (args.live_dir / "squeeze_D-215.json").write_text(json.dumps(dict(adopted=True, before=SQ.BEFORE, after=SQ.AFTER, checks=checks), indent=1),
                                                          encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
