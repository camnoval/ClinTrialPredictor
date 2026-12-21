#!/usr/bin/env python3
"""D-180 (2026-12-20): who moves, and by how much, by company size at the readout. For every priced
readout event of phase 2 or later in this run (step 3 on D-173's 848 events): the company's market value
five trading days before (SEC share counts public then, times the actual close; services/market_size.py),
its size band, and per band the real spread of the readout window (days -2 to +1 against XBI, simple and
log), the met-minus-missed jump on labelled events, the events a year, and the years a test at 95% (two
sided, D-179) with 80% power would need for each split (its ceiling against a market that knows each
trial's phase rate: D-178 RESULT's correction). Returns are read by size band and outcome label only;
no return is ever grouped by a prediction (predictions size the books, nothing more).

  .venv\\Scripts\\python.exe audit\\size_by_company.py --run-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import statistics as st
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_company_facts as FC  # noqa: E402
import fetch_prices as FP  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_reading as RD  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

LEVEL = 0.95                       # D-179: 95% two-sided
LOOKBACK = 5                       # trading days before day 0 for the size
YEARS = (date(2017, 1, 1), date(2025, 12, 31))
MIN_LABELLED = 20                  # a band's jump read with fewer labelled events is marked thin
COMBINED = "every band but over $10 billion"


def fmt(v: float) -> str:
    return "n/a" if v != v else f"{100 * v:+.1f}"


def closes(sym: str, source: str) -> dict:
    try:
        if source == FP.YAHOO:
            return MS.yahoo_actual_closes(FP.cache_path(sym).read_bytes())
        if source == "tiingo":
            return MS.tiingo_actual_closes((FP.SECOND["tiingo"] / f"{sym}.json").read_bytes())
    except (OSError, ValueError, KeyError):
        return {}
    return {}


def priced_events(ret: Path) -> list:
    """D-180's events: the scorer's (look 'matched'), priced, phase 2 or later, with an announcement
    return. D-182 reads the same list."""
    return [r for r in csv.DictReader(ret.open(encoding="utf-8")) if r["look"] == FP.LOOK_ALL and r["status"] == FP.OK
            and FP.phase_group(r["phase"]) == FP.LATER and r["announcement"]]


def size_events(ev: list, cal) -> tuple:
    """D-180's size at day -5, written into each event as r["size"] (a band of services/market_size.py,
    or MS.UNKNOWN) and r["value"]. -> (why each unknown is unknown, the float control's events, those
    within a factor of 3, value over float per controlled event). D-182 (2026-12-20) moved it out of
    main unchanged, so the verification sheet selects its events by the same rule."""
    why, price_cache, facts_cache = Counter(), {}, {}
    ctl_n = ctl_ok = 0
    ratio = []
    for r in ev:
        i0 = cal.on_or_after(date.fromisoformat(r["day0_trading"]))
        d5 = cal.day(i0 - LOOKBACK) if i0 is not None else None
        r["size"], r["value"] = MS.UNKNOWN, None
        if d5 is None:
            why["no day -5"] += 1
            continue
        key = (r["symbol"], r["source"])
        if key not in price_cache:
            price_cache[key] = closes(*key)
        px = price_cache[key]
        pdays = sorted(d for d in px if d <= d5)
        if not pdays or (d5 - pdays[-1]).days > 10:
            why["no actual close near day -5"] += 1
            continue
        cik = int(r["cik"])
        if cik not in facts_cache:
            try:
                body = FC.cache_path(cik).read_bytes()
                facts_cache[cik] = (MS.shares(body), MS.parse_facts(body, MS.FLOAT_CONCEPT, "USD"))
            except (OSError, MS.NoFacts, ValueError):
                facts_cache[cik] = ([], [])
        sh, fl = facts_cache[cik]
        n, pick = MS.value_as_of(sh, d5)
        if n is None:
            why[pick if isinstance(pick, str) else "no share count"] += 1
            continue
        value = n * px[pdays[-1]]
        r["value"], r["size"] = value, MS.band(value)
        fv, _p = MS.value_as_of(fl, d5, max_stale=550)
        if fv is not None:
            ctl_n += 1
            ctl_ok += MS.log_ratio_within(value, fv)
            ratio.append(value / fv)
    return why, ctl_n, ctl_ok, ratio


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    args = ap.parse_args()
    ret = args.run_dir / FP.RETURNS_FILE
    if not ret.exists():
        raise I.MissingInput(f"{ret} not found")
    rule("D-180, WHO MOVES, BY COMPANY SIZE AT THE READOUT (returns read by band and label only)")
    fit = RMR.registration_only_fit()
    print(fit.line)
    met_t = np.asarray(fit.test_label, dtype=float)
    raw_t = np.asarray(fit.test_prediction, dtype=float)
    pr_t = np.asarray(fit.test_phase_rate, dtype=float)
    q_t = T.rank_fractions(raw_t - pr_t, fit.test_ids)
    z = T.z_needed(level=LEVEL)

    ev = priced_events(ret)
    print(f"  priced events of phase 2 or later: {len(ev):,} (companies {len(set(r['cik'] for r in ev)):,})")
    xbi = MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes
    cal = MP.Calendar(xbi)
    labels_dir, _f, _m = I.target_dirs(RMR.TARGET)
    ids = {r["nct_id"] for r in ev}
    label = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
             for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in ids}
    feats = {r[I.NCT]: r for r in I.read_rows(fit.features_path, (I.NCT,)) if r[I.NCT] in ids}

    # ---- size at day -5 ---------------------------------------------------------------------------------
    rule("1. SIZE AT THE READOUT (SEC share counts public five trading days before, times the actual close)")
    why, ctl_n, ctl_ok, ratio = size_events(ev, cal)
    sized = [r for r in ev if r["size"] != MS.UNKNOWN]
    print(f"  sized {len(sized):,} of {len(ev):,}; unknown, by reason: " + "; ".join(f"{k} {v:,}" for k, v in why.most_common()))
    if ratio:
        print(f"  control, against the public float on the latest annual cover (where filed): {ctl_n:,} events, "
              f"within a factor of 3 {pct(ctl_ok, ctl_n)}; median value / float {st.median(ratio):.2f} "
              "(above 1 expected: insiders' shares are not float)")
    by = Counter(r["size"] for r in ev)
    print("  by band: " + "; ".join(f"{b} {by[b]:,}" for b in MS.BAND_NAMES))
    cross = Counter((r["group"], r["size"]) for r in ev)
    for g in ("small", "big"):
        print(f"    pipeline group {g:5s}: " + "; ".join(f"{b} {cross[(g, b)]}" for b in MS.BAND_NAMES))

    # ---- per band: spread, jump, pace -----------------------------------------------------------------
    rule("2. PER BAND: THE READOUT WINDOW'S SPREAD, THE MET-MINUS-MISSED JUMP, EVENTS A YEAR")
    groups = {b: [r for r in sized if r["size"] == b] for b in MS.BAND_NAMES[:-1]}
    groups[COMBINED] = [r for r in sized if r["size"] != MS.BANDS[-1][1]]
    stats = {}
    for b, rs in groups.items():
        if len(rs) < 3:
            print(f"  {b:34s} {len(rs)} events: too few")
            continue
        x = np.array([float(r["announcement"]) for r in rs])
        lx = np.log1p(np.maximum(x, -0.99))
        per_year = sum(1 for r in rs if YEARS[0] <= date.fromisoformat(r["day0"]) <= YEARS[1]) / 9.0
        lab = [(r, label.get(r["nct_id"], MR.UNLABELLED)) for r in rs]
        lr = np.array([float(r["announcement"]) for r, l in lab if l in (MR.MET, MR.NOT_MET)])
        ly = np.array([1 if l == MR.MET else 0 for r, l in lab if l in (MR.MET, MR.NOT_MET)])
        cl = [r["cik"] for r, l in lab if l in (MR.MET, MR.NOT_MET)]
        jump = RD.met_gap(lr, ly) if len(lr) else float("nan")
        ci = RD.cluster_bootstrap(RD.met_gap, cl, (lr, ly)) if len(lr) >= 4 else (float("nan"), float("nan"))
        stats[b] = (float(x.std(ddof=1)), float(lx.std(ddof=1)), jump, ci, per_year, rs, len(lr))
        thin = " (THIN: under 20 labelled)" if len(lr) < MIN_LABELLED else ""
        print(f"  {b:34s} events {len(rs):4d} ({len(set(r['cik'] for r in rs)):3d} companies, about {per_year:5.1f} a "
              f"year): spread {fmt(stats[b][0])} points (log {fmt(stats[b][1])}), median move "
              f"{fmt(float(np.median(np.abs(x))))}; met minus missed {fmt(jump)} [{fmt(ci[0])}, {fmt(ci[1])}] on "
              f"{int(ly.sum())} met and {int(len(ly) - ly.sum())} missed{thin}")

    # ---- the years ------------------------------------------------------------------------------------
    rule("3. THE YEARS A 95% TEST WOULD NEED, PER BAND AND SPLIT (ceiling against the phase rate)")
    print("  years = factor x (z x spread / ceiling)^2 / events a year; the ceiling uses the band's own jump; "
          "in brackets, at the jump's lower 95% bound")
    for b, (sd, lsd, jump, ci, per_year, rs, nl) in stats.items():
        evids = [r["nct_id"] for r in rs if r["nct_id"] in feats]
        rows = [feats[n] for n in evids]
        raw = np.asarray(fit.predict(rows), dtype=float) if rows else np.array([])
        pr = np.asarray(fit.phase_rate(rows), dtype=float) if rows else np.array([])
        q = T.rank_fractions(raw - pr, evids) if rows else np.array([])
        print(f"\n  {b} (events about {per_year:.1f} a year; spread {fmt(sd)}, log {fmt(lsd)}; jump {fmt(jump)})")
        best = None
        for sp in T.SPLITS:
            retail = sp.version == T.RETAIL
            twl, tws = (T.rule_weights(rl, q_t, raw_t, raw_t - pr_t) for rl in (sp.long, sp.short))
            wl, ws = (T.rule_weights(rl, q, raw, raw - pr) for rl in (sp.long, sp.short))
            fac = T.variance_factor(sp.version, wl, ws) if len(q) else float("nan")
            out = []
            for j in (jump, ci[0]):
                ceil = MS.split_ceiling_vs_phase(retail, twl, tws, met_t, pr_t, j)
                yrs = (fac * (z * sd / ceil) ** 2 / per_year) if (ceil == ceil and ceil > 0 and fac == fac
                                                                     and per_year > 0) else float("nan")
                out.append((ceil, yrs))
            (c0, y0), (_c1, y1) = out
            if y0 == y0 and (best is None or y0 < best[1]):
                best = (sp.key, y0)
            yl = (fac * (z * lsd / c0) ** 2 / per_year) if (c0 == c0 and c0 > 0 and fac == fac and per_year > 0) else float("nan")
            name = f"{sp.key} {sp.version[:4]} {sp.long}" + (f" / {sp.short}" if sp.short else "")
            print(f"    {name[:70]:70s} ceiling {fmt(c0):>6s} factor {fac:5.1f}: years "
                  f"{('%.0f' % y0) if y0 == y0 else 'n/a':>6s} [{('%.0f' % y1) if y1 == y1 else 'n/a'}]; "
                  f"on log spread {('%.0f' % yl) if yl == yl else 'n/a'}")
        if best:
            print(f"    fewest: {best[0]}, about {best[1]:.0f} years")
    print("\n  caveats: the events are the scorer's at 0.50 (65% right on its sheet: a wrong pair shrinks the jump and "
          "keeps the spread, so the years are too many rather than too few); events a year are what this pipeline "
          "found, not every readout; met trials are found more often than missed ones (D-173's lean)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
