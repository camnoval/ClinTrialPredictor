#!/usr/bin/env python3
"""D-142: sponsor resources, step 0: how many labelled trials have a lead sponsor that is an
SEC filer, matched by name to SEC's cumulative CIK list; D-134's rules plus D-141's relative
era rule, fixed before the run; what "matched" could add beyond the served lead agency class.

Reads the list pinned by scripts\\download_sec_cik_list.py (verified first) and AACT's sponsors
rows on disk. Test-side labels are never read. Downloads nothing; writes nothing under data\\;
writes the hand-check sample only where --sample-out says (the runner's folder).
  0. inputs; 1. per target: how the trials matched, by side, label and era; the largest matched
  and unmatched sponsors; 2. the marginal gain within industry-led training trials;
  3. the rules. With --score-review, scores an answered sample instead.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_sponsor_coverage.py --sample-out <folder>
  .venv\\Scripts\\python.exe audit\\probe_sponsor_coverage.py --score-review <sample.csv>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import target_coverage as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TARGETS_ORDER = (F.TARGET_ENDPOINT_MET, F.TARGET_ADVANCEMENT, F.TARGET_MARKET)
FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
SAMPLE_FILE = "sponsor_review_sample.csv"
SAMPLE_META = "sponsor_review_sample.meta.json"
SHOW = 12


def pinned_list() -> tuple:
    folder = ROOT / S.LOCAL_DIR
    if not (folder / S.MANIFEST).exists():
        raise I.MissingInput(f"{folder / S.MANIFEST} not found: run scripts\\download_sec_cik_list.py")
    m = json.loads((folder / S.MANIFEST).read_text(encoding="utf-8"))
    status = R.verify_file(ROOT / m["path"], m["bytes"], m["sha256"])
    if status != R.STATUS_VERIFIED:
        raise I.MissingInput(f"{m['path']}: {status} against {S.MANIFEST}")
    return m, (ROOT / m["path"]).read_bytes()


def score(path: Path) -> int:
    meta = json.loads(path.with_name(SAMPLE_META).read_text(encoding="utf-8"))
    with path.open(newline="", encoding="utf-8-sig") as f:
        answers = [r.get(S.ANSWER_COLUMN, "") for r in csv.DictReader(f)]
    share, why = S.score_review(answers, [tuple(x) for x in meta["written"]], meta["rest_trials"])
    rule("THE HAND-CHECKED SAMPLE (wrong-match rule, fixed before the run)")
    print(f"  {len(answers)} rows; trial-weighted wrong share about {share:.1%} "
          f"(limit {S.WRONG_MATCH_MAX:.0%}): {S.VERDICT_PASS if not why else 'FAILS'}")
    for w in why:
        print(f"      - {w}")
    return 0


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample-out", type=Path, default=None, help="folder for the review sample")
    ap.add_argument("--score-review", type=Path, default=None, help="an answered sample.csv")
    args = ap.parse_args()
    if args.score_review:
        return score(args.score_review)
    for p in (FIELDS, SPONSORS):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    rule("0. INPUTS")
    m, body = pinned_list()
    text, encoding = S.decode_list(body)
    entries, audit, bad = S.parse_cik_lines(text.splitlines())
    problems = S.check_parsed(audit)
    if problems:
        raise I.MissingInput(f"{m['path']}: {problems}")
    idx = S.cik_index(entries)
    print(f"  {m['path']}: {m['bytes']:,} bytes ({encoding}), downloaded {m['downloaded_utc']}, "
          f"verified; {dict(sorted(audit.items()))}")
    for tier in (S.TIER_A, S.TIER_B):
        keys = idx.by_key[tier]
        print(f"  tier {tier}: {len(keys):,} name keys; naming more than one CIK "
              f"{sum(1 for v in keys.values() if len(v) > 1):,}")
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))
    print(f"  {SPONSORS}: lead sponsors for {len(leads):,} trials")

    results, matched_pairs, matched_ids = {}, Counter(), set()
    for t in TARGETS_ORDER:
        labels_dir, features_dir, _ = I.target_dirs(t)
        data, _ = I.load_labelled(labels_dir / RF.TARGETS, FIELDS, features_dir / RF.FEATURES,
                                  LABEL_COLUMN[t])
        ids = sorted(data.label)
        side = {n: T.side_of(t, data, n) for n in ids}
        by_side = {s: [n for n in ids if side[n] == s] for s in T.SIDES_SHOWN}
        train = by_side[T.SIDE_TRAIN]
        tm = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in ids}
        tb = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_B) for n in ids}
        for n in ids:
            if tm[n].status == S.MATCHED and n not in matched_ids:
                matched_ids.add(n)
                name = next(x for x, cls in leads[n] if cls == S.INDUSTRY
                            and S.match_name(x, idx, S.TIER_A)[1] == tm[n].cik)
                matched_pairs[(name, tm[n].cik)] += 1

        rule(f"1. {t.upper()} ({labels_dir}): lead sponsors matched to SEC filers (tier A)")
        print(f"    {'side':9s} {'n':>7s}  " + "  ".join(f"[{i}]".rjust(7)
                                                       for i in range(len(S.STATUSES))))
        print("    " + "; ".join(f"[{i}] {s}" for i, s in enumerate(S.STATUSES)))
        for s in T.SIDES_SHOWN:
            c = Counter(tm[n].status for n in by_side[s])
            print(f"    {s:9s} {len(by_side[s]):7,}  " + "  ".join(
                f"{pct(c.get(x, 0), len(by_side[s])):>7}" for x in S.STATUSES))
        is_m = lambda n, tm=tm: tm[n].status == S.MATCHED  # noqa: E731
        n_tr, k_tr = T.share(train, is_m)
        kb = sum(1 for n in train if tb[n].status == S.MATCHED)
        print(f"  training side matched: tier A {k_tr:,} of {n_tr:,} {pct(k_tr, n_tr)}; tier B "
              f"(diagnostic) {kb:,} {pct(kb, n_tr)}")
        lab = T.share_by_label(train, data.label, is_m)
        print(f"  training side by label (test-side labels not read): label 1 {lab[1][1]:,} of "
              f"{lab[1][0]:,} {pct(lab[1][1], lab[1][0])}; label 0 {lab[0][1]:,} of {lab[0][0]:,} "
              f"{pct(lab[0][1], lab[0][0])}")
        era = {n: E.year_bin(data.readout[n].year) if data.readout.get(n) else None for n in ids}
        per = {e: T.share([n for n in ids if era[n] == e], is_m) for e in E.bin_labels()}
        per = {e: q for e, q in per.items() if q[0]}
        sw, ratio = T.swing(per), S.era_ratio(per)
        print("  matched share by readout era (every side): " + "; ".join(
            f"{e} {pct(k, n_)} (n {n_:,})" for e, (n_, k) in per.items()))
        print(f"  swing {'undefined' if sw is None else f'{sw:.3f}'}; highest over lowest "
              f"(eras of {S.ERA_MIN_TRIALS_FOR_RATIO}+ trials) "
              f"{'undefined' if ratio is None else f'{ratio:.2f}'}")
        top = Counter(tm[n].cik for n in train if tm[n].status == S.MATCHED)
        print(f"  largest matched sponsors (training trials): " + "; ".join(
            f"{idx.names[c][0]} [{c}] {k:,}" for c, k in top.most_common(SHOW)))
        miss = Counter(nm for n in train if tm[n].status == S.UNMATCHED
                       for nm, cls in leads[n] if cls == S.INDUSTRY)
        print(f"  largest UNMATCHED industry sponsors: " + "; ".join(
            f"{nm} {k:,}" for nm, k in miss.most_common(SHOW)))
        amb = Counter(nm for n in train if tm[n].status == S.AMBIGUOUS
                      for nm, cls in leads[n] if cls == S.INDUSTRY)
        print(f"  largest REFUSED (ambiguous) names: " + "; ".join(
            f"{nm} {k:,}" for nm, k in amb.most_common(8)))

        industry = [n for n in train if tm[n].status not in (S.NOT_INDUSTRY, S.NO_LEAD)]
        a = [n for n in industry if tm[n].status == S.MATCHED]
        b = [n for n in industry if tm[n].status != S.MATCHED]
        g = S.split_gain(len(train), (len(a), sum(data.label[n] for n in a)),
                         (len(b), sum(data.label[n] for n in b)))
        results[t] = (S.verdict((n_tr, k_tr), lab, sw, ratio, E.ERA_SWING_MAX), g, len(industry))

    rule("2. WHAT 'MATCHED' COULD ADD BEYOND THE SERVED LEAD AGENCY CLASS (training side)")
    print("  within industry-led training trials, matched against not; in sample, the split on its "
          "own: MARGINAL, not a bound")
    for t, (_, g, n_ind) in results.items():
        if g is None:
            print(f"  {t:13s} industry-led {n_ind:,}: undefined (an empty group)")
            continue
        print(f"  {t:13s} industry-led {n_ind:,}: success matched {g.rate_a:.3f}, not {g.rate_b:.3f}; "
              f"difference {g.diff:+.3f} [{g.diff_lo:+.3f}, {g.diff_hi:+.3f}]; Brier gain "
              f"{g.gain:.5f} [{g.gain_lo:.5f}, {g.gain_hi:.5f}]")
    print("  for scale: D-81's looks resolved about 0.001 at best (intervals +/-0.002 to 0.003)")

    rule("3. STEP 0's RULES, fixed before this run (D-134, D-141, D-142)")
    for t, (why, _, _) in results.items():
        print(f"  {t:13s} coverage {T.VERDICT_PASS if not why else 'FAILS'}; wrong matches "
              f"{S.PENDING}")
        for w in why:
            print(f"      - {w}")

    if args.sample_out:
        rows = S.review_sample(matched_pairs, idx)
        args.sample_out.mkdir(parents=True, exist_ok=True)
        out = args.sample_out / SAMPLE_FILE
        with out.open("w", newline="", encoding="utf-8-sig") as f:   # Excel reads accents
            w = csv.DictWriter(f, fieldnames=S.SAMPLE_COLUMNS)
            w.writeheader()
            w.writerows(rows)
        top_trials = sum(r["trials"] for r in rows if r["stratum"] == S.STRATUM_TOP)
        meta = {"written": [[r["stratum"], r["trials"]] for r in rows],
                "matched_trials": sum(matched_pairs.values()),
                "rest_trials": sum(matched_pairs.values()) - top_trials,
                "seed": S.SAMPLE_SEED, "list_sha256": m["sha256"]}
        (args.sample_out / SAMPLE_META).write_text(json.dumps(meta, indent=1) + "\n",
                                                   encoding="utf-8")
        print(f"\n  review sample: {out} ({len(rows)} rows; {top_trials:,} of "
              f"{meta['matched_trials']:,} matched labelled trials in the top {S.SAMPLE_TOP}). "
              f"Fill the '{S.ANSWER_COLUMN}' column with y or n.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
