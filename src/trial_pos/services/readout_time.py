"""D-202 (2026-12-23): stage 1 of the readout-time route. For each traded event, what dated information about
its trial the company filed before the readout: a statement of when results are due, earlier data (an interim,
preliminary data, a cohort) and enrolment complete. Coverage only: nothing here reads a score, a prediction or a
return. Pure; the caller reads the corpora. Every count is a CANDIDATE count (an upper bound): a mention of a drug
name in a release listing many programs can sit beside another program's statement; a labelled sample sizes it.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable, Mapping, Optional

KIND_TIMING = "states when results are due"
KIND_DATA = "reports earlier data"
KIND_ENROLLED = "enrolment complete"
KINDS = (KIND_TIMING, KIND_DATA, KIND_ENROLLED)
NEAR = 300           # characters either side of a mention searched for a statement
MIN_TERM = 4         # shorter acronyms, codes and names match too much
MIN_LEAD_DAYS = 7    # a filing at least a week before day 0 (closer is S11's own window)
GENERIC = frozenset("""placebo vehicle saline sham standard care usual control drug study trial phase
    tablet capsule injection infusion oral dose""".split())

_GAP = r"[^.;]{0,80}?"
_WHAT = r"(?:top[- ]?line|results|data|read[- ]?out)"
_WHEN = (r"(?:\b(?:in|by|during|around|before|mid|early|late|end of)\b[^.;]{0,30}?"
         r"(?:\b20\d\d\b|\bq[1-4]\b|\b[12]h\b|\b(?:first|second|third|fourth) (?:quarter|half)\b|year[- ]end|"
         r"\bcoming weeks\b|\bnext few weeks\b|\bweeks\b|\bmonths\b)|\b[12]h\s*20\d\d\b|\bq[1-4]\s*20\d\d\b)")
_EXPECT = r"\b(?:expect\w*|anticipat\w*|plan\w*|on track|remains? on track|guid\w*)\b"
TIMING = re.compile(rf"{_EXPECT}{_GAP}{_WHAT}{_GAP}{_WHEN}|{_WHAT}{_GAP}{_EXPECT}{_GAP}{_WHEN}", re.IGNORECASE)
DATA = re.compile(r"\b(?:interim|preliminary|initial|early)\b[^.;]{0,40}?\b(?:data|results|analysis|read[- ]?out)\b|"
                  r"\b(?:cohort|part [ab12])\b[^.;]{0,40}?\b(?:data|results)\b", re.IGNORECASE)
ENROLLED = re.compile(r"\bcomplet\w*\s+(?:patient\s+|subject\s+)?enrol?l?ment\b|\benrol?l?ment\s+(?:is\s+|was\s+|has\s+been\s+)?"
                      r"complete\w*\b|\bfully\s+enrol?led\b|\blast\s+(?:patient|subject)\b", re.IGNORECASE)
PATTERNS = ((KIND_TIMING, TIMING), (KIND_DATA, DATA), (KIND_ENROLLED, ENROLLED))
_SPLIT = re.compile(r"\s*[|;]\s*")
_NCT = re.compile(r"^NCT\d{8}$")


def trial_terms(nct_id: str, acronym: str = "", drug_names: str = "", study_codes: str = "") -> list:
    """The trial's names as compiled patterns: its NCT number; its acronym (as written, a whole word); each study
    code and drug name of at least MIN_TERM characters, not a generic word (any case, whole words; a code's
    hyphens and spaces alike)."""
    out = []
    if _NCT.match(nct_id or ""):
        out.append(re.compile(rf"\b{nct_id}\b", re.IGNORECASE))
    a = (acronym or "").strip()
    if len(a) >= MIN_TERM:
        out.append(re.compile(rf"(?<![A-Za-z0-9]){re.escape(a)}(?![A-Za-z0-9])"))
    for raw in _SPLIT.split(study_codes or "") + _SPLIT.split(drug_names or ""):
        t = raw.strip()
        if len(t) < MIN_TERM or t.lower() in GENERIC:
            continue
        body = r"[-\s]?".join(re.escape(p) for p in re.split(r"[-\s]+", t) if p)
        out.append(re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE))
    return out


def windows(text: str, terms: Iterable, near: int = NEAR) -> list:
    """The stretches of text within `near` characters of each mention of the trial, merged where they overlap."""
    spans = sorted((max(0, m.start() - near), m.end() + near) for p in terms for m in p.finditer(text or ""))
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [text[a:b] for a, b in merged]


def classify(window: str) -> dict:
    """{kind: the first matching statement} for each kind found in one window."""
    out = {}
    for kind, pat in PATTERNS:
        m = pat.search(window or "")
        if m:
            out[kind] = m.group(0)
    return out


def earliest(docs: Iterable, day0: date, terms: list, min_lead_days: int = MIN_LEAD_DAYS) -> dict:
    """docs: (filed date, url, text). -> {kind: (filed, url, statement)} for the earliest filing at least
    min_lead_days before day0 that mentions the trial with that kind of statement near the mention; ties on the
    date go to the smaller url, so the result does not depend on the order the docs arrive in."""
    best = {}
    for filed, url, text in docs:
        if (day0 - filed).days < min_lead_days:
            continue
        found = {}
        for w in windows(text, terms):
            for k, s in classify(w).items():
                found.setdefault(k, s)
        for k, s in found.items():
            if k not in best or (filed, url) < best[k][:2]:
                best[k] = (filed, url, s)
    return best


def quartiles(values: Iterable) -> Optional[tuple]:
    """(lower quartile, median, upper quartile) by nearest rank; None for no values."""
    v = sorted(values)
    if not v:
        return None
    q = lambda f: v[min(len(v) - 1, int(f * (len(v) - 1) + 0.5))]
    return q(0.25), q(0.5), q(0.75)


def worth(counts: Mapping, history_era: str, history_worth: float) -> float:
    """D-199's worth: every era's count at full worth except the history era's at history_worth."""
    return sum(n * (history_worth if era == history_era else 1.0) for era, n in counts.items())
