"""Tests for scoring (D-93). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import numpy as np

from trial_pos.services import scoring as S
from trial_pos.services.band_metrics import BAND_LOWER, BAND_UPPER


def _side(n=400, seed=2):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.1, 0.9, n)
    y = (rng.uniform(size=n) < p).astype(int)
    return p, y


def test_placement_uses_the_middle_half_with_its_edges_inside():
    assert S.place(0.1, 0.3, 0.7) == S.GROUP_BOTTOM
    assert S.place(0.3, 0.3, 0.7) == S.GROUP_MIDDLE
    assert S.place(0.7, 0.3, 0.7) == S.GROUP_MIDDLE
    assert S.place(0.71, 0.3, 0.7) == S.GROUP_TOP


def test_the_profile_reads_the_test_side_it_is_given():
    p, y = _side()
    prof = S.test_side_profile(p, y, np.full(len(p), y.mean()))
    lo, hi = np.quantile(p, (BAND_LOWER, BAND_UPPER))
    assert (prof.lower, prof.upper) == (lo, hi)
    assert sum(prof.counts.values()) == prof.n == len(p)
    assert prof.observed[S.GROUP_BOTTOM] == float(y[p < lo].mean())
    assert prof.observed[S.GROUP_TOP] == float(y[p > hi].mean())
    assert prof.observed[S.GROUP_BOTTOM] < prof.overall < prof.observed[S.GROUP_TOP]
    assert prof.band_auroc is not None
    assert S.test_side_profile(p, y).band_auroc is None


def test_bad_profiles_fail_closed():
    for args in (([], []), ([0.5, 0.6], [1])):
        try:
            S.test_side_profile(*args)
        except ValueError:
            continue
        raise AssertionError(f"{args} accepted")


def test_a_model_applies_only_to_phases_it_was_trained_on():
    assert S.applies("PHASE2", {"PHASE1", "PHASE2"})
    assert not S.applies("PHASE3", {"PHASE1", "PHASE2"})
    assert not S.applies("", {"PHASE1", ""})


def test_log_rows_carry_every_column_and_blank_a_missing_score():
    row = S.log_row("2026-11-05T00:00:00+00:00", "NCT1", "advancement", None, None, False,
                    False, "abc")
    assert tuple(row) == S.LOG_COLUMNS and row["probability"] == "" and row["group"] == ""
    assert S.log_row("t", "N", "x", 0.123456789, S.GROUP_TOP, True, True, "s")[
        "probability"] == "0.123457"


def test_pick_takes_the_newest_unread_trials_of_a_trained_phase():
    trials = [("NCT00000001", "PHASE2"), ("NCT00000009", "PHASE2"), ("NCT00000005", "PHASE3"),
              ("NCT00000007", "PHASE2"), ("NCT00000008", ""), ("NCT00000006", "PHASE2")]
    got = S.pick_unscored(trials, {"NCT00000009"}, {"PHASE2"}, 2)
    assert got == ["NCT00000007", "NCT00000006"]
    try:
        S.pick_unscored(trials, set(), {"PHASE2"}, 0)
    except ValueError:
        return
    raise AssertionError("a pick of 0 was accepted")


def test_plain_words_read_numbers_as_a_lay_reader_would():
    assert S.per_hundred(0.587) == "59 in 100" and S.percent(0.736) == "74%"
    assert "9% smaller" in S.better_than_guess(0.09)
    assert "4% LARGER" in S.better_than_guess(-0.04)
    assert "no better" in S.better_than_guess(0.001)
    assert (S.size_words(0.09), S.size_words(-0.03), S.size_words(0.0)) == (
        "9% smaller", "3% larger", "no different")
    assert S.and_list(["a"]) == "a" and S.and_list(["a", "b"]) == "a and b"
    assert S.and_list(["a", "b", "c"]) == "a, b and c"
    assert set(S.GROUP_WORDS) == set(S.GROUPS)


def test_the_phase_track_record_skips_thin_phases():
    from trial_pos.services.modeling import brier_skill
    n = S.MIN_PHASE_TEST_TRIALS
    phases = ["P2"] * n + ["P1"] * (n - 1)
    rng = np.random.default_rng(5)
    p = rng.uniform(0.2, 0.8, len(phases))
    y = (rng.uniform(size=len(phases)) < p).astype(int)
    rec = S.phase_track_record(phases, p, np.full(len(p), 0.5), y, brier_skill)
    assert set(rec) == {"P2"} and rec["P2"][0] == n


def test_a_phase_the_tool_never_beat_is_flagged_and_a_helpful_one_is_not():
    assert S.unhelpful(-0.01) and S.unhelpful(0.004)
    assert not S.unhelpful(0.02)
