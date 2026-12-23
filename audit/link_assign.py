#!/usr/bin/env python3
"""D-169 (2026-12-20): assign readout releases to trials with the locally fitted scorer
(services/market_scorer.py), on the corpus plus the any-filer documents (D-168 v6), and draw fresh
test sheets. No label of the endpoint is read; the hand labels are of release-trial pairs only.

  .venv\\Scripts\\python.exe audit\\link_assign.py --run-dir <a *_market_linking folder> --anyfiler-dir <the v6 overnight folder> --out-dir <this run>

Writes, in --out-dir: market_reaction_matched.csv and a copy of the mapped trials (the shape steps
3 and 4 read), link_assigned.csv (every assigned pair with its probability), link_test_precision.csv
(60 assigned events) and link_test_recall.csv (50 trials), both drawn after the fit, from releases
and trials no label has touched.

D-192 (2026-12-22): the steps are functions (load_trials, load_documents, read_labels, build_pairs,
fit_on_labels, readout_keys, assign_events) so the history assignment (audit/link_assign_history.py) runs
D-173's fit on exactly this code path; main() prints and writes what it did before.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import random
import shutil
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import find_announcements as FA  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_anyfiler as AF  # noqa: E402
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_linking as L  # noqa: E402
from trial_pos.services import market_match as MM  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_scorer as SC  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.aact_fields import MESH_LIST, output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
DOCS = ROOT / "data" / "market" / "docs"
LABELS_TRAINING = ROOT / "docs" / "market_reaction" / "linking_training_assistant.csv"
LABELS_SHEETS = ROOT / "docs" / "market_reaction" / "handcheck_pairs_all.csv"
RECALL_DONE = ROOT / "docs" / "market_reaction" / "linking_recall_assistant.csv"
TEST_PRECISION_DONE = ROOT / "docs" / "market_reaction" / "link_test_precision_assistant.csv"   # D-169 RESULT
TEST_RECALL_DONE = ROOT / "docs" / "market_reaction" / "link_test_recall_assistant.csv"
ANYFILER_DOCS, ANYFILER_HITS = "anyfiler_docs.csv", "anyfiler_hits.csv"
MATCHED_FILE = "market_reaction_matched.csv"
ACRONYM = output_name("studies", "acronym")
TITLES = (output_name("studies", "brief_title"), output_name("studies", "official_title"))
EARLY = {"EARLY_PHASE1", "PHASE1", "NA", ""}
PRECISION_N, RECALL_SMALL, RECALL_BIG = 60, 35, 15
PRECISION_SEED, RECALL_SEED = 20261225, 20261226      # D-172: fresh draws
HEAD_CHARS = 600


def full_text(url: str, lead: str) -> str:
    path = DOCS / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
    if path.exists():
        try:
            return MC.clean_text(gzip.decompress(path.read_bytes()))
        except (OSError, EOFError):
            pass
    return lead


class Trials(NamedTuple):
    infos: dict                 # nct -> market_linking.TrialInfo
    row_of: dict                # nct -> the mapped row with pc, phase, population, phase_group
    by_cik: dict                # cik -> [nct, ...]


def load_trials(mapped_path: Path) -> Trials:
    """The mapped trials with a CIK and a primary completion, as the scorer sees them."""
    mapped = [r for r in csv.DictReader(Path(mapped_path).open(encoding="utf-8")) if r["cik"] and r["primary_completion"]]
    ids = {r["nct_id"] for r in mapped}
    aact = {r[I.NCT]: r for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase") + MR.POPULATION_COLUMNS) if r[I.NCT] in ids}
    A = FA.AACT
    ivs = FA.rows_for(A / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = FA.rows_for(A / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = FA.rows_for(A / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = FA.rows_for(A / AR.file_name("design_group_interventions"), ("nct_id", "design_group_id", "intervention_id"), ids)
    cond = FA.rows_for(A / AR.file_name("conditions"), ("nct_id", "name"), ids)
    mesh = FA.rows_for(A / AR.file_name("browse_conditions"), ("nct_id", "mesh_term", "mesh_type"), ids)
    idinfo = FA.rows_for(A / AR.file_name("id_information"), ("nct_id", "id_type", "id_value"), ids)
    acr = {r[I.NCT]: (r[ACRONYM] or "") for r in I.read_rows(A / RF.REGISTRATION_FIELDS, (I.NCT, ACRONYM)) if r[I.NCT] in ids}
    tpath = A / RF.REGISTRATION_TEXT
    titles = ({r[I.NCT]: " | ".join(x for x in (r[TITLES[0]], r[TITLES[1]]) if x)
               for r in I.read_rows(tpath, (I.NCT,) + TITLES) if r[I.NCT] in ids} if tpath.exists() else {})
    infos, row_of, by_cik = {}, {}, defaultdict(list)
    for r in sorted(mapped, key=lambda x: x["nct_id"]):
        n = r["nct_id"]
        pc = parse_date(r["primary_completion"])
        first, last = AF.wide_window(pc)
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        acronym = acr.get(n, "")
        if acronym and any(MM.condition_named(c["name"], acronym, MM._tokens(acronym)) for c in cond.get(n, ())):
            acronym = ""                         # D-167's labels: 'COVID-19' is a disease, not a name
        t = MM.Trial(n, int(r["cik"]), first, last, (aact.get(n, {}).get("phase") or ""), names,
                     tuple(c["name"] for c in cond.get(n, ())), acronym)
        infos[n] = L.TrialInfo(t, L.study_codes(idinfo.get(n, ()), n),
                               tuple(m["mesh_term"] for m in mesh.get(n, ()) if m.get("mesh_type") == MESH_LIST),
                               titles.get(n, ""))
        row_of[n] = dict(r, pc=pc, phase=t.phase,
                         population=(MR.POPULATION_BASE if MR.in_base_population(aact.get(n, {})) else MR.POPULATION_WIDENED),
                         phase_group=("phase 1 or none" if t.phase in EARLY else "phase 2 or later"))
        by_cik[t.cik].append(n)
    return Trials(infos, row_of, by_cik)


def doc_row(r: dict, src: str):
    """A documents-file row -> the scorer's document, or None (an amendment, or no filing date)."""
    if "/A" in (r.get("forms") or "") or not r.get("filed"):
        return None
    return dict(url=r["url"], cik=int(r["cik"] or 0), filed=date.fromisoformat(r["filed"]), kind=r["kind"], lead=r["lead"],
                source=src)


def load_documents(sources, hits_path: Path, infos: dict, extra_rows=()) -> tuple:
    """(docs, hit_trials): every document of the (source, path) files, the first file holding a url
    winning; then `extra_rows` ((source, row) pairs in the same columns, D-192); and the trials each
    any-filer hit names."""
    docs = {}
    for src, path in sources:
        for r in csv.DictReader(Path(path).open(encoding="utf-8")):
            if r["url"] in docs:
                continue
            d = doc_row(r, src)
            if d is not None:
                docs[r["url"]] = d
    for src, r in extra_rows:
        if r["url"] not in docs:
            d = doc_row(r, src)
            if d is not None:
                docs[r["url"]] = d
    hit_trials = defaultdict(set)
    for h in csv.DictReader(Path(hits_path).open(encoding="utf-8")):
        if h["nct_id"] in infos:
            hit_trials[h["url"]].add(h["nct_id"])
    return docs, hit_trials


def read_labels() -> tuple:
    """(train_labels, sheet_labels): D-167's training releases and every hand-labelled pair, as D-172 read them."""
    train_labels = {}
    for r in csv.DictReader(LABELS_TRAINING.open(encoding="utf-8")):
        if r["kind"] == "unsure":
            continue
        train_labels[r["document_url"]] = set(r["answer"].split(";")) if r["kind"] == "first" else set()
    sheet_labels = [(r["document_url"], r["nct_id"], int(r["answer"] == "yes"))
                    for r in csv.DictReader(LABELS_SHEETS.open(encoding="utf-8")) if r["answer"] in ("yes", "no")]
    if TEST_PRECISION_DONE.exists():           # D-172: D-169's test labels train the refit; fresh sheets test it
        sheet_labels += [(r["document_url"], r["nct_id"], int(r["answer"] == "yes"))
                         for r in csv.DictReader(TEST_PRECISION_DONE.open(encoding="utf-8")) if r["answer"] in ("yes", "no")]
    return train_labels, sheet_labels


class Pairs(NamedTuple):
    keys: list                  # sorted (url, nct)
    X: np.ndarray               # the scorer's inputs, one row per key
    pairs: dict                 # (url, nct) -> dict(e=evidence, d=document, n=nct)
    heads: dict                 # url -> (head text, readout-looking)
    per_doc: dict               # url -> [nct, ...]
    index: dict                 # (url, nct) -> row of X
    n_read: Counter


def build_pairs(docs: dict, hit_trials: dict, T: Trials, sheet_labels=(), labelled_urls=frozenset()) -> Pairs:
    """Evidence and the scorer's inputs for every pair worth scoring (D-169): a readout-looking
    release (or a labelled one) against each candidate trial (the company's trials in the wide
    window, every trial whose search hit the document, every labelled trial of it)."""
    infos, row_of, by_cik = T
    labelled_of = defaultdict(set)
    for u, n, _y in sheet_labels:
        if n in infos:
            labelled_of[u].add(n)
    pairs, heads, n_read = {}, {}, Counter()
    for url, d in sorted(docs.items(), key=lambda kv: (kv[1]["filed"], kv[0])):
        cands = {n for n in by_cik.get(d["cik"], ()) if infos[n].trial.first <= d["filed"] <= infos[n].trial.last}
        cands |= hit_trials.get(url, set())
        cands |= labelled_of.get(url, set())
        if not cands:
            continue
        full = full_text(url, d["lead"])
        head = SC.release_head(d["lead"], full)
        ro = MM.readout_headline(d["kind"] == MC.KIND_OTHER, head)
        if not ro and url not in labelled_urls:
            continue
        n_read["readout-looking" if ro else "labelled, not readout-looking"] += 1
        heads[url] = (head, ro)
        abbr_doc = L.defined_abbreviations(full)
        for n in sorted(cands):              # D-192: sorted, so the order never follows the hash seed
            inf = infos[n]
            ab = dict(L.defined_abbreviations(inf.title))
            ab.update(abbr_doc)
            pairs[(url, n)] = dict(e=L.evidence(inf, head, full, ab), d=d, n=n)
    strong_dates = defaultdict(list)
    for (url, n), p in pairs.items():
        if p["e"].tier >= L.T_ACRONYM:
            strong_dates[n].append(p["d"]["filed"])
    per_doc = defaultdict(list)
    for (url, n) in pairs:
        per_doc[url].append(n)
    keys = sorted(pairs)
    X = []
    for (url, n) in keys:
        p = pairs[(url, n)]
        e, d = p["e"], p["d"]
        same = sum(1 for m in per_doc[url] if m != n and pairs[(url, m)]["e"].tier == e.tier)
        earlier = any(x < d["filed"] for x in strong_dates.get(n, ()))
        X.append(SC.features(e, heads[url][1], d["kind"] == MC.KIND_EARNINGS, d["cik"] != infos[n].trial.cik,
                             len(per_doc[url]), same, earlier, (d["filed"] - row_of[n]["pc"]).days))
    X = np.array(X, dtype=float).reshape(len(keys), len(SC.FEATURES))
    return Pairs(keys, X, pairs, heads, per_doc, {k: i for i, k in enumerate(keys)}, n_read)


def fit_on_labels(P: Pairs, train_labels: dict, sheet_labels) -> tuple:
    """(the fit, what was missing): D-169's scorer fitted on every label found among the pairs."""
    rows, y, groups = [], [], []
    missing = Counter()
    for url, answer in train_labels.items():
        ns = P.per_doc.get(url)
        if not ns:
            missing["training release not found"] += 1
            continue
        for n in ns:
            rows.append(P.index[(url, n)])
            y.append(int(n in answer))
            groups.append(url)
    for url, n, lab in sheet_labels:
        if (url, n) not in P.index:
            missing["sheet pair not found"] += 1
            continue
        if url in train_labels:
            continue
        rows.append(P.index[(url, n)])
        y.append(lab)
        groups.append(url)
    y = np.array(y)
    strong_rows = [P.pairs[P.keys[i]]["e"].tier >= L.T_ACRONYM for i in rows]
    return SC.fit(P.X[rows], y, groups, strong_rows), missing


def readout_keys(P: Pairs) -> list:
    """The pairs the assignment may use: a readout-looking release with some evidence, always."""
    return [k for k in P.keys if P.heads[k[0]][1] and P.pairs[k]["e"].tier > L.T_NONE]


def assign_events(P: Pairs, ro_keys: list, prob, t: float) -> tuple:
    """(assigned pairs, events) at threshold t: D-169's ASSIGN, then each trial's earliest release.
    Assigned rows are (nct, filed, url, probability, evidence tier)."""
    grp_ = [k[0] for k in ro_keys]
    strong = [P.pairs[k]["e"].tier >= L.T_ACRONYM for k in ro_keys]
    acc = SC.accepted(prob, grp_, strong, t)
    assigned = [(k[1], P.pairs[k]["d"]["filed"], k[0], float(pr), P.pairs[k]["e"].tier)
                for k, pr, a in zip(ro_keys, prob, acc) if a]
    return assigned, SC.earliest_events(assigned)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--anyfiler-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--threshold", type=float, default=None,
                    help="D-173: the owner's threshold, in place of D-169's rule (logged as an override)")
    ap.add_argument("--extra-docs", type=Path, nargs="*", default=[],
                    help="D-172: more documents in the corpus's columns (data\\market\\biospace_docs.csv)")
    args = ap.parse_args()
    need = (args.run_dir / FA.MAPPED_FILE, CORPUS, args.anyfiler_dir / ANYFILER_DOCS, args.anyfiler_dir / ANYFILER_HITS,
            LABELS_TRAINING, LABELS_SHEETS, FA.AACT_LABELS)
    for p in need:
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("ASSIGNING RELEASES TO TRIALS (D-169: the scorer fitted here, on hand labels only; no API)")
    csv.field_size_limit(10 ** 8)

    # ---- trials ----------------------------------------------------------------------------------
    T = load_trials(args.run_dir / FA.MAPPED_FILE)
    infos, row_of = T.infos, T.row_of
    print(f"  trials {len(infos):,}")

    # ---- documents -------------------------------------------------------------------------------
    sources = [("corpus", CORPUS), ("any filer", args.anyfiler_dir / ANYFILER_DOCS)]
    sources += [(Path(x).stem.replace("_docs", ""), Path(x)) for x in args.extra_docs if Path(x).exists()]
    docs, _hits = load_documents(sources, args.anyfiler_dir / ANYFILER_HITS, infos)
    print("  documents " + f"{len(docs):,} (" + "; ".join(f"{s} {k:,}" for s, k in
                                              sorted(Counter(d["source"] for d in docs.values()).items())) + ")")

    train_labels, sheet_labels = read_labels()
    labelled_urls = set(train_labels) | {u for u, _n, _y in sheet_labels}
    labelled_trials = {n for _u, n, _y in sheet_labels} | {n for s in train_labels.values() for n in s}

    # ---- evidence for every pair worth scoring ----------------------------------------------------
    P = build_pairs(docs, _hits, T, sheet_labels, labelled_urls)
    keys, pairs, heads, n_read = P.keys, P.pairs, P.heads, P.n_read
    print(f"  releases scored {sum(n_read.values()):,} (" + "; ".join(f"{k} {v:,}" for k, v in n_read.items())
          + f"); pairs {len(keys):,}")

    # ---- labels -> fit --------------------------------------------------------------------------
    f, missing = fit_on_labels(P, train_labels, sheet_labels)
    rule("THE FIT (out-of-fold, 5 folds grouped by release)")
    print(f"  labelled pairs {f.n_pairs} ({f.n_positive} right); " + "; ".join(f"{k} {v}" for k, v in missing.items()))
    for t, prec, rec, n in f.table:
        print(f"    threshold {t:.2f}: accepted {n:3d}, precision {prec:.2f}, recall {rec:.2f}" if n else f"    threshold {t:.2f}: accepted 0")
    print(f"  chosen threshold (lowest with precision at least {SC.TARGET_PRECISION:.0%}): {f.threshold}")
    print("  what the scorer leans on (coefficients):")
    for name, c in SC.coefficients(f)[:12]:
        print(f"    {c:+.2f}  {name}")
    if f.model is None or (f.threshold is None and args.threshold is None):
        print("!! no threshold reaches the precision target: nothing is assigned.")
        return 0

    # ---- assign ---------------------------------------------------------------------------------
    ro_keys = readout_keys(P)                                  # some evidence, always
    if not ro_keys:
        print("!! no readout-looking release to assign.")
        return 0
    prob = f.model.predict_proba(P.X[[P.index[k] for k in ro_keys]])[:, 1]
    # D-173: the trade, before any test sheet: events at every threshold, with the fit's out-of-fold
    # precision and the lean check (labels read only for coverage, as step 1)
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    lab = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
           for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in infos}
    later = [n for n in infos if row_of[n]["phase_group"] == "phase 2 or later"]
    pools = {g: [n for n in later if lab.get(n) == g] for g in (MR.MET, MR.NOT_MET)}
    oof = {round(tt, 2): (pr_, rc_) for tt, pr_, rc_, _n in f.table}
    rule("THE TRADE (D-173: events at each threshold; precision and recall out of fold on the labels)")
    for tt in SC.THRESHOLD_GRID:
        _a, ev_ = assign_events(P, ro_keys, prob, tt)
        l2 = sum(1 for n in ev_ if row_of[n]["phase_group"] == "phase 2 or later")
        sh = {g: (sum(1 for n in pl if n in ev_) / len(pl) if pl else float("nan")) for g, pl in pools.items()}
        pr_, rc_ = oof.get(round(tt, 2), (float("nan"), float("nan")))
        print(f"    threshold {tt:.2f}: events {len(ev_):5,} (phase 2 or later {l2:5,}); precision {pr_:.2f}, recall {rc_:.2f}; "
              f"lean gap {sh[MR.MET] - sh[MR.NOT_MET]:+.3f}")
    chosen = args.threshold if args.threshold is not None else f.threshold
    print(f"  threshold used: {chosen:.2f} ({'the owner' + chr(39) + 's override (D-173)' if args.threshold is not None else 'D-169' + chr(39) + 's rule'})")
    assigned, events = assign_events(P, ro_keys, prob, chosen)
    rule("THE EVENTS (each trial's earliest assigned release)")
    c = Counter((row_of[n]["population"], row_of[n]["group"], row_of[n]["phase_group"]) for n in events)
    print(f"  assigned pairs {len(assigned):,}; events {len(events):,}")
    for key, k in sorted(c.items()):
        print(f"    {' '.join(key):45s} {k:,}")
    src = Counter((docs[e[2]]["source"], docs[e[2]]["cik"] != infos[n].trial.cik) for n, e in events.items())
    print("  by source: " + "; ".join(f"{s}{' (another filer)' if o else ''} {k:,}" for (s, o), k in sorted(src.items())))
    print("  by evidence: " + "; ".join(f"{L.TIER_NAMES[t]} {k:,}" for t, k in
                                       sorted(Counter(e[4] for e in events.values()).items(), reverse=True)))
    # D-172: the lean check, labels read only for coverage (as step 1): the share of phase 2 or later trials
    # with an event, met against not met; D-159's rule allows a gap of 10 points
    cov = {}
    for g in (MR.MET, MR.NOT_MET):
        pool_g = [n for n in later if lab.get(n) == g]
        cov[g] = (sum(1 for n in pool_g if n in events), len(pool_g))
    sh = {g: (k / n if n else float("nan")) for g, (k, n) in cov.items()}
    gap = sh[MR.MET] - sh[MR.NOT_MET]
    print(f"  lean check (phase 2 or later): met {cov[MR.MET][0]:,} of {cov[MR.MET][1]:,} ({pct(*cov[MR.MET])}), "
          f"not met {cov[MR.NOT_MET][0]:,} of {cov[MR.NOT_MET][1]:,} ({pct(*cov[MR.NOT_MET])}); gap {gap:+.3f} "
          f"({'within' if abs(gap) <= 0.10 else 'OVER'} D-159's 0.10)")

    with (args.out_dir / MATCHED_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "group", "phase", "cik", "ticker", "filed", "how", "document_url", "headline"))
        for n, (_n, filed, url, pr, tier) in sorted(events.items()):
            r = row_of[n]
            w.writerow((n, r["group"], r["phase"], r["cik"], r["ticker"], filed.isoformat(),
                        f"{L.TIER_NAMES[tier]} (p {pr:.2f})", url, " ".join(heads[url][0][:300].split())))
    shutil.copy(args.run_dir / FA.MAPPED_FILE, args.out_dir / FA.MAPPED_FILE)
    with (args.out_dir / "link_assigned.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "filed", "document_url", "probability", "evidence"))
        for n, filed, url, pr, tier in sorted(assigned):
            w.writerow((n, filed.isoformat(), url, f"{pr:.4f}", L.TIER_NAMES[tier]))

    # ---- fresh test sheets ----------------------------------------------------------------------
    def trial_cells(n):
        inf, r = infos[n], row_of[n]
        return (n, inf.title[:300], inf.trial.acronym, " | ".join(inf.trial.conditions)[:200], inf.trial.phase,
                " | ".join(inf.trial.names)[:200], r["pc"].isoformat(), " | ".join(inf.codes), r["group"], r["population"])
    tcols = ("nct_id", "title", "acronym", "conditions", "phase", "drug_names", "primary_completion", "study_codes",
             "group", "population")
    pool = sorted(n for n, e in events.items() if e[2] not in labelled_urls and n not in labelled_trials)
    random.Random(PRECISION_SEED).shuffle(pool)
    with (args.out_dir / "link_test_precision.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row",) + tcols + ("filed", "document_url", "headline", "evidence", "probability",
                                       "is this release this trial's first main-result announcement? (yes/no)", "note"))
        for i, n in enumerate(pool[:PRECISION_N], 1):
            _n, filed, url, pr, tier = events[n]
            w.writerow((i,) + trial_cells(n) + (filed.isoformat(), url, " ".join(heads[url][0][:HEAD_CHARS].split()),
                                                L.TIER_NAMES[tier], f"{pr:.2f}", "", ""))
    done = set()
    for pth in (RECALL_DONE, TEST_RECALL_DONE):
        if pth.exists():
            done |= {r["nct_id"] for r in csv.DictReader(pth.open(encoding="utf-8"))}
    rng = random.Random(RECALL_SEED)
    chosen = []
    for g, k in ((MR.SMALL, RECALL_SMALL), (MR.BIG, RECALL_BIG)):
        pl = sorted(n for n in infos if row_of[n]["group"] == g and row_of[n]["phase_group"] == "phase 2 or later"
                    and n not in done and n not in labelled_trials)
        rng.shuffle(pl)
        chosen += pl[:k]
    with (args.out_dir / "link_test_recall.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row",) + tcols + ("assigned_release", "releases_listed", "readout-looking releases naming it or its company (filed | headline | url)",
                                       "which release is this trial's readout? (url, 'none in the list', or 'none found')", "note"))
        for i, n in enumerate(chosen, 1):
            mine = sorted({k[0] for k in ro_keys if k[1] == n}, key=lambda u: docs[u]["filed"])
            listed = " || ".join(f"{docs[u]['filed']} | {' '.join(heads[u][0][:160].split())} | {u}" for u in mine[:15])
            ev = events.get(n)
            w.writerow((i,) + trial_cells(n) + ((f"{ev[1]} {ev[2]}" if ev else ""), len(mine), listed, "", ""))
    print(f"\n  test sheets drawn after the fit: link_test_precision.csv ({min(PRECISION_N, len(pool))} events, seed "
          f"{PRECISION_SEED}), link_test_recall.csv ({len(chosen)} trials, seed {RECALL_SEED}); events written to "
          f"{MATCHED_FILE} ({len(events):,}; {pct(len(events), len(infos))} of the trials)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
