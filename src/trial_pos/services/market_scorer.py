"""D-169 (2026-12-20): the release-to-trial scorer. Pure; the script is audit/link_assign.py.

What it does. Every readout-looking release (the corpus and the any-filer documents) is scored
against each candidate trial with a logistic regression fitted LOCALLY (scikit-learn, no API, free)
on hand labels: the assistant's training sheet (D-167) and sheets 2 to 4. The owner (D-167): an AI
may label the training data; it never runs day to day. Its inputs are the evidence of
market_linking.evidence plus the context below, every one named in full.

The rules, fixed before any test sheet is drawn:
  THRESHOLD  the lowest probability on the grid whose out-of-fold precision on the labels (5 folds,
             grouped by release) is at least TARGET_PRECISION (the owner: false matches are worse
             than misses); none reaching it -> no assignment at all (the run says so).
  ASSIGN     a release goes to its best candidate when that candidate's probability clears the
             threshold and beats the runner-up by MARGIN; a release naming several trials by their
             own identifiers (NCT number, study code or acronym, each above the threshold) goes to
             each of them.
  EVENT      each trial takes its EARLIEST assigned release (the follow-ups D-167's labels found
             most often wrong are thereby later releases of a trial already dated).
"""
from __future__ import annotations

import math
import re
from typing import NamedTuple, Optional, Sequence

import numpy as np

from trial_pos.services import market_linking as L

TARGET_PRECISION = 0.90
THRESHOLD_GRID = tuple(round(0.30 + 0.05 * k, 2) for k in range(14))   # 0.30 .. 0.95
MARGIN = 0.20
FOLDS = 5
C_REGULARISATION = 1.0
DAY_BINS = ((-10 ** 6, -1, "released before primary completion"), (0, 60, "released 0 to 60 days after primary completion"),
            (61, 180, "released 61 to 180 days after primary completion"),
            (181, 365, "released 181 to 365 days after primary completion"),
            (366, 10 ** 6, "released over 365 days after primary completion"))
FEATURES = ("NCT number in the text", "study code in the text", "acronym in the headline", "drug name in the headline",
            "drug name only further down the text", "condition in the headline", "phase named in the headline conflicts",
            "the text cites another NCT number", "extension in one of title or headline only",
            "age group of title and headline disagree", "the headline reads as a readout",
            "the document is a quarterly results release", "the filer is not the sponsor",
            "candidate trials of the release (log of 1 plus the count)",
            "other candidates at the same evidence level (log of 1 plus the count)",
            "the trial has an earlier release at acronym level or stronger") + tuple(b[2] for b in DAY_BINS)

_COVER = re.compile(r"\b(FORM\s+8-K|FORM\s+6-K|CURRENT\s+REPORT|REPORT\s+OF\s+FOREIGN\s+PRIVATE\s+ISSUER)\b", re.IGNORECASE)
_ITEM = re.compile(r"\bItem\s+(7\.01|8\.01|2\.02)\b", re.IGNORECASE)
COVER_CHARS = 600
ITEM_TEXT_CHARS = 2000


def release_head(lead: str, full: str) -> str:
    """The text a reader meets first. An 8-K or 6-K whose opening is the form's cover (D-167 RESULT:
    AMPLIFY and ATLAS were refused for it) is read from its first Item 7.01, 8.01 or 2.02 in the
    full text; any other document, from its opening."""
    if _COVER.search((lead or "")[:COVER_CHARS]):
        m = _ITEM.search(full or "")
        if m:
            return " ".join(full[m.start():m.start() + ITEM_TEXT_CHARS].split())
    return lead or ""


def day_bin(days: int) -> int:
    for k, (a, b, _n) in enumerate(DAY_BINS):
        if a <= days <= b:
            return k
    return len(DAY_BINS) - 1


def features(e: L.Evidence, readout_head: bool, results_release: bool, other_filer: bool, n_candidates: int,
             n_same_level: int, earlier_strong: bool, days: int) -> list:
    """One pair's inputs, in FEATURES order."""
    v = [float(e.nct_full), float(bool(e.code)), float(e.acronym_head), float(e.drug_head),
         float(e.drug_full and not e.drug_head), float(bool(e.condition_head)), float(e.phase_conflict),
         float(e.other_nct), float(e.extension_mismatch), float(e.age_mismatch), float(readout_head),
         float(results_release), float(other_filer), math.log1p(max(0, n_candidates)),
         math.log1p(max(0, n_same_level)), float(earlier_strong)]
    bins = [0.0] * len(DAY_BINS)
    bins[day_bin(days)] = 1.0
    return v + bins


class Fit(NamedTuple):
    model: object
    threshold: Optional[float]
    table: tuple            # (threshold, out-of-fold precision, recall, accepted) per grid point
    n_pairs: int
    n_positive: int


def _model():
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=C_REGULARISATION, max_iter=2000, solver="lbfgs")


def group_folds(groups: Sequence[str], k: int = FOLDS) -> list:
    """Fold index per row, whole groups (releases) together, assigned by sorted group name."""
    names = sorted(set(groups))
    of = {g: i % k for i, g in enumerate(names)}
    return [of[g] for g in groups]


def out_of_fold(x: np.ndarray, y: np.ndarray, groups: Sequence[str], k: int = FOLDS) -> np.ndarray:
    folds = np.array(group_folds(groups, k))
    p = np.full(len(y), np.nan)
    for f in range(k):
        tr, te = folds != f, folds == f
        if te.sum() == 0 or len(set(y[tr])) < 2:
            continue
        m = _model().fit(x[tr], y[tr])
        p[te] = m.predict_proba(x[te])[:, 1]
    return p


def accepted(p: np.ndarray, groups: Sequence[str], strong: Sequence[bool], t: float, margin: float = MARGIN) -> np.ndarray:
    """ASSIGN applied to scored pairs: per release (group), the best pair when it clears t and beats
    the runner-up by margin; plus every pair above t whose evidence is an identifier (strong)."""
    out = np.zeros(len(p), dtype=bool)
    by = {}
    for i, g in enumerate(groups):
        by.setdefault(g, []).append(i)
    for g, idx in by.items():
        idx = [i for i in idx if p[i] == p[i]]
        if not idx:
            continue
        order = sorted(idx, key=lambda i: -p[i])
        best = order[0]
        second = p[order[1]] if len(order) > 1 else 0.0
        if p[best] >= t and p[best] - second >= margin:
            out[best] = True
        for i in order:
            if p[i] >= t and strong[i]:
                out[i] = True
    return out


def fit(x: np.ndarray, y: np.ndarray, groups: Sequence[str], strong: Sequence[bool]) -> Fit:
    """THRESHOLD by out-of-fold precision, then the model refitted on every label."""
    p = out_of_fold(x, y, groups)
    table, chosen = [], None
    for t in THRESHOLD_GRID:
        a = accepted(p, groups, strong, t)
        tp = int((a & (y == 1)).sum())
        n = int(a.sum())
        prec = tp / n if n else float("nan")
        rec = tp / int((y == 1).sum()) if (y == 1).any() else float("nan")
        table.append((t, prec, rec, n))
        if chosen is None and n and prec >= TARGET_PRECISION:
            chosen = t
    model = _model().fit(x, y) if len(set(y)) == 2 else None
    return Fit(model, chosen, tuple(table), len(y), int((y == 1).sum()))


def coefficients(f: Fit) -> list:
    """(feature, coefficient) sorted by size: what the fitted scorer leans on."""
    if f.model is None:
        return []
    return sorted(zip(FEATURES, f.model.coef_[0].tolist()), key=lambda kv: -abs(kv[1]))


def earliest_events(assigned: Sequence[tuple]) -> dict:
    """EVENT: (nct, filed date, url, ...) rows -> {nct: the earliest row}; ties by url."""
    out = {}
    for row in sorted(assigned, key=lambda r: (r[1], r[2])):
        out.setdefault(row[0], row)
    return out
