"""D-161 (2026-12-17): the matcher, pairing trials with readout press releases in the corpus
(D-160). Pure. Its rules are fixed here before it runs on the owner's corpus.

A trial is matched to the EARLIEST document that passes all of:
  1. the trial's company (its routed CIK), filed inside its search window;
  2. not a results release (market_corpus.kind), not a slide deck (PRESENTATION in the headline);
  3. the headline (HEADLINE_CHARS of the opening) reads as a readout (READOUT) and does not read
     as another kind of news (NOT_READOUT: approvals, rejections, filings accepted, enrolment,
     first patient, designations, share grants);
  4. the trial is named: its NCT number anywhere in the opening; or one of its drug names in the
     headline AND (one of its conditions or its phase) anywhere in the opening;
  5. a document matched by drug name (not NCT number) to more than PORTFOLIO_MAX trials is a
     portfolio release and is dropped for those matches (an NCT match stands).
Controls, checked first: a made-up drug name must match nothing (negative); the earlier run's
NCT-found events in the corpus should mostly be matched again, to the same document (positive).

D-162 (2026-12-17), from the owner's second hand-check (32 yes, 18 no; it is now the development
sample, and the next draw excludes it): rule 4 for a drug match now needs the trial's ACRONYM in
the opening when it has one (4 or more letters and digits), else one of its CONDITIONS (matched by
its words, so "Friedreich Ataxia" finds "Friedreich's ataxia"); a phase alone no longer names the
trial; a headline naming a phase the trial is not in rejects the match (PHASE CONFLICT); 8-K/A and
6-K/A amendments are skipped; NOT_READOUT and PRESENTATION gain the misses the check showed. Not
changed: conference wording (three of the owner's yes rows were first readouts at a congress).

D-163 (2026-12-17), from the assistant's sheet 3 (39 yes, 11 no; with sheet 2 the development
sample, the next draw excluding both): without an acronym the CONDITION must be in the headline (not
merely the opening); "program update", "business update" and "corporate update" are not results.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Iterable, Mapping, NamedTuple, Optional

HEADLINE_CHARS = 400
PORTFOLIO_MAX = 3
NEGATIVE_NAME = "Zyqvoxitab"
READOUT = re.compile(r"\b(top[- ]?line|results?|data|primary endpoint|read[- ]?out|met|did not meet)\b",
                     re.IGNORECASE)
NOT_READOUT = re.compile(
    r"\b(approv\w*|complete response letter|accept\w*|first patient|enrol\w*|enroll\w*|initiat\w*|"
    r"inducement|dosed|submit\w*|submission|designation|priority review|fast track|breakthrough "
    r"therapy|pdufa|offering|financing|grants?|patents?|expected|to present|will present|"
    r"posters?|amending|amendment to|program update|business update|corporate update)\b", re.IGNORECASE)
PRESENTATION = re.compile(r"\bpresentations?\b", re.IGNORECASE)
PRESENTATION_CHARS = 200      # the headline proper (D-162: "Investor Presentations" as an 8-K's next heading)
ANY_PHASE = re.compile(r"phase\s*(0|1|2|3|4|i{1,3}|iv)[ab]?\b", re.IGNORECASE)
MIN_ACRONYM_CHARS = 4
CONDITION_STOP = frozenset("disease diseases syndrome syndromes disorder disorders and of the with in "
                           "or for to a an patients subjects adult adults".split())
PHASE_PATTERNS = {
    "EARLY_PHASE1": (r"phase\s*(0|1|i)\b",),
    "PHASE1": (r"phase\s*(1|i)[ab]?\b",),
    "PHASE1/PHASE2": (r"phase\s*(1|i)[ab]?\b", r"phase\s*(2|ii)[ab]?\b", r"phase\s*1/2\b"),
    "PHASE2": (r"phase\s*(2|ii)[ab]?\b",),
    "PHASE2/PHASE3": (r"phase\s*(2|ii)[ab]?\b", r"phase\s*(3|iii)\b", r"phase\s*2/3\b"),
    "PHASE3": (r"phase\s*(3|iii)[ab]?\b",),
    "PHASE4": (r"phase\s*(4|iv)\b",),
}
MIN_CONDITION_CHARS = 5
HOW_NCT, HOW_DRUG = "NCT number", "drug name with condition or phase"


class Doc(NamedTuple):
    cik: int
    filed: date
    kind: str
    lead: str
    url: str
    forms: str = ""


class Trial(NamedTuple):
    nct: str
    cik: int
    first: date
    last: date
    phase: str
    names: tuple
    conditions: tuple
    acronym: str = ""


def _tokens(text: str) -> set:
    """Lower-case words with a possessive or plural s dropped ("Friedreich's" -> "friedreich")."""
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:['’]s)?", text.lower()):
        w = re.sub(r"['’]s$", "", w)
        out.add(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def _collapsed(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def condition_named(condition: str, lead: str, lead_tokens: set = None) -> bool:
    """Every word of the condition (stop words and words under 3 letters dropped; for two or more
    words, all but one: "Epithelial Ovarian Cancer" finds "advanced ovarian cancer", "Osteoarthritis,
    Knee" finds "osteoarthritis pain", D-163) appears
    in the opening, or the condition with spaces and punctuation removed appears in it ("Covid19" finds
    "COVID-19")."""
    words = {w for w in _tokens(condition) if len(w) >= 3 and w not in CONDITION_STOP}
    have = lead_tokens if lead_tokens is not None else _tokens(lead)
    need = len(words) if len(words) <= 1 else len(words) - 1      # one qualifier may be missing
    if words and len(words & have) >= need:
        return True
    c = _collapsed(condition)
    return len(c) >= MIN_CONDITION_CHARS and c in _collapsed(lead)


def acronym_named(acronym: str, lead: str) -> bool:
    parts = re.findall(r"[A-Za-z0-9]+", acronym or "")
    if sum(len(x) for x in parts) < MIN_ACRONYM_CHARS:
        return True                          # too short to require (treated as no acronym)
    pat = r"(?<![A-Za-z0-9])" + r"[\s\-–]*".join(re.escape(x) for x in parts) + r"(?![A-Za-z0-9])"
    return bool(re.search(pat, lead, re.IGNORECASE))


def has_acronym(acronym: str) -> bool:
    return sum(len(x) for x in re.findall(r"[A-Za-z0-9]+", acronym or "")) >= MIN_ACRONYM_CHARS


def phase_conflict(phase: str, headline: str) -> bool:
    """The headline names a phase, and none of the trial's phases."""
    return bool(ANY_PHASE.search(headline)) and not phase_named(phase, headline)


def _word(term: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", re.IGNORECASE)


def readout_headline(doc_kind_other: bool, lead: str) -> bool:
    """Rules 2 and 3 on one document's opening."""
    h = lead[:HEADLINE_CHARS]
    return (doc_kind_other and not PRESENTATION.search(lead[:PRESENTATION_CHARS]) and bool(READOUT.search(h))
            and not NOT_READOUT.search(h))


def phase_named(phase: str, text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in PHASE_PATTERNS.get(phase or "", ()))


def names_trial(t: Trial, lead: str) -> Optional[str]:
    """Rule 4: HOW_NCT, HOW_DRUG or None."""
    if _word(t.nct).search(lead):
        return HOW_NCT
    h = lead[:HEADLINE_CHARS]
    if not any(_word(n).search(h) for n in t.names) or phase_conflict(t.phase, h):
        return None
    if has_acronym(t.acronym):
        return HOW_DRUG if acronym_named(t.acronym, lead) else None
    # D-163: without an acronym, the condition must be in the headline itself (sheet 3: a
    # condition found later in the opening let the same drug's other trial through)
    toks = _tokens(h)
    return HOW_DRUG if any(condition_named(c, h, toks) for c in t.conditions) else None


def match(trials: Iterable[Trial], docs_by_cik: Mapping, other_kind: str) -> dict:
    """{nct: (Doc, how)} for the trials matched under rules 1 to 5."""
    cand = {}
    for t in trials:
        hits = []
        for d in docs_by_cik.get(t.cik, ()):
            if "/A" in d.forms:
                continue                     # an amendment restates an earlier filing (D-162)
            if t.first <= d.filed <= t.last and readout_headline(d.kind == other_kind, d.lead):
                how = names_trial(t, d.lead)
                if how:
                    hits.append((d.filed, d.url, d, how))
        if hits:
            cand[t.nct] = sorted(hits)
    by_drug_doc = defaultdict(set)
    for n, hits in cand.items():
        for _, url, _, how in hits:
            if how == HOW_DRUG:
                by_drug_doc[url].add(n)
    out = {}
    for n, hits in cand.items():
        for _, url, d, how in hits:
            if how == HOW_DRUG and len(by_drug_doc[url]) > PORTFOLIO_MAX:
                continue
            out[n] = (d, how)
            break
    return out


def negative_control(trials: Iterable[Trial], docs_by_cik: Mapping, other_kind: str) -> int:
    """Matches when every trial carries only a made-up drug name and no NCT: must be 0."""
    fake = [t._replace(nct="NCT99999999", names=(NEGATIVE_NAME,)) for t in trials]
    return len(match(fake, docs_by_cik, other_kind))
