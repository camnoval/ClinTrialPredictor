"""The registration-text score for the D-88 screen. The models so far read the registry's prose
only as counts and flags (eligibility length, biomarker named, title words). This turns the
prose itself into ONE number per trial: a word-weight model (TF-IDF, L2 logistic) trained
on the label, whose score the main model then reads as a feature.

Two guards keep it honest:
  - CROSS-FITTED: a trial's score never comes from a text model that saw its own label.
    Fitting trials get out-of-fold scores (folds by lead sponsor, a stable hash, so the same
    under every hash seed); scored trials get the score of a model fitted on all fitting
    trials;
  - RESULT WORDS OUT: a summary can be edited after a trial ends; words that report an
    outcome ('results', 'showed', 'terminated', ...) are removed before fitting, and only
    letter tokens are read (no NCT ids, doses or dates).
"""
from __future__ import annotations

import hashlib
import re
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

# Which prose each candidate reads (the screen judges each on its own).
SOURCE_SUMMARY = "titles_and_summary"
SOURCE_ELIGIBILITY = "eligibility"
SOURCE_ALL = "all_registration_text"
SOURCES = (SOURCE_SUMMARY, SOURCE_ELIGIBILITY, SOURCE_ALL)

TEXT_FOLDS = 5
MIN_DOC_FREQ = 5                  # a word in fewer training documents is noise
MAX_WORDS = 50_000
NGRAMS = (1, 2)
TEXT_C = 1.0                      # L2 strength of the word-weight model
TEXT_MAX_ITER = 2000
TOKEN_PATTERN = r"(?u)\b[a-z][a-z]+\b"
RESULT_WORDS = frozenset({
    "result", "results", "resulted", "showed", "shown", "demonstrated", "demonstrate",
    "significant", "significantly", "terminated", "termination", "stopped", "withdrawn",
    "failed", "futility", "succeeded", "positive", "negative", "achieved", "met",
    "approved", "approval", "completed", "concluded", "conclusion", "conclusions",
})
_RESULT = re.compile(r"(?<![a-z])(" + "|".join(sorted(RESULT_WORDS)) + r")(?![a-z])")


class Texts(NamedTuple):
    brief_title: str
    official_title: str
    summary: str
    criteria: str
    conditions: str               # condition MeSH terms, space-joined
    interventions: str            # intervention names, space-joined


def clean(text) -> str:
    """Lower-cased, result words removed."""
    return _RESULT.sub(" ", str(text or "").casefold())


def document(t: Texts, source: str) -> str:
    if source == SOURCE_SUMMARY:
        parts = (t.brief_title, t.official_title, t.summary)
    elif source == SOURCE_ELIGIBILITY:
        parts = (t.criteria,)
    elif source == SOURCE_ALL:
        parts = t
    else:
        raise ValueError(f"{source!r} is not a text source")
    return clean(" ".join(str(p or "") for p in parts))


def fold_of(sponsor: str, n_folds: int = TEXT_FOLDS) -> int:
    """A stable fold for a lead sponsor: the same on every machine and under every hash seed
    (Python's hash() is salted per process)."""
    h = hashlib.sha256(str(sponsor or "").encode("utf-8")).hexdigest()
    return int(h, 16) % n_folds


def _model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    return make_pipeline(
        TfidfVectorizer(token_pattern=TOKEN_PATTERN, ngram_range=NGRAMS,
                        min_df=MIN_DOC_FREQ, max_features=MAX_WORDS, sublinear_tf=True,
                        lowercase=False, dtype=np.float64),
        LogisticRegression(C=TEXT_C, max_iter=TEXT_MAX_ITER))


def _fit_predict(docs_fit: Sequence[str], y_fit: Sequence[int],
                 docs_score: Sequence[str]) -> np.ndarray:
    y_fit = np.asarray(y_fit, int)
    if len(set(y_fit.tolist())) < 2:
        return np.full(len(docs_score), float(y_fit.mean()) if len(y_fit) else np.nan)
    m = _model().fit(list(docs_fit), y_fit)
    return m.predict_proba(list(docs_score))[:, 1]


def cross_fitted(fit_ids: Sequence[str], score_ids: Sequence[str], docs: Mapping[str, str],
                 y: Mapping[str, int], sponsor: Mapping[str, str],
                 n_folds: int = TEXT_FOLDS) -> dict:
    """{nct_id: text score}. Fitting trials: out-of-fold (their own sponsor's fold held out).
    Scored trials: a model fitted on every fitting trial. A scored trial that is also a
    fitting trial raises: its score would have seen its label."""
    fit_ids, score_ids = list(fit_ids), list(score_ids)
    if set(fit_ids) & set(score_ids):
        raise ValueError("a trial is both fitted and scored")
    out = {}
    folds = {n: fold_of(sponsor.get(n, ""), n_folds) for n in fit_ids}
    for k in range(n_folds):
        held = [n for n in fit_ids if folds[n] == k]
        rest = [n for n in fit_ids if folds[n] != k]
        if not held:
            continue
        if not rest:
            raise ValueError("one fold holds every fitting trial: no out-of-fold score")
        for n, p in zip(held, _fit_predict([docs[r] for r in rest], [y[r] for r in rest],
                                           [docs[h] for h in held])):
            out[n] = float(p)
    if score_ids:
        for n, p in zip(score_ids, _fit_predict([docs[r] for r in fit_ids],
                                                [y[r] for r in fit_ids],
                                                [docs[s] for s in score_ids])):
            out[n] = float(p)
    return out


def fit_model(docs: Sequence[str], y: Sequence[int]):
    """The word-weight model fitted on every given trial: what a served model keeps to score
    a new trial's text (D-89)."""
    y = np.asarray(y, int)
    if len(set(y.tolist())) < 2:
        raise ValueError("a text model needs both outcomes")
    return _model().fit(list(docs), y)


def score_name(source: str) -> str:
    return f"text_score_{source}"


def joined(values: Optional[Iterable[str]]) -> str:
    return " ".join(sorted({str(v) for v in (values or ()) if v}))
