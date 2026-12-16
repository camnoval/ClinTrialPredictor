"""D-151 (2026-12-15): the December check, an early out-of-sample look at endpoint met.

The trials that were in the October snapshot's features file WITHOUT an endpoint met label,
held back only for want of a posted result, and that have posted one since: the served model
scores them from their OCTOBER features (nothing refit), and their December result grades it.
Their outcomes did not exist in any data the model was built from.

Relabelled with exactly build_targets.py's functions: December's results pull, merged with each
trial's registration date and primary-outcome classes from the OCTOBER files (facts that do not
move with a result), then eligibility.eligible_for_endpoint_met and the strict label.

Fixed before the run: a result first posted before the October snapshot is excluded and counted
(the snapshot missed it: a pipeline mismatch, not new information); fewer than MIN_GRADED graded
trials and nothing is read but the counts (wait for the next monthly pull). Report-only.
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Iterable, Mapping, Optional

from trial_pos.services import eligibility as EL
from trial_pos.services.population import parse_date

SNAPSHOT = date(2026, 10, 1)                    # the pinned AACT snapshot the model rests on
# Only these October reasons can change once a result posts; every other reason is a fact about
# the trial (not a drug trial, not pivotal, registered late, the gate refusing it).
CANDIDATE_REASONS = (EL.REASON_NO_ANALYSIS_POSTED, EL.REASON_READOUT_NOT_ACTUAL)
MIN_GRADED = 200
POSTED = "results_first_posted_date"
EXCLUDED_EARLY = "result first posted before the October snapshot"
EXCLUDED_NOT_PULLED = "not in December's pull"
LABEL_TOKENS = ("0", "1")


def candidates(october_targets: Iterable[Mapping], feature_ids: Iterable[str]) -> tuple:
    """October's trial_targets rows -> (sorted candidate ids, Counter of their reasons)."""
    have = set(feature_ids)
    ids, why = [], Counter()
    for r in october_targets:
        if r["nct_id"] in have and r["endpoint_met_label"] == "" \
                and r["endpoint_met_reason"] in CANDIDATE_REASONS:
            ids.append(r["nct_id"])
            why[r["endpoint_met_reason"]] += 1
    return sorted(ids), why


def relabel(december_rows: Iterable[Mapping], submitted: Mapping, classes: Mapping) -> dict:
    """December's results rows -> {nct_id: (verdict, reason, label "" | "0" | "1", posted)},
    through build_targets.py's own merge and eligibility functions."""
    rows = EL.merge_registration_timing(list(december_rows), submitted)
    rows = EL.merge_gate_exclusion(rows, classes)
    out = {}
    for row in rows:
        e = EL.eligible_for_endpoint_met(row)
        label = row["endpoint_met_strict"].strip() if e["verdict"] == EL.ELIGIBLE else ""
        out[row["nct_id"]] = (e["verdict"], e["reason"], label, parse_date(row.get(POSTED)))
    return out


def graded(candidate_ids: Iterable[str], relabelled: Mapping,
           snapshot: date = SNAPSHOT) -> tuple:
    """-> ({nct_id: 0/1} the trials to grade, Counter of why the other candidates are not)."""
    keep, why = {}, Counter()
    for n in candidate_ids:
        got = relabelled.get(n)
        if got is None:
            why[EXCLUDED_NOT_PULLED] += 1
            continue
        verdict, reason, label, posted = got
        if label not in LABEL_TOKENS:
            why[f"still unlabelled: {reason or verdict}"] += 1
        elif posted is not None and posted < snapshot:
            why[EXCLUDED_EARLY] += 1
        else:
            keep[n] = int(label)
    return keep, why


def verdict(skill: float, lo: float, hi: float) -> str:
    """The skill interval against the training-side phase rate, in plain words."""
    if lo > 0:
        return "the edge over base rates HOLDS on results posted since October"
    if hi < 0:
        return "WORSE than base rates on results posted since October"
    return "no clear edge either way on results posted since October (the interval spans 0)"


def size_ok(n_graded: int, floor: int = MIN_GRADED) -> Optional[str]:
    if n_graded < floor:
        return (f"{n_graded} graded trials, under {floor}: nothing is read beyond the counts; "
                f"repeat with next month's pull")
    return None
