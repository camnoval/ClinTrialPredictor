"""D-182 (2026-12-20): step 1 of D-181's plan, the readout jump on clean links. Pure logic for the
verification sheet; the scripts are audit/build_verify_sheet.py (this delivery) and the reading
(next delivery, its rules fixed in D-182 before any label exists).

The sheet holds every priced phase 2 or later event of D-180's run at a company under $10 billion or
of unknown size (over $10 billion is out: a readout does not move it, D-180 RESULT). Each row shows
the trial's registration beside the release's opening and the sentences in it that speak of an
endpoint, and asks two questions: is this release the trial's first main-result announcement, and
what does it say of the primary endpoint. The sheet is BLIND: no return, price, prediction, ticker,
size or registry label is on it. Rows are ordered by a hash of the pair, never by date or company.

Who answers (D-182, the owner): the assistant labels every row, once, from the release's text only;
the owner then answers a blind spot check of SPOT_N rows drawn by a seed taken from the SHA-256 of
the assistant's finished answers (so the draw cannot be known while labelling). The assistant's
labels stand only if the owner agrees on at least SPOT_MIN_AGREE of them; otherwise the owner labels
the rest. The release's stated outcome is used beside the registry's only if the two agree on at
least OUTCOME_MIN_AGREE of the events that carry both.
"""
from __future__ import annotations

import hashlib
import random
import re
from statistics import NormalDist
from typing import Iterable, Mapping, Optional, Sequence

SHEET_FILE = "verify_sheet.csv"
SHEET_META = "verify_sheet.json"
Q_LINK = "is this release this trial's first main-result announcement? (yes/no)"
Q_OUTCOME = "what does it say of the primary endpoint? (met/missed/unclear)"
YES, NO = "yes", "no"
MET, MISSED, UNCLEAR = "met", "missed", "unclear"
LINK_ANSWERS = (YES, NO)
OUTCOME_ANSWERS = (MET, MISSED, UNCLEAR)
CONFLICT = "conflict"

OPENING_CHARS = 700        # the release's opening shown on the sheet (about a headline and a paragraph)
SENTENCE_CHARS = 320       # one endpoint sentence, trimmed
MAX_SENTENCES = 3          # endpoint sentences shown beyond the opening
SPOT_N = 50                # the owner's blind spot check
SPOT_MIN_AGREE = 47        # 94%: the assistant's labels stand at 47 of 50 or better
SPOT_MIN_FINAL = 45        # D-184: 45 of 50 final agreements after adjudication
OUTCOME_MIN_AGREE = 0.90   # the release's stated outcome against the registry's label
WRONG_LINK_SHARE = 0.5     # rejected links' jump at half the clean jump or more: wrong links carry signal
VERDICT_LEVEL = 0.95       # D-181: one-sided 95% for the trading test
POWER = 0.80
REG_MET, REG_NOT_MET = "met", "not met"     # services/market_reaction's registry label groups

# words that mark a sentence as speaking of a trial's result (shown, never scored)
_RESULT = re.compile(
    r"primary (?:efficacy )?(?:end ?point|outcome|objective|analysis)|end ?points?\b|\bmet\b|did not meet|"
    r"failed to|top-?line|statistically significant|p ?[<=] ?0?\.\d|did not achieve|achieved", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")


def pair_key(nct_id: str, url: str) -> str:
    """The row's order key: SHA-256 of the pair, so the order follows neither date nor company."""
    return hashlib.sha256(f"{nct_id}|{url}".encode("utf-8")).hexdigest()


def squeeze(text: str) -> str:
    return " ".join((text or "").split())


def opening(head: str, chars: int = OPENING_CHARS) -> str:
    return squeeze(head)[:chars]


def result_sentences(full: str, shown: str, limit: int = MAX_SENTENCES,
                     chars: int = SENTENCE_CHARS) -> tuple:
    """The first `limit` sentences of the full text that speak of a result and are not already in
    the opening shown, each trimmed to `chars`, in document order."""
    seen, out = squeeze(shown), []
    for s in _SENTENCE.split(squeeze(full)):
        if len(out) >= limit:
            break
        if _RESULT.search(s) and s[:80] not in seen:
            out.append(s[:chars])
    return tuple(out)


def nct_named(text: str, nct_id: str) -> bool:
    """Does the document name the trial's NCT number (spaces and case ignored)?"""
    return nct_id.upper() in re.sub(r"\s+", "", (text or "").upper())


def normalise(answer: str, allowed: Sequence[str]) -> Optional[str]:
    """A sheet answer -> one of `allowed`, or None (blank or anything else: fail closed)."""
    a = (answer or "").strip().lower()
    return a if a in allowed else None


def earlier_answers(rows: Iterable[tuple]) -> dict:
    """(source, nct_id, url, answer) rows of earlier sheets -> {(nct_id, url): (answer, sources)}.
    Only yes/no answers count; two sources that disagree give CONFLICT (never pre-filled)."""
    out: dict = {}
    for source, nct, url, answer in rows:
        a = normalise(answer, LINK_ANSWERS)
        if a is None:
            continue
        k = (nct, url)
        if k not in out:
            out[k] = (a, (source,))
        else:
            prev, srcs = out[k]
            out[k] = (prev if prev == a else CONFLICT, tuple(sorted(set(srcs) | {source})))
    return out


def answers_digest(rows: Sequence[Mapping]) -> str:
    """SHA-256 of the finished answers (key, link answer, outcome answer), in key order: the seed of
    the spot check, unknowable until every answer is written."""
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda x: x["key"]):
        h.update(f"{r['key']}|{(r.get(Q_LINK) or '').strip().lower()}|"
                 f"{(r.get(Q_OUTCOME) or '').strip().lower()}\n".encode("utf-8"))
    return h.hexdigest()


def spot_check_keys(rows: Sequence[Mapping], n: int = SPOT_N, exclude: Iterable[str] = ()) -> list:
    """The keys of the owner's spot check, drawn by a seed from answers_digest; refuses a sheet with
    any unanswered or unreadable row (labels must be final before the draw). D-184: `exclude` keeps
    rows already checked out of a fresh draw."""
    bad = [r["key"] for r in rows if normalise(r.get(Q_LINK), LINK_ANSWERS) is None
           or normalise(r.get(Q_OUTCOME), OUTCOME_ANSWERS) is None]
    if bad:
        raise ValueError(f"{len(bad)} rows lack a readable answer (first {bad[0][:12]}); the draw waits")
    skip = set(exclude)
    keys = sorted(r["key"] for r in rows if r["key"] not in skip)
    rng = random.Random(int(answers_digest(rows)[:16], 16))
    return sorted(rng.sample(keys, min(n, len(keys))))


def labels_stand(agree: int, checked: int, n: int = SPOT_N, min_agree: int = SPOT_MIN_AGREE) -> bool:
    """The rule: the assistant's labels stand if the owner checked all n and agreed on min_agree."""
    return checked >= n and agree >= min_agree


def outcome_agreement(pairs: Iterable[tuple]) -> tuple:
    """(registry label 'met'/'not met', release answer) pairs -> (agree, compared, unclear, usable).
    'unclear' releases are counted apart and not compared; usable at OUTCOME_MIN_AGREE or more."""
    agree = compared = unclear = 0
    for reg, rel in pairs:
        rel = normalise(rel, OUTCOME_ANSWERS)
        if rel is None:
            continue
        if rel == UNCLEAR:
            unclear += 1
            continue
        compared += 1
        agree += (reg == "met") == (rel == MET)
    usable = compared > 0 and agree / compared >= OUTCOME_MIN_AGREE
    return agree, compared, unclear, usable


# ---- the reading's rules (D-182, fixed before any label existed; built in v19) --------------------------
def score_spot(owner_rows: Sequence[Mapping], keys: Sequence[str], mine: Mapping, nct_of: Mapping) -> dict:
    """The owner's spot check, read by ROW ORDER and the two answer columns only (Excel may rewrite
    any other cell, section 7): row i is keys[i]. -> counts; a row whose nct_id differs from the
    committed one, or a missing row, is unanswered (fail closed)."""
    out = dict(checked=0, agree=0, outcome_checked=0, outcome_agree=0, mismatched=0, rows=len(owner_rows))
    for i, k in enumerate(keys):
        if i >= len(owner_rows):
            break
        r = owner_rows[i]
        if (r.get("nct_id") or "").strip().upper() != nct_of[k].upper():
            out["mismatched"] += 1
            continue
        a = normalise(r.get(Q_LINK), LINK_ANSWERS)
        if a is not None:
            out["checked"] += 1
            out["agree"] += a == mine[k][0]
        o = normalise(r.get(Q_OUTCOME), OUTCOME_ANSWERS)
        if o is not None:
            out["outcome_checked"] += 1
            out["outcome_agree"] += o == mine[k][1]
    return out


def combine_label(registry: Optional[str], release: Optional[str], release_usable: bool) -> Optional[str]:
    """The primary's outcome label: the registry's where it has one; else, only when the release's
    stated outcome passed OUTCOME_MIN_AGREE, the release's (met -> met, missed -> not met)."""
    if registry in (REG_MET, REG_NOT_MET):
        return registry
    if release_usable and release in (MET, MISSED):
        return REG_MET if release == MET else REG_NOT_MET
    return None


def z_one_sided(level: float = VERDICT_LEVEL, power: float = POWER) -> float:
    nd = NormalDist()
    return nd.inv_cdf(level) + nd.inv_cdf(power)


def events_needed(factor: float, z: float, spread: float, ceiling: float) -> float:
    """Correct events a test needs (D-180's years times events a year): factor x (z x spread / ceiling)^2;
    nan when the ceiling is not positive."""
    if not (ceiling == ceiling and ceiling > 0 and factor == factor and spread == spread):
        return float("nan")
    return factor * (z * spread / ceiling) ** 2


def wrong_links_carry_signal(j_wrong: float, j_clean: float, share: float = WRONG_LINK_SHARE) -> Optional[bool]:
    """The dilution check: True when the rejected links' jump is at least `share` of the clean jump."""
    if j_wrong != j_wrong or j_clean != j_clean or j_clean <= 0:
        return None
    return j_wrong >= share * j_clean


def interval_excludes_zero(ci: tuple) -> Optional[bool]:
    lo, hi = ci
    if lo != lo or hi != hi:
        return None
    return lo > 0 or hi < 0


def apply_finals(owner_rows: Sequence[Mapping], adjudication: Sequence[Mapping]) -> list:
    """D-184: the owner's final calls on the disagreements, written over his blind answers. Each
    adjudication row names a spot_row (1-based), its nct_id, the question ('link' or 'outcome') and a
    final_answer. Raises on a row whose nct_id is not the spot row's, an unknown question, or a final
    answer that is blank or unreadable (a final call is never guessed)."""
    out = [dict(r) for r in owner_rows]
    for a in adjudication:
        i = int(a["spot_row"]) - 1
        if not 0 <= i < len(out) or (out[i].get("nct_id") or "").strip().upper() != (a["nct_id"] or "").strip().upper():
            raise ValueError(f"adjudication row {a.get('spot_row')}: not the spot sheet's trial")
        q = (a.get("question") or "").strip()
        col, allowed = {"link": (Q_LINK, LINK_ANSWERS), "outcome": (Q_OUTCOME, OUTCOME_ANSWERS)}.get(q, (None, None))
        if col is None:
            raise ValueError(f"adjudication row {a['spot_row']}: unknown question {q!r}")
        f = normalise(a.get("final_answer"), allowed)
        if f is None:
            raise ValueError(f"adjudication row {a['spot_row']}: final answer {a.get('final_answer')!r} unreadable")
        out[i][col] = f
    return out
