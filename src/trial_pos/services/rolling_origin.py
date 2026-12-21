"""D-186 (2026-12-20): step 2 of D-181's plan, rolling-origin predictions for readouts of 2008 to 2016.

For each origin year Y the frozen registration-only endpoint met model (its family, its 86 features,
no reselection, no recalibration) is refitted on the trials whose outcome was known before 1 January Y
(training_side.split_sides at that boundary), and it scores (a) its EVALUATION set, the labelled trials
whose outcome became known during Y, and (b) every trial whose primary completion falls in Y (the
backtest's candidates), none of them in its training set. The 2017 origin must reproduce the frozen
fit's test predictions exactly, or nothing runs.

What an origin's events are worth: a backtest needs events in proportion to 1 / ceiling^2 (the sample
size formula; D-186), and the ceiling is the jump times the S11 books' separation, the long book's met
rate above the phase rate minus the short book's. So one event of origin Y carries
(separation_Y / separation_2017)^2 of a 2017 event: its WORTH. Rule fixed before any origin is fitted:
a ratio of 0.8 or more counts nearly in full (worth 0.64 or more); 0.5 or less counts a quarter or less.
"""
from __future__ import annotations

import hashlib
from datetime import date
from typing import Iterable, Mapping, Optional, Sequence

import numpy as np

from trial_pos.services import market_size as MS
from trial_pos.services import market_trading as T

ORIGINS = tuple(range(2008, 2018))     # 2008 to 2016 for the backtest; 2017 the reproduction
REFERENCE_ORIGIN = 2017
MIN_TRAIN = 500                        # fewer training trials: the origin is not fitted (said, not guessed)
MIN_EVAL = 100                         # fewer evaluation trials: its separation is not read
FULL_RATIO = 0.8                       # separation ratio for "nearly in full"
QUARTER_RATIO = 0.5                    # and for "a quarter or less"
BOOT_REPS = 1000
BOOT_SEED = 20261220
BOOT_LEVEL = 0.90
SPLIT = "S11"
FULL, PARTIAL, QUARTER, UNREAD = "nearly in full", "partly", "a quarter or less", "not readable"


def boundary(year: int) -> date:
    return date(year, 1, 1)


def in_year(d: Optional[date], year: int) -> bool:
    return d is not None and boundary(year) <= d < boundary(year + 1)


def known_in_year(known: Mapping, year: int, exclude: Iterable = ()) -> list:
    """Labelled ids whose outcome became known during `year`, sorted, never one of `exclude`."""
    skip = set(exclude)
    return sorted(n for n, k in known.items() if in_year(k, year) and n not in skip)


def separation(raw: Sequence[float], phase_rate: Sequence[float], met: Sequence[float], ids: Sequence[str],
               split: str = SPLIT) -> float:
    """The S11 books' separation on one set: the ceiling per unit jump (market_size.split_ceiling_vs_phase
    with jump 1), books formed by the same rule weights as the trade (rank fractions of raw minus phase)."""
    raw, pr, met = (np.asarray(a, dtype=float) for a in (raw, phase_rate, met))
    if len(raw) == 0:
        return float("nan")
    sp = next(s for s in T.SPLITS if s.key == split)
    q = T.rank_fractions(raw - pr, list(ids))
    wl, ws = (T.rule_weights(r, q, raw, raw - pr) for r in (sp.long, sp.short))
    return MS.split_ceiling_vs_phase(False, wl, ws, met, pr, 1.0)


def separation_interval(raw, phase_rate, met, ids, reps: int = BOOT_REPS, seed: int = BOOT_SEED,
                        level: float = BOOT_LEVEL) -> tuple:
    """Percentile interval of the separation over trials resampled with replacement (a fixed seed)."""
    raw, pr, met = (np.asarray(a, dtype=float) for a in (raw, phase_rate, met))
    ids = list(ids)
    n = len(raw)
    if n < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(reps):
        i = rng.integers(0, n, n)
        out.append(separation(raw[i], pr[i], met[i], [f"{ids[j]}#{k}" for k, j in enumerate(i)]))
    out = np.array([v for v in out if v == v])
    if len(out) == 0:
        return float("nan"), float("nan")
    a = (1 - level) / 2
    return float(np.quantile(out, a)), float(np.quantile(out, 1 - a))


def worth(ratio: float) -> float:
    return ratio * ratio if ratio == ratio else float("nan")


def verdict(ratio: float) -> str:
    if ratio != ratio:
        return UNREAD
    if ratio >= FULL_RATIO:
        return FULL
    if ratio <= QUARTER_RATIO:
        return QUARTER
    return PARTIAL


def predictions_digest(rows: Iterable[Mapping]) -> str:
    """SHA-256 of (nct_id, origin, raw, phase rate) in id order: the predictions' fingerprint, written
    before any price is joined."""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda x: (x["nct_id"], int(x["origin"]))):
        h.update(f"{r['nct_id']}|{r['origin']}|{float(r['raw']):.12f}|{float(r['phase_rate']):.12f}\n".encode())
    return h.hexdigest()
