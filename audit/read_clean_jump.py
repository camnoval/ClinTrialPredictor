#!/usr/bin/env python3
"""D-182 (2026-12-20): step 1's reading, the readout jump on clean links, by the rules fixed in D-182 before
any label existed. In order, each stopping the run (exit 3) when it fails:
  0. integrity: the built sheet is the run's (SHA-256 in verify_sheet.json), the labelled sheet holds the
     same pairs, every row answered, and its answers hash to the digest committed before the draw;
  1. the owner's blind spot check (row order and answer columns only) and, by D-184, his final calls on
     the disagreements: the labels stand at SPOT_MIN_FINAL of SPOT_N final agreements (the blind agreement
     printed beside); or the owner's waiver (--waive-spot-check, D-183), marked on every line below;
  2. the population: D-180's events and sizes, reproduced (+38.9 on 108 met and 53 missed under $10 billion);
  3. the release's stated outcome against the registry's (OUTCOME_MIN_AGREE decides whether it fills gaps);
  4. controls, before the primary: positive, the hand-verified pairs' jump above zero (D-164); negative, the
     placebo window (days -30 to -27; its 95% interval must include zero) and the rejected links' jump
     (the dilution check: printed, it decides how the backtest is sized, it does not stop the run);
  5. PRIMARY: met minus missed, days -2 to +1 against XBI, verified-correct events under $10 billion,
     company-clustered bootstrap; best case the point, realistic case the one-sided 95% lower bound; the
     correct events S11 needs at each (and at half priced) against the correct events in hand;
  6. beside: the scorer's 0.80 look, registry labels only, and the clean events by band.
Returns are read by link answer, size band and outcome label only; predictions size the books, nothing more.

  .venv\\Scripts\\python.exe audit\\read_clean_jump.py --events-dir <*_company_size> --sheet-dir <*_verify_sheet>
      --assign-dir <*_market_assign> --out-dir <this run> (--spot <blind sheet> --adjudication <final calls>
      | --waive-spot-check)
D-184 (2026-12-20): the labels are the D-184 relabel (`verify_sheet_assistant_d184.csv`, digest in `commit_d184.json`,
the fresh draw excluding the 50 checked under D-182).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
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
import read_market_reaction as RMR  # noqa: E402
import size_by_company as SB  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_reading as RD  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import market_trading as T  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

LABELLED = ROOT / "docs" / "market_reaction" / "verify_sheet_assistant_d184.csv"     # D-184
COMMIT = ROOT / "docs" / "market_reaction" / "commit_d184.json"
OVER = MS.BANDS[-1][1]
UNDER = tuple(b for _c, b in MS.BANDS[:-1])
PLACEBO = (-30, -27)                     # D-182: same length as days -2 to +1, a month before
ONE_SIDED_CI = 0.90                      # a two-sided 90% interval's lower end is the one-sided 95% bound
CI = 0.95
D180 = (0.389, 108, 53)                  # D-180 RESULT under $10 billion: jump, met, missed (registry labels)
D180_TOL = 0.0005
SPLIT = "S11"
OUT = "clean_events.csv"


def fmt(v: float) -> str:
    return "n/a" if v != v else f"{100 * v:+.1f}"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stop(msg: str) -> int:
    print(f"!! {msg}")
    print("   Nothing below is read (D-182).")
    return 3


def adjusted_closes(sym: str, source: str) -> dict:
    try:
        if source == FP.YAHOO:
            return MP.parse_chart(FP.cache_path(sym).read_bytes()).closes
        if source == "tiingo":
            return MP.parse_tiingo_prices((FP.SECOND["tiingo"] / f"{sym}.json").read_bytes())
        if source == "stooq":
            return MP.parse_stooq((FP.SECOND["stooq"] / f"{sym}.csv").read_bytes())
    except (OSError, ValueError, KeyError, MP.NoData):
        return {}
    return {}


def jump(rows: list, lab: dict, key: str = "announcement", level: float = CI) -> tuple:
    """-> (met minus missed, interval, n met, n missed) on rows with a label in lab."""
    use = [r for r in rows if lab.get(r["nct_id"]) in (V.REG_MET, V.REG_NOT_MET) and r.get(key) not in (None, "")]
    x = np.array([float(r[key]) for r in use])
    y = np.array([1 if lab[r["nct_id"]] == V.REG_MET else 0 for r in use])
    cl = [r["cik"] for r in use]
    j = RD.met_gap(x, y) if len(use) else float("nan")
    ci = RD.cluster_bootstrap(RD.met_gap, cl, (x, y), level=level) if len(use) >= 4 else (float("nan"), float("nan"))
    return j, ci, int(y.sum()), int(len(y) - y.sum())


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events-dir", type=Path, required=True)
    ap.add_argument("--sheet-dir", type=Path, required=True)
    ap.add_argument("--assign-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--spot", type=Path, default=None, help="the owner's blind spot sheet (verify_spotcheck_owner_2.csv)")
    ap.add_argument("--adjudication", type=Path, default=None, help="his final calls (verify_adjudication_2.csv)")
    ap.add_argument("--waive-spot-check", action="store_true", help="D-183: the owner's waiver, marked on every line")
    args = ap.parse_args()
    if (args.spot is None) == (not args.waive_spot_check) or (args.spot is None) != (args.adjudication is None):
        raise SystemExit("!! give --spot and --adjudication together, or --waive-spot-check. Nothing concluded.")
    sheet, meta_p = args.sheet_dir / V.SHEET_FILE, args.sheet_dir / V.SHEET_META
    ret, assigned = args.events_dir / FP.RETURNS_FILE, args.assign_dir / "link_assigned.csv"
    for p in (sheet, meta_p, ret, assigned, LABELLED, COMMIT) + ((args.spot, args.adjudication) if args.spot else ()):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("D-182, STEP 1: THE READOUT JUMP ON CLEAN LINKS (rules fixed before any label existed)")
    csv.field_size_limit(10 ** 8)

    # ---- 0. integrity ---------------------------------------------------------------------------------
    rule("0. INTEGRITY")
    meta, commit = json.loads(meta_p.read_text(encoding="utf-8")), json.loads(COMMIT.read_text(encoding="utf-8"))
    if sha256(sheet) != meta["sheet_sha256"]:
        return stop("the built sheet's SHA-256 is not the one its run recorded")
    built = list(csv.DictReader(sheet.open(encoding="utf-8")))
    lab_rows = list(csv.DictReader(LABELLED.open(encoding="utf-8")))
    pairs = lambda rows: sorted((r["key"], r["nct_id"], r["document_url"]) for r in rows)   # noqa: E731
    if pairs(built) != pairs(lab_rows):
        return stop("the labelled sheet does not hold the built sheet's pairs")
    digest = V.answers_digest(lab_rows)
    if digest != commit["answers_digest"]:
        return stop(f"the answers hash to {digest[:16]}..., not the committed {commit['answers_digest'][:16]}...")
    if V.spot_check_keys(lab_rows, n=V.SPOT_N, exclude=commit.get("excluded_keys", ())) != sorted(commit["spot_keys"]):
        return stop("the spot-check draw does not follow from the committed answers")
    mine = {r["key"]: (V.normalise(r[V.Q_LINK], V.LINK_ANSWERS), V.normalise(r[V.Q_OUTCOME], V.OUTCOME_ANSWERS))
            for r in lab_rows}
    by_nct = {r["nct_id"]: r for r in lab_rows}
    print(f"  built sheet {len(built):,} rows (SHA-256 matches its run); labelled sheet the same pairs, every row "
          f"answered; answers digest {digest[:16]}... = the committed one; the draw follows from it")

    # ---- 1. the spot check ------------------------------------------------------------------------------
    rule("1. THE OWNER'S BLIND SPOT CHECK")
    mark = ""
    if args.waive_spot_check:
        mark = "  [UNVERIFIED LABELS: spot check waived by the owner, D-183]"
        print("  WAIVED by the owner (D-183): every line below rests on the assistant's labels alone." + mark)
    else:
        owner = list(csv.DictReader(args.spot.open(encoding="utf-8-sig")))
        adj = list(csv.DictReader(args.adjudication.open(encoding="utf-8-sig")))
        keys = sorted(commit["spot_keys"])
        nct_of = {r["key"]: r["nct_id"] for r in lab_rows}
        s = V.score_spot(owner, keys, mine, nct_of)
        print(f"  blind: rows {s['rows']}; answered {s['checked']} of {V.SPOT_N}; agree on the link {s['agree']}; trial "
              f"mismatches {s['mismatched']}; outcome answered {s['outcome_checked']}, agree {s['outcome_agree']}")
        try:
            final = V.apply_finals(owner, adj)
        except ValueError as e:
            return stop(f"the final calls cannot be read: {e}")
        f = V.score_spot(final, keys, mine, nct_of)
        print(f"  final (the owner's calls on {len(adj)} disagreements): agree on the link {f['agree']} of {f['checked']}; "
              f"outcome {f['outcome_agree']} of {f['outcome_checked']}")
        if not V.labels_stand(f["agree"], f["checked"], n=V.SPOT_N, min_agree=V.SPOT_MIN_FINAL):
            print(f"  NOT ACCEPTED: under {V.SPOT_MIN_FINAL} of {V.SPOT_N}; by D-184 the owner relabels the assistant's no rows.")
            return 3
        print(f"  ACCEPTED: the assistant's labels stand ({f['agree']} of {V.SPOT_N} final; {s['agree']} blind)")

    # ---- 2. population ------------------------------------------------------------------------------------
    rule("2. THE POPULATION (D-180's events and sizes, reproduced)")
    ev = SB.priced_events(ret)
    xbi = MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes
    cal = MP.Calendar(xbi)
    SB.size_events(ev, cal)
    hv = [r for r in csv.DictReader(ret.open(encoding="utf-8")) if r["look"] == FP.LOOK_VERIFIED and r["status"] == FP.OK
          and FP.phase_group(r["phase"]) == FP.LATER and r["announcement"]]
    SB.size_events(hv, cal)
    ids = {r["nct_id"] for r in ev} | {r["nct_id"] for r in hv}
    labels_dir, _f, _m = I.target_dirs(RMR.TARGET)
    reg = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
           for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in ids}
    under = [r for r in ev if r["size"] in UNDER]
    j0, ci0, m0, n0 = jump(under, reg)
    print(f"  priced events {len(ev):,}; under $10 billion {len(under):,}; registry labels: met minus missed {fmt(j0)} "
          f"[{fmt(ci0[0])}, {fmt(ci0[1])}] on {m0} met and {n0} missed (D-180 RESULT +38.9 on 108 and 53)")
    if abs(j0 - D180[0]) > D180_TOL or (m0, n0) != D180[1:]:
        return stop("DIFFERS from D-180 RESULT")
    print("  REPRODUCED")
    unlabelled = [r for r in ev if r["size"] != OVER and r["nct_id"] not in by_nct]
    if unlabelled:
        return stop(f"{len(unlabelled)} events under $10 billion or of unknown size are not on the labelled sheet")
    link = {n: V.normalise(by_nct[n][V.Q_LINK], V.LINK_ANSWERS) for n in by_nct}
    rel = {n: V.normalise(by_nct[n][V.Q_OUTCOME], V.OUTCOME_ANSWERS) for n in by_nct}
    clean = [r for r in under if link[r["nct_id"]] == V.YES]
    wrong = [r for r in under if link[r["nct_id"]] == V.NO]
    unk_yes = [r for r in ev if r["size"] == MS.UNKNOWN and link[r["nct_id"]] == V.YES]
    print(f"  under $10 billion: correct {len(clean):,} ({len(clean) / len(under):.1%}), wrong {len(wrong):,}; size "
          f"unknown: correct {len(unk_yes):,} of {sum(1 for r in ev if r['size'] == MS.UNKNOWN):,} (they join after step 3 "
          f"sizes them){mark}")

    # ---- 3. the release's outcome against the registry's -------------------------------------------------------
    rule("3. THE RELEASE'S STATED OUTCOME AGAINST THE REGISTRY'S LABEL (correct links, under $10 billion and of unknown size)")
    yes_all = [n for n in by_nct if link[n] == V.YES]
    agree, compared, unclear, usable = V.outcome_agreement(
        (reg[n], rel[n]) for n in yes_all if reg.get(n) in (V.REG_MET, V.REG_NOT_MET))
    fill = " and, where it has none, the release's" if usable else " alone"
    print(f"  compared {compared} (unclear {unclear}); agree {agree} ({agree / compared:.1%})" if compared else
          "  nothing to compare")
    print(f"  {'USABLE' if usable else 'NOT USABLE'} at {V.OUTCOME_MIN_AGREE:.0%}: the primary's labels are the "
          f"registry's{fill}{mark}")
    lab = {n: V.combine_label(reg.get(n), rel.get(n), usable) for n in by_nct}

    # ---- 4. controls ------------------------------------------------------------------------------------
    rule("4. CONTROLS (read before the primary)")
    hv_under = [r for r in hv if r["size"] in UNDER]
    jp, cip, mp_, np_ = jump(hv_under, reg)
    print(f"  positive, the hand-verified pairs under $10 billion (D-164): {fmt(jp)} [{fmt(cip[0])}, {fmt(cip[1])}] on "
          f"{mp_} met and {np_} missed")
    if not (jp == jp and jp > 0):
        return stop("POSITIVE CONTROL FAILS: the hand-verified pairs do not show a positive jump")
    print("  passes (above zero)")
    px_cache = {}
    for r in clean:
        key = (r["symbol"], r["source"])
        if key not in px_cache:
            px_cache[key] = adjusted_closes(*key)
        i0 = cal.on_or_after(date.fromisoformat(r["day0_trading"]))
        v = MP.leg_return(px_cache[key], xbi, cal, i0, *PLACEBO) if (i0 is not None and px_cache[key]) else None
        r["placebo"] = "" if v is None else v
    jpl, cipl, mpl, npl = jump(clean, lab, key="placebo")
    print(f"  negative, the placebo window (days {PLACEBO[0]} to {PLACEBO[1]}) on the clean events: {fmt(jpl)} "
          f"[{fmt(cipl[0])}, {fmt(cipl[1])}] on {mpl} met and {npl} missed")
    if V.interval_excludes_zero(cipl):
        return stop("PLACEBO GAP: the label already separates returns a month before; the jump is not read as the readout's")
    print("  passes (its 95% interval includes zero)" if cipl[0] == cipl[0] else "  too few to read; noted")
    jw, ciw, mw, nw = jump(wrong, reg)
    print(f"  negative, the rejected links under $10 billion (registry labels): {fmt(jw)} [{fmt(ciw[0])}, {fmt(ciw[1])}] "
          f"on {mw} met and {nw} missed (read against the primary below)")

    # ---- 5. primary -------------------------------------------------------------------------------------
    rule("5. PRIMARY: THE CLEAN JUMP AND THE CORRECT EVENTS S11 NEEDS" + mark)
    j, ci90, m, n = jump(clean, lab, level=ONE_SIDED_CI)
    _j, ci95, _m, _n = jump(clean, lab)
    print(f"  clean jump {fmt(j)} on {m} met and {n} missed; one-sided 95% lower bound {fmt(ci90[0])}; two-sided 95% "
          f"[{fmt(ci95[0])}, {fmt(ci95[1])}]")
    carry = V.wrong_links_carry_signal(jw, j)
    print(f"  dilution check: the rejected links' jump {fmt(jw)} is "
          + ("AT LEAST HALF the clean jump: wrong links carry signal; the backtest keeps every event, sized as a mixed "
             "sample" if carry else "under half the clean jump: wrong links carry little; the backtest uses the clean "
             "events" if carry is False else "not readable"))
    fit = RMR.registration_only_fit()
    print(f"  {fit.line}")
    met_t, raw_t, pr_t = (np.asarray(a, dtype=float) for a in (fit.test_label, fit.test_prediction, fit.test_phase_rate))
    q_t = T.rank_fractions(raw_t - pr_t, fit.test_ids)
    feats = {r[I.NCT]: r for r in I.read_rows(fit.features_path, (I.NCT,)) if r[I.NCT] in {x["nct_id"] for x in clean}}
    evids = [x["nct_id"] for x in clean if x["nct_id"] in feats]
    rows = [feats[k] for k in evids]
    raw, pr = np.asarray(fit.predict(rows), dtype=float), np.asarray(fit.phase_rate(rows), dtype=float)
    q = T.rank_fractions(raw - pr, evids)
    sp = next(s for s in T.SPLITS if s.key == SPLIT)
    twl, tws = (T.rule_weights(rl, q_t, raw_t, raw_t - pr_t) for rl in (sp.long, sp.short))
    wl, ws = (T.rule_weights(rl, q, raw, raw - pr) for rl in (sp.long, sp.short))
    fac = T.variance_factor(sp.version, wl, ws)
    spread = float(np.std([float(x["announcement"]) for x in clean], ddof=1))
    z = V.z_one_sided()
    print(f"  S11 on the clean events: variance factor {fac:.1f}; readout-window spread {fmt(spread)} points; z {z:.3f} "
          f"(one-sided 95%, 80% power); correct events in hand under $10 billion {len(clean):,}")
    for name, jj in (("best case (the point)", j), ("realistic (the lower bound)", ci90[0])):
        ceil = MS.split_ceiling_vs_phase(False, twl, tws, met_t, pr_t, jj)
        need = V.events_needed(fac, z, spread, ceil)
        half = V.events_needed(fac, z, spread, ceil / 2) if ceil == ceil else float("nan")
        print(f"    {name:28s} jump {fmt(jj)}: ceiling {fmt(ceil)}; needed {need:,.0f} correct events "
              f"(at half priced {half:,.0f}); in hand {len(clean):,}" if need == need else
              f"    {name:28s} jump {fmt(jj)}: no positive ceiling; not decidable")

    # ---- 6. beside -----------------------------------------------------------------------------------------
    rule("6. BESIDE (not the primary)")
    prob = {r["nct_id"]: float(r["probability"]) for r in csv.DictReader(assigned.open(encoding="utf-8"))}
    at80 = [r for r in under if prob.get(r["nct_id"], 0) >= 0.80]
    for name, rs, lb in (("scorer's pairs at 0.80 or more (all, unverified)", at80, reg),
                         ("clean events, registry labels only", clean, reg)):
        jj, cc, mm, nn = jump(rs, lb)
        print(f"  {name:48s} {len(rs):4d} events: {fmt(jj)} [{fmt(cc[0])}, {fmt(cc[1])}] on {mm} met and {nn} missed")
    by = Counter(r["size"] for r in clean)
    print("  clean events by band: " + "; ".join(f"{b} {by[b]}" for b in UNDER))
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "size", "link", "registry_label", "release_outcome", "label_used"))
        for r in sorted(under + unk_yes, key=lambda x: x["nct_id"]):
            k = r["nct_id"]
            w.writerow((k, r["size"], link[k], reg.get(k, MR.UNLABELLED), rel.get(k) or "", lab.get(k) or ""))
    print(f"  written: {OUT} (every event under $10 billion and the correct unknown-size ones){mark}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
