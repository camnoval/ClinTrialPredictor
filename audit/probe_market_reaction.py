#!/usr/bin/env python3
"""D-154 (2026-12-16), step 1: the size of the market reaction test, in counts only. No price, no
return and no prediction is read (services/market_reaction.py states the rules).

The pre-readout population (endpoint met's test side by facts known before the readout, posted
or not), then each trial through the reach funnel to a stock, for small sponsors, big sponsors
and combined; every stage by endpoint met label (met / not met / no label), the one rule fixed
before the run (the label gap), and step 2's budget (the 8-Ks and 6-Ks it would fetch).

Inputs, each available before a trial's announcement or used only to reach its stock:
  data\\aact\\trial_labels.csv            drug trial, start, primary completion and their types
                                          (the October snapshot's current values), phase
  data\\aact\\trial_registration_fields   the first-submitted (registration) date
  the frozen features file                which trials the model can score
  the frozen targets file                 endpoint met labels: selection check only
  data\\aact\\ sponsors                   the CURRENT lead sponsor (a known limit, D-142)
  data\\sec\\ CIK list and form indexes   pinned (D-142, D-147); filings strictly by filing date
  data\\market\\ ticker file              pinned by scripts\\download_sec_tickers.py (current)

  .venv\\Scripts\\python.exe audit\\probe_market_reaction.py --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import market_parents as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

T = TARGET_ENDPOINT_MET
LABEL_COLUMN = "endpoint_met_label"
AACT_LABELS = Path("data") / "aact" / RF.TRIAL_LABELS
FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
SUBMITTED = output_name("studies", "study_first_submitted_date")
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
REACHABLE_FILE = "market_reaction_reachable.csv"
MAPPED_FILE = "market_reaction_reachable_mapped.csv"
MAPPED_COLUMNS = ("nct_id", "group", "route", "cik", "primary_completion", "ticker", "basis")
REACHABLE_COLUMNS = ("nct_id", "cik", "size", "other_trials", "primary_completion",
                     "window_first", "window_last", "current_reports_in_window", "chosen_ticker",
                     "tickers")
CENSUS_FILE = "market_reaction_sponsor_census.csv"
SAMPLE_FILE = "market_reaction_sponsor_sample.csv"
FRAME_COLUMNS = ("key_type", "key", "trials", "stages", "aact_lead_names", "cik", "sec_name",
                 "median_primary_completion", "class", "source")


def ticker_map(root: Path) -> tuple:
    folder = root / MR.LOCAL_DIR
    mpath = folder / MR.TICKER_MANIFEST
    if not mpath.exists():
        raise I.MissingInput(f"{mpath} not found: run scripts\\download_sec_tickers.py")
    m = json.loads(mpath.read_text(encoding="utf-8"))
    status = R.verify_file(root / m["path"], m["bytes"], m["sha256"])
    if status != R.STATUS_VERIFIED:
        raise I.MissingInput(f"{m['path']}: {status} against {MR.TICKER_MANIFEST}")
    tickers, audit = MR.parse_tickers((root / m["path"]).read_bytes())
    return tickers, audit, m


def by_label(ids, group_of) -> Counter:
    return Counter(group_of[n] for n in ids)


def label_line(c: Counter, base: Counter = None) -> str:
    parts = []
    for g in MR.LABEL_GROUPS:
        tail = f" ({pct(c[g], base[g])})" if base is not None else ""
        parts.append(f"{g} {c[g]:,}{tail}")
    return "; ".join(parts)


SHOW_SPONSORS = 25


def _kind_table(title, kinds, order, ids, size, group_of, groups=(MR.COMBINED,) + MR.GROUPS):
    """Label counts per kind, for combined, small and big (or `groups`)."""
    print(f"  {title}")
    for k in order:
        line = []
        for name in groups:
            sel = [n for n in ids if kinds[n] == k and (name == MR.COMBINED or size[n][0] == name)]
            c = by_label(sel, group_of)
            line.append(f"{name} {len(sel):,} (met {c[MR.MET]:,}, not met {c[MR.NOT_MET]:,})")
        print(f"    {k:52s} " + "; ".join(line))


def who_leaves(pop, res, match, size, group_of, filings, aact, idx) -> None:
    """D-155: who leaves at each mapping stage and why. Category lines carry label counts; the
    per-sponsor lines carry TRIAL COUNTS ONLY, so no fix is chosen by its sponsor's outcomes."""
    rule("6. WHO LEAVES, AND WHY (D-155: mapping facts; sponsor lines carry trial counts only)")
    gone = [n for n in pop if res[n].stage == MR.STAGE_MATCHED]
    status = {n: match[n].status for n in gone}
    print(f"  a. industry-led, NOT MATCHED: {len(gone):,}")
    _kind_table("by match status (no size without a match):", status,
                (S.UNMATCHED, S.AMBIGUOUS, S.CONFLICT), gone, {}, group_of, (MR.COMBINED,))
    names = Counter(" / ".join(match[n].names) for n in gone)
    print(f"  the {SHOW_SPONSORS} commonest lead sponsor names here (trials):")
    for nm, k in names.most_common(SHOW_SPONSORS):
        print(f"    {k:5,}  {nm[:90]}")

    gone = [n for n in pop if res[n].stage == MR.STAGE_REPORTING]
    pcd = {n: parse_date(aact[n]["primary_completion_date"]) for n in gone}
    kind = {n: MR.not_reporting_kind(filings.get(res[n].cik, {}).get(MR.PERIODIC_GROUP), pcd[n])
            for n in gone}
    print(f"\n  b. matched, NOT REPORTING at primary completion: {len(gone):,}")
    _kind_table("by kind:", kind, MR.NOT_REPORTING_KINDS, gone, size, group_of)
    _sponsor_lines(gone, res, match, idx, filings, kind, MR.PERIODIC_GROUP)

    gone = [n for n in pop if res[n].stage == MR.STAGE_TICKER]
    last = {}
    for n in gone:
        end = MR.search_window(parse_date(aact[n]["primary_completion_date"]))[1]
        last[n] = MR.no_ticker_kind(filings.get(res[n].cik), end)
    kind = {n: last[n][0] for n in gone}
    print(f"\n  c. reporting, NO CURRENT TICKER: {len(gone):,}")
    _kind_table("by kind:", kind, MR.NO_TICKER_KINDS, gone, size, group_of)
    years = Counter(last[n][1].year if last[n][1] else "none" for n in gone)
    print("    by year of the last filing (trials): " + "; ".join(
        f"{y} {k:,}" for y, k in sorted(years.items(), key=lambda x: str(x[0]))))
    _sponsor_lines(gone, res, match, idx, filings, kind, None)


def resolve_table(table, tickers, idx) -> dict:
    """D-158: each US row of the parent table -> its CIK on this machine (None: unresolved)."""
    by_ticker = MP.ticker_index(tickers)
    out, failed, several = {}, [], []
    for key, rows in table.items():
        for i, row in enumerate(rows):
            cands, how = MP.resolve(row, by_ticker,
                                    lambda nm: idx.by_key[S.TIER_A].get(S.name_key(nm, S.TIER_A)))
            out[(key, i)] = cands
            if row.route == MP.ROUTE_US and not cands:
                failed.append((key, row, how))
            elif len(cands) > 1:
                several.append((key, row, how, cands))
    us = sum(1 for rows in table.values() for r in rows if r.route == MP.ROUTE_US)
    print(f"  parent table (D-158): {len(table):,} sponsors, {sum(len(v) for v in table.values()):,} "
          f"rows; US rows {us:,}, resolved {us - len(failed):,} ({len(several):,} by the tie-break: "
          f"the candidate reporting at each trial's date); OTC rows "
          f"{sum(1 for rows in table.values() for r in rows if r.route == MP.ROUTE_OTC):,}")
    for key, row, how, cands in several:
        print(f"    SEVERAL {key[1][:40]!r} {row.ticker}: {how}: CIKs {', '.join(map(str, cands))}")
    for key, row, how in failed:
        print(f"    UNRESOLVED {key[0]} {key[1][:40]!r} {row.ticker}: {how}")
    return out


def mapped_funnel(pop, counted, res, match, aact, registered, filings, tickers, table,
                  parent_cik, cik_of, group_of, keep_no_ticker: bool = False) -> list:
    """D-158: the funnel again with the parent table; small, big and OTC ADR measured apart."""
    rule("8. THE FUNNEL WITH THE PARENT TABLE (D-158: small, big, OTC ADR; D-154's rule unchanged)")

    def row_cik(n, day):
        key = MR.sponsor_key(match[n])
        rows = table.get(key) if MR.table_applies(match[n]) else None
        row = MP.row_on(rows, day) if rows else None
        if row is None:
            return None, cik_of.get(n)
        cands = parent_cik.get((key, rows.index(row)), ())
        return row, MR.pick_reporting(cands, filings, day) if cands else None

    def size_cik(n):
        # a trial counts toward its sponsor's size under the company it belonged to at
        # registration (D-154: size is dated as of registration); an OTC sponsor has no CIK
        row, cik = row_cik(n, registered.get(n))
        return None if row is not None and row.route == MP.ROUTE_OTC else cik

    dated = MR.sponsor_trials((n, size_cik(n), registered.get(n), aact[n].get("phase"))
                              for n in counted)
    res2, group, out, moved = {}, {}, [], Counter()
    for n in pop:
        pc = parse_date(aact[n]["primary_completion_date"])
        row, cik = row_cik(n, pc)
        res2[n] = MR.reach_mapped(match[n], row, cik, filings.get(cik), pc, tickers)
        if row is not None and row.route == MP.ROUTE_OTC:
            group[n] = MR.OTC
        elif res2[n].cik is not None:
            reg = registered.get(n)
            group[n] = MR.size_class(MR.other_trials(n, reg, dated.get(res2[n].cik, ())))
        else:
            group[n] = None
        if row is not None and res[n].stage != MR.REACHABLE and res2[n].stage == MR.REACHABLE:
            moved[row.route] += 1
        if res2[n].stage == MR.REACHABLE:
            out.append((n, group[n], row.route if row else "match", res2[n].cik,
                        res2[n].tickers[0][0] if row else ":".join(MR.chosen_ticker(res2[n].tickers)),
                        row.basis if row else ""))
        elif keep_no_ticker and row is None and MR.dated_at_pricing(res2[n]):
            out.append((n, group[n], "match", res2[n].cik, "", MR.NO_TICKER_BASIS))       # D-188
    print(f"  trials newly reaching a stock through the table: US {moved[MP.ROUTE_US]:,}; "
          f"OTC ADR {moved[MP.ROUTE_OTC]:,}")
    print("\n  COMBINED, mapped (each trial stops at the first stage it fails; for a trial the table "
          "routes, the ticker stage is the table's ticker at the readout, and an OTC trial passes "
          "every SEC stage by construction)")
    base = by_label(pop, group_of)
    for stage, left in MR.funnel(res2[n].stage for n in pop):
        still = pop if stage == "population" else [n for n in pop if MR.passed(res2[n].stage, stage)]
        print(f"    {stage:58s} {left:7,}   {label_line(by_label(still, group_of), base)}")
    reach2 = [n for n in pop if res2[n].stage == MR.REACHABLE]
    got = by_label(reach2, group_of)
    industry = by_label([n for n in pop if MR.passed(res2[n].stage, MR.STAGE_INDUSTRY)], group_of)
    print(f"\n  THE RULE (D-159: among industry-led trials, 10 points; combined decides): combined "
          f"reachable {len(reach2):,}: {label_line(got, industry)}; "
          f"{MR.gap_verdict(MR.label_gap(got, industry))}")
    g = MR.label_gap(got, base)
    print(f"    information (D-154's base, the whole population; D-158 RESULT: no full mapping could "
          f"pass it): gap {'-' if g is None else f'{g:.3f}'}")
    print("\n  BY GROUP (each read from its own base: trials routed to a company of that group)")
    for g in MR.GROUPS_MAPPED:
        ids = [n for n in pop if group[n] == g]
        r = [n for n in ids if res2[n].stage == MR.REACHABLE]
        b, c = by_label(ids, group_of), by_label(r, group_of)
        verdict = ("all reach by construction (no SEC stage); a measurement, not a selection test"
                   if g == MR.OTC else MR.gap_verdict(MR.label_gap(c, b)))
        print(f"    {g:8s} base {len(ids):6,}; reachable {len(r):6,}: {label_line(c, b)}; {verdict}")
    reach_by = Counter(group[n] for n in reach2)
    print("  reachable by group: " + "; ".join(f"{g} {reach_by[g]:,}" for g in MR.GROUPS_MAPPED))
    if keep_no_ticker:
        kept = [x[0] for x in out if x[5] == MR.NO_TICKER_BASIS]
        kb = Counter(group[n] for n in kept)
        print(f"\n  D-188: kept for the corpus with no current ticker (dated at pricing): {len(kept):,} "
              f"({'; '.join(f'{g} {kb[g]:,}' for g in MR.GROUPS_MAPPED if kb[g])}); "
              f"{label_line(by_label(kept, group_of))}")
    return out


def sponsor_frame(pop, res, match, aact, idx) -> dict:
    """D-157: every industry-led trial that does not reach a stock, keyed by sponsor; the census
    (at least 10 trials) and the tail's proportional sample. Trial counts only: no label."""
    rule("7. WHO THE UNREACHED INDUSTRY TRIALS BELONG TO (D-157: census and sample, no labels)")
    gone = [n for n in pop if MR.passed(res[n].stage, MR.STAGE_INDUSTRY)
            and res[n].stage != MR.REACHABLE]
    by_key = defaultdict(list)
    for n in gone:
        by_key[MR.sponsor_key(match[n])].append(n)
    counts = {k: len(v) for k, v in by_key.items()}
    census, tail = MR.split_census(counts)
    draws = MR.pps_sample(counts, tail)
    info = {}
    for k, ids in by_key.items():
        names = Counter(" / ".join(match[n].names) for n in ids).most_common(3)
        cik = match[ids[0]].cik if k[0] == MR.KEY_CIK else None
        sec = (idx.names.get(cik) or ("",))[0] if cik else ""
        pcs = sorted(aact[n]["primary_completion_date"] for n in ids)
        stages = Counter(res[n].stage for n in ids)
        info[k] = {"trials": len(ids), "names": " | ".join(nm for nm, _ in names),
                   "cik": str(int(cik)) if cik else "", "sec": sec,
                   "median_pc": pcs[len(pcs) // 2],
                   "stages": "; ".join(f"{s} {c}" for s, c in stages.most_common())}
    t_census = sum(counts[k] for k in census)
    t_tail = sum(counts[k] for k in tail)
    print(f"  the frame: {len(gone):,} industry-led trials that reach no stock, {len(counts):,} "
          f"sponsor keys")
    print(f"  census (at least {MR.CENSUS_MIN_TRIALS} trials): {len(census):,} keys, {t_census:,} "
          f"trials ({t_census / len(gone):.1%}); tail: {len(tail):,} keys, {t_tail:,} trials")
    print(f"  tail sample: {MR.SAMPLE_DRAWS} draws proportional to trials, seed {MR.SAMPLE_SEED}: "
          f"{len(set(draws)):,} distinct sponsors to look up")
    return {"census": census, "draws": draws, "info": info, "t_tail": t_tail}


def write_frame(path, keys, frame, numbered=False) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow((("draw",) if numbered else ()) + FRAME_COLUMNS)
        for i, k in enumerate(keys, 1):
            d = frame["info"][k]
            w.writerow(((i,) if numbered else ()) + (k[0], k[1], d["trials"], d["stages"],
                                                    d["names"], d["cik"], d["sec"],
                                                    d["median_pc"], "", ""))


def _sponsor_lines(gone, res, match, idx, filings, kind, group) -> None:
    by_cik = defaultdict(list)
    for n in gone:
        by_cik[res[n].cik].append(n)
    print(f"  the {SHOW_SPONSORS} CIKs with most trials here: trials | CIK | AACT lead name | "
          f"SEC name | {'first and last periodic report' if group else 'last filing'} | kind")
    top = sorted(by_cik.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:SHOW_SPONSORS]
    for cik, ids in top:
        aname = Counter(" / ".join(match[n].names) for n in ids).most_common(1)[0][0]
        sec = (idx.names.get(match[ids[0]].cik) or ("?",))[0]
        f = filings.get(cik, {})
        if group:
            d = sorted(f.get(group, ()))
            span = f"{d[0]} to {d[-1]}" if d else "none"
        else:
            all_d = [x for v in f.values() for x in v]
            span = str(max(all_d)) if all_d else "none"
        k = Counter(kind[n] for n in ids).most_common(1)[0][0]
        print(f"    {len(ids):5,} | {cik} | {aname[:40]} | {sec[:40]} | {span} | {k}")


def trained_side(targets_path: Path, fields_path: Path) -> set:
    """D-167: the trials on endpoint met's training side (outcome known before the boundary), by
    D-59's rule, read the way train_target reads them: they trained the model, so they are never
    in the widened population."""
    readout = {r[I.NCT]: parse_date(r[I.READOUT]) for r in I.read_rows(targets_path, (I.NCT, I.READOUT, LABEL_COLUMN))
               if r[LABEL_COLUMN] in ("0", "1")}
    start = {r[I.NCT]: (parse_date(r[I.START_COLUMN]), r[I.START_TYPE_COLUMN])
             for r in I.read_rows(fields_path, (I.NCT, I.START_COLUMN, I.START_TYPE_COLUMN)) if r[I.NCT] in readout}
    out = set()
    for n, ro in readout.items():
        s, st = start.get(n, (None, ""))
        side, _why = D.split_side_for(T, ro, s, st)
        if side == D.SIDE_TRAIN:
            out.add(n)
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="the run folder: the reachable trials are written there (no labels)")
    ap.add_argument("--keep-no-ticker", action="store_true",
                    help="D-206: keep reporting companies with no current ticker (gone since), as D-188 does for history")
    ap.add_argument("--population", choices=MR.POPULATIONS, default=MR.POPULATION_BASE,
                    help="D-167: 'widened' adds trials started before the boundary that completed after it; "
                         "D-187: 'history' is the readouts of 2009 to 2016")
    args = ap.parse_args()
    labels_dir, features_dir, _ = I.target_dirs(T)
    for p in (AACT_LABELS, FIELDS, SPONSORS, labels_dir / RF.TARGETS, features_dir / RF.FEATURES):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")

    rule("0. INPUTS (every pinned file verified first)")
    sec_files = LS.verified_manifest(ROOT, ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST)
    idx, cik_m = LS.cik_index(ROOT)
    tickers, t_audit, t_m = ticker_map(ROOT)
    print(f"  SEC form indexes {sum(1 for f in sec_files if f['group'] == 'sec_index')} verified "
          f"(to {MR.LAST_INDEX_DAY}); CIK list {cik_m['bytes']:,} bytes verified; ticker file "
          f"{t_m['bytes']:,} bytes downloaded {t_m['downloaded_utc']} verified: {t_audit['rows']:,} "
          f"rows, {t_audit['ciks']:,} CIKs")
    registered = {r[I.NCT]: parse_date(r[SUBMITTED]) for r in I.read_rows(FIELDS, (I.NCT, SUBMITTED))}
    features = {r[I.NCT] for r in I.read_rows(features_dir / RF.FEATURES, (I.NCT,))}
    label = {r[I.NCT]: r[LABEL_COLUMN]
             for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, LABEL_COLUMN))}
    aact = {r[I.NCT]: r for r in I.read_rows(AACT_LABELS, (I.NCT, "phase") + MR.POPULATION_COLUMNS)}
    print(f"  trials: AACT rows {len(aact):,}; registration dates {len(registered):,}; features "
          f"{len(features):,}; targets rows {len(label):,}")
    print("  as of: every population fact is known by the trial's primary completion; the "
          "lead sponsor, start and completion are the October 2026 snapshot's current values")

    rule("1. THE PRE-READOUT POPULATION (posting never asked)")
    if args.population == MR.POPULATION_WIDENED:
        trained = trained_side(labels_dir / RF.TARGETS, FIELDS)
        why = {n: MR.population_reason_widened(r, registered.get(n), n in features, n in trained)
               for n, r in aact.items()}
        reasons = MR.WIDENED_REASONS
    elif args.population == MR.POPULATION_HISTORY:
        # D-187: readouts of 2009 to 2016, each with its rolling-origin model (D-186)
        why = {n: MR.population_reason_history(r, registered.get(n), n in features) for n, r in aact.items()}
        reasons = MR.HISTORY_REASONS
    else:
        why = {n: MR.population_reason(r, registered.get(n), n in features) for n, r in aact.items()}
        reasons = MR.POPULATION_REASONS
    pop = sorted(n for n, w in why.items() if w == MR.IN_POPULATION)
    out_c = Counter(w for w in why.values() if w != MR.IN_POPULATION)
    print(f"  population '{args.population}' (D-167): {len(pop):,} of {len(aact):,} AACT trials; out, by first reason: "
          + "; ".join(f"{k} {out_c[k]:,}" for k in reasons if out_c[k]))
    if args.population == MR.POPULATION_WIDENED:
        base_n = sum(1 for n in pop if MR.in_base_population(aact[n]))
        print(f"  of them in D-154's base population (an ACTUAL start on or after the boundary): {base_n:,}; "
              f"added by the widening (started before it, completed after): {len(pop) - base_n:,}; on the "
              f"training side, kept out: {out_c[MR.TRAINED_ON]:,}")
    group_of = {n: MR.label_group(label.get(n)) for n in pop}
    pop_l = by_label(pop, group_of)
    print(f"  by endpoint met label: {label_line(pop_l)}")
    years = Counter(parse_date(aact[n]["start_date"]).year for n in pop)
    print("  by start year: " + "; ".join(f"{y} {k:,}" for y, k in sorted(years.items())))
    if args.population == MR.POPULATION_HISTORY:
        done_y = Counter(parse_date(aact[n]["primary_completion_date"]).year for n in pop)
        print("  by primary completion year (D-187): " + "; ".join(f"{y} {k:,}" for y, k in sorted(done_y.items())))
    phases = Counter(aact[n]["phase"] or "(blank)" for n in pop)
    print("  by phase: " + "; ".join(f"{p} {k:,}" for p, k in phases.most_common()))

    rule("2. SPONSORS: tier-A match for the population and for every phase 2-or-later trial")
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))
    counted = [n for n, r in aact.items() if MR.counts_toward_size(r.get("phase"))]
    need = sorted(set(pop) | set(counted))
    match = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in need}
    cik_of = {n: int(m.cik) for n, m in match.items() if m.status == S.MATCHED}
    dated = MR.sponsor_trials((n, cik_of.get(n), registered.get(n), aact[n].get("phase"))
                              for n in counted)
    table = MP.parse()
    parent_cik = resolve_table(table, tickers, idx)
    filings, _, audit = LS.filings_from_indexes(
        ROOT, sec_files, {cik_of[n] for n in pop if n in cik_of}
        | {c for cands in parent_cik.values() for c in cands}, MR.FORM_GROUPS)
    print(f"  matched: population {sum(1 for n in pop if n in cik_of):,}; phase 2-or-later "
          f"trials {sum(1 for n in counted if n in cik_of):,} of {len(counted):,}; index lines "
          f"kept {audit['lines']:,}")

    rule("3. THE REACH FUNNEL (each trial stops at the first stage it fails)")
    res, size = {}, {}
    for n in pop:
        pc = parse_date(aact[n]["primary_completion_date"])
        res[n] = MR.reach(match[n], filings.get(cik_of.get(n)), pc, tickers)
        c = cik_of.get(n)
        n_other = MR.other_trials(n, registered.get(n), dated.get(c, ())) if c is not None else None
        size[n] = (MR.size_class(n_other) if c is not None else None, n_other)
    sets = {MR.COMBINED: pop}
    for g in MR.GROUPS + (MR.SIZE_UNKNOWN,):
        sets[g] = [n for n in pop if size[n][0] == g]
    reach_ids = {}
    for name in (MR.COMBINED,) + MR.GROUPS:
        ids = sets[name]
        print(f"\n  {name.upper()} ({len(ids):,} trials"
              + ("" if name == MR.COMBINED else ", from the matched stage on") + ")")
        base = by_label(ids, group_of)
        for stage, left in MR.funnel(res[n].stage for n in ids):
            if name != MR.COMBINED and stage in ("population", MR.STAGE_INDUSTRY):
                continue
            still = ids if stage == "population" else [
                n for n in ids if MR.passed(res[n].stage, stage)]
            print(f"    {stage:58s} {left:7,}   {label_line(by_label(still, group_of), base)}")
        reach_ids[name] = [n for n in ids if res[n].stage == MR.REACHABLE]
    if sets[MR.SIZE_UNKNOWN]:
        print(f"\n  matched but size unknown (no registration date): {len(sets[MR.SIZE_UNKNOWN]):,}")
    others = [size[n][1] for n in pop if size[n][1] is not None]
    if others:
        print(f"  other phase 2-or-later trials in the 3 years before registration, matched "
              f"trials: median {median(others):g}; at most {MR.SMALL_MAX_OTHER_TRIALS} (small) "
              f"{sum(1 for k in others if k <= MR.SMALL_MAX_OTHER_TRIALS):,}")

    rule("4. THE RULE, fixed before the run: reachable share, met against not met")
    for name in (MR.COMBINED,) + MR.GROUPS:
        base = by_label(sets[name], group_of)
        got = by_label(reach_ids[name], group_of)
        print(f"  {name:9s} reachable {len(reach_ids[name]):,}: {label_line(got, base)}; "
              f"{MR.gap_verdict(MR.label_gap(got, base))}")
    print("  (small and big read from the matched stage, whose own shares are in section 3; the "
          "verdict that decides is COMBINED's)")
    got = by_label(reach_ids[MR.COMBINED], group_of)
    print("  information, never the rule (D-154 RESULT corrected): the combined gap from other bases")
    for stage in (MR.STAGE_INDUSTRY, MR.STAGE_MATCHED):
        base = by_label([n for n in pop if MR.passed(res[n].stage, stage)], group_of)
        g = MR.label_gap(got, base)
        print(f"    of trials past '{stage}': {label_line(got, base)}; gap "
              f"{'-' if g is None else f'{g:.3f}'}")

    rule("5. STEP 2'S BUDGET AND THE STOCKS (information)")
    for name in (MR.COMBINED,) + MR.GROUPS:
        ids = reach_ids[name]
        pairs = set()
        for n in ids:
            first, last = MR.search_window(parse_date(aact[n]["primary_completion_date"]))
            pairs |= {(res[n].cik, d) for d in filings[res[n].cik].get(MR.CURRENT_GROUP, ())
                      if first <= d <= last}
        per = [res[n].current_in_window for n in ids]
        print(f"  {name:9s} {len(ids):,} trials, {len({res[n].cik for n in ids}):,} companies; "
              f"8-K/6-K filings in their windows: {len(pairs):,} distinct company-days"
              + (f" (median {median(per):g} per trial)" if per else ""))
    ex = Counter((MR.chosen_ticker(res[n].tickers)[1] or "(blank)") for n in reach_ids[MR.COMBINED])
    print("  exchange of the chosen ticker (D-157: plain symbol, US exchange first): "
          + "; ".join(f"{e} {k:,}" for e, k in ex.most_common()))
    multi = sum(1 for n in reach_ids[MR.COMBINED] if len(res[n].tickers) > 1)
    print(f"  companies with more than one current ticker (share classes, warrants): trials {multi:,}")

    who_leaves(pop, res, match, size, group_of, filings, aact, idx)
    frame = sponsor_frame(pop, res, match, aact, idx)
    mapped = mapped_funnel(pop, counted, res, match, aact, registered, filings, tickers, table,
                           parent_cik, cik_of, group_of, keep_no_ticker=args.population == MR.POPULATION_HISTORY or args.keep_no_ticker)

    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        path = args.out_dir / REACHABLE_FILE
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(REACHABLE_COLUMNS)
            for n in reach_ids[MR.COMBINED]:
                first, last = MR.search_window(parse_date(aact[n]["primary_completion_date"]))
                w.writerow([n, res[n].cik, size[n][0], size[n][1], aact[n]["primary_completion_date"],
                            first.isoformat(), last.isoformat(), res[n].current_in_window,
                            ":".join(MR.chosen_ticker(res[n].tickers)),
                            " ".join(f"{t}:{e}" for t, e in res[n].tickers)])
        print(f"\n  reachable trials written to {path} (no labels in it)")
        write_frame(args.out_dir / CENSUS_FILE, frame["census"], frame)
        write_frame(args.out_dir / SAMPLE_FILE, frame["draws"], frame, numbered=True)
        print(f"  sponsor census and sample written to {CENSUS_FILE} and {SAMPLE_FILE} (no labels): "
              "the class and source columns are left empty for the hand lookup")
        with (args.out_dir / MAPPED_FILE).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(MAPPED_COLUMNS)
            for n, group, route, cik, ticker, basis in mapped:
                w.writerow([n, group, route, "" if cik is None else cik,
                            aact[n]["primary_completion_date"], ticker, basis])
        print(f"  the mapped reachable trials written to {MAPPED_FILE} (no labels in it)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
