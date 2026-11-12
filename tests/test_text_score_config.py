"""Tests for D-89's configuration: the served text score and its fitted model."""
from __future__ import annotations

from trial_pos.services import text_score as T
from trial_pos.services import training_design as D
from trial_pos.services.trial_features import TARGETS


def test_every_configured_text_source_exists_for_a_real_target():
    for target, source in D.TEXT_SCORE_SOURCE.items():
        assert target in TARGETS and source in T.SOURCES


def test_each_target_s_attempt_number_is_positive():
    assert set(D.TEST_SIDE_ATTEMPT) == set(TARGETS)
    assert all(v >= 1 for v in D.TEST_SIDE_ATTEMPT.values())


def test_the_served_text_model_needs_both_outcomes_and_scores_new_text():
    try:
        T.fit_model(["alpha beta"] * 10, [1] * 10)
    except ValueError:
        pass
    else:
        raise AssertionError("a one-outcome text model was accepted")
    docs = [f"word{'a' * (i % 3)} common shared text" for i in range(40)]
    m = T.fit_model([d.replace("worda", "good") for d in docs], [i % 3 == 1 for i in range(40)])
    p = m.predict_proba(["good common shared text"])[:, 1]
    assert 0.0 < float(p[0]) < 1.0
