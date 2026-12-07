#!/usr/bin/env python3
"""Score trials with the served models (D-93, plain language D-94): the scoring tool.

Give it NCT IDs from your ClinicalTrials.gov snapshot, or --pick N for the N newest trials
whose outcome is not known yet. It prints, in plain words for a reader who has never seen
this project: what the tool estimates and how far to trust it, then for each trial the
chance it meets its main goal, the chance the drug moves on to a later phase (early-phase
trials only), how trials rated like it actually turned out, and the tool's track record for
the trial's phase. Every number is computed from your own files when it runs. Every
estimate is appended to data/models/scoring_log.csv (with the model file's fingerprint) so
it can be checked once the trials finish. Reads only; changes no model.

The group figures come from each model's own scored test run (predictions.csv): trials it
had not seen while it was built. A trial must be in the features file (a drug trial in the
snapshot); a trial still being designed cannot be scored in this version.

Usage (PowerShell), one line; the IDs are your own, or --pick N:
  python scripts\\\\score_trial.py --pick 5
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import sys
import textwrap

import numpy as np
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import LABEL_COLUMN, OUT_FEATURES, OUT_MANIFEST  # noqa: E402
from build_targets import OUT_TARGETS  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import recalibration as RC  # noqa: E402
from trial_pos.services import scoring as S  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402

csv.field_size_limit(10 ** 9)

SERVED_TARGETS = (F.TARGET_ENDPOINT_MET, F.TARGET_ADVANCEMENT)   # market: D-85
PHASE_FEATURE = "phase"
MODEL_FILE, PREDICTIONS = "final_model.pkl", "predictions.csv"
LOG_FILE = "scoring_log.csv"
WIDTH = 78
W = D.ADVANCEMENT_HEADLINE_WINDOW_YEARS
TITLE = {F.TARGET_ENDPOINT_MET: "Meets its main goal",
         F.TARGET_ADVANCEMENT: f"Drug moves on to a later phase within {W} years"}
PHASE_WORDS = {"EARLY_PHASE1": "early phase 1", "PHASE1": "phase 1",
               "PHASE1/PHASE2": "phase 1/2", "PHASE2": "phase 2",
               "PHASE2/PHASE3": "phase 2/3", "PHASE3": "phase 3", "PHASE4": "phase 4",
               "not_applicable": "no phase listed", "": "no phase listed"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _say(text: str, indent: int = 2) -> None:
    pad = " " * indent
    print(textwrap.fill(" ".join(text.split()), WIDTH, initial_indent=pad,
                        subsequent_indent=pad))


def _phase(ph: str) -> str:
    return PHASE_WORDS.get(ph, ph.lower())


def _intro(models, profile) -> None:
    em, adv = profile[F.TARGET_ENDPOINT_MET], profile[F.TARGET_ADVANCEMENT]
    print("=" * WIDTH + "\nCLINICAL TRIAL OUTLOOK\n" + "=" * WIDTH)
    _say("What this does: from a trial's public record on ClinicalTrials.gov alone (its "
         "design, sponsor, sites, disease and the drug's history), it estimates two things:")
    _say("1. MEETS ITS MAIN GOAL: will the trial succeed on the main result it was designed "
         "to measure (its 'primary endpoint')? This assumes the trial reports that result "
         "publicly: it learned only from trials that did, and a trial that never reports "
         "is not counted as a failure (Handoff section 6, D-118).", 4)
    _say(f"2. DRUG MOVES ON (early-phase trials only): will a later-phase trial of the same "
         f"drug in the same disease start within {W} years of this trial ending?", 4)
    _say(f"How it learned: from past trials whose outcome is known: "
         f"{models[F.TARGET_ENDPOINT_MET]['trained_on']:,} for the main goal and "
         f"{models[F.TARGET_ADVANCEMENT]['trained_on']:,} for moving on.")
    _say(f"How it was checked: on {em.n:,} and {adv.n:,} later trials it had never seen. It "
         "sorts trials clearly better than a guess from the trial's phase alone, but it is "
         "far from certain. It is most useful at the extremes:")
    _say(f"- trials it rated LOWER than most met their goal {S.per_hundred(em.observed[S.GROUP_BOTTOM])} "
         f"times, those it rated HIGHER {S.per_hundred(em.observed[S.GROUP_TOP])} times "
         f"(all trials: {S.per_hundred(em.overall)});", 4)
    _say(f"- for moving on: {S.per_hundred(adv.observed[S.GROUP_BOTTOM])} against "
         f"{S.per_hundred(adv.observed[S.GROUP_TOP])} (all early-phase trials: "
         f"{S.per_hundred(adv.overall)}).", 4)
    _say("What it cannot know: whether the drug actually works. Treat every number as a "
         "rough guide, never as a verdict. 'Moving on' also depends on business decisions the "
         "record cannot show, so it is the rougher of the two. FDA approval is not estimated "
         "yet: that part has not passed its tests.")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("nct_ids", nargs="*")
    ap.add_argument("--pick", type=int, default=0,
                    help="also score the N newest trials with no known outcome")
    ap.add_argument("--labels-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--features-dir", type=Path, default=Path("data") / "features")
    ap.add_argument("--models-dir", type=Path, default=Path("data") / "models")
    args = ap.parse_args()
    wanted = [n.strip().upper() for n in args.nct_ids]
    if not wanted and args.pick < 1:
        raise SystemExit("!! give NCT IDs, or --pick N to score the N newest unread trials")
    paths = {"features": args.features_dir / OUT_FEATURES,
             "manifest": args.features_dir / OUT_MANIFEST, "targets": args.labels_dir / OUT_TARGETS}
    paths.update({t: args.models_dir / t / MODEL_FILE for t in SERVED_TARGETS})
    paths.update({f"{t}_pred": args.models_dir / t / PREDICTIONS for t in SERVED_TARGETS})
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing scored.")
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    fnames = [f_["name"] for f_ in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(fnames))
    if [s.name for s in specs] != fnames:
        raise SystemExit("!! the features file is not the code's: rebuild it first")

    models, sha, pred = {}, {}, {}
    for t in SERVED_TARGETS:
        with paths[t].open("rb") as f:
            models[t] = pickle.load(f)
        if models[t].get("text_model") is not None:
            raise SystemExit(f"!! the {t} model reads a text score, which this tool does not "
                             "compute yet. Nothing scored.")
        missing = [x for x in models[t]["features"] if x not in fnames]
        if missing:
            raise SystemExit(f"!! the {t} model needs features the file lacks: {missing[:5]}")
        sha[t] = _sha(paths[t])
        pr = list(read_csv(paths[f"{t}_pred"]))
        col = "served" if pr and "served" in pr[0] else "headline"
        pred[t] = [(r["nct_id"], float(r[col]), float(r["reference"]), int(r["label"]))
                   for r in pr]
    labelled = {t: {} for t in SERVED_TARGETS}
    for r in read_csv(paths["targets"]):
        for t in SERVED_TARGETS:
            if r[LABEL_COLUMN[t]] != "":
                labelled[t][r["nct_id"]] = int(r[LABEL_COLUMN[t]])
    test_ids = {n for t in SERVED_TARGETS for n, *_ in pred[t]}
    rows, phases, all_trials, phase_of = {}, {t: set() for t in SERVED_TARGETS}, [], {}
    for r in read_csv(paths["features"]):
        n = r["nct_id"]
        for t in SERVED_TARGETS:
            if n in labelled[t]:
                phases[t].add(r[PHASE_FEATURE])
        if n in test_ids:
            phase_of[n] = r[PHASE_FEATURE]
        if n in wanted:
            rows[n] = r
        if args.pick:
            all_trials.append((n, r[PHASE_FEATURE]))
    profile, by_phase, overall_skill = {}, {}, {}
    for t in SERVED_TARGETS:
        _ids, sv, rf, yy = zip(*pred[t])
        profile[t] = S.test_side_profile(sv, yy, rf)
        by_phase[t] = S.phase_track_record([phase_of.get(n, "") for n in _ids], sv, rf, yy,
                                           M.brier_skill)

        overall_skill[t] = float(M.brier_skill(np.array(sv), np.array(rf), np.array(yy)))
    if args.pick:
        known = set().union(*(set(v) for v in labelled.values()))
        picked = [n for n in S.pick_unscored(all_trials, known,
                                             set().union(*phases.values()), args.pick)
                  if n not in wanted]
        wanted += picked
        for r in read_csv(paths["features"]):
            if r["nct_id"] in picked:
                rows[r["nct_id"]] = r

    _intro(models, profile)
    if args.pick:
        print()
        _say(f"Trials chosen with --pick: the {args.pick} newest registered drug trials whose "
             "outcome is not known yet. Newly registered records are often incomplete (sites "
             "and countries get added later), so score them again once they are recruiting.")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    log = []
    for n in wanted:
        print("\n" + "-" * WIDTH)
        if n not in rows:
            print(n)
            _say("Not found among the drug trials in your copy of ClinicalTrials.gov. It may "
                 "not be a drug trial, the ID may be mistyped, or it was registered after your "
                 "copy was downloaded. Not scored.")
            continue
        r = rows[n]
        print(f"{n}  ({_phase(r[PHASE_FEATURE])})")
        for t in SERVED_TARGETS:
            m, prof = models[t], profile[t]
            ok = S.applies(r[PHASE_FEATURE], phases[t])
            ins = n in labelled[t]
            print()
            if not ok:
                _say(f"{TITLE[t]}: not estimated. This estimate only covers "
                     + S.and_list(_phase(x) for x in sorted(phases[t]) if x) + " trials.")
                log.append(S.log_row(now, n, t, None, None, False, ins, sha[t]))
                continue
            p = float(RC.apply_shift(M.predict(m["fitted"], [r]), m.get("logit_shift", 0.0))[0])
            g = S.place(p, prof.lower, prof.upper)
            _say(f"{TITLE[t]}: about {S.percent(p)}  ({S.GROUP_WORDS[g]})")
            _say(f"Of past trials the tool rated like this, {S.per_hundred(prof.observed[g])} "
                 f"did (average trial: {S.per_hundred(prof.overall)}).", 4)
            if g == S.GROUP_MIDDLE:
                _say("Typical trials are hard to tell apart, so read this as rough.", 4)
            ph = r[PHASE_FEATURE]
            if ph in by_phase[t]:
                k, sk = by_phase[t][ph]
                _say(f"Track record for {_phase(ph)} trials ({k:,} tested): "
                     f"{S.better_than_guess(sk)} (all trials: "
                     f"{S.size_words(overall_skill[t])}).", 4)
                if S.unhelpful(sk):
                    _say(f"WARNING: for {_phase(ph)} trials the tool has not beaten a simple "
                         "guess, so do not rely on this number.", 4)
            else:
                _say(f"Track record for {_phase(ph)} trials: too few tested to say.", 4)
            if ins:
                _say(f"ALREADY KNOWN: this trial has finished "
                     f"({'it did' if labelled[t][n] else 'it did not'}), and its result was "
                     "used to build the tool, so this is not a forecast.", 4)
            log.append(S.log_row(now, n, t, p, g, True, ins, sha[t]))
        print()
        _say("FDA approval: not estimated yet (this part has not passed its tests).")

    print("\n" + "-" * WIDTH)
    if log:
        out = args.models_dir / LOG_FILE
        new = not out.exists()
        with out.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=S.LOG_COLUMNS)
            if new:
                w.writeheader()
            w.writerows(log)
        _say(f"Saved these estimates to {out}, so they can be checked against what actually "
             "happens once the trials finish.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
