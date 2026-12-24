"""D-205 (2026-12-23): the three levers in one probe, rules in services/d205.py fixed before it runs.

  PART A, outcomes only: the yearly refits and the small-sponsor recipe against the frozen model on the 410
          decided traded readouts, confirmed on posted outcomes no one has looked at.
  PART C, the assumptions, from returns grouped by OUTCOME or by nothing (never by a prediction): the jump,
          its scale with volatility, the scatter, the run-up's outcome content, the give-back, the model
          against the run-up, the unclear readouts; then each design's power if the market ignored the model.
  PART B, the one trade look: S11 x inverse pre-entry variance on give-back-removed returns, the extended
          events, the adopted model's scores (else the frozen model's). Beside, no verdict: D-199 reproduced,
          each change alone, the 621 alone.
Stops (exit 3): a label file off its commitment, the frozen fit not reproduced, a traded event on its own
origin's training side, fewer than 90% of the 621 announcement returns reproduced from the price caches, or
our S11 on the 621 not equal to D-199's.

  .venv\\Scripts\\python.exe audit\\probe_d205.py --backtest-dir ... (see scripts\\run_d205.ps1) --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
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
from scipy.stats import norm, spearmanr  # noqa: E402

import fetch_prices as FP  # noqa: E402
import population_mismatch as PM  # noqa: E402
import price_history_queue as PQ  # noqa: E402
import read_market_reaction as RMR  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import d205 as D  # noqa: E402
from trial_pos.services import market_backtest as B  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import population_mismatch as P  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as TD  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.advancement_label import PHASE_RANK  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

HISTORY_CUT = 165.2e6        # D-197 RESULT: 2009 to 2016's dollar-volume cut (12.2% wrong out of fold: dilution only, D-180)
REPRODUCE_MIN = 0.90         # share of the 621 announcement returns the caches must reproduce
TOL = 1e-6
OUT_EVENTS = "d205_events.csv"
OUT_SUMMARY = "d205.json"


def pts(v):
    return "  n/a" if v != v else f"{100 * v:+.1f}"


def boot_ci(stat, groups, arrays, reps=2000, seed=7, level=0.95):
    """Companies resampled; percentile interval of stat(*arrays[idx])."""
    comp = sorted(set(groups))
    mem = {c: np.array([i for i, g in enumerate(groups) if g == c]) for c in comp}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reps):
        i = np.concatenate([mem[comp[j]] for j in rng.integers(0, len(comp), len(comp))])
        v = stat(*[a[i] for a in arrays])
        if v == v:
            out.append(v)
    a = (1 - level) / 2
    return (float(np.quantile(out, a)), float(np.quantile(out, 1 - a))) if out else (float("nan"),) * 2


def iv(t):
    return f"[{pts(t[0])}, {pts(t[1])}]"


def met_minus_missed(ret, y, w=None):
    w = np.ones(len(ret)) if w is None else w
    m, x = y == 1, y == 0
    if not m.any() or not x.any():
        return float("nan")
    return float((w[m] * ret[m]).sum() / w[m].sum() - (w[x] * ret[x]).sum() / w[x].sum())


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("--backtest-dir", "--coverage-dir", "--clean-dir", "--price-dir", "--matched-dir", "--history-dir",
              "--rolling-dir", "--out-dir"):
        ap.add_argument(a, type=Path, required=True)
    args = ap.parse_args()
    files = {"backtest": args.backtest_dir / "backtest_events.csv", "coverage": args.coverage_dir / "coverage_by_event.csv",
             "clean": args.clean_dir / "clean_events.csv", "queue": args.price_dir / "priced_queue.csv",
             "unknowns": args.price_dir / "sized_2017_unknowns.csv", "matched": args.matched_dir / "market_reaction_matched.csv",
             "hassign": args.history_dir / "history_assigned.csv", "rolling": args.rolling_dir / "rolling_predictions.csv",
             "xbi": PQ.PRICES_2008 / "XBI.json", "d184": PM.D184, "ext": PM.EXT, "hist": PM.HIST, "hist204": PM.HIST_D204,
             **PM.COMMITS}
    miss = I.first_missing(files)
    if miss:
        raise I.MissingInput(f"{miss} not found")
    csv.field_size_limit(10 ** 8)
    rule("D-205: THE THREE LEVERS (rules fixed before; outcomes first, returns grouped by a prediction once, at the end)")

    # ---- labels (as part (1)) ---------------------------------------------------------------------------
    sheets = {"d184": PM.read(PM.D184), "ext": PM.read(PM.EXT), "hist": PM.read(PM.HIST), "hist204": PM.read(PM.HIST_D204)}
    c184, c200, c204 = (json.loads(PM.COMMITS[k].read_text(encoding="utf-8")) for k in ("d184", "d200", "d204"))
    want = {"d184": c184["answers_digest"], "ext": c200["sheets"]["extension"]["answers_digest"],
            "hist": c200["sheets"]["history"]["answers_digest"], "hist204": c204["answers_digest"]}
    for k, rows in sheets.items():
        if V.answers_digest(rows) != want[k]:
            print(f"!! {k}: the answers are not the committed ones. Nothing concluded.")
            return 3
    hist_rows = PM.history_rows(sheets["hist"], sheets["hist204"])
    out184, _ = P.first_yes(sheets["d184"], V.Q_LINK, V.Q_OUTCOME)
    outext, _ = P.first_yes(sheets["ext"], V.Q_LINK, V.Q_OUTCOME)
    outhist, prob = P.first_yes(hist_rows, V.Q_LINK, V.Q_OUTCOME)
    if prob:
        print(f"!! history queues break the first-yes rule ({prob[:3]}). Nothing concluded.")
        return 3
    print("  labels: every digest matches its commitment")
    bt = PM.read(files["backtest"])
    cov = {r["nct_id"]: r for r in PM.read(files["coverage"])}
    if len(bt) != 621 or {r["nct_id"] for r in bt} != set(cov):
        print("!! backtest_events.csv is not D-199's 621. Nothing concluded.")
        return 3
    src_sheet = {"D-184": out184, "3(e)": out184, "extension": outext, "history": outhist}
    outcome = {r["nct_id"]: src_sheet[r["from"]][r["nct_id"]].outcome for r in bt}
    cik = {r["nct_id"]: r["cik"] for r in PM.read(files["matched"]) if r.get("cik")}
    for r in PM.read(files["hassign"]):
        cik.setdefault(r["nct_id"], r["cik"]) if r.get("cik") else None
    queue = PM.read(files["queue"])
    for r in queue:
        cik.setdefault(r["nct_id"], r["cik"]) if r.get("cik") else None
    size = {r["nct_id"]: r["size"] for r in PM.read(files["clean"]) if r.get("size")}
    for r in PM.read(files["unknowns"]):
        size[r["nct_id"]] = f"size unknown, {r['size']} by the cut"
    for r in queue:
        if r.get("size"):
            size.setdefault(r["nct_id"], r["size"])
    grp = lambda n: cik.get(n) or f"trial:{n}"                       # noqa: E731

    # ---- the model data ------------------------------------------------------------------------------------
    frozen = RMR.registration_only_fit()
    print(frozen.line)
    target = RMR.TARGET
    labels_dir, features_dir, models_dir = I.target_dirs(target)
    paths = {"targets": labels_dir / RF.TARGETS, "fields": RMR.AACT / RF.REGISTRATION_FIELDS,
             "features": features_dir / RF.FEATURES, "manifest": features_dir / RF.FEATURES_MANIFEST,
             "metrics": models_dir / target / RMR.METRICS}
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    specs = F.build_specs(F.disease_codes_from_names([f["name"] for f in manifest["features"]]))
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    family, cand = metrics["family"], metrics["adopted_candidate"]
    reg = tuple(s for s in TD.without_era_dependent(target, F.served(specs, cand == "with_bundle")) if F.is_registration_only(s))
    data, _x = I.load_labelled(paths["targets"], paths["fields"], paths["features"], LABEL_COLUMN[target])
    feats = {r[I.NCT]: r for r in I.read_rows(paths["features"], (I.NCT,))}
    known = TS.known_dates(target, list(data.label), data.readout)
    yl = lambda ids: np.array([int(data.label[n]) for n in ids])      # noqa: E731

    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    # ===================================== PART A ========================================================
    rule("PART A, OUTCOMES ONLY: THE MODEL A TRADER WOULD HAVE HAD, AND THE SMALL-SPONSOR RECIPE")
    have_prior = any(k == "sponsor_prior_trials" for k in next(iter(feats.values())))
    # D-205 (fix, v38): the TRADED trials' sponsors define "small" (features only; the history sheets hold big pharma too:
    # v37's cut from them was 382 prior trials, half the training side)
    thr = D.slice_threshold([num(feats[n].get("sponsor_prior_trials")) for n in {r["nct_id"] for r in bt} if n in feats]) \
        if have_prior else None
    slice_of = lambda n: D.in_slice(feats[n].get("lead_agency_class", ""), PHASE_RANK.get(feats[n].get("phase", "")),  # noqa: E731
                                    num(feats[n].get("sponsor_prior_trials")), thr) if n in feats else False
    print(f"  small-sponsor slice: industry-led, phase 1/2 or later, prior registered trials at most "
          f"{'%.0f' % thr if thr is not None else 'n/a (sponsor_prior_trials absent: the slice is not fitted)'} "
          f"(the {int(100 * D.SLICE_QUANTILE)}th percentile of the traded trials' sponsors)")
    day0 = {r["nct_id"]: date.fromisoformat(r["day0_trading"]) for r in bt}
    traded_ids = {r["nct_id"] for r in bt}
    fit_origins = tuple(sorted(set(D.ORIGINS) | {D.origin_of(day0[r["nct_id"]]) for r in bt if r["era"] == B.ERA_RECENT} - {D.FIRST_ORIGIN}))
    models, trains = {}, {}
    for y in (D.FIRST_ORIGIN,) + fit_origins:
        sides = TS.split_sides(target, data.label, data.readout, data.start, data.rows, boundary=date(y, 1, 1))
        tr = [n for n in sides.train if n not in traded_ids]       # v39: a traded trial never trains a refit
        trains[y] = set(tr)
        models[("R", y)] = None if y == D.FIRST_ORIGIN else M.fit(family, reg, [data.rows[n] for n in tr], yl(tr))
        sl = [n for n in tr if slice_of(n)]
        models[("RS", y)] = M.fit(family, reg, [data.rows[n] for n in sl], yl(sl)) if len(sl) >= D.SLICE_MIN_TRAIN else None
        print(f"  origin {y}: trained on {len(tr):,}; slice {len(sl):,}{'' if models[('RS', y)] else ' (not fitted)'}")

    def predict(kind, y, rows):
        m = models[(kind, y)]
        if kind == "R" and y == D.FIRST_ORIGIN:
            return np.asarray(frozen.predict(rows), dtype=float)
        return None if m is None else np.asarray(M.predict(m, rows), dtype=float)

    recent = sorted(r["nct_id"] for r in bt if r["era"] == B.ERA_RECENT)
    on_train = [n for n in recent if n in trains[D.origin_of(day0[n])]]
    if on_train:
        print(f"!! {len(on_train)} traded readouts sit on their own origin's training side ({on_train[:5]}). Nothing concluded.")
        return 3
    dec = [n for n in recent if P.decided(outcome[n]) is not None and n in feats]
    yv = np.array([P.decided(outcome[n]) for n in dec], dtype=float)
    rows_dec = [feats[n] for n in dec]
    raw0 = np.asarray(frozen.predict(rows_dec), dtype=float)
    prd = np.asarray(frozen.phase_rate(rows_dec), dtype=float)
    cand_scores = {}
    for kind in ("R", "RS"):
        v = np.full(len(dec), np.nan)
        for y in (D.FIRST_ORIGIN,) + fit_origins:
            idx = [i for i, n in enumerate(dec) if D.origin_of(day0[n]) == y]
            if idx:
                p = predict(kind, y, [rows_dec[i] for i in idx])
                if p is not None:
                    v[idx] = p
        cand_scores[kind] = v
    results, adopted = {}, None
    print(f"  traded readouts decided: {len(dec):,} (met {int(yv.sum())}); frozen model {pts(P.books(raw0, prd, yv, dec)[0])} / "
          f"AUROC {P.books(raw0, prd, yv, dec)[1]:.3f}")
    # the independent confirmation set: posted outcomes known in 2018 to 2025, none of them traded
    traded_all = {r["nct_id"] for r in bt}
    # completed in Y + buffer, scored by origin Y (the same year's buffer as the trades); origins 2018-25 only
    conf = [(n, y) for y in D.ORIGINS for n in sorted(data.label) if n not in traded_all and n in feats and known.get(n) is not None
            and date(y + D.BUFFER_YEARS, 1, 1) <= known[n] < date(y + D.BUFFER_YEARS + 1, 1, 1)]
    for kind, name in (("R", "yearly refits"), ("RS", "small-sponsor recipe, yearly")):
        v = cand_scores[kind]
        ok = ~np.isnan(v)
        if ok.sum() < len(dec):
            print(f"  {name}: scores {int(ok.sum())} of {len(dec)} (a missing origin); NOT ADOPTED")
            results[kind] = None
            continue
        g = P.paired_gain(raw0, v, prd, yv, dec, [grp(n) for n in dec], q=D.ALPHA_A / 2)
        cs = [(n, y) for n, y in conf if kind == "R" or slice_of(n)]
        cr = [feats[n] for n, _ in cs]
        c0 = np.asarray(frozen.predict(cr), dtype=float)
        parts = [predict(kind, y, [feats[n] for n, yy in cs if yy == y]) for y in D.ORIGINS if any(yy == y for _n, yy in cs)]
        if any(x is None for x in parts):
            print(f"  {name}: an origin of the confirmation set has no model; NOT ADOPTED")
            results[kind] = None
            continue
        c1 = np.concatenate(parts)
        order = [k for y in D.ORIGINS for k, (_n, yy) in enumerate(cs) if yy == y]
        c0, cpr = c0[order], np.asarray(frozen.phase_rate(cr), dtype=float)[order]
        cy = yl([cs[k][0] for k in order]).astype(float)
        cids = [cs[k][0] for k in order]
        s0, a0 = P.books(c0, cpr, cy, cids)
        s1, a1 = P.books(c1, cpr, cy, cids)
        verdict = D.adopt(g.lower, g.auc_gain, s1 - s0)
        results[kind] = dict(gain=g._asdict(), confirm=dict(n=len(cids), frozen=[s0, a0], candidate=[s1, a1]), verdict=verdict)
        print(f"  {name}: traded {pts(g.sep_b)} / {g.auc_b:.3f}; gain {pts(g.gain)} (one-sided {100 * (1 - D.ALPHA_A / 2):.1f}% "
              f"lower {pts(g.lower)}), AUROC gain {g.auc_gain:+.3f}; INDEPENDENT posted outcomes 2018-25 (n {len(cids):,}): "
              f"frozen {pts(s0)} / {a0:.3f}, candidate {pts(s1)} / {a1:.3f}  ->  {verdict}")
        if verdict == D.ADOPTED and (adopted is None or g.gain > results[adopted]["gain"]["gain"]):
            adopted = kind
    print(f"  ADOPTED for the trade look: {dict(R='the yearly refits', RS='the small-sponsor recipe').get(adopted, 'none: the frozen model')}")
    print("  beside, by release year (frozen / yearly refits, separation):")
    for lo, hi in ((2017, 2019), (2020, 2022), (2023, 2026)):
        i = [k for k, n in enumerate(dec) if lo <= day0[n].year <= hi]
        if len(i) >= 30:
            ii = np.array(i)
            print(f"    {lo}-{hi}: n {len(i)}: {pts(P.books(raw0[ii], prd[ii], yv[ii], [dec[k] for k in i])[0])} / "
                  f"{pts(P.books(cand_scores['R'][ii], prd[ii], yv[ii], [dec[k] for k in i])[0])}")

    # ===================================== PART C ========================================================
    rule("PART C, THE ASSUMPTIONS: RETURNS GROUPED BY OUTCOME OR BY NOTHING")
    xbi = MP.parse_chart(files["xbi"].read_bytes()).closes
    cal = MP.Calendar(xbi)
    benches = [(xbi, cal)]                    # the 2008 folder's XBI first, then the 2017 to 2025 folder's (D-165)
    try:
        x2 = MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes
        benches.append((x2, MP.Calendar(x2)))
    except (OSError, ValueError, MP.NoData):
        pass
    cache = {}

    def series(sym):
        out = []
        for kind, path in (("y08", PQ.PRICES_2008 / FP.cache_path(MP.yahoo_symbol(sym)).name), ("t08", PQ.TIINGO_2008 / f"{sym}.json"),
                           ("y", FP.cache_path(MP.yahoo_symbol(sym))), ("t", FP.SECOND["tiingo"] / f"{sym}.json")):
            if (sym, kind) not in cache:
                try:
                    b = path.read_bytes()
                    cache[(sym, kind)] = MP.parse_chart(b).closes if kind.startswith("y") else MP.parse_tiingo_prices(b)
                except (OSError, ValueError, MP.NoData):
                    cache[(sym, kind)] = {}
            if cache[(sym, kind)]:
                out.append(cache[(sym, kind)])
        return out

    ev = []                    # era, nct, from, ann, runup, vol, score_frozen_or_rolling, pr, outcome
    reproduced = 0
    roll = {r["nct_id"]: (float(r["raw"]), float(r["phase_rate"])) for r in PM.read(files["rolling"])}
    for r in bt:
        n, ann = r["nct_id"], float(r["return"])
        ru = vol = None
        found = False
        for bx, cx in benches:
            i0 = cx.on_or_after(day0[n])
            for st in series(r["symbol"]):
                if i0 is not None and (v := MP.leg_return(st, bx, cx, i0, *B.LEG)) is not None and abs(v - ann) < TOL:
                    reproduced += 1
                    ru = MP.leg_return(st, bx, cx, i0, -60, -2)
                    vol = D.pre_entry_vol(st, bx, cx.days, i0)
                    found = True
                    break
            if found:
                break
        if r["era"] == B.ERA_HISTORY:
            raw, pr_ = roll[n]
        else:
            raw, pr_ = float(np.asarray(frozen.predict([feats[n]]))[0]), float(np.asarray(frozen.phase_rate([feats[n]]))[0])
        ev.append(dict(era=r["era"], n=n, src=r["from"], ann=ann, runup=ru, vol=vol, raw=raw, pr=pr_, outcome=outcome[n],
                       bt_score=float(r["score"]), wl=float(r["long_weight"]), ws=float(r["short_weight"])))
    print(f"  the 621's announcement returns reproduced from the price caches: {reproduced} ({reproduced / 621:.0%})")
    if reproduced < REPRODUCE_MIN * 621:
        print(f"!! under {REPRODUCE_MIN:.0%}: the caches are not the series D-199 read. Nothing concluded.")
        return 3
    # D-199 reproduced: our books on its scores, against its file's own weights
    ret621 = np.array([e["ann"] for e in ev])
    keys621, era621 = [e["n"] for e in ev], [e["era"] for e in ev]
    wl0, ws0 = D.books([e["bt_score"] for e in ev], keys621, era621)
    s_ours, s_file = D.spread(ret621, wl0, ws0), D.spread(ret621, np.array([e["wl"] for e in ev]), np.array([e["ws"] for e in ev]))
    print(f"  D-199's S11 on the 621: ours {pts(s_ours)}, its file's weights {pts(s_file)}")
    # v40: the file stores weights to 6 decimals, so compare the weights themselves at that precision and the spreads at 1e-5
    wdiff = max(np.max(np.abs(wl0 - np.array([e["wl"] for e in ev]))), np.max(np.abs(ws0 - np.array([e["ws"] for e in ev]))))
    print(f"  largest weight difference {wdiff:.1e} (the file rounds to 1e-6); spread difference {abs(s_ours - s_file):.1e}")
    if wdiff > 1e-6 or abs(s_ours - s_file) > 1e-5:
        print("!! the books are not D-199's. Nothing concluded.")
        return 3
    # the extended events: 2009 to 2016 releases of unknown size under the dollar-volume cut, now labelled
    extra, why = [], Counter()
    qkey = {r["key"]: r for r in queue}
    for n, o in sorted(outhist.items()):
        if n in traded_all:
            continue
        q = qkey.get(o.key)
        if not q or q["size"] != "size unknown" or not q["symbol"] or q["why_unpriced"]:
            why["not priced or not of unknown size"] += 1
            continue
        if not q["median_dollar_volume"] or float(q["median_dollar_volume"]) >= HISTORY_CUT:
            why["over the history cut"] += 1
            continue
        if n not in roll:
            why["no rolling-origin score"] += 1
            continue
        i0 = cal.on_or_after(date.fromisoformat(q["day0"]))
        got = None
        for st in series(q["symbol"]):
            if i0 is None or MP.split_error(st, cal, i0):
                continue
            if (v := MP.leg_return(st, xbi, cal, i0, *B.LEG)) is not None:
                got = (v, MP.leg_return(st, xbi, cal, i0, -60, -2), D.pre_entry_vol(st, xbi, cal.days, i0))
                break
        if got is None:
            why["no announcement window"] += 1
            continue
        raw, pr_ = roll[n]
        extra.append(dict(era=B.ERA_HISTORY, n=n, src="D-205 extension", ann=got[0], runup=got[1], vol=got[2], raw=raw, pr=pr_,
                          outcome=o.outcome, bt_score=raw - pr_, wl=0.0, ws=0.0))
    print(f"  extended events (2009-16, unknown size, under the history cut, now labelled): {len(extra)}"
          + ("; left out: " + "; ".join(f"{k} {v}" for k, v in sorted(why.items())) if why else ""))

    def arrays(evs):
        g = [grp(e["n"]) for e in evs]
        return (np.array([e["ann"] for e in evs]), np.array([np.nan if e["runup"] is None else e["runup"] for e in evs]),
                [e["vol"] for e in evs], [e["era"] for e in evs], g, np.array([P.decided(e["outcome"]) if e["outcome"] != P.UNCLEAR
                                                                             else np.nan for e in evs], dtype=float))
    allev = ev + extra
    ann, ru, vol, era, g, y = arrays(allev)
    d = ~np.isnan(y)
    yd = y[d]
    print("  (points; 95% intervals from companies resampled)")
    j = met_minus_missed(ann[d], yd)
    print(f"  T1 the readout jump, met minus missed: {pts(j)} {iv(boot_ci(met_minus_missed, list(np.array(g)[d]), (ann[d], yd)))} "
          f"(assumed +46.0, D-182); n met {int(yd.sum())}, missed {int((yd == 0).sum())}")
    vv = np.array([np.nan if v is None else v for v in vol])
    hv = ~np.isnan(vv)
    print(f"  T2 pre-entry volatility known for {int(hv.sum())} of {len(vv)}; median {pts(np.nanmedian(vv))} per window; "
          f"log-SD {np.nanstd(np.log(vv[hv])):.2f}; Spearman of |return| on volatility {spearmanr(np.abs(ann[hv]), vv[hv])[0]:+.3f}")
    dz = d & hv
    print(f"      the jump in each stock's own units (met minus missed of return / volatility): "
          f"{met_minus_missed(ann[dz] / vv[dz], y[dz]):+.2f} volatility units")
    print(f"  T3 the scatter: SD of the announcement return {pts(np.std(ann))} (sized 59.2; D-199 67.3)")
    hr = ~np.isnan(ru)
    print(f"  T4 the run-up's outcome content, met minus missed in days -60 to -2: {pts(met_minus_missed(ru[d & hr], y[d & hr]))} "
          f"(read from D-170's benchmark: about +16, small companies +25)")
    gb = D.giveback(ann, ru, era)
    gci = boot_ci(lambda a, r, *e: D.giveback(a, r, ["x"] * len(a))["x"], g, (ann, ru))
    print(f"  T5 the give-back, announcement return per SD of run-up: " + "; ".join(f"{e} {pts(v)}" for e, v in gb.items())
          + f"; pooled {pts(D.giveback(ann, ru, ['x'] * len(ann))['x'])} {iv(gci)} (part (2) needs about -6)")
    sc = np.array([e["raw"] - e["pr"] for e in allev])
    print(f"  T6 the model against the run-up: Spearman {spearmanr(sc[hr], ru[hr])[0]:+.3f} (D-170: -0.006)")
    un = np.array([e["outcome"] == P.UNCLEAR for e in allev])
    print(f"  T7 unclear readouts: mean return {pts(ann[un].mean())} (n {int(un.sum())}); met {pts(ann[d][yd == 1].mean())}, "
          f"missed {pts(ann[d][yd == 0].mean())}")

    rule("PART C, EACH DESIGN'S POWER IF THE MARKET IGNORED THE MODEL (outcomes by books; returns by outcome or by nothing)")
    use_scores = {e["n"]: e["raw"] - e["pr"] for e in allev}
    if adopted:
        for k, n in enumerate(dec):
            use_scores[n] = cand_scores[adopted][k] - prd[k]
    keys = [e["n"] for e in allev]
    s_use = [use_scores[n] for n in keys]
    ivw = D.inverse_variance_weights(vol, era)
    res = D.residual(ann, ru, era, gb)
    pr_all = np.array([e["pr"] for e in allev])
    designs = {"S11 (D-199's design)": (None, ann), "S11 x inverse variance": (ivw, ann), "S11 on give-back-removed returns": (None, res),
               "PRIMARY: S11 x inverse variance, give-back removed": (ivw, res)}
    za = norm.ppf(D.LEVEL_B)
    summary_pow = {}
    for name, (w, r) in designs.items():
        wl, ws = D.books(s_use, keys, era, w)
        exc = np.where(d, y - pr_all, np.nan)
        sep = float(np.nansum(wl[d] * exc[d]) / wl[d].sum() - np.nansum(ws[d] * exc[d]) / ws[d].sum())
        wj = np.ones(len(r)) if w is None else w
        jump = met_minus_missed(r[d], yd, wj[d])
        e_ = r - np.array([r[[k for k in range(len(r)) if era[k] == era[i]]].mean() for i in range(len(r))])
        se = float(np.sqrt(np.sum((wl / wl.sum()) ** 2 * e_ ** 2) + np.sum((ws / ws.sum()) ** 2 * e_ ** 2)))
        exp_ = jump * sep
        powr = float(norm.cdf(exp_ / se - za)) if se > 0 else float("nan")
        need = len(r) * ((za + norm.ppf(0.8)) * se / exp_) ** 2 if exp_ > 0 else float("inf")
        summary_pow[name] = dict(sep=sep, jump=jump, expected=exp_, se=se, power=powr, events_for_80=need)
        print(f"  {name:52s} separation {pts(sep)}, jump {pts(jump)}: ceiling {pts(exp_)}, SE {pts(se)}; power at one-sided "
              f"{100 * D.LEVEL_B:.1f}% with {len(r)} events {powr:.0%}; 80% needs {'about %s' % format(round(need), ',') if need < 1e5 else 'over 100,000 (out of reach)'}")

    # ===================================== PART B ========================================================
    rule(f"PART B, THE ONE TRADE LOOK: PRIMARY, one-sided {100 * D.LEVEL_B:.1f}%, companies resampled within era, give-back refitted")
    wl, ws = D.books(s_use, keys, era, ivw)
    look = D.confirmatory(ann, ru, era, g, wl, ws)
    print(f"  spread {pts(look.spread)} points; lower bound {pts(look.lower)}; without the {D.DROP_TOP} largest moves {pts(look.without_top)}")
    print(f"  VERDICT: {look.verdict}")
    rule("BESIDE (no verdict)")
    rng = np.random.default_rng(D.SEED + 1)
    luck = []
    for _ in range(1000):
        sh = np.array(s_use, dtype=float)
        for e in set(era):
            i = np.array([k for k in range(len(era)) if era[k] == e])
            sh[i] = rng.permutation(sh[i])
        a, b = D.books(sh, keys, era, ivw)
        luck.append(D.spread(res, a, b))
    print(f"  luck line (1,000 within-era shuffles): 97.5th percentile {pts(float(np.quantile(luck, 0.975)))}; share at or above "
          f"the actual {float(np.mean(np.array(luck) >= look.spread)):.3f}")
    for name, (w, r) in designs.items():
        a, b = D.books(s_use, keys, era, w)
        print(f"  {name:52s} all {len(r)}: {pts(D.spread(r, a, b))}; without the {D.DROP_TOP} largest {pts(D.drop_largest(r, a, b))}")
    n621 = len(ev)
    a, b = D.books(s_use[:n621], keys[:n621], era[:n621], ivw[:n621])
    print(f"  PRIMARY on the 621 only: {pts(D.spread(res[:n621], a, b))}")
    ir = [k for k in range(len(era)) if era[k] == B.ERA_RECENT]
    a, b = D.books([s_use[k] for k in ir], [keys[k] for k in ir], [era[k] for k in ir], ivw[ir])
    print(f"  PRIMARY on 2017 to 2025 alone (its scores carry no completion-date look-ahead): {pts(D.spread(res[ir], a, b))}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / OUT_EVENTS).open("w", newline="", encoding="utf-8") as h:
        w_ = csv.writer(h)
        w_.writerow(("era", "nct_id", "from", "outcome", "score_used", "phase_rate", "runup", "volatility", "weight", "announcement",
                     "giveback_removed", "company"))
        for k, e in enumerate(allev):
            w_.writerow((e["era"], e["n"], e["src"], e["outcome"], f"{s_use[k]:.6f}", f"{e['pr']:.6f}",
                         "" if e["runup"] is None else f"{e['runup']:.6f}", "" if e["vol"] is None else f"{e['vol']:.6f}",
                         f"{ivw[k]:.4f}", f"{e['ann']:.6f}", f"{res[k]:.6f}", g[k]))
    (args.out_dir / OUT_SUMMARY).write_text(json.dumps(dict(decision="D-205", part_a=results, adopted=adopted, power=summary_pow,
                                                            look=look._asdict(), extended=len(extra)), indent=1, default=float),
                                            encoding="utf-8")
    print(f"\n  written {OUT_EVENTS} ({len(allev)} events) and {OUT_SUMMARY}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
