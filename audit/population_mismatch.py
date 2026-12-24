"""D-204 (2026-12-23): part (1) of D-203, the population mismatch; outcomes only, no price or return read.

Does a model taught on trials like the traded ones rank the traded readouts' OUTCOMES (D-184's release
labels) better than the frozen registration-only endpoint met model? Rules in services/population_mismatch.py,
fixed before any refit or new label. In order, each stopping the run (exit 3) when it fails:
  1. the labels: every sheet's answers digest equals its commitment (D-184, D-200, D-204); every traded
     event has its release outcome; the history queues follow the first-yes rule;
  2. the frozen fit reproduced (metrics.json), and this script's unweighted refit IDENTICAL to it;
  3. the training side's choice: company-grouped folds over the pre-2017 release outcomes, the frozen
     recipe, C1 (reweighted toward event-like trials) and C2 (release outcomes added);
  4. the test side, once: the 2017 to 2025 traded events decided met or missed, no one of them on any
     training side; the frozen model's separation and AUROC ALWAYS printed; the winner's beside, paired,
     companies resampled; ADOPTED or NOT ADOPTED by the bar. Beside, no verdict: unclear as missed, posted
     or not, size bands, the 2009 to 2016 traded events on their rolling-origin scores, the 2017 to 2025
     labelled events outside the trades.
Reads: the sheets in docs/market_reaction, coverage_by_event.csv (era, nct_id, from), clean_events.csv
(size), priced_queue.csv (size, cik), market_reaction_matched.csv and history_assigned.csv (cik),
rolling_predictions.csv, and the endpoint met features, labels and metrics.

  .venv\\Scripts\\python.exe audit\\population_mismatch.py --coverage-dir ... --clean-dir ... --price-dir ...
      --matched-dir ... --history-dir ... --rolling-dir ... --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import read_market_reaction as RMR  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import population_mismatch as P  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

LABELS = ROOT / "docs" / "market_reaction"
D184 = LABELS / "verify_sheet_assistant_d184.csv"
EXT = LABELS / "verify_sheet_extension_assistant.csv"
HIST = LABELS / "verify_sheet_history_assistant.csv"
HIST_D204 = LABELS / "verify_sheet_history_d204_assistant.csv"     # D-204: the 333 trials outside D-200's scope
COMMITS = {"d184": LABELS / "commit_d184.json", "d200": LABELS / "commit_d200.json", "d204": LABELS / "commit_d204.json"}
RECENT, HISTORY = "2017 to 2025", "2009 to 2016"
N_TRADED = {RECENT: 496, HISTORY: 125}          # D-199 RESULT's 621
SCORES_FILE = "population_mismatch_scores.csv"
SUMMARY_FILE = "population_mismatch.json"


def read(path: Path) -> list:
    with path.open(encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h))


def pts(v: float) -> str:
    return "  n/a" if v != v else f"{100 * v:+.1f}"


def auc(v: float) -> str:
    return " n/a " if v != v else f"{v:.3f}"


def history_rows(sheet: list, extra: list) -> list:
    """The history queues: D-200's answered sheet with D-204's answers filled into its blank rows.
    Refuses a D-204 key the sheet lacks or a row answered by both."""
    by_key = {r["key"]: dict(r) for r in sheet}
    for e in extra:
        r = by_key.get(e["key"])
        if r is None:
            raise ValueError(f"D-204 key {e['key'][:12]} is not on the history sheet")
        if (r.get(V.Q_LINK) or "").strip():
            raise ValueError(f"history row {e['key'][:12]} is answered by both D-200 and D-204")
        r[V.Q_LINK], r[V.Q_OUTCOME] = e[V.Q_LINK], e[V.Q_OUTCOME]
    return list(by_key.values())


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("--coverage-dir", "--clean-dir", "--price-dir", "--matched-dir", "--history-dir", "--rolling-dir", "--out-dir"):
        ap.add_argument(a, type=Path, required=True)
    args = ap.parse_args()
    files = {"coverage": args.coverage_dir / "coverage_by_event.csv", "clean": args.clean_dir / "clean_events.csv",
             "queue": args.price_dir / "priced_queue.csv", "unknowns": args.price_dir / "sized_2017_unknowns.csv",
             "matched": args.matched_dir / "market_reaction_matched.csv",
             "hassign": args.history_dir / "history_assigned.csv", "rolling": args.rolling_dir / "rolling_predictions.csv",
             "d184": D184, "ext": EXT, "hist": HIST, "hist204": HIST_D204, **COMMITS}
    miss = I.first_missing(files)
    if miss:
        raise I.MissingInput(f"{miss} not found")
    csv.field_size_limit(10 ** 8)
    rule("D-204, PART (1): THE POPULATION MISMATCH, ON OUTCOMES ONLY (rules fixed before; no price or return read)")

    # ---- 1. the labels ------------------------------------------------------------------------------------
    rule("1. THE RELEASE LABELS (digests against their commitments)")
    sheets = {"d184": read(D184), "ext": read(EXT), "hist": read(HIST), "hist204": read(HIST_D204)}
    c184, c200, c204 = (json.loads(COMMITS[k].read_text(encoding="utf-8")) for k in ("d184", "d200", "d204"))
    want = {"d184": c184["answers_digest"], "ext": c200["sheets"]["extension"]["answers_digest"],
            "hist": c200["sheets"]["history"]["answers_digest"], "hist204": c204["answers_digest"]}
    for k, rows in sheets.items():
        got = V.answers_digest(rows)
        print(f"  {k:8s} {len(rows):5,d} rows, answers digest {got[:16]}... {'matches' if got == want[k] else 'DIFFERS'}")
        if got != want[k]:
            print("!! a label file is not the committed one. Nothing concluded.")
            return 3
    try:
        hist_rows = history_rows(sheets["hist"], sheets["hist204"])
    except ValueError as e:
        print(f"!! {e}. Nothing concluded.")
        return 3
    outcomes = {}
    for name, rows in (("D-184", sheets["d184"]), ("extension", sheets["ext"]), ("history", hist_rows)):
        out, problems = P.first_yes(rows, V.Q_LINK, V.Q_OUTCOME)
        if problems:
            print(f"!! {name}: {len(problems)} answers the first-yes rule does not allow (first {problems[:3]}). Nothing concluded.")
            return 3
        outcomes[name] = out
        c = Counter(o.outcome for o in out.values())
        print(f"  {name:9s} first yes on {len(out):4,d} trials: met {c['met']}, missed {c['missed']}, unclear {c['unclear']}")
    hist_trials = sorted({r["nct_id"] for r in hist_rows})

    traded = read(files["coverage"])
    era = {r["nct_id"]: r["era"] for r in traded}
    src = {r["nct_id"]: r["from"] for r in traded}
    n_era = Counter(era.values())
    if dict(n_era) != N_TRADED or len(era) != len(traded):
        print(f"!! the traded events are {dict(n_era)}, D-199 RESULT's are {N_TRADED}. Nothing concluded.")
        return 3
    sheet_of = {"D-184": "D-184", "3(e)": "D-184", "extension": "extension", "history": "history"}
    ev_out, lacking = {}, []
    for n in era:
        o = outcomes[sheet_of[src[n]]].get(n)
        (lacking.append(n) if o is None else ev_out.__setitem__(n, o))
    if lacking:
        print(f"!! {len(lacking)} traded events lack their release outcome (first {lacking[:5]}). Nothing concluded.")
        return 3

    cik = {r["nct_id"]: r["cik"] for r in read(files["matched"]) if r.get("cik")}
    for r in read(files["hassign"]):
        if r.get("cik"):
            cik.setdefault(r["nct_id"], r["cik"])
    queue = read(files["queue"])
    size = {r["nct_id"]: r["size"] for r in read(files["clean"]) if r.get("size")}
    for r in read(files["unknowns"]):          # D-197 RESULT's cut for the 139 unknown sizes
        if r.get("size"):
            size[r["nct_id"]] = f"size unknown, {r['size']} by the cut"
    for r in queue:
        if r["sheet"] == "extension" and r.get("size"):
            size.setdefault(r["nct_id"], r["size"])
        if r.get("cik"):
            cik.setdefault(r["nct_id"], r["cik"])

    # ---- 2. the frozen fit and the training side -----------------------------------------------------------
    rule("2. THE FROZEN FIT, REPRODUCED; THIS SCRIPT'S REFIT IDENTICAL")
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
    reg = tuple(s for s in D.without_era_dependent(target, F.served(specs, cand == "with_bundle")) if F.is_registration_only(s))
    data, _x = I.load_labelled(paths["targets"], paths["fields"], paths["features"], LABEL_COLUMN[target])
    sides = TS.split_sides(target, data.label, data.readout, data.start, data.rows)
    train = list(sides.train)
    feats = {r[I.NCT]: r for r in I.read_rows(paths["features"], (I.NCT,))}
    row = lambda n: data.rows[n] if n in data.rows else feats[n]          # noqa: E731
    posted_y = {n: int(data.label[n]) for n in train}
    m0 = M.fit(family, reg, [data.rows[n] for n in train], np.array([posted_y[n] for n in train]))
    same = np.array_equal(np.asarray(M.predict(m0, [data.rows[n] for n in frozen.test_ids])), np.asarray(frozen.test_prediction))
    print(f"  this script's unweighted refit on the {len(train):,} training trials: {'IDENTICAL' if same else 'DIFFERS'}")
    if not same:
        print("!! the refit is not the frozen fit. Nothing concluded.")
        return 3

    rule("3. THE TRAINING SIDE'S CHOICE (D-113): COMPANY-GROUPED FOLDS OVER THE PRE-2017 RELEASE OUTCOMES")
    rel_train = {n: y for n, y in P.training_outcomes(outcomes["history"]).items() if n in feats}
    ev_ids = sorted(rel_train)
    agree = [(posted_y[n], rel_train[n]) for n in ev_ids if n in posted_y]
    print(f"  release outcomes decided and released before {P.TRAIN_BEFORE}: {len(ev_ids):,} (met {sum(rel_train.values())}); "
          f"with a posted label too {len(agree):,}, the two agreeing on {sum(a == b for a, b in agree):,}")
    if len(set(rel_train.values())) < 2 or len(ev_ids) < 2 * P.FOLDS:
        print("!! too few training-side release outcomes to choose. Nothing concluded.")
        return 3
    event_like = [n for n in hist_trials if n in feats]
    cls_ids = sorted(set(train) | set(event_like))
    cls_y = np.array([1 if n in set(event_like) else 0 for n in cls_ids])
    clf = M.fit(M.FAMILY_LOGISTIC, reg, [row(n) for n in cls_ids], cls_y)
    p_ev = dict(zip(cls_ids, M.predict(clf, [row(n) for n in cls_ids])))
    w_all = dict(zip(train, P.event_weights([p_ev[n] for n in train])))
    wv = np.array(list(w_all.values()))
    print(f"  event-likeness: {len(event_like):,} history-sheet trials against the training side; weights median "
          f"{np.median(wv):.2f}, 99th percentile {np.quantile(wv, 0.99):.2f}, effective trials {wv.sum() ** 2 / (wv ** 2).sum():,.0f} of {len(wv):,}")

    def fit_models(exclude: set, which=(P.C0, P.C1, P.C2)) -> dict:
        tr = [n for n in train if n not in exclude]
        ys = np.array([posted_y[n] for n in tr])
        out = {}
        if P.C0 in which:
            out[P.C0] = M.fit(family, reg, [data.rows[n] for n in tr], ys)
        if P.C1 in which:
            out[P.C1] = M.fit(family, reg, [data.rows[n] for n in tr], ys, weights=[w_all[n] for n in tr])
        if P.C2 in which:
            add = [n for n in ev_ids if n not in exclude]
            ids2 = tr + [n for n in add if n not in set(tr)]
            y2 = np.array([rel_train[n] if n in rel_train and n in set(add) else posted_y[n] for n in ids2])
            out[P.C2] = M.fit(family, reg, [row(n) for n in ids2], y2)
        out["_table"] = M.rate_table([data.rows[n]["phase"] for n in tr], ys)
        return out

    folds = P.company_folds(ev_ids, cik)
    oof = {c: {} for c in (P.C0, P.C1, P.C2)}
    oof_pr = {}
    for k in range(P.FOLDS):
        held = {n for n in ev_ids if folds[n] == k}
        ms = fit_models(held)
        hr = [row(n) for n in sorted(held)]
        for c in oof:
            oof[c].update(zip(sorted(held), M.predict(ms[c], hr)))
        oof_pr.update(zip(sorted(held), M.rate_predict(ms["_table"], [r["phase"] for r in hr])))
        print(f"  fold {k + 1}: {len(held):,} held out, {len({cik.get(n, n) for n in held}):,} companies")
    yv = np.array([rel_train[n] for n in ev_ids])
    prv = np.array([oof_pr[n] for n in ev_ids])
    cv = {c: P.books([oof[c][n] for n in ev_ids], prv, yv, ev_ids) for c in oof}
    for c in (P.C0, P.C1, P.C2):
        print(f"  {c:38s} separation {pts(cv[c][0])}  AUROC {auc(cv[c][1])}")
    winner = P.choose(cv)
    print(f"  the choice: {winner or 'none (no candidate beats the frozen recipe on both)'}")

    # ---- 4. the test side, once ----------------------------------------------------------------------------
    rule("4. THE TEST SIDE, ONCE: THE 2017 TO 2025 TRADED EVENTS DECIDED MET OR MISSED")
    test = sorted(n for n in era if era[n] == RECENT)
    added = set(ev_ids) if winner == P.C2 else set()
    clash = P.overlap(set(train) | added, test)
    if clash:
        print(f"!! {len(clash)} test events sit on a training side (first {clash[:5]}). Nothing concluded.")
        return 3
    if any(n not in feats for n in test):
        print(f"!! {sum(n not in feats for n in test)} test events lack a features row. Nothing concluded.")
        return 3
    final = fit_models(set(), (winner,)) if winner else {}
    trows = [feats[n] for n in test]
    raw0 = np.asarray(frozen.predict(trows), dtype=float)
    pr = np.asarray(frozen.phase_rate(trows), dtype=float)
    raw1 = np.asarray(M.predict(final[winner], trows), dtype=float) if winner else raw0.copy()
    y_of = {n: P.decided(ev_out[n].outcome) for n in test}
    dec = [i for i, n in enumerate(test) if y_of[n] is not None]
    ids = [test[i] for i in dec]
    y = np.array([y_of[n] for n in ids], dtype=float)
    groups = [cik.get(n) or f"trial:{n}" for n in ids]
    g = P.paired_gain(raw0[dec], raw1[dec], pr[dec], y, ids, groups)
    print(f"  events {g.n:,} (met {int(y.sum())}, missed {int(len(y) - y.sum())}), companies {g.companies:,}; unclear left out "
          f"{len(test) - len(dec):,}")
    print(f"  THE FROZEN MODEL ON THE TRADED OUTCOMES: separation {pts(g.sep_a)} points (30.4 on its posted test side), "
          f"AUROC {auc(g.auc_a)} (0.700 there)")
    if winner:
        print(f"  {winner}: separation {pts(g.sep_b)}, AUROC {auc(g.auc_b)}; gain {pts(g.gain)} (one-sided 95% lower "
              f"{pts(g.lower)}), AUROC gain {g.auc_gain:+.3f} (lower {g.auc_lower:+.3f})")
        result = P.verdict(g)
    else:
        result = P.NOT_SCORED
    print(f"  VERDICT: {result}")

    rule("5. BESIDE, NO VERDICT")
    unclear_as_missed = np.array([0.0 if y_of[n] is None else float(y_of[n]) for n in test])

    def line(label, sel, raw_a, raw_b=None, yy=unclear_as_missed, prr=None, idx=None):
        s0, a0 = P.books(raw_a[sel], prr[sel], yy[sel], [idx[i] for i in np.flatnonzero(sel)])
        txt = f"  {label:44s} n {int(sel.sum()):4d} met {int(yy[sel].sum()):4d}: frozen {pts(s0)} / {auc(a0)}"
        if raw_b is not None and winner:
            s1, a1 = P.books(raw_b[sel], prr[sel], yy[sel], [idx[i] for i in np.flatnonzero(sel)])
            txt += f"; {winner[:20]} {pts(s1)} / {auc(a1)}"
        print(txt)
    every = np.ones(len(test), dtype=bool)
    print("  (separation points / AUROC)")
    line("unclear read as missed", every, raw0, raw1, prr=pr, idx=test)
    decm = np.array([y_of[n] is not None for n in test])
    posted = np.array([n in data.label for n in test])
    line("decided, with a posted endpoint analysis", decm & posted, raw0, raw1, prr=pr, idx=test)
    line("decided, without one", decm & ~posted, raw0, raw1, prr=pr, idx=test)
    for band in sorted({size.get(n, "size unknown") for n in test}):
        line(f"decided, {band}", decm & np.array([size.get(n, "size unknown") == band for n in test]), raw0, raw1, prr=pr, idx=test)
    hist_ev = sorted(n for n in era if era[n] == HISTORY and P.decided(ev_out[n].outcome) is not None)
    roll = {r["nct_id"]: (float(r["raw"]), float(r["phase_rate"])) for r in read(files["rolling"])}
    hh = [n for n in hist_ev if n in roll]
    if hh:
        yh = np.array([P.decided(ev_out[n].outcome) for n in hh], dtype=float)
        line(f"{HISTORY} traded, rolling-origin scores", np.ones(len(hh), dtype=bool), np.array([roll[n][0] for n in hh]),
             yy=yh, prr=np.array([roll[n][1] for n in hh]), idx=hh)
    outside = sorted(n for n, o in outcomes["D-184"].items() if n not in era and P.decided(o.outcome) is not None and n in feats)
    outside += sorted(n for n, o in outcomes["extension"].items() if n not in era and P.decided(o.outcome) is not None and n in feats)
    if outside:
        orows = [feats[n] for n in outside]
        oa = np.asarray(frozen.predict(orows), dtype=float)
        ob = np.asarray(M.predict(final[winner], orows), dtype=float) if winner else None
        oy = np.array([P.decided((outcomes["D-184"].get(n) or outcomes["extension"][n]).outcome) for n in outside], dtype=float)
        line(f"{RECENT} labelled outside the trades", np.ones(len(outside), dtype=bool), oa, ob, yy=oy,
             prr=np.asarray(frozen.phase_rate(orows), dtype=float), idx=outside)

    out_rows = []
    for i, n in enumerate(test):
        out_rows.append({"nct_id": n, "era": RECENT, "from": src[n], "outcome": ev_out[n].outcome, "posted": int(n in data.label),
                         "size": size.get(n, ""), "cik": cik.get(n, ""), "frozen_raw": f"{raw0[i]:.12f}",
                         "phase_rate": f"{pr[i]:.12f}", "winner_raw": f"{raw1[i]:.12f}" if winner else ""})
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / SCORES_FILE).open("w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    summary = {"decision": "D-204", "training_outcomes": len(ev_ids), "cv": {c: list(v) for c, v in cv.items()},
               "winner": winner, "test": g._asdict(), "verdict": result}
    (args.out_dir / SUMMARY_FILE).write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    print(f"\n  written {SCORES_FILE} ({len(out_rows):,} rows; outcomes and scores only) and {SUMMARY_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
