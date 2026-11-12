"""Tests for text_score (D-88). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from trial_pos.services import text_score as T
from trial_pos.services.modeling import auroc

ROOT = Path(__file__).resolve().parent.parent


def test_result_words_are_removed_and_other_words_kept():
    out = T.clean("Results showed a significant benefit; the trial was terminated.")
    for w in ("results", "showed", "significant", "terminated"):
        assert w not in out.split()
    for w in ("benefit", "trial"):
        assert w in out
    assert "metformin" in T.clean("Metformin")          # 'met' inside a word survives


def test_each_source_reads_its_own_prose():
    t = T.Texts("Brief", "Official", "Summary here", "Inclusion adults", "asthma", "drugx")
    assert T.document(t, T.SOURCE_SUMMARY) == "brief official summary here"
    assert T.document(t, T.SOURCE_ELIGIBILITY) == "inclusion adults"
    for w in ("brief", "summary", "inclusion", "asthma", "drugx"):
        assert w in T.document(t, T.SOURCE_ALL)
    try:
        T.document(t, "not a source")
    except ValueError:
        return
    raise AssertionError("an unknown source was accepted")


def test_folds_are_stable_and_spread():
    folds = [T.fold_of(f"sponsor {i}") for i in range(500)]
    assert set(folds) == set(range(T.TEXT_FOLDS))
    assert folds == [T.fold_of(f"sponsor {i}") for i in range(500)]


def _letters(i: int) -> str:
    """A word unique to trial i, letters only (the token pattern reads no digits)."""
    out = "uq"
    while True:
        i, r = divmod(i, 26)
        out += chr(ord("a") + r)
        if not i:
            return out


def _data(n=600, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    common = ["alpha", "beta", "gamma", "delta"]
    docs, sponsor = {}, {}
    for i in range(n):
        signal = "responder" if (y[i] and rng.random() < 0.8) or (not y[i] and rng.random() < 0.2) \
            else "other"
        # a word unique to the trial: it carries the label only for a model that saw it
        docs[f"N{i}"] = " ".join(rng.choice(common, 5)) + f" {signal} {_letters(i)}"
        sponsor[f"N{i}"] = f"sp{i % 40}"
    return {f"N{i}": int(y[i]) for i in range(n)}, docs, sponsor


def test_out_of_fold_scores_find_real_signal_but_never_a_trial_s_own_label():
    y, docs, sponsor = _data()
    ids = sorted(y)
    fit, score = ids[:450], ids[450:]
    keep = T.MIN_DOC_FREQ, T.TEXT_C
    # keep each trial's unique word and barely penalise it, so a leak would show
    T.MIN_DOC_FREQ, T.TEXT_C = 1, 1000.0
    try:
        s = T.cross_fitted(fit, score, docs, y, sponsor)
        in_sample = T._fit_predict([docs[n] for n in fit], [y[n] for n in fit],
                                   [docs[n] for n in fit])
    finally:
        T.MIN_DOC_FREQ, T.TEXT_C = keep
    assert set(s) == set(ids)
    yf = np.array([y[n] for n in fit])
    oof = auroc(np.array([s[n] for n in fit]), yf)
    held = auroc(np.array([s[n] for n in score]), np.array([y[n] for n in score]))
    leaked = auroc(in_sample, yf)
    assert 0.7 < oof < 0.9 and 0.7 < held < 0.9     # the shared word, not the unique one
    assert leaked > 0.99 and leaked > oof + 0.1      # in-sample scores would have leaked


def test_a_trial_both_fitted_and_scored_is_refused():
    y, docs, sponsor = _data(60)
    ids = sorted(y)
    try:
        T.cross_fitted(ids[:40], ids[39:], docs, y, sponsor)
    except ValueError:
        return
    raise AssertionError("an overlap was accepted")


_SNIPPET = """
import sys; sys.path.insert(0, {tests!r})
from test_text_score import _data
from trial_pos.services import text_score as T
y, docs, sponsor = _data(300, 3)
ids = sorted(y)
s = T.cross_fitted(ids[:240], ids[240:], docs, y, sponsor)
print([round(s[n], 10) for n in ids])
"""


def test_scores_are_the_same_under_every_hash_seed():
    outs = set()
    code = _SNIPPET.format(tests=str(ROOT / "tests"))
    for seed in ("0", "1", "42"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
        outs.add(subprocess.run([sys.executable, "-c", code], env=env, check=True,
                                capture_output=True, text=True).stdout)
    assert len(outs) == 1
