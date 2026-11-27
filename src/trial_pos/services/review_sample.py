"""D-106 (pre-registered 2026-11-16): a random review sample of the rebuilt market labels, and
its scoring. Pure; `audit/draw_review_sample.py` writes the sheet and
`audit/score_review_sample.py` scores it.

The question asked of every row: is every tested agent matched to the right drug? (Approval
itself is not asked: D-25 found it needs a lookup.) An optional second column takes 'the label
looks wrong', only when the reviewer already knows.

Design, fixed before any row is read:
  - strata: how the trial's drugs were found (label_comparison.ROUTES), equal allocation;
  - order: within a stratum, by SHA-256 of seed and trial id (no dependence on Python's random
    module or hash seed); strata interleaved, so every prefix of the sheet is itself a
    stratified random sample;
  - stopping: only at a STOP_POINT, chosen by time spent, never by what has been found;
  - scoring: per stratum, the wrong share of rows answered right or wrong, with a Wilson
    interval; overall, the strata weighted by their share of the population, with a normal
    interval. Unsure rows are counted and left out of the rates.
"""
from __future__ import annotations

import hashlib
import math
from statistics import NormalDist
from typing import Iterable

REVIEW_SEED = 20261116                    # the session date; a different seed is a new sample
STOP_POINTS = (200, 400)                  # D-106, the owner's: 200, or 400 if it is quick
CONFIDENCE = 0.95
Z = NormalDist().inv_cdf(1 - (1 - CONFIDENCE) / 2)
ANSWER_RIGHT, ANSWER_WRONG, ANSWER_UNSURE = "y", "n", "?"
ANSWERS = (ANSWER_RIGHT, ANSWER_WRONG, ANSWER_UNSURE)


def order_key(seed: int, trial: str) -> str:
    return hashlib.sha256(f"{seed}:{trial}".encode("utf-8")).hexdigest()


def draw_order(trials_by_stratum: dict, n_total: int, strata: Iterable[str],
               seed: int = REVIEW_SEED) -> list:
    """[(stratum, trial)] of length min(n_total, population): strata taken in turn (the
    `strata` order), each in its own hash order. A stratum that runs out is skipped, so the
    others fill the rest (reported by the caller)."""
    queues = {s: sorted(trials_by_stratum.get(s, ()), key=lambda t: order_key(seed, t))
              for s in strata}
    out, pos = [], {s: 0 for s in queues}
    while len(out) < n_total and any(pos[s] < len(queues[s]) for s in queues):
        for s in queues:
            if len(out) >= n_total:
                break
            if pos[s] < len(queues[s]):
                out.append((s, queues[s][pos[s]]))
                pos[s] += 1
    return out


def reviewed_prefix(answers: list, stop_points: Iterable[int] = STOP_POINTS) -> int:
    """`answers` in sheet order ('' for not reviewed). The reviewed rows must be a prefix with
    no gap, ending at a stop point (or at the end of a shorter sheet). Returns its length."""
    a = [x.strip().lower() for x in answers]
    bad = [x for x in a if x and x not in ANSWERS]
    if bad:
        raise ValueError(f"answers must be one of {ANSWERS} or blank; found {sorted(set(bad))}")
    n = next((i for i, x in enumerate(a) if not x), len(a))
    if any(a[n:]):
        raise ValueError(f"row {n + 1} is blank but later rows are answered: review in sheet "
                         "order, without gaps (D-106)")
    if n not in tuple(stop_points) and n != len(a):
        raise ValueError(f"{n} rows reviewed; D-106 stops only at {tuple(stop_points)} or at "
                         "the end of the sheet")
    return n


def wilson(k: int, n: int, z: float = Z) -> tuple:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    # Exact at the ends: rounding would leave a lower bound like 3e-17 at k = 0.
    return (0.0 if k == 0 else max(0.0, c - h), 1.0 if k == n else min(1.0, c + h))


def score(rows: Iterable[tuple], population: dict, z: float = Z) -> dict:
    """rows: (stratum, answer) of the reviewed prefix. population: {stratum: trials in the
    population}. -> {'strata': {s: {...}}, 'overall': {...}}."""
    per = {s: {"rows": 0, "right": 0, "wrong": 0, "unsure": 0} for s in population}
    for s, a in rows:
        if s not in per:
            raise ValueError(f"stratum {s!r} is not in the population")
        per[s]["rows"] += 1
        per[s][{ANSWER_RIGHT: "right", ANSWER_WRONG: "wrong",
                 ANSWER_UNSURE: "unsure"}[a.strip().lower()]] += 1
    total = sum(population.values())
    est, var = 0.0, 0.0
    for s, c in per.items():
        n = c["right"] + c["wrong"]
        c["wrong_share"] = c["wrong"] / n if n else math.nan
        c["interval"] = wilson(c["wrong"], n, z)
        w = population[s] / total if total else math.nan
        c["weight"] = w
        if n:
            p = c["wrong_share"]
            est += w * p
            var += w * w * p * (1 - p) / n
    # The overall share needs every populated stratum answered at least once.
    complete = all(per[s]["right"] + per[s]["wrong"] for s in per if population[s])
    half = z * math.sqrt(var)
    return {"strata": per,
            "overall": {"wrong_share": est if complete else math.nan,
                        "interval": ((max(0.0, est - half), min(1.0, est + half))
                                     if complete else (math.nan, math.nan))}}


def apply_answers(rows: list, answers: dict, answer_col: str, extra_cols: tuple,
                  default: str, overwrite: bool = False) -> int:
    """Write a reviewer's answers into sheet rows in place. `answers`: {row number: (trial,
    answer, {column: value})}; every row not listed gets `default`. Stops if a listed row's
    trial differs from the sheet's, an answer is not in ANSWERS, or a row is already
    answered and `overwrite` is off. Returns the rows written."""
    by_row = {int(r["row"]): r for r in rows}
    for n, (trial, ans, _extra) in answers.items():
        if n not in by_row or by_row[n]["nct_id"] != trial:
            raise ValueError(f"row {n}: expected {trial}, sheet has "
                             f"{by_row.get(n, {}).get('nct_id')}")
        if ans not in ANSWERS:
            raise ValueError(f"row {n}: answer {ans!r} not in {ANSWERS}")
    if default not in ANSWERS:
        raise ValueError(f"default {default!r} not in {ANSWERS}")
    if not overwrite and any((r.get(answer_col) or "").strip() for r in rows):
        raise ValueError("the sheet already holds answers: pass overwrite to replace them")
    for r in rows:
        ans, extra = default, {}
        if int(r["row"]) in answers:
            _t, ans, extra = answers[int(r["row"])]
        r[answer_col] = ans
        for c in extra_cols:
            r[c] = extra.get(c, "")
    return len(rows)


def edited_labels(rows: list, labels: dict, label_col: str) -> list:
    """[(row, sheet value, labels-file value)] where the sheet's label column no longer matches
    the labels file the sample was drawn from. The score never reads it; the report must not
    print an edited value as the label."""
    out = []
    for r in rows:
        want = labels.get(r["nct_id"], "")
        if (r.get(label_col) or "").strip() != (want or "").strip():
            out.append((int(r["row"]), (r.get(label_col) or "").strip(), want))
    return out


CARRY_NEW = "new in this draw: review"
CARRY_MATCH_CHANGED = "matches changed since the last review: review"
CARRY_LABEL_CHANGED = "re-check the label mark: the label is now {now} (was {was})"


def carry_answers(new_rows: list, old_rows: list, answer_col: str, mark_col: str,
                  note_col: str, same_cols: tuple, label_col: str) -> list:
    """Carry a reviewed sheet's answers into a fresh draw of the same seed. A trial is carried
    when it was reviewed and every `same_cols` value is unchanged; its label mark is kept, but
    flagged when the label moved. New or changed trials are left blank with a note, so the
    scorer refuses the sheet until a person answers them. -> [(row, reason)] to look at."""
    if any((r.get(answer_col) or "").strip() for r in new_rows):
        raise ValueError("the new sheet already holds answers")
    old = {r["nct_id"]: r for r in old_rows}
    todo = []
    for r in new_rows:
        o = old.get(r["nct_id"])
        if o is None:
            r[note_col] = CARRY_NEW
            todo.append((int(r["row"]), CARRY_NEW))
            continue
        if any((r.get(c) or "") != (o.get(c) or "") for c in same_cols):
            r[note_col] = CARRY_MATCH_CHANGED
            todo.append((int(r["row"]), CARRY_MATCH_CHANGED))
            continue
        r[answer_col] = o.get(answer_col, "")
        r[mark_col] = o.get(mark_col, "")
        r[note_col] = o.get(note_col, "")
        was, now = (o.get(label_col) or "").strip(), (r.get(label_col) or "").strip()
        if (r[mark_col] or "").strip() and was != now:
            why = CARRY_LABEL_CHANGED.format(now=now, was=was)
            r[note_col] = (why + "; " + r[note_col]).strip("; ")
            todo.append((int(r["row"]), why))
    return todo
