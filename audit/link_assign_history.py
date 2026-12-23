#!/usr/bin/env python3
"""D-192 (2026-12-22): step 3(b) and 3(c) for readouts of 2009 to 2016, and the 2017 to 2025 extension
(services/market_history.py has the rules). Local only: every document is read from data\\market\\docs.

  1. D-173's fit, on exactly D-173's code path (audit/link_assign.py's functions) and labels; its figures
     must reproduce D-173 RESULT (trials, documents, pairs, labels, the 0.50 line, 848 events) or nothing
     is written;
  2. the history pairs (the history corpus, the history any-filer documents plus the hit documents held
     only in the 2017 to 2025 corpus, BioSpace 2008 to 2018), scored by that fit, never refitted;
  3. the trade at every threshold (events, queue rows, the lean gap) and the threshold by D-192's rule;
  4. the events, the queues, and how many releases state their own ticker (sizing step 3(d));
  5. the history verification sheet: every phase 2 or later trial's assigned releases as a queue;
  6. the 2017 to 2025 extension sheet (unless --no-extension).
BLIND: no return, price, prediction, ticker, size, probability or registry label is written to a sheet.

  .venv\\\\Scripts\\\\python.exe audit\\\\link_assign_history.py --fit-run-dir <20261218_1710_market_linking>
      --fit-anyfiler-dir <20261219_1638_overnight> --history-dir <20261222_0804_history_corpus> --out-dir <this run>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_verify_sheet as BV  # noqa: E402
import find_announcements as FA  # noqa: E402
import link_assign as LA  # noqa: E402
from trial_pos.services import market_history as H  # noqa: E402
from trial_pos.services import market_linking as L  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_scorer as SC  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

CORPUS_HISTORY = ROOT / "data" / "market" / "readout_corpus_history.csv"
BIOSPACE = ROOT / "data" / "market" / "biospace_docs.csv"
BIOSPACE_HISTORY = ROOT / "data" / "market" / "biospace_docs_history.csv"
D184_SHEET = ROOT / "docs" / "market_reaction" / "verify_sheet_assistant_d184.csv"
HISTORY_SHEET, EXTENSION_SHEET = "verify_sheet_history.csv", "verify_sheet_extension.csv"
SRC_HELD = "any filer (held in the 2017 to 2025 corpus)"
LATER = "phase 2 or later"
US_EXCHANGES = ("Nasdaq", "NYSE", "NYSE American")
COLUMNS = ("row", "key", "trial_in_order", "queue_position", "queue_length") + BV.COLUMNS[2:]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scored(P, model):
    ro = LA.readout_keys(P)
    prob = model.predict_proba(P.X[[P.index[k] for k in ro]])[:, 1] if ro else []
    return ro, prob


def endpoint_labels(ids) -> dict:
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    return {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
            for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in ids}


def the_trade(P, ro, prob, T, lab, title) -> dict:
    """Events, phase 2 or later events, queue rows and the lean gap at every grid threshold -> {t: gap}."""
    rule(title)
    later = [n for n in T.infos if T.row_of[n]["phase_group"] == LATER]
    lean = {}
    for t in SC.THRESHOLD_GRID:
        assigned, ev = LA.assign_events(P, ro, prob, t)
        q = H.build_queues(assigned, keep=later)
        lean[t] = H.lean_gap(ev, lab, later, MR.MET, MR.NOT_MET)
        print(f"    threshold {t:.2f}: events {len(ev):5,} (phase 2 or later {sum(1 for n in ev if n in q):5,}); "
              f"queue rows {sum(len(v) for v in q.values()):5,}; lean gap {lean[t]:+.3f}")
    return lean


def describe_events(events, docs, T, lab, title):
    rule(title)
    c = Counter((T.row_of[n]["group"], T.row_of[n]["phase_group"]) for n in events)
    for key, k in sorted(c.items()):
        print(f"    {' '.join(key):35s} {k:,}")
    src = Counter((docs[e[2]]["source"], docs[e[2]]["cik"] != T.infos[n].trial.cik) for n, e in events.items())
    print("  by source: " + "; ".join(f"{s}{' (another filer)' if o else ''} {k:,}" for (s, o), k in sorted(src.items())))
    print("  by evidence: " + "; ".join(f"{L.TIER_NAMES[t]} {k:,}" for t, k in
                                       sorted(Counter(e[4] for e in events.values()).items(), reverse=True)))
    later = [n for n in T.infos if T.row_of[n]["phase_group"] == LATER]
    for g in (MR.MET, MR.NOT_MET):
        pool = [n for n in later if lab.get(n) == g]
        k = sum(1 for n in pool if n in events)
        print(f"  lean check (phase 2 or later), {g}: {k:,} of {len(pool):,} ({pct(k, len(pool))})")


def ticker_sizing(queues, docs, T, lab):
    """Sizing step 3(d): does each queued trial's first release state its own US-exchange ticker?"""
    rule("SIZING STEP 3(d): THE RELEASE'S OWN TICKER (first release of each queue; nothing priced)")
    c, same = Counter(), Counter()
    for n, q in queues.items():
        u = q[0].url
        full = LA.full_text(u, docs[u]["lead"])
        us = [s for ex, s in H.stated_tickers(full) if ex in US_EXCHANGES]
        cur = current_symbol(T.row_of[n].get("ticker", ""))
        has = bool(us)
        c[("all", has)] += 1
        c[("source " + docs[u]["source"], has)] += 1
        c[("current ticker" if cur else "no current ticker (dated at pricing)", has)] += 1
        c[("label " + lab.get(n, MR.UNLABELLED), has)] += 1
        if cur and has:
            same[cur in us] += 1
    for k in sorted({k for k, _h in c}):
        y, n_ = c[(k, True)], c[(k, False)]
        print(f"    {k:45s} states one {y:5,} of {y + n_:5,} ({pct(y, y + n_)})")
    print(f"  of those with a current ticker that state one, the stated symbol IS the current one: {same[True]:,} of "
          f"{same[True] + same[False]:,} (the rest renamed or reused since: 3(d) must date them)")


def current_symbol(t: str) -> str:
    return MP.yahoo_symbol(t).replace("-", ".")


def write_sheet(path: Path, queues, T, docs, earlier, title: str) -> dict:
    """The queue sheet: D-182's blind columns, each trial's releases in filing order, trials by hash."""
    mapped = {n: dict(primary_completion=T.row_of[n]["primary_completion"]) for n in queues}
    cells = BV.trial_cells(set(queues), mapped)
    shared = Counter(i.url for q in queues.values() for i in q)
    rows, pre, trial_no, last = [], Counter(), 0, None
    for n, pos, length in H.sheet_order(queues):
        if n != last:
            trial_no, last = trial_no + 1, n
        i = queues[n][pos - 1]
        d = docs[i.url]
        full = LA.full_text(i.url, d["lead"])
        head = V.opening(SC.release_head(d["lead"], full))
        d0, _basis = MP.day0(d["lead"], d["filed"])
        ans, srcs = earlier.get((n, i.url), ("", ()))
        pre[ans or "none"] += 1
        rows.append(dict(cells[n], key=V.pair_key(n, i.url), trial_in_order=trial_no, queue_position=pos,
                         queue_length=length, nct_id=n, phase=T.row_of[n]["phase"], filed=d["filed"].isoformat(),
                         release_date=d0.isoformat(), filer_is_trial_company=V.YES if d["cik"] == T.infos[n].trial.cik else V.NO,
                         trials_sharing_release=shared[i.url], nct_named=V.YES if V.nct_named(full, n) else V.NO,
                         document_url=i.url, opening=head, result_sentences=" || ".join(V.result_sentences(full, head)),
                         earlier_answer=ans, earlier_source="; ".join(srcs)))
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for k, x in enumerate(rows, 1):
            x["row"] = k
            w.writerow(tuple(x.get(c, "") for c in COLUMNS))
    lengths = Counter(len(q) for q in queues.values())
    print(f"  {title}: {path.name}, {len(rows):,} rows for {len(queues):,} trials (queue lengths "
          + "; ".join(f"{k}: {v:,}" for k, v in sorted(lengths.items())) + ")")
    print("  earlier answers on the same pair: " + "; ".join(f"{k} {v:,}" for k, v in sorted(pre.items())))
    return dict(rows=len(rows), trials=len(queues), sheet_sha256=sha256(path))


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fit-run-dir", type=Path, required=True, help="D-173's mapped trials (20261218_1710_market_linking)")
    ap.add_argument("--fit-anyfiler-dir", type=Path, required=True, help="D-173's any-filer folder (20261219_1638_overnight)")
    ap.add_argument("--history-dir", type=Path, required=True, help="the finished history corpus run (20261222_0804)")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--threshold", type=float, default=H.PROPOSED_THRESHOLD, help="the proposed threshold (D-192: 0.30)")
    ap.add_argument("--no-extension", action="store_true", help="leave out the 2017 to 2025 extension sheet")
    ap.add_argument("--reference", type=Path, default=None,
                    help="sandbox smoke runs only: a JSON of figures in place of D-173 RESULT's (printed as an override)")
    args = ap.parse_args()
    fm, fa, hd = args.fit_run_dir, args.fit_anyfiler_dir, args.history_dir
    need = (fm / FA.MAPPED_FILE, LA.CORPUS, fa / LA.ANYFILER_DOCS, fa / LA.ANYFILER_HITS, BIOSPACE, LA.LABELS_TRAINING,
            LA.LABELS_SHEETS, FA.AACT_LABELS, hd / FA.MAPPED_FILE, CORPUS_HISTORY, hd / LA.ANYFILER_DOCS,
            hd / LA.ANYFILER_HITS, BIOSPACE_HISTORY) + (() if args.no_extension else (D184_SHEET,))
    for p in need:
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    if CORPUS_HISTORY.resolve() == LA.CORPUS.resolve() or BIOSPACE_HISTORY.resolve() == BIOSPACE.resolve():
        sys.exit("!! the history sources are the 2017 to 2025 files (D-188: never). Nothing written.")
    csv.field_size_limit(10 ** 8)
    rule("D-192, STEP 3(b) AND 3(c): THE HISTORY ASSIGNMENT AND ITS VERIFICATION SHEETS (no price, no return)")

    # ---- 1. D-173's fit, reproduced -------------------------------------------------------------------------
    rule("1. D-173'S FIT ON D-173'S CODE PATH AND LABELS (must reproduce D-173 RESULT)")
    T17 = LA.load_trials(fm / FA.MAPPED_FILE)
    docs17, hits17 = LA.load_documents([("corpus", LA.CORPUS), ("any filer", fa / LA.ANYFILER_DOCS), ("biospace", BIOSPACE)],
                                       fa / LA.ANYFILER_HITS, T17.infos)
    train_labels, sheet_labels = LA.read_labels()
    labelled_urls = set(train_labels) | {u for u, _n, _y in sheet_labels}
    P17 = LA.build_pairs(docs17, hits17, T17, sheet_labels, labelled_urls)
    f, _missing = LA.fit_on_labels(P17, train_labels, sheet_labels)
    if f.model is None:
        print("!! the fit has one class only. Nothing written.")
        return 3
    ro17, prob17 = scored(P17, f.model)
    _a50, ev50 = LA.assign_events(P17, ro17, prob17, H.D173_THRESHOLD)
    at50 = next((x for x in f.table if round(x[0], 2) == H.D173_THRESHOLD), (H.D173_THRESHOLD, float("nan"), float("nan"), 0))
    observed = {"trials": len(T17.infos), "documents": len(docs17), "pairs": len(P17.keys), "labelled pairs": f.n_pairs,
                "labelled right": f.n_positive, "accepted at 0.50": at50[3], "precision at 0.50": at50[1],
                "recall at 0.50": at50[2], "events at 0.50": len(ev50),
                "phase 2 or later events at 0.50": sum(1 for n in ev50 if T17.row_of[n]["phase_group"] == LATER)}
    reference = H.D173_REFERENCE
    if args.reference is not None:
        reference = json.loads(args.reference.read_text(encoding="utf-8"))
        print(f"  !! REFERENCE OVERRIDDEN from {args.reference} (sandbox smoke runs only; no figure from this run is read)")
    for k, v in observed.items():
        print(f"    {k:35s} {v if not isinstance(v, float) else round(v, 2)} (logged {reference.get(k)})")
    diffs = H.reproduction_diffs(observed, reference)
    if diffs:
        print("!! NOT REPRODUCED: " + "; ".join(diffs) + ". Nothing written.")
        return 3
    print("  REPRODUCED: the fit and the 0.50 events are D-173's")

    # ---- 2. the history pairs ---------------------------------------------------------------------------------
    rule("2. THE HISTORY PAIRS, SCORED BY THAT FIT (never refitted on history)")
    TH = LA.load_trials(hd / FA.MAPPED_FILE)
    bad = H.outside_history({n: r["pc"] for n, r in TH.row_of.items()})
    if bad:
        print(f"!! {len(bad):,} trials complete outside 2009 to 2016 (first {bad[:5]}). Nothing written.")
        return 3
    docsH, hitsH = LA.load_documents([("corpus", CORPUS_HISTORY), ("any filer", hd / LA.ANYFILER_DOCS),
                                      ("biospace", BIOSPACE_HISTORY)], hd / LA.ANYFILER_HITS, TH.infos)
    held = H.held_hit_rows(set(hitsH), csv.DictReader(LA.CORPUS.open(encoding="utf-8")), docsH)
    n_held = 0
    for r in held:
        d = LA.doc_row(r, SRC_HELD)
        if d is not None:
            docsH[r["url"]] = d
            n_held += 1
    print(f"  trials {len(TH.infos):,} (" + "; ".join(f"{g} {k:,}" for g, k in sorted(Counter(r['group'] for r in TH.row_of.values()).items()))
          + f"); documents {len(docsH):,} (" + "; ".join(f"{s} {k:,}" for s, k in sorted(Counter(d['source'] for d in docsH.values()).items()))
          + ")")
    print(f"  hit documents held only in the 2017 to 2025 corpus, added (D-192's repair): {n_held:,}")
    PH = LA.build_pairs(docsH, hitsH, TH)
    print(f"  releases scored {sum(PH.n_read.values()):,}; pairs {len(PH.keys):,}")
    roH, probH = scored(PH, f.model)
    if not len(roH):
        print("!! no readout-looking history release to assign. Nothing written.")
        return 3

    # ---- 3. the trade and the threshold -----------------------------------------------------------------------
    labH = endpoint_labels(set(TH.infos))
    leanH = the_trade(PH, roH, probH, TH, labH, "3. THE TRADE ON HISTORY (precision is measured on the sheet, 3(c))")
    t = H.choose_threshold(leanH, args.threshold)
    if t is None:
        print(f"!! no threshold from {args.threshold:.2f} up has a lean gap within {H.LEAN_LIMIT:.2f}. Nothing written.")
        return 3
    print(f"  threshold used: {t:.2f} (D-192's rule from {args.threshold:.2f}: the lean gap within {H.LEAN_LIMIT:.2f})")

    # ---- 4. events, queues, tickers -----------------------------------------------------------------------------
    assignedH, eventsH = LA.assign_events(PH, roH, probH, t)
    describe_events(eventsH, docsH, TH, labH, f"4. THE HISTORY EVENTS AT {t:.2f} (each trial's earliest assigned release)")
    laterH = [n for n in TH.infos if TH.row_of[n]["phase_group"] == LATER]
    qH = H.build_queues(assignedH, keep=laterH)
    ticker_sizing(qH, docsH, TH, labH)
    out = args.out_dir
    with (out / "history_assigned.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "group", "phase", "cik", "current_ticker", "filed", "document_url", "source", "probability", "evidence"))
        for n, filed, url, pr, tier in sorted(assignedH):
            r = TH.row_of[n]
            w.writerow((n, r["group"], r["phase"], r["cik"], r["ticker"], filed.isoformat(), url, docsH[url]["source"],
                        f"{pr:.4f}", L.TIER_NAMES[tier]))

    # ---- 5. the history sheet -----------------------------------------------------------------------------------
    rule("5. THE HISTORY VERIFICATION SHEET (D-184's rules; answer each queue in order up to the first yes)")
    earlier = BV.earlier(ROOT / "docs" / "market_reaction")
    inputs = [hd / FA.MAPPED_FILE, CORPUS_HISTORY, hd / LA.ANYFILER_DOCS, BIOSPACE_HISTORY]
    metaH = write_sheet(out / HISTORY_SHEET, qH, TH, docsH, earlier, "history sheet")
    metaH.update(decision="D-192", written=datetime.now().isoformat(timespec="seconds"), threshold=t,
                 proposed_threshold=args.threshold, inputs={str(p): sha256(p) for p in inputs},
                 rules=dict(queue="answer in filing order up to the first yes; the event is the earliest yes",
                            labels="D-184's rules unchanged", spot_n=V.SPOT_N, spot_min_final=V.SPOT_MIN_FINAL))
    (out / "verify_sheet_history.json").write_text(json.dumps(metaH, indent=1), encoding="utf-8")

    # ---- 6. the 2017 to 2025 extension ----------------------------------------------------------------------------
    if not args.no_extension:
        lab17 = endpoint_labels(set(T17.infos))
        lean17 = the_trade(P17, ro17, prob17, T17, lab17, "6. THE 2017 TO 2025 EXTENSION: THE TRADE (fit and events as reproduced)")
        t17 = H.choose_threshold(lean17, args.threshold)
        if t17 is None:
            print(f"  !! no threshold from {args.threshold:.2f} passes the lean rule: no extension sheet")
        else:
            a17, _e17 = LA.assign_events(P17, ro17, prob17, t17)
            later17 = [n for n in T17.infos if T17.row_of[n]["phase_group"] == LATER]
            known = {}
            for r in csv.DictReader(D184_SHEET.open(encoding="utf-8")):
                known[(r["nct_id"], r["document_url"])] = r[V.Q_LINK]
            on_sheet = {n for n, _u in known}
            excluded = {n for n in ev50 if n in set(later17) and n not in on_sheet}
            q17 = H.extension_queues(H.build_queues(a17, keep=later17), known, excluded, later17)
            rej = {n for (n, _u), a in known.items() if (a or "").strip().lower() == H.NO}
            print(f"  threshold used: {t17:.2f}; D-184 pairs known {len(known):,}; trials left out (their 0.50 event was off "
                  f"D-182's sheet: over $10 billion or unpriced) {len(excluded):,}")
            print(f"  extension trials {len(q17):,}: after a D-184 rejection {sum(1 for n in q17 if n in rej):,}, "
                  f"new {sum(1 for n in q17 if n not in rej):,}")
            meta17 = write_sheet(out / EXTENSION_SHEET, q17, T17, docs17, earlier, "extension sheet")
            meta17.update(decision="D-192", written=datetime.now().isoformat(timespec="seconds"), threshold=t17,
                          inputs={str(p): sha256(p) for p in (fm / FA.MAPPED_FILE, LA.CORPUS, fa / LA.ANYFILER_DOCS, BIOSPACE, D184_SHEET)},
                          rules=dict(extension="no D-184 yes; 0.50 events off D-182's sheet stay out; D-184 rejections leave the queue"))
            (out / "verify_sheet_extension.json").write_text(json.dumps(meta17, indent=1), encoding="utf-8")
    print("\n  next (D-192): the assistant labels each queue in order up to the first yes, from the sheet's text only, "
          "commits the answers' SHA-256; the owner's blind 50 is drawn from it (D-184's rules; 45 of 50 final)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
