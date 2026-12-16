#!/usr/bin/env python3
"""D-147 (2026-12-15): D-144's step 2a on the pins of 2b: the late split's sizes and the
coverage of G7, GD, SP and SF, by side and by readout era within the late training side.

The split: train = outcome known before 2020-01-01; late test = started from it (late_split).
NO LATE-TEST LABEL IS PARSED (late_split.load_presence). Late-training labels are read for one
thing only, printed as information and never ruled on: the marginal gain each feature could
show within its own coverage (D-140 RESULT's lesson: marginal, not a bound).
  0. inputs, every pinned file verified; 1. per target: sizes, the late test by start year and
  duration, the slices, the 1,000 rule; 2. G7 and GD; 3. SP and SF; 4. the rules fixed before
  the run; 5. the SP/SF hand-check sample (--sample-out). --score-review scores it.
Downloads nothing; writes nothing under data\\.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_late_split.py --sample-out <folder>
  .venv\\Scripts\\python.exe audit\\probe_late_split.py --score-review <sample.csv>
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import genetic_support as G  # noqa: E402
from trial_pos.services import gwas_distance as GD  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
CS_MANIFEST = "credible_set.manifest.json"
SAMPLE_FILE = "late_sponsor_review_sample.csv"
SAMPLE_META = "late_sponsor_review_sample.meta.json"
SAMPLE_COLUMNS = ("row", "stratum", "sponsor_name", "edgar_names", "cik", "trials",
                  "first_periodic_filing", "earliest_registration", "edgar_url", "correct")
SAMPLE_QUESTION = ("y if this CIK is the sponsor itself or its parent AND it had filed a "
                   "periodic report (10-K, 10-Q, 20-F or their older forms) before the "
                   "earliest registration shown; n otherwise")
EDGAR_URL = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=10-&dateb=&owner=include&count=40"
RUNWAY_SPLIT = 8.0            # quarters: the one split section 3 prints (information only)
FEATURES = ("G7", "GD", "SP", "SF")
SHOW = 10


def score(path: Path) -> int:
    meta = json.loads(path.with_name(SAMPLE_META).read_text(encoding="utf-8"))
    with path.open(newline="", encoding="utf-8-sig") as f:
        answers = [r.get(S.ANSWER_COLUMN, "") for r in csv.DictReader(f)]
    share, why = S.score_review(answers, [tuple(x) for x in meta["written"]], meta["rest_trials"])
    rule("THE SP/SF HAND-CHECKED SAMPLE (D-144's wrong-match rule)")
    print(f"  question: {meta['question']}")
    print(f"  {len(answers)} rows; trial-weighted wrong share about {share:.1%} "
          f"(limit {S.WRONG_MATCH_MAX:.0%}): {LS.VERDICT_PASS if not why else 'FAILS'}")
    for w in why:
        print(f"      - {w}")
    return 0


class Feature:
    """One feature's values for one target: covered(n), in_control(n) (its non-missing set,
    the coverage-only control's), and the value label for the status table."""

    def __init__(self, name, status, covered, control):
        self.name, self.status, self.covered, self.control = name, status, covered, control


def report(t, f: Feature, late, data, slices, ids_by_side) -> tuple:
    """Print one feature's coverage; -> (covered late-train, swing, ratio, verdict list)."""
    print(f"\n  {f.name}:")
    for side, ids in ids_by_side.items():
        c = Counter(f.status(n) for n in ids)
        print(f"    {side:10s} {len(ids):7,}: " + "; ".join(
            f"{k or 'unknown'} {pct(v, len(ids))}" for k, v in sorted(c.items())))
    train = late.train
    k = sum(1 for n in train if f.covered(n))
    shares = LS.era_shares(train, data.readout, f.covered)
    sw, ratio = LS.era_rules(shares)
    print("    covered share by readout era (late training): " + "; ".join(
        f"{e} {pct(kk, nn)} (n {nn:,})" for e, (nn, kk) in shares.items()))
    print(f"    swing {'undefined' if sw is None else f'{sw:.3f}'}; highest over lowest "
          f"{'undefined' if ratio is None else f'{ratio:.2f}'} (eras of {LS.ERA_MIN_TRIALS}+)")
    print(f"    covered in the slices: validation {sum(1 for n in slices.valid if f.covered(n)):,} "
          f"of {len(slices.valid):,}; early {sum(1 for n in slices.early if f.covered(n)):,} of "
          f"{len(slices.early):,}; inner {sum(1 for n in slices.inner if f.covered(n)):,} of "
          f"{len(slices.inner):,}")
    ctl = [n for n in train if f.control(n)]
    a = [n for n in ctl if f.covered(n)]
    b = [n for n in ctl if not f.covered(n)]
    g = S.split_gain(len(train), (len(a), sum(data.label[n] for n in a)),
                     (len(b), sum(data.label[n] for n in b)))
    if g is None:
        print("    marginal gain within its coverage: undefined (an empty group)")
    else:
        print(f"    within its non-missing set ({len(ctl):,}): success covered {g.rate_a:.3f}, "
              f"not {g.rate_b:.3f}; difference {g.diff:+.3f} [{g.diff_lo:+.3f}, {g.diff_hi:+.3f}]; "
              f"Brier gain {g.gain:.5f} [{g.gain_lo:.5f}, {g.gain_hi:.5f}] (MARGINAL)")
    why = LS.coverage_verdict(k, sw, ratio)
    print(f"    late-training covered {k:,}: {LS.VERDICT_PASS if not why else 'NOT GOOD'}")
    for w in why:
        print(f"      - {w}")
    return k, sw, ratio, why


def sponsors(live, state, leads, idx, sec_files, registered_all, results) -> tuple:
    """Section 3: SP and SF for the targets that passed the 1,000 rule; fills `results`.
    -> (review counts {(sponsor name, cik): trials}, first registration per trial,
    periodic filing dates per CIK)."""
    matched = {}
    for t in live:
        data = state[t]["data"]
        matched[t] = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in data.label}
    ciks = {int(m.cik) for t in live for m in matched[t].values() if m.status == S.MATCHED}
    periodic, forms_by_year, index_audit = LS.periodic_from_indexes(ROOT, sec_files, ciks)
    subs, sub_audit = defaultdict(list), Counter()
    fsds = sorted((f for f in sec_files if f["group"] == "sec_fsds"), key=lambda f: f["label"])
    for f in fsds:
        with zipfile.ZipFile(ROOT / f["path"]) as z, z.open("sub.txt") as h:
            got, n_, bad = SEC.parse_sub(io.TextIOWrapper(h, encoding="utf-8", errors="replace"),
                                         ciks)
        sub_audit.update(rows=n_, malformed=bad, kept=len(got))
        for x in got:
            subs[x.cik].append(x)
    sf, chosen = {}, {}
    for t in live:
        for n, m in matched[t].items():
            if m.status == S.MATCHED:
                c = SEC.choose_filing(subs.get(int(m.cik), ()), registered_all.get(n))
                if c is not None:
                    chosen[c.adsh] = c
                    sf[(t, n)] = c
    values = {}
    wanted = {a: c.period for a, c in chosen.items()}
    for f in fsds:                    # a filing's numbers sit in its own quarter's data set
        with zipfile.ZipFile(ROOT / f["path"]) as z, z.open("num.txt") as h:
            values.update(SEC.parse_num(io.TextIOWrapper(h, encoding="utf-8", errors="replace"),
                                        wanted))
    fin = {a: SEC.financials(values.get(a, {})) for a in chosen}
    rule("3. SP (public before registration) and SF (financials at the last filing), SEC")
    print(f"  CIKs matched (tier A) across the targets {len(ciks):,}; with a periodic report in "
          f"the indexes {len(periodic):,}; index lines kept {index_audit['lines']:,} (malformed "
          f"{index_audit['malformed']:,}, overflow {index_audit['overflow']:,})")
    yrs = sorted(forms_by_year)
    for y0 in range(yrs[0] if yrs else 0, (yrs[-1] + 1) if yrs else 0, 4):
        span = Counter()
        for y in range(y0, y0 + 4):
            span.update(forms_by_year.get(y, {}))
        print(f"    forms filed {y0}-{y0 + 3} by these CIKs: " + "; ".join(
            f"{k} {v:,}" for k, v in span.most_common(6)))
    print(f"  data sets: sub rows {sub_audit['rows']:,} (malformed {sub_audit['malformed']:,}); "
          f"periodic filings of these CIKs {sub_audit['kept']:,}; chosen for a trial {len(chosen):,}; "
          f"with a cash tag {sum(1 for v in fin.values() if v):,}")
    tag_year = defaultdict(Counter)
    for a, v in fin.items():
        tag_year[chosen[a].filed.year][v.cash_tag if v else "(no cash tag)"] += 1
    for y in sorted(tag_year):
        print(f"    filed {y}: " + "; ".join(f"{k} {v:,}" for k, v in tag_year[y].most_common(4)))
    print(f"  non-USD {sum(1 for v in fin.values() if v and v.uom != SEC.USD):,}; no operating "
          f"flow {sum(1 for v in fin.values() if v and v.runway_quarters is None):,}")
    review = Counter()
    first_reg = {}
    for t in live:
        st = state[t]
        data, late = st["data"], st["late"]
        reg = registered_all
        m_ = matched[t]
        is_m = lambda n, m_=m_: m_[n].status == S.MATCHED  # noqa: E731
        spv = {n: (SEC.sponsor_public(periodic.get(int(m_[n].cik)), reg.get(n)) if is_m(n)
                   else SEC.UNKNOWN) for n in data.label}
        fv = {n: fin.get(sf[(t, n)].adsh) if (t, n) in sf else None for n in data.label}
        still = sum(1 for n in late.train if spv[n] == SEC.SP_PUBLIC
                    and SEC.still_reporting(periodic.get(int(m_[n].cik)), reg.get(n)))
        print(f"\n  {t.upper()}: late training matched {sum(1 for n in late.train if is_m(n)):,} of "
              f"{len(late.train):,}; SP public {sum(1 for n in late.train if spv[n] == SEC.SP_PUBLIC):,} "
              f"(still reporting within {SEC.STALE_DAYS} days: {still:,})")
        ids_by_side = {"late train": list(late.train), "late test": list(late.test)}
        sp_f = Feature("SP", lambda n, v=spv: v.get(n, SEC.UNKNOWN),
                       lambda n, v=spv: v.get(n) == SEC.SP_PUBLIC,
                       lambda n, v=spv: v.get(n, SEC.UNKNOWN) != SEC.UNKNOWN)
        results[(t, "SP")] = report(t, sp_f, late, data, st["slices"], ids_by_side) + ([],)
        sf_status = lambda n, v=fv: ("" if v.get(n) is None else  # noqa: E731
                                     "runway unknown" if v[n].runway_quarters is None else
                                     f"runway <{RUNWAY_SPLIT:.0f}q" if v[n].runway_quarters < RUNWAY_SPLIT
                                     else f"runway {RUNWAY_SPLIT:.0f}q+")
        short = lambda n, v=fv: (v.get(n) is not None and v[n].runway_quarters is not None  # noqa: E731
                                 and v[n].runway_quarters < RUNWAY_SPLIT)
        sf_f = Feature("SF", sf_status, lambda n, v=fv: v.get(n) is not None,
                       lambda n, v=fv: v.get(n) is not None)
        results[(t, "SF")] = report(t, sf_f, late, data, st["slices"], ids_by_side) + ([],)
        ctl = [n for n in late.train if fv[n] is not None and fv[n].runway_quarters is not None]
        a = [n for n in ctl if short(n)]
        b = [n for n in ctl if not short(n)]
        g = S.split_gain(len(late.train), (len(a), sum(data.label[n] for n in a)),
                         (len(b), sum(data.label[n] for n in b)))
        if g:
            print(f"    SF by runway under {RUNWAY_SPLIT:.0f} quarters vs not (late training, "
                  f"information only): success {g.rate_a:.3f} vs {g.rate_b:.3f}; difference "
                  f"{g.diff:+.3f} [{g.diff_lo:+.3f}, {g.diff_hi:+.3f}]")
        for n in list(late.train) + list(late.test):
            if is_m(n) and n not in first_reg:
                key = (next(x for x, cls in leads[n] if cls == S.INDUSTRY
                            and S.match_name(x, idx, S.TIER_A)[1] == m_[n].cik), m_[n].cik)
                review[key] += 1
                first_reg[n] = (key, reg.get(n))
    return review, first_reg, periodic


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None)
    ap.add_argument("--sample-out", type=Path, default=None)
    ap.add_argument("--score-review", type=Path, default=None)
    args = ap.parse_args()
    if args.score_review:
        return score(args.score_review)
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    for p in GI.required_paths(CONDITIONS) + (SPONSORS,):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    # ---- 0. inputs ------------------------------------------------------------------------
    rule("0. INPUTS (every pinned file verified first)")
    pinned = OI.pinned_releases(ROOT)
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None:
        raise I.MissingInput(f"pinned releases {pinned}: pass --release")
    cs_files = LS.verified_manifest(ROOT, ROOT / O.LOCAL_ROOT / release / CS_MANIFEST)
    sec_files = LS.verified_manifest(ROOT, ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST)
    idx, cikm = LS.cik_index(ROOT)
    print(f"  Open Targets {release}: credible_set {len(cs_files)} file(s), "
          f"{sum(f['bytes'] for f in cs_files):,} bytes, verified")
    print(f"  SEC: {sum(1 for f in sec_files if f['group'] == 'sec_index')} form indexes, "
          f"{sum(1 for f in sec_files if f['group'] == 'sec_fsds')} financial data sets, "
          f"{sum(f['bytes'] for f in sec_files):,} bytes, verified; CIK list "
          f"{cikm['bytes']:,} bytes, verified")
    print(f"  late boundary {LS.LATE_BOUNDARY}; targets {list(LS.LATE_TARGETS)}")
    registered_all = {r["nct_id"]: parse_date(r[GI.SUBMITTED])
                      for r in I.read_rows(GI.FIELDS, ("nct_id", GI.SUBMITTED))}
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))

    # ---- 1. sizes -----------------------------------------------------------------------------
    state = {}
    for t in LS.LATE_TARGETS:
        labels_dir, features_dir, _ = I.target_dirs(t)
        data = LS.load_presence(labels_dir / RF.TARGETS, GI.FIELDS, features_dir / RF.FEATURES,
                                LABEL_COLUMN[t], t)
        served = TS.split_sides(t, data.label, data.readout, data.start, data.rows)
        late = TS.split_sides(t, data.label, data.readout, data.start, data.rows,
                              LS.LATE_BOUNDARY)
        rule(f"1. {t.upper()}: SIZES ({len(data.label):,} labelled; test-side labels not read)")
        print(f"  served split from this loader (check against the log): train "
              f"{len(served.train):,}, test {len(served.test):,}")
        sides = Counter(late.side.values())
        print("  late split, every labelled trial with a start date: " + "; ".join(
            f"{k} {v:,}" for k, v in sorted(sides.items())) + f"; with a features row: train "
              f"{len(late.train):,}, LATE TEST {len(late.test):,}")
        print(f"  late training trials on the served TEST side (fitted on in this research only): "
              f"{len(set(late.train) & set(served.test)):,}")
        by_year = Counter(data.start[n][0].year for n in late.test if data.start[n][0])
        print("  late test by start year: " + "; ".join(f"{y} {k:,}" for y, k in sorted(by_year.items())))
        dur = Counter(E.duration_bucket(data.start[n][0], data.readout.get(n)) for n in late.test)
        dur_tr = Counter(E.duration_bucket(data.start[n][0], data.readout.get(n))
                         for n in late.train if n in data.start)
        print("  start to readout, late test: " + "; ".join(
            f"{b} {pct(dur.get(b, 0), len(late.test))}" for b in E.duration_labels())
              + "   late training: " + "; ".join(
            f"{b} {pct(dur_tr.get(b, 0), len(late.train))}" for b in E.duration_labels()))
        era = LS.era_shares(late.train, data.readout, lambda n: True)
        print("  late training by readout era: " + "; ".join(f"{e} {n_:,}" for e, (n_, _) in era.items()))
        slices = TS.training_slices(t, late.train, data.readout, LS.LATE_BOUNDARY)
        print(f"  slices (known from): validation {slices.valid_from} {len(slices.valid):,}; early "
              f"{slices.early_from} {len(slices.early):,}; inner {len(slices.inner):,}")
        y = sum(data.label[n] for n in late.train)
        print(f"  late training success {pct(y, len(late.train))} (training side; the late test's "
              f"is not read)")
        why = LS.size_verdict(len(late.test))
        print(f"  the 1,000 rule: {LS.VERDICT_PASS if not why else 'STOP'}")
        for w in why:
            print(f"      - {w}")
        state[t] = dict(data=data, late=late, slices=slices, stop=bool(why), served=served)

    live = [t for t in LS.LATE_TARGETS if not state[t]["stop"]]
    results = {}

    # ---- 2. G7 and GD ----------------------------------------------------------------------
    for t in live:
        st = state[t]
        data, late = st["data"], st["late"]
        rule(f"2. {t.upper()}: G7 (seven curated sources) and GD (GWAS by distance), as of registration")
        A = GI.assemble(ROOT, release, pq, t, LABEL_COLUMN[t], CONDITIONS, MESH_LIST_TYPE,
                        log=print, data=data)
        failed = {s: G.verdict_2a(A.dating[s]) for s in O.GENETIC_SOURCES}
        headline = G.headline_after_2a([s for s, w in failed.items() if w])
        print(f"  headline sources after 2a: {list(headline)}")
        g7 = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), A.ev,
                           headline) for n in A.ids}
        wanted_t = set().union(*A.targets.values()) if A.targets else set()
        wanted_d = set().union(*A.dset.values()) if A.dset else set()
        ev = G.EvidenceIndex(wanted_t, wanted_d)
        files = dict(A.files)
        files[GD.CREDIBLE_SET_DATASET] = sorted(ROOT / f["path"] for f in cs_files)
        diag = GD.build(pq, files, ev, log=print)
        d = diag.dating
        why_d = GD.dating_verdict(d)
        print(f"  GD dating: {d.studies:,} GWAS studies with a credible set; dated {d.dated:,}; "
              f"earliest {d.earliest}; before {GD.DATING_FLOOR} {d.before_floor:,} "
              f"{d.examples_before}; undated by project {dict(d.undated_by_project.most_common(6))}")
        print(f"  GD dating check: {LS.VERDICT_PASS if not why_d else 'NOT GOOD'} {why_d}")
        print(f"  GD genes: {diag.genes:,} protein-coding; credible sets {diag.sets:,}; lead id "
              f"unparsed {diag.unparsed:,}; no gene within {GD.MAX_DISTANCE_BP:,} bp "
              f"{diag.no_gene:,}; tied nearest {diag.ties:,}; by distance "
              f"{dict(diag.bands)}; rows kept for these trials {diag.kept:,}")
        gd = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), ev,
                           (GD.GD_SOURCE,)) for n in A.ids}
        gd_today = {n: G.support(A.targets[n], A.dset[n], A.ot_ids[n], A.registered.get(n), ev,
                                 (GD.GD_SOURCE,), as_of=False) for n in late.train}
        sup = lambda r: (lambda n, r=r: n in r and r[n].status == G.SUPPORTED)  # noqa: E731
        cand = lambda n: n in g7 and g7[n].status != G.UNKNOWN  # noqa: E731
        ids_by_side = {"late train": list(late.train), "late test": list(late.test)}
        status = lambda r: (lambda n, r=r: r[n].status if n in r else G.UNKNOWN)  # noqa: E731
        for name, res in (("G7", g7), ("GD", gd)):
            results[(t, name)] = report(t, Feature(name, status(res), sup(res), cand), late, data,
                                        st["slices"], ids_by_side) + (why_d if name == "GD" else [],)
        both = sum(1 for n in late.train if sup(g7)(n) and sup(gd)(n))
        print(f"\n  late training supported by both G7 and GD {both:,}; GD today (any date, a "
              f"diagnostic) {sum(1 for n in late.train if gd_today[n].status == G.SUPPORTED):,}")
        st["registered"] = A.registered

    # ---- 3. SP and SF ------------------------------------------------------------------------
    if live:
        review, first_reg, periodic = sponsors(live, state, leads, idx, sec_files,
                                               registered_all, results)
    else:
        rule("2-3. NOT COMPUTED: every target stopped at the 1,000 rule")
        review, first_reg, periodic = Counter(), {}, {}

    # ---- 4. the rules ----------------------------------------------------------------------------
    rule("4. D-144's RULES, fixed before this run (D-146, D-147)")
    for t in LS.LATE_TARGETS:
        if state[t]["stop"]:
            print(f"  {t:13s} STOPPED by the 1,000 rule: no feature measured")
            continue
        for name in FEATURES:
            k, sw, ratio, why, extra = results[(t, name)]
            allwhy = list(why) + list(extra)
            print(f"  {t:13s} {name}: covered {k:6,}; swing "
                  f"{'-' if sw is None else f'{sw:.3f}'}; ratio {'-' if ratio is None else f'{ratio:.2f}'}"
                  f": {LS.VERDICT_PASS if not allwhy else 'NOT GOOD'}"
                  + (f"; wrong matches {S.PENDING}" if name in ("SP", "SF") else ""))
            for w in allwhy:
                print(f"      - {w}")
    print("  Not decided here: the coverage-only controls (2d) and the late test (2e).")

    # ---- 5. the sample ------------------------------------------------------------------------
    if args.sample_out and review:
        earliest = {}
        for _, (key, when) in first_reg.items():
            if when and (key not in earliest or when < earliest[key]):
                earliest[key] = when
        rows = S.review_sample(review, idx)
        for r in rows:
            key = (r["sponsor_name"], r["cik"])
            fp = periodic.get(int(r["cik"]))
            r["first_periodic_filing"] = fp[0].isoformat() if fp else ""
            r["earliest_registration"] = earliest[key].isoformat() if key in earliest else ""
            r["edgar_url"] = EDGAR_URL.format(cik=int(r["cik"]))
        args.sample_out.mkdir(parents=True, exist_ok=True)
        out = args.sample_out / SAMPLE_FILE
        with out.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=SAMPLE_COLUMNS)
            w.writeheader()
            w.writerows({c: r.get(c, "") for c in SAMPLE_COLUMNS} for r in rows)
        top = sum(r["trials"] for r in rows if r["stratum"] == S.STRATUM_TOP)
        meta = {"written": [[r["stratum"], r["trials"]] for r in rows],
                "matched_trials": sum(review.values()), "rest_trials": sum(review.values()) - top,
                "seed": S.SAMPLE_SEED, "question": SAMPLE_QUESTION}
        (args.sample_out / SAMPLE_META).write_text(json.dumps(meta, indent=1) + "\n",
                                                   encoding="utf-8")
        rule("5. THE SP/SF HAND-CHECK SAMPLE")
        print(f"  {out}: {len(rows)} rows ({top:,} of {meta['matched_trials']:,} matched late-split "
              f"trials in the top {S.SAMPLE_TOP}). Fill '{S.ANSWER_COLUMN}' with y or n: "
              f"{SAMPLE_QUESTION}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
