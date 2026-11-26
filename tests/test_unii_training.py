"""D-99 and D-103: which labels each target may train on. Plain asserts."""
from __future__ import annotations

from pathlib import Path

from trial_pos.services import training_design as D
from trial_pos.services.trial_features import TARGETS
from trial_pos.services.unii import FROZEN_MODELS_DIR, UNII_MODELS_DIR

BLOCK = {"records": {"file": "r.txt", "sha256": "a" * 64}}
OTHER = {"records": {"file": "r.txt", "sha256": "b" * 64}}


def test_market_trains_only_on_unii_labels_and_never_into_the_frozen_models():
    for t in D.UNII_LABEL_TARGETS:
        assert D.labels_refusal(t, None, None, UNII_MODELS_DIR, FROZEN_MODELS_DIR)
        assert D.labels_refusal(t, BLOCK, BLOCK, FROZEN_MODELS_DIR, FROZEN_MODELS_DIR)
        assert D.labels_refusal(t, BLOCK, BLOCK, Path(".") / FROZEN_MODELS_DIR,
                                FROZEN_MODELS_DIR)
        assert D.labels_refusal(t, BLOCK, BLOCK, UNII_MODELS_DIR, FROZEN_MODELS_DIR) == ""


def test_served_targets_never_train_on_a_unii_resolution():
    others = [t for t in TARGETS if t not in D.UNII_LABEL_TARGETS]
    assert others
    for t in others:
        assert D.labels_refusal(t, None, None, FROZEN_MODELS_DIR, FROZEN_MODELS_DIR) == ""
        assert D.labels_refusal(t, BLOCK, BLOCK, UNII_MODELS_DIR, FROZEN_MODELS_DIR)


def test_features_and_labels_must_share_their_unii_files():
    for t in TARGETS:
        assert D.labels_refusal(t, BLOCK, OTHER, UNII_MODELS_DIR, FROZEN_MODELS_DIR)
        assert D.labels_refusal(t, BLOCK, None, UNII_MODELS_DIR, FROZEN_MODELS_DIR)
        assert D.labels_refusal(t, None, BLOCK, UNII_MODELS_DIR, FROZEN_MODELS_DIR)
    assert D.labels_refusal("no such target", None, None, UNII_MODELS_DIR, FROZEN_MODELS_DIR)
