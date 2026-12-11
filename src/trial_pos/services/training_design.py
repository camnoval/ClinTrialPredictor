"""The decided training design, as constants (Handoff D-55 to D-62). Pure.

One place so every training script reads the same split. Each constant names its decision.
"""
from __future__ import annotations

from datetime import date

from trial_pos.services.temporal_split import START_ANY, TRAIN_BY_LABEL_KNOWN

# D-59: one boundary for all three targets. Train = outcome known before it; test = started
# on or after it.
SPLIT_BOUNDARY = date(2017, 1, 1)
TRAIN_RULE = TRAIN_BY_LABEL_KNOWN
# D-58: a labelled trial's unconfirmed start date still places it (its start happened).
START_RULE = START_ANY
# D-57: advancement trains only on readouts from this date (the registry-start artefact).
ADVANCEMENT_LEFT_CUT = date(2007, 1, 1)
# D-60: drug, disease and entity history counts look back this many years before the
# trial's own registration. Lifetime counts grow with calendar time (the median prior
# trials of a trial's lead sponsor rose from 85 to 545 across readout bands,
# probe_feature_candidates_20261001.txt), so they would encode the era. Three years: with
# ClinicalTrials.gov registration required by ICMJE from September 2005, windows are
# complete for trials registered from late 2008; earlier ones are truncated and the
# builder prints coverage by band.
HISTORY_LOOKBACK_YEARS = 3
# D-67: diagnostics printed beside the headline, never instead of it.
# Extra cut-off dates, scored with exactly the headline's rules: does the skill hold in other
# eras? Two years either side of the headline boundary.
ROLLING_BOUNDARIES = (date(2015, 1, 1), date(2017, 1, 1), date(2019, 1, 1))
# The mixed-era check: grouped folds over every labelled trial (grouped_split.py).
GROUPED_FOLDS = 5

# ---- the split, per target ------------------------------------------------------------------
from trial_pos.services.eligibility import DEFAULT_ADVANCEMENT_WINDOW_YEARS  # noqa: E402
from trial_pos.services.temporal_split import SIDE_TRAIN, split_side  # noqa: E402
from trial_pos.services.trial_features import (  # noqa: E402
    TARGET_ADVANCEMENT, TARGET_ENDPOINT_MET, TARGET_MARKET, TARGETS,
)

# D-36: market's headline window. D-51: advancement's (eligibility's default).
MARKET_HEADLINE_WINDOW_YEARS = 5
# D-36: market's sensitivity window, rerun only to show whether conclusions depend on it.
MARKET_SENSITIVITY_WINDOW_YEARS = 3
# D-77: the attempt this code runs on each target's test side (endpoint met and advancement
# each had two before the D-76 fixes; market has had none). Printed and written with every
# run, so a later attempt must change it here, logged first.
# D-103: market's attempt 2 runs on the labels rebuilt with UNII names (D-98 to D-100). Its
# test side overlaps attempt 1's: trials labelled under both resolutions were seen once.
TEST_SIDE_ATTEMPT = {TARGET_ENDPOINT_MET: 3, TARGET_ADVANCEMENT: 4, TARGET_MARKET: 2}
# D-127 RESULT (2026-12-09): market's served features drop these 22, whose filled share
# differs by 0.30 or more between readout eras (audit/compare_market_feature_sets.py; V1
# beat V0 on both training-side looks in both families). A FIXED list, so market's next
# attempt uses exactly what was chosen on the training side. Endpoint met and advancement
# are unchanged (their served models; a candidate for their own attempts).
ERA_DEPENDENT_FEATURES = {TARGET_MARKET: frozenset({
    "active_comparator_arm", "arms_active_comparator", "arms_experimental",
    "arms_no_intervention", "arms_other", "arms_placebo_comparator", "arms_sham_comparator",
    "caregiver_masked", "has_dmc", "investigator_masked", "n_other_names", "n_other_outcomes",
    "n_primary_outcomes", "n_secondary_outcomes", "no_intervention_arm", "number_of_arms",
    "outcomes_assessor_masked", "placebo_arm", "responsible_party_type", "sham_arm",
    "sponsor_track_record", "subject_masked",
})}


def without_era_dependent(target: str, specs) -> tuple:
    """`specs` without the target's era-dependent features (D-127); unchanged for a target
    with none."""
    drop = ERA_DEPENDENT_FEATURES.get(target, frozenset())
    return tuple(s for s in specs if s.name not in drop)
# D-89 served the registration-text score for advancement (attempt 4). D-92 (owner, on the
# test results across split dates) switched it off: no target reads it. The machinery stays
# for D-82's revisit. Advancement has spent 4 attempts; its served configuration is attempt 3's.
TEXT_SCORE_SOURCE = {}
# D-91: the after-result advancement model has its own test side; this is its first attempt.
AFTER_RESULT_ATTEMPT = 1
# D-77: the prior-shift recalibration is tried for endpoint met only (owner, 2026-11-12).
RECALIBRATED_TARGETS = (TARGET_ENDPOINT_MET,)
ADVANCEMENT_HEADLINE_WINDOW_YEARS = DEFAULT_ADVANCEMENT_WINDOW_YEARS
# How long after the readout each label is known: the split's label lag (D-59).
LABEL_LAG_YEARS = {TARGET_ENDPOINT_MET: 0,
                   TARGET_ADVANCEMENT: ADVANCEMENT_HEADLINE_WINDOW_YEARS,
                   TARGET_MARKET: MARKET_HEADLINE_WINDOW_YEARS}
SIDE_BEFORE_LEFT_CUT = "before_left_cut"
REASON_BEFORE_LEFT_CUT = "advancement_readout_before_left_cut"


def split_side_for(target: str, readout, start, start_type, boundary: date = SPLIT_BOUNDARY
                   ) -> tuple:
    """(side, reason) under the decided split: D-59's boundary and train rule, D-58's start
    rule, and for advancement D-57's left cut (a training trial read out before it is set
    aside, never trained on). `boundary` is changed only by D-67's rolling diagnostic."""
    if target not in TARGETS:
        raise ValueError(f"target {target!r} not in {TARGETS}")
    side, why = split_side(readout, start, start_type, boundary,
                           LABEL_LAG_YEARS[target], TRAIN_RULE, START_RULE)
    if (target == TARGET_ADVANCEMENT and side == SIDE_TRAIN
            and readout < ADVANCEMENT_LEFT_CUT):
        return SIDE_BEFORE_LEFT_CUT, REASON_BEFORE_LEFT_CUT
    return side, why


def in_left_cut(target: str, readout) -> bool:
    """True when D-57 removes this trial from every fit: an advancement trial read out
    before the left cut. The mixed-era check and the final model honour it too."""
    return target == TARGET_ADVANCEMENT and (readout is None or readout < ADVANCEMENT_LEFT_CUT)


# ---- D-73: the pre-registered label sensitivities, rerun through the same pipeline ----------
# Market: D-36's W=3 window. Advancement: D-51's family disease rule at the headline window.
# Endpoint met has none here: its D-54 all-primaries-met sensitivity runs inside every run.
# The split rules stay the target's own (market keeps its 5-year label lag), so the sides
# are chosen exactly as for the headline and only the label differs. Never served.
SENSITIVITY_SUFFIX = "__sensitivity"


def sensitivity_label(target: str) -> tuple:
    """-> (window years, advancement disease rule or None) of the target's D-73 sensitivity.
    Raises for a target without one."""
    from trial_pos.services.advancement_label import DISEASE_FAMILY
    if target == TARGET_MARKET:
        return MARKET_SENSITIVITY_WINDOW_YEARS, None
    if target == TARGET_ADVANCEMENT:
        return ADVANCEMENT_HEADLINE_WINDOW_YEARS, DISEASE_FAMILY
    raise ValueError(f"{target!r} has no D-73 sensitivity (endpoint met's runs inside: D-54)")


# ---- D-99 and D-103: which labels each target may train on ----------------------------------
# Market's attempt 2 is defined on a UNII resolution. Endpoint met and advancement serve models
# fitted on the frozen labels (D-53), so a UNII resolution may never retrain them.
UNII_LABEL_TARGETS = (TARGET_MARKET,)


def labels_refusal(target: str, labels_unii, features_unii, out_dir, frozen_models) -> str:
    """'' when `target` may train on these inputs, else the reason it may not. `labels_unii`
    and `features_unii` are the UNII blocks of the labels folder's resolution and of the
    features manifest (None without UNII)."""
    from pathlib import Path
    if target not in TARGETS:
        return f"target {target!r} not in {TARGETS}"
    if labels_unii != features_unii:
        return ("the features file and the labels were built with different UNII files (or "
                "one without): rebuild the features from these labels")
    if target in UNII_LABEL_TARGETS:
        if labels_unii is None:
            return (f"{target} attempt {TEST_SIDE_ATTEMPT[target]} is defined on labels "
                    "rebuilt with UNII names (D-103): pass the UNII labels and features folders")
        if Path(out_dir).resolve() == Path(frozen_models).resolve():
            return (f"{target} attempt {TEST_SIDE_ATTEMPT[target]} writes to its own models "
                    f"folder, never {frozen_models}, which keeps attempt 1 (D-99)")
        return ""
    if labels_unii is not None:
        return (f"{target}'s served model rests on the frozen labels (D-53, D-99): it may not "
                "train on a UNII resolution")
    return ""
