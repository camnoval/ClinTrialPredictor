"""D-167 (2026-12-18): document-first linking of readout releases to trials, the diagnostic stage.
Pure; the script is audit/link_diagnostic.py.

THE CHANGE OF DIRECTION. v19 went trial by trial and required every rule to pass in the first
400 characters. Here every readout-looking release in the corpus is a candidate event, and each
trial of its company whose search window holds the filing date is a candidate trial. For each
pair the evidence is measured, strongest first:
  NCT        the trial's NCT number anywhere in the document's full text;
  CODE       one of the trial's own study codes (the sponsor's study ID, secondary IDs) anywhere in
             the full text, matched whole and ignoring separators ("KP415.E01" = "KP415 E01");
  ACRONYM    the trial's acronym (at least 4 characters) in the headline;
  DRUG+COND  a drug name and a condition in the headline; a condition may be named by its words,
             its MeSH term, or an abbreviation the document or the trial's title defines
             ("pulmonary arterial hypertension (PAH)", then "PAH" in the headline);
  DRUG       a drug name in the headline only;
  DRUG-TEXT  a drug name only further down the full text;
  NONE       nothing.
Nothing is decided here: the tiers are counted, a placebo (each document against another
company's trials) gives each tier's chance rate, and sheets are drawn for hand labels. The
owner (D-167): an AI may label the training sheets, never run day to day; the scorer that will
assign documents is rules and a local fit only, free, with no API call.
"""
from __future__ import annotations

import re
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

from trial_pos.services import market_match as MM

NCT_RE = re.compile(r"\bNCT\d{8}\b")
T_NONE, T_DRUG_TEXT, T_DRUG, T_DRUG_COND, T_ACRONYM, T_CODE, T_NCT = range(7)
TIER_NAMES = {T_NCT: "NCT number in the text", T_CODE: "study code in the text", T_ACRONYM: "acronym in the headline",
              T_DRUG_COND: "drug and condition in the headline", T_DRUG: "drug in the headline only",
              T_DRUG_TEXT: "drug only further down the text", T_NONE: "nothing"}
TIERS_STRONG_FIRST = (T_NCT, T_CODE, T_ACRONYM, T_DRUG_COND, T_DRUG, T_DRUG_TEXT, T_NONE)
MIN_CODE_CHARS = 5            # alphanumerics; "Study 501" alone is too short to be safe
EUDRACT = re.compile(r"^\d{4}-\d{6}-\d{2}$")
EXTENSION = re.compile(r"\b(extension|long[- ]term follow|rollover|roll-over)\b", re.IGNORECASE)
PEDIATRIC = re.compile(r"\b(pediatric|paediatric|children|child|adolescents?|infants?|juvenile)\b", re.IGNORECASE)
ADULT = re.compile(r"\badults?\b", re.IGNORECASE)


class TrialInfo(NamedTuple):
    trial: MM.Trial              # nct, cik, window, phase, drug names, conditions, acronym
    codes: tuple                 # the trial's own study codes (id_information values), as registered
    mesh: tuple                  # MeSH condition terms (browse_conditions, mesh-list)
    title: str                   # brief and official titles joined


class Evidence(NamedTuple):
    tier: int
    nct_full: bool
    code: str                    # the code found, '' when none
    acronym_head: bool
    drug_head: bool
    drug_full: bool
    condition_head: str          # how the condition was found: 'words', 'mesh', 'abbreviation', ''
    phase_conflict: bool
    other_nct: bool              # the text cites some NCT number, not this trial's
    extension_mismatch: bool     # 'extension' in one of title or headline, not the other
    age_mismatch: bool           # pediatric trial, adult headline, or the reverse


def usable_code(value: str) -> bool:
    """A study code safe to search for: an EudraCT number, or at least MIN_CODE_CHARS letters and
    digits holding both a letter and a digit (a bare number or word is too common)."""
    v = (value or "").strip()
    if EUDRACT.match(v):
        return True
    an = re.sub(r"[^A-Za-z0-9]", "", v)
    return len(an) >= MIN_CODE_CHARS and bool(re.search(r"[A-Za-z]", an)) and bool(re.search(r"\d", an))


def study_codes(id_rows: Iterable[Mapping], nct: str) -> tuple:
    """The trial's own codes from id_information rows (org study ID and secondary IDs), minus its
    NCT number and anything not usable_code; de-duplicated ignoring separators and case."""
    out, seen = [], set()
    for r in id_rows:
        v = (r.get("id_value") or "").strip()
        key = re.sub(r"[^A-Za-z0-9]", "", v).upper()
        if not v or key == nct.upper() or NCT_RE.fullmatch(v.upper()) or not usable_code(v) or key in seen:
            continue
        seen.add(key)
        out.append(v)
    return tuple(out)


def code_pattern(code: str) -> re.Pattern:
    """The code matched whole, any separator (space, hyphen, dot, slash, underscore) or none allowed
    between its letter and digit runs, case ignored."""
    runs = re.findall(r"[A-Za-z]+|\d+", code)
    body = r"[\s\-./_]?".join(re.escape(r) for r in runs)
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE)


_ABBR = re.compile(r"((?:[A-Za-z][A-Za-z'’\-]*\s+){0,6}[A-Za-z][A-Za-z'’\-]*)\s*\(\s*([A-Z][A-Za-z0-9\-]{1,9})\s*\)")


def defined_abbreviations(text: str) -> dict:
    """{ABBREVIATION: long form} for every 'long form (ABBR)' whose abbreviation's letters are the
    initials of the long form's last words, in order (so "pulmonary arterial hypertension (PAH)"
    counts and "the Company (the 'Company')" does not)."""
    out = {}
    for m in _ABBR.finditer(text or ""):
        words, abbr = m.group(1).split(), m.group(2)
        letters = [c.lower() for c in abbr if c.isalpha()]
        if len(letters) < 2:
            continue
        for k in range(len(words), 0, -1):
            tail = words[-k:]
            initials = [w[0].lower() for w in re.split(r"[\s\-]+", " ".join(tail)) if w]
            if initials == letters:
                out.setdefault(abbr, " ".join(tail))
                break
    return out


def _abbr_in(abbr: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(abbr)}(?![A-Za-z0-9])", text) is not None


def condition_in_headline(info: TrialInfo, head: str, abbreviations: Mapping) -> str:
    """'words', 'mesh', 'abbreviation' or '' (see the module docstring)."""
    toks = MM._tokens(head)
    if any(MM.condition_named(c, head, toks) for c in info.trial.conditions):
        return "words"
    if any(MM.condition_named(c, head, toks) for c in info.mesh):
        return "mesh"
    for abbr, long_form in abbreviations.items():
        if not _abbr_in(abbr, head):
            continue
        lt = MM._tokens(long_form)
        if any(MM.condition_named(c, long_form, lt) for c in info.trial.conditions + info.mesh):
            return "abbreviation"
    return ""


def evidence(info: TrialInfo, lead: str, full: str, abbreviations: Mapping) -> Evidence:
    """The evidence that this document announces this trial; `abbreviations` from the document and
    the trial's title together."""
    t = info.trial
    head = lead[:MM.HEADLINE_CHARS]
    text = full or lead
    ncts = set(NCT_RE.findall(text))
    nct_full = t.nct in ncts
    code = next((c for c in info.codes if code_pattern(c).search(text)), "")
    acr = MM.has_acronym(t.acronym) and MM.acronym_named(t.acronym, head)
    drug_head = any(MM._word(n).search(head) for n in t.names)
    drug_full = drug_head or any(MM._word(n).search(text) for n in t.names)
    cond = condition_in_headline(info, head, abbreviations) if drug_head else ""
    conflict = MM.phase_conflict(t.phase, head)
    ext = bool(EXTENSION.search(info.title)) != bool(EXTENSION.search(head))
    age = ((bool(PEDIATRIC.search(info.title)) and bool(ADULT.search(head)) and not PEDIATRIC.search(head))
           or (bool(PEDIATRIC.search(head)) and not PEDIATRIC.search(info.title)))
    if nct_full:
        tier = T_NCT
    elif code:
        tier = T_CODE
    elif acr:
        tier = T_ACRONYM
    elif drug_head and cond and not conflict:
        tier = T_DRUG_COND
    elif drug_head and not conflict:
        tier = T_DRUG
    elif drug_full:
        tier = T_DRUG_TEXT
    else:
        tier = T_NONE
    return Evidence(tier, nct_full, code, acr, drug_head, drug_full, cond, conflict,
                    bool(ncts) and not nct_full, ext, age)


def v19_reason(t: MM.Trial, lead: str) -> str:
    """Why v19's rules (market_match.names_trial) refuse this pair: '' when they accept it."""
    if MM.names_trial(t, lead):
        return ""
    h = lead[:MM.HEADLINE_CHARS]
    if not any(MM._word(n).search(h) for n in t.names):
        return "no drug name in the headline"
    if MM.phase_conflict(t.phase, h):
        return "phase conflict"
    if MM.has_acronym(t.acronym):
        return "the trial has an acronym the opening does not name"
    return "condition not in the headline"


def strongest(evs: Mapping) -> tuple:
    """{nct: Evidence} -> (top tier, the NCT IDs sharing it, sorted)."""
    tiers = {n: e.tier for n, e in evs.items()}
    if not tiers:
        return T_NONE, ()
    best = max(tiers.values())
    return best, tuple(sorted(k for k, v in tiers.items() if v == best))


def snippet(text: str, needle_pattern: Optional[re.Pattern], width: int = 80) -> str:
    """The text around the first hit of the pattern, on one line."""
    if not needle_pattern or not text:
        return ""
    m = needle_pattern.search(text)
    if not m:
        return ""
    a, b = max(0, m.start() - width), min(len(text), m.end() + width)
    return " ".join(text[a:b].split())


def stratified(keys_by_stratum: Mapping, per_stratum: int, rng) -> list:
    """Up to per_stratum keys from each stratum, in TIERS_STRONG_FIRST order, each drawn with rng
    from the sorted keys (so the draw does not rest on input order)."""
    out = []
    for s in TIERS_STRONG_FIRST:
        keys = sorted(keys_by_stratum.get(s, ()))
        rng.shuffle(keys)
        out += [(s, k) for k in keys[:per_stratum]]
    return out


def placebo_company(ciks: Sequence[int], cik: int) -> Optional[int]:
    """The next company in sorted order (wrapping): the source of a document's placebo trials."""
    s = sorted(set(ciks))
    if len(s) < 2 or cik not in s:
        return None
    return s[(s.index(cik) + 1) % len(s)]
