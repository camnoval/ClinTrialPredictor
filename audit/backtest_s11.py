#!/usr/bin/env python3
"""D-199 (2026-12-22): step 5, the backtest (services/market_backtest.py has the rules, fixed before any return of
these events is read).

  1. the events: D-184's 350 (reproduced, else stop), the unknown-size 2017 to 2025 events sized under $10 billion
     by 3(e), and the extension's and history's queues read to their earliest yes (an open queue stops it), each
     priced and under $10 billion by D-197; D-201: only the queues of D-200's labelling scope are read (the scope
     file must equal D-200's rule on priced_queue.csv, and each scoped queue its listed length), and an answer
     outside the scope stops it;
  2. THE GATE, before any return is read: 2017 to 2025 events plus 0.88 times the 2009 to 2016 events must reach
     591 (exit 3 otherwise: the backtest could not decide);
  3. predictions (the frozen model; the rolling-origin models), returns (days -2 to +1 against XBI), S11 within era;
  4. the verdict (one-sided 95% from resampling within era), and beside it the luck line, each era, net of costs.

  .venv\\\\Scripts\\\\python.exe audit\\\\backtest_s11.py --assign-dir <0930> --price-dir <*_price_history>
      --size-dir <1748> --rolling-dir <0000_rolling_origin> --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import fetch_prices as FP  # noqa: E402
import price_history_queue as PQ  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
import size_by_company as SB  # noqa: E402
from trial_pos.services import market_backtest as B  # noqa: E402
from trial_pos.services import market_history as H  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

LABELS = ROOT / "docs" / "market_reaction"
LABELLED = {"history": LABELS / "verify_sheet_history_assistant.csv", "extension": LABELS / "verify_sheet_extension_assistant.csv"}
D184_SHEET = LABELS / "verify_sheet_assistant_d184.csv"
SCOPE = LABELS / "labelling_scope_d200.csv"         # D-200: the trials labelled (D-201 reads it)
D182_CLEAN = 350                      # D-182 RESULT: correct events under $10 billion in hand
OUT = "backtest_events.csv"


def pts(v: float) -> str:
    return "n/a" if v != v else f"{100 * v:+.1f}"


def queue_answers(sheet: Path, labelled: Path) -> tuple:
    """(queues {nct: [url in order]}, answers {(nct, url): answer}); the labelled copy must hold the sheet's keys."""
    rows = list(csv.DictReader(sheet.open(encoding="utf-8")))
    lab = {r["key"]: r for r in csv.DictReader(labelled.open(encoding="utf-8-sig"))}
    if set(lab) != {r["key"] for r in rows}:
        raise SystemExit(f"!! {labelled.name} does not hold exactly {sheet.name}'s rows. Nothing concluded.")
    queues = {}
    for r in sorted(rows, key=lambda x: (x["nct_id"], int(x["queue_position"]))):
        queues.setdefault(r["nct_id"], []).append(r["document_url"])
    answers = {(r["nct_id"], r["document_url"]): lab[r["key"]].get(V.Q_LINK, "") for r in rows}
    return queues, answers


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("--assign-dir", "--price-dir", "--size-dir", "--rolling-dir", "--out-dir"):
        ap.add_argument(a, type=Path, required=True)
    args = ap.parse_args()
    need = [args.assign_dir / f for _s, f in PQ.SHEETS] + list(LABELLED.values()) + [
        args.price_dir / PQ.OUT, args.price_dir / PQ.OUT_UNKNOWN, args.size_dir / FP.RETURNS_FILE, D184_SHEET,
        args.rolling_dir / "rolling_predictions.csv", SCOPE]
    for p in need:
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    csv.field_size_limit(10 ** 8)
    rule("D-199, STEP 5: THE BACKTEST, S11 ON EVERY VERIFIED, PRICED READOUT UNDER $10 BILLION (rules fixed before)")

    # ---- 1. the events, no return read ----------------------------------------------------------------------
    rule("1. THE EVENTS")
    yes = {r["nct_id"] for r in csv.DictReader(D184_SHEET.open(encoding="utf-8")) if (r[V.Q_LINK] or "").strip().lower() == V.YES}
    sized = SB.priced_events(args.size_dir / FP.RETURNS_FILE)
    SB.size_events(sized, MP.Calendar(MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes))
    under = lambda size: size not in (PQ.OVER_BAND, MS.UNKNOWN)                         # noqa: E731
    clean = [r for r in sized if r["nct_id"] in yes and under(r["size"])]
    if len(clean) != D182_CLEAN:
        print(f"!! D-184's correct events under $10 billion: {len(clean)}, logged {D182_CLEAN}. Nothing concluded.")
        return 3
    unk = {r["nct_id"] for r in csv.DictReader((args.price_dir / PQ.OUT_UNKNOWN).open(encoding="utf-8")) if r["size"] == PQ.UNDER}
    unknown = [r for r in sized if r["nct_id"] in yes and r["size"] == MS.UNKNOWN and r["nct_id"] in unk]
    priced_rows = list(csv.DictReader((args.price_dir / PQ.OUT).open(encoding="utf-8")))
    priced = {(r["sheet"], r["nct_id"], r["document_url"]): r for r in priced_rows}
    scope_rows = list(csv.DictReader(SCOPE.open(encoding="utf-8-sig")))
    listed = {(r["sheet"], r["nct_id"]): int(r["queue_rows"]) for r in scope_rows}
    by_rule = H.labelling_scope(priced_rows, (PQ.OVER_BAND, MS.UNKNOWN))
    if len(listed) != len(scope_rows) or set(listed) != by_rule:
        print(f"!! {SCOPE.name} ({len(scope_rows):,} rows) is not D-200's rule on {PQ.OUT} ({len(by_rule):,} trials; "
              f"{len(set(listed) - by_rule):,} listed only, {len(by_rule - set(listed)):,} by the rule only). Nothing concluded.")
        return 3
    queued, counts = {}, {}
    for sheet, f in PQ.SHEETS:
        q_all, ans = queue_answers(args.assign_dir / f, LABELLED[sheet])
        q, out_of_scope = H.scope_queues(q_all, ans, {n for s, n in listed if s == sheet})
        short = [n for n in q if len(q[n]) != listed[(sheet, n)]]
        if out_of_scope or short:
            print(f"!! {sheet}: {len(out_of_scope):,} scope problems, {len(short):,} queues not of their listed length "
                  f"(first {([p[:2] for p in out_of_scope] + short)[:5]}). Nothing concluded.")
            return 3
        res = H.queue_events(q, ans)
        open_ = [n for n, s in res.state.items() if s == H.STATE_OPEN]
        if open_ or res.problems:
            print(f"!! {sheet}: {len(open_)} queues unanswered before their first yes, {len(res.problems)} answers the rule "
                  f"does not allow (first {(open_ + [p[0] for p in res.problems])[:5]}). Nothing concluded.")
            return 3
        ev = []
        for n, u in sorted(res.events.items()):
            p = priced.get((sheet, n, u))
            if p and p["symbol"] and under(p["size"]):
                ev.append(p)
        queued[sheet] = ev
        counts[sheet] = Counter(res.state.values())
        print(f"  {sheet}: {len(q):,} queues in D-200's scope (of {len(q_all):,}); " + "; ".join(f"{k} {v:,}" for k, v in sorted(counts[sheet].items()))
              + f"; priced and under $10 billion {len(ev):,}")
    n_recent = len(clean) + len(unknown) + len(queued["extension"])
    n_history = len(queued["history"])
    print(f"  2017 to 2025: D-184's {len(clean):,}, unknown size sized under $10 billion {len(unknown):,}, extension "
          f"{len(queued['extension']):,}: {n_recent:,}; 2009 to 2016: {n_history:,}")

    # ---- 2. the gate ----------------------------------------------------------------------------------------
    rule("2. THE GATE (before any return is read)")
    w = B.worth_count(n_recent, n_history)
    print(f"  worth {n_recent:,} + {B.HISTORY_WORTH} x {n_history:,} = {w:,.1f} against {B.NEEDED} (D-182 RESULT's best case)")
    if not B.decidable(n_recent, n_history, B.NEEDED):
        print(f"  NOT DECIDABLE: short by {B.NEEDED - w:,.1f}. No return was read; the backtest does not run.")
        return 3
    print("  decidable: the backtest runs")

    # ---- 3. predictions and returns -----------------------------------------------------------------------------
    rule("3. PREDICTIONS (the frozen model; the rolling-origin models) AND RETURNS (days -2 to +1 against XBI)")
    fit = RMR.registration_only_fit()
    print(f"  {fit.line}")
    rec_ids = sorted({r["nct_id"] for r in clean + unknown} | {p["nct_id"] for p in queued["extension"]})
    feats = {r[I.NCT]: r for r in I.read_rows(fit.features_path, (I.NCT,)) if r[I.NCT] in set(rec_ids)}
    have = [n for n in rec_ids if n in feats]
    raw, pr = np.asarray(fit.predict([feats[n] for n in have]), dtype=float), np.asarray(fit.phase_rate([feats[n] for n in have]), dtype=float)
    score = dict(zip(have, raw - pr))
    roll = {r["nct_id"]: float(r["raw"]) - float(r["phase_rate"])
            for r in csv.DictReader((args.rolling_dir / "rolling_predictions.csv").open(encoding="utf-8"))}
    xbi = MP.parse_chart((PQ.PRICES_2008 / "XBI.json").read_bytes()).closes
    cal = MP.Calendar(xbi)
    cache, trades, rows, why = {}, [], [], Counter()

    def closes(sym, source):
        k = (sym, source)
        if k not in cache:
            try:
                if source == "yahoo":
                    cache[k] = MP.parse_chart((PQ.PRICES_2008 / FP.cache_path(MP.yahoo_symbol(sym)).name).read_bytes()).closes
                else:
                    cache[k] = MP.parse_tiingo_prices((PQ.TIINGO_2008 / f"{sym}.json").read_bytes())
            except (OSError, ValueError, MP.NoData):
                cache[k] = {}
        return cache[k]
    for r in clean + unknown:
        if r["nct_id"] not in score:
            why["no frozen prediction"] += 1
            continue
        i0 = cal.on_or_after(date.fromisoformat(r["day0_trading"]))
        trades.append(B.Trade(B.ERA_RECENT, r["nct_id"], score[r["nct_id"]], float(r[MP.ANNOUNCEMENT])))
        rows.append((B.ERA_RECENT, r["nct_id"], "D-184" if r in clean else "3(e)", r["symbol"], r["day0_trading"], i0))
    for sheet, era in (("extension", B.ERA_RECENT), ("history", B.ERA_HISTORY)):
        for p in queued[sheet]:
            n = p["nct_id"]
            s = score.get(n) if era == B.ERA_RECENT else roll.get(n)
            if s is None:
                why[f"no prediction ({sheet})"] += 1
                continue
            st = closes(p["symbol"], p["source"])
            i0 = cal.on_or_after(date.fromisoformat(p["day0"]))
            if i0 is None or not st:
                why[f"no prices ({sheet})"] += 1
                continue
            if MP.split_error(st, cal, i0):
                why[f"split error ({sheet})"] += 1
                continue
            v = MP.leg_return(st, xbi, cal, i0, *B.LEG)
            if v is None:
                why[f"lacks days -2 to +1 ({sheet})"] += 1
                continue
            trades.append(B.Trade(era, n, s, v))
            rows.append((era, n, sheet, p["symbol"], cal.day(i0).isoformat(), i0))
    print(f"  trades {len(trades):,} (" + "; ".join(f"{e} {sum(1 for t in trades if t.era == e):,}" for e in B.ERAS) + ")"
          + ("; left out: " + "; ".join(f"{k} {v:,}" for k, v in sorted(why.items())) if why else ""))

    # ---- 4. the verdict -------------------------------------------------------------------------------------------
    rule("4. THE VERDICT (S11, one-sided 95%, resampled within era)")
    ret = np.asarray([t.ret for t in trades], dtype=float)
    wl, ws = B.era_books(trades)
    s11 = B.spread(ret, wl, ws)
    lo = B.bootstrap_lower(trades, wl, ws)
    print(f"  S11, long minus short, days -2 to +1 against XBI: {pts(s11)} points; one-sided 95% lower bound {pts(lo)}")
    print(f"  VERDICT: {B.verdict(lo)}" + ("  (the model knows something the market did not price)" if B.verdict(lo) == B.EDGE else
                                          "  (not shown at this size: this does not separate 'the market already knows' from bad luck)"))
    rule("BESIDE (none changes the verdict)")
    luck = B.luck_line(trades)
    print(f"  the luck line ({B.LUCK_SHUFFLES:,} within-era shuffles): 95th percentile {pts(float(np.quantile(luck, 0.95)))}; "
          f"share at or above the actual {float(np.mean(luck >= s11)):.3f}")
    for e in B.ERAS:
        i = [k for k, t in enumerate(trades) if t.era == e]
        if i:
            sub = [trades[k] for k in i]
            a, b = B.era_books(sub)
            print(f"  {e} alone: {len(i):,} trades, {pts(B.spread(ret[i], a, b))} points, lower bound {pts(B.bootstrap_lower(sub, a, b))}")
    days = np.asarray([(cal.day(i0 + B.LEG[1]) - cal.day(i0 + B.LEG[0])).days if i0 is not None and cal.day(i0 + B.LEG[1]) else 4
                       for _e, _n, _s, _y, _d, i0 in rows], dtype=float)
    for b_ in T.BORROW_PER_YEAR:
        print(f"  after a 1% round trip a leg and a {int(100 * b_)}% borrow: {pts(T.institutional_profit(ret, days, wl, ws, b_))} points a $1 book pair")
    labels_dir, _, _ = I.target_dirs(RMR.TARGET)
    lab = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
           for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in {t.key for t in trades}}
    for e in B.ERAS:
        c = Counter(lab.get(t.key, MR.UNLABELLED) for t in trades if t.era == e)
        print(f"  label mix, {e}: " + "; ".join(f"{k} {v:,}" for k, v in sorted(c.items())))
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(("era", "nct_id", "from", "symbol", "day0_trading", "score", "long_weight", "short_weight", "return"))
        for k, (e, n, src, sym, d0, _i0) in enumerate(rows):
            wr.writerow((e, n, src, sym, d0, f"{trades[k].score:.6f}", f"{wl[k]:.6f}", f"{ws[k]:.6f}", f"{trades[k].ret:.6f}"))
    print(f"\n  written: {OUT} ({len(rows):,} trades)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
