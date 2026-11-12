"""The scoring tool's logic (D-93). Pure: scripts/score_trial.py reads the files and prints.

For one trial and one served model it gives:
  - the served probability (endpoint met's includes D-80's shift);
  - where it falls among the model's own test-side predictions (bottom quarter, middle
    half, top quarter) and how often trials in that group actually succeeded there (D-79);
  - whether the model applies (the trial's phase is one the model was trained on);
  - whether the score is IN-SAMPLE: the served model was fitted on every labelled trial, so
    for a trial whose outcome is already known the number is a fit, not a prediction.
Every figure shown comes from the owner's own files at run time; nothing is typed in.
"""
from __future__ import annotations

from typing import Iterable, NamedTuple, Optional

import numpy as np

from trial_pos.services.band_metrics import BAND_LOWER, BAND_UPPER, band_report

GROUP_BOTTOM = "bottom quarter"
GROUP_MIDDLE = "middle half"
GROUP_TOP = "top quarter"
GROUPS = (GROUP_BOTTOM, GROUP_MIDDLE, GROUP_TOP)

LOG_COLUMNS = ("scored_at_utc", "nct_id", "target", "probability", "group", "applies",
               "in_sample", "model_sha256")


class TestSideProfile(NamedTuple):
    """What the model's own scored test side looks like (from its predictions.csv)."""
    lower: float                   # prediction at BAND_LOWER
    upper: float                   # prediction at BAND_UPPER
    observed: dict                 # group -> observed success rate on the test side
    counts: dict                   # group -> number of test trials
    overall: float                 # observed rate on the whole test side
    band_auroc: Optional[float]    # ranking inside the middle half (D-75)
    n: int


def place(p: float, lower: float, upper: float) -> str:
    if p < lower:
        return GROUP_BOTTOM
    if p > upper:
        return GROUP_TOP
    return GROUP_MIDDLE


def test_side_profile(served: Iterable[float], labels: Iterable[int],
                      reference: Optional[Iterable[float]] = None) -> TestSideProfile:
    p, y = np.asarray(list(served), float), np.asarray(list(labels), int)
    if not len(p) or len(p) != len(y):
        raise ValueError("predictions and labels must be non-empty and of one length")
    lo, hi = (float(x) for x in np.quantile(p, (BAND_LOWER, BAND_UPPER)))
    groups = np.array([place(v, lo, hi) for v in p])
    observed, counts = {}, {}
    for g in GROUPS:
        m = groups == g
        counts[g] = int(m.sum())
        observed[g] = float(y[m].mean()) if m.any() else float("nan")
    band = None
    if reference is not None:
        b = band_report(p, np.asarray(list(reference), float), y)
        band = None if b is None else b.auroc
    return TestSideProfile(lo, hi, observed, counts, float(y.mean()), band, len(p))


def applies(phase: str, trained_phases: Iterable[str]) -> bool:
    """A model applies to a trial whose phase it was trained on."""
    return bool(phase) and phase in set(trained_phases)


def log_row(scored_at: str, nct_id: str, target: str, probability: Optional[float],
            group: Optional[str], applies_: bool, in_sample: bool, model_sha: str) -> dict:
    return {"scored_at_utc": scored_at, "nct_id": nct_id, "target": target,
            "probability": "" if probability is None else f"{probability:.6f}",
            "group": group or "", "applies": applies_, "in_sample": in_sample,
            "model_sha256": model_sha}


def pick_unscored(trials, labelled: set, phases: set, n: int) -> list:
    """The `n` most recently registered trials (NCT numbers are issued in order) that have
    no known outcome and whose phase a model was trained on: honest examples to score.
    `trials`: (nct_id, phase) pairs."""
    if n < 1:
        raise ValueError("pick at least one trial")
    ok = sorted({t for t, ph in trials if t not in labelled and ph and ph in phases},
                reverse=True)
    return ok[:n]


# ---- plain-language wording (D-94): the tool's reader has never seen the project -------------
# How each group is named to a lay reader.
GROUP_WORDS = {GROUP_BOTTOM: "LOWER than most trials", GROUP_MIDDLE: "about typical",
               GROUP_TOP: "HIGHER than most trials"}
# A phase with fewer scored test trials than this gets no track-record line of its own.
MIN_PHASE_TEST_TRIALS = 50


def per_hundred(rate: float) -> str:
    """0.587 -> '59 in 100'."""
    return f"{round(100 * rate)} in 100"


def percent(p: float) -> str:
    return f"{round(100 * p)}%"


def phase_track_record(phases, served, reference, labels, skill) -> dict:
    """{phase: (n test trials, skill)} over the scored test trials, phases with at least
    MIN_PHASE_TEST_TRIALS only; `skill(p, ref, y)` is the headline's own measure."""
    by = {}
    for ph, p, r, y in zip(phases, served, reference, labels):
        by.setdefault(ph, ([], [], []))
        by[ph][0].append(p)
        by[ph][1].append(r)
        by[ph][2].append(y)
    out = {}
    for ph in sorted(by):
        p, r, y = (np.asarray(v, float) for v in by[ph])
        if len(p) >= MIN_PHASE_TEST_TRIALS and len(set(y.tolist())) == 2:
            out[ph] = (len(p), float(skill(p, r, y.astype(int))))
    return out


def better_than_guess(skill_value: float) -> str:
    """A Brier skill read to a lay reader: how much smaller the tool's errors were than a
    guess from the trial's phase alone."""
    pct = round(100 * skill_value)
    if pct > 0:
        return f"its errors were {pct}% smaller than a simple guess from the trial's phase alone"
    if pct < 0:
        return f"its errors were {-pct}% LARGER than a simple guess from the trial's phase alone"
    return "it did no better than a simple guess from the trial's phase alone"


def size_words(skill_value: float) -> str:
    """The same measure, short: '9% smaller', '3% larger', 'no different'."""
    pct = round(100 * skill_value)
    return f"{pct}% smaller" if pct > 0 else f"{-pct}% larger" if pct < 0 else "no different"


def and_list(items) -> str:
    items = list(items)
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def unhelpful(skill_value: float) -> bool:
    """True when, at the precision shown, the tool did no better than the phase-only guess for
    this kind of trial: the card then tells the reader not to rely on the number."""
    return round(100 * skill_value) <= 0
