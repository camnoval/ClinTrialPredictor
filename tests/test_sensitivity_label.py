"""Tests for D-73's sensitivity labels (training_design.sensitivity_label)."""
from __future__ import annotations

from trial_pos.services import training_design as D
from trial_pos.services.advancement_label import DISEASE_EXACT, DISEASE_FAMILY
from trial_pos.services.trial_features import (
    TARGET_ADVANCEMENT, TARGET_ENDPOINT_MET, TARGET_MARKET,
)


def test_market_reruns_at_its_sensitivity_window_not_the_headline():
    w, rule = D.sensitivity_label(TARGET_MARKET)
    assert (w, rule) == (D.MARKET_SENSITIVITY_WINDOW_YEARS, None)
    assert w != D.MARKET_HEADLINE_WINDOW_YEARS


def test_advancement_reruns_with_the_family_rule_at_the_headline_window():
    w, rule = D.sensitivity_label(TARGET_ADVANCEMENT)
    assert (w, rule) == (D.ADVANCEMENT_HEADLINE_WINDOW_YEARS, DISEASE_FAMILY)
    assert rule != DISEASE_EXACT


def test_endpoint_met_has_no_separate_sensitivity_run():
    try:
        D.sensitivity_label(TARGET_ENDPOINT_MET)
    except ValueError:
        return
    raise AssertionError("endpoint met was given a D-73 sensitivity")


def test_the_sensitivity_never_writes_into_the_served_model_folder():
    assert D.SENSITIVITY_SUFFIX and "/" not in D.SENSITIVITY_SUFFIX
    assert "\\\\" not in D.SENSITIVITY_SUFFIX
