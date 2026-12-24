"""D-204 (2026-12-23): part (1) of D-203, the population mismatch, rules fixed before any refit or label.

The frozen registration-only endpoint met model learned from trials with a POSTED endpoint analysis; most
of the trades (362 of 621) had none, and their outcome is the company's release (D-184's labels). This
service holds the rules that test whether a model taught on trials like the traded ones ranks the traded
outcomes better than the frozen one. Outcomes only: nothing here reads a price or a return.

- Forward only (D-59): a release outcome trains only if it was released before TRAIN_BEFORE; the test is
  the 2017 to 2025 traded events decided met or missed, scored once.
- Two candidates: C1 refits the frozen recipe on the posted training side weighted toward event-like
  trials (a classifier of being on the history sheets, features only: no release outcome is used); C2
  refits it with the pre-2017 release outcomes added (the release outcome taking precedence). A
  recalibration alone is not a candidate: a monotone map of the prediction cannot reorder trials within a
  phase, and S11 trades the order.
- The choice on the training side (D-113): company-grouped folds over the pre-2017 release outcomes; the
  better candidate by separation goes on only if it beats the frozen recipe refitted in the same folds
  and its AUROC is not lower.
- The bar: ADOPTED if the paired separation gain's one-sided 95% lower bound, resampling companies, is
  above 0 and the AUROC gain is not negative.
"""
from __future__ import annotations

import hashlib
from datetime import date
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from trial_pos.services import modeling as M
from trial_pos.services import rolling_origin as RO

TRAIN_BEFORE = date(2017, 1, 1)        # D-59's boundary, applied to the release's own date
FOLDS = 5                              # the training-side choice: company-grouped folds
FOLD_SEED = "d204"
BOOT_REPS = 10_000
BOOT_SEED = 20261223
LOWER_Q = 0.05                         # one-sided 95% (D-181's level for this kind of reading)
CLIP_Q = 0.99                          # event-likeness weights clipped at this quantile (a few trials must not carry the fit)
P_FLOOR = 1e-6
MET, MISSED, UNCLEAR = "met", "missed", "unclear"
C0 = "frozen recipe"
C1 = "reweighted toward event-like trials"
C2 = "release outcomes added"
CANDIDATES = (C1, C2)                  # their order breaks a tie
ADOPTED, NOT_ADOPTED, NOT_SCORED = "ADOPTED", "NOT ADOPTED", "NOT SCORED (no candidate passed the training side)"


def decided(outcome: str) -> Optional[int]:
    """met 1, missed 0, unclear None; anything else is refused (an answer the rules do not allow)."""
    o = (outcome or "").strip().lower()
    if o == MET:
        return 1
    if o == MISSED:
        return 0
    if o == UNCLEAR:
        return None
    raise ValueError(f"outcome {outcome!r} is not met, missed or unclear")


def parse_day(s: str) -> Optional[date]:
    try:
        return date.fromisoformat((s or "").strip()[:10])
    except ValueError:
        return None


class Outcome(NamedTuple):
    outcome: str
    day: Optional[date]
    key: str


def first_yes(rows: Sequence[Mapping], link_col: str, outcome_col: str) -> tuple:
    """-> ({nct_id: Outcome of its first yes in queue order}, problems). Rows are taken in queue order
    (trial_in_order, queue_position, row; a sheet without queues is one row per trial). A problem: a row
    answered after the trial's first yes, an answer that is not yes or no, or a queue's earlier row left
    blank before an answered one."""
    def num(r, k):
        try:
            return int(r.get(k) or 0)
        except ValueError:
            return 0
    order = sorted(rows, key=lambda r: (num(r, "trial_in_order"), r["nct_id"], num(r, "queue_position"), num(r, "row")))
    out, problems, blank_seen = {}, [], set()
    for r in order:
        n, a = r["nct_id"], (r.get(link_col) or "").strip().lower()
        if a == "":
            blank_seen.add(n)
            continue
        if a not in ("yes", "no"):
            problems.append((r.get("key", ""), f"link answer {a!r}"))
            continue
        if n in out:
            problems.append((r.get("key", ""), "answered after the trial's first yes"))
            continue
        if n in blank_seen:
            problems.append((r.get("key", ""), "answered after a blank row of the same queue"))
            continue
        if a == "yes":
            decided(r.get(outcome_col) or "")          # refuses an outcome the rules do not allow
            out[n] = Outcome((r.get(outcome_col) or "").strip().lower(), parse_day(r.get("release_date") or r.get("filed")),
                             r.get("key", ""))
    return out, problems


def training_outcomes(outcomes: Mapping[str, Outcome], before: date = TRAIN_BEFORE) -> dict:
    """{nct_id: 1 or 0} for release outcomes decided met or missed and released before `before`."""
    res = {}
    for n, o in outcomes.items():
        y = decided(o.outcome)
        if y is not None and o.day is not None and o.day < before:
            res[n] = y
    return res


def event_weights(p: Sequence[float], clip_q: float = CLIP_Q) -> np.ndarray:
    """Odds of event-likeness p / (1 - p), clipped at the clip_q quantile, scaled to mean 1."""
    p = np.clip(np.asarray(p, dtype=float), P_FLOOR, 1 - P_FLOOR)
    w = p / (1 - p)
    w = np.minimum(w, np.quantile(w, clip_q, method="lower"))    # an observed value: interpolation lets one outlier through
    return w / w.mean()


def _h(seed: str, g: str) -> str:
    return hashlib.sha256(f"{seed}|{g}".encode("utf-8")).hexdigest()


def company_folds(ids: Sequence[str], group: Mapping[str, str], k: int = FOLDS, seed: str = FOLD_SEED) -> dict:
    """{id: fold} with every company in one fold: companies largest first (ties by a seeded hash), each to
    the fold holding fewest trials so far (ties to the lowest fold). An id without a company is its own."""
    of = {n: (group.get(n) or f"trial:{n}") for n in ids}
    size = {}
    for g in of.values():
        size[g] = size.get(g, 0) + 1
    fill, fold_of = [0] * k, {}
    for g in sorted(size, key=lambda g: (-size[g], _h(seed, g))):
        f = min(range(k), key=lambda i: (fill[i], i))
        fold_of[g] = f
        fill[f] += size[g]
    return {n: fold_of[of[n]] for n in ids}


def books(raw, pr, y, ids) -> tuple:
    """(S11 separation against the phase rate, AUROC) on one set."""
    raw, pr, y = (np.asarray(a, dtype=float) for a in (raw, pr, y))
    if len(y) == 0 or len(set(y.tolist())) < 2:
        return float("nan"), float("nan")
    return RO.separation(raw, pr, y, list(ids)), M.auroc(raw, y)


class Gain(NamedTuple):
    n: int
    companies: int
    sep_a: float
    sep_b: float
    gain: float
    lower: float
    auc_a: float
    auc_b: float
    auc_gain: float
    auc_lower: float


def paired_gain(raw_a, raw_b, pr, y, ids, groups, reps: int = BOOT_REPS, seed: int = BOOT_SEED,
                q: float = LOWER_Q) -> Gain:
    """Model b against model a on the same events: the separation and AUROC gains, with lower bounds at
    quantile q from resampling COMPANIES with replacement (each keeps all its events)."""
    raw_a, raw_b, pr, y = (np.asarray(a, dtype=float) for a in (raw_a, raw_b, pr, y))
    ids, groups = list(ids), list(groups)
    sa, aa = books(raw_a, pr, y, ids)
    sb, ab = books(raw_b, pr, y, ids)
    comp = sorted(set(groups))
    members = {g: [i for i, h in enumerate(groups) if h == g] for g in comp}
    rng = np.random.default_rng(seed)
    gs, ga = [], []
    for _ in range(reps):
        pick = rng.integers(0, len(comp), len(comp))
        i = np.array([j for c in pick for j in members[comp[c]]], dtype=int)
        bid = [f"{ids[j]}#{k}" for k, j in enumerate(i)]
        s1, a1 = books(raw_a[i], pr[i], y[i], bid)
        s2, a2 = books(raw_b[i], pr[i], y[i], bid)
        if s1 == s1 and s2 == s2:
            gs.append(s2 - s1)
            ga.append(a2 - a1)
    lo = float(np.quantile(gs, q)) if gs else float("nan")
    alo = float(np.quantile(ga, q)) if ga else float("nan")
    return Gain(len(y), len(comp), sa, sb, sb - sa, lo, aa, ab, ab - aa, alo)


def choose(cv: Mapping[str, tuple]) -> Optional[str]:
    """The training side's choice: the candidate with the higher separation (ties in CANDIDATES order),
    if its separation is above the frozen recipe's and its AUROC not below; else None."""
    best = None
    for c in CANDIDATES:
        s = cv[c][0]
        if s == s and (best is None or s > cv[best][0]):
            best = c
    if best is None:
        return None
    s0, a0 = cv[C0]
    s, a = cv[best]
    return best if (s > s0 and a >= a0) else None


def verdict(g: Gain) -> str:
    return ADOPTED if (g.lower > 0 and g.auc_gain >= 0) else NOT_ADOPTED


def overlap(train_ids: Iterable[str], test_ids: Iterable[str]) -> list:
    """Test events that sit on the training side (the run stops on any)."""
    return sorted(set(train_ids) & set(test_ids))
