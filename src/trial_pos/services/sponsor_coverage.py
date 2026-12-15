"""Sponsor resources, step 0 (D-120 item 6; D-141, D-142): how many labelled trials have a lead
sponsor that is an SEC filer, matched by name. Pure; the caller owns files and the network.

Inputs: SEC's list of every CIK with its names (cik-lookup-data.txt: historically cumulative,
keeps entities that no longer file; never the current ticker map, which keeps only the
survivors) and AACT's sponsors rows already on disk. Undated: a name in the list says the
company filed at some time, not before the trial registered; dating is step 1 (the filing
indexes). So this step measures coverage only, and its rules are D-134's, fixed before the run:
  ceiling      matched trials under a third of the training side;
  outcome      the matched share differs by more than 10 points between labels;
  era          the matched share swings 0.30 or more across readout eras, or (D-141, after
               D-140 RESULT) its highest era is more than twice its lowest;
  wrong        over 5% of matched trials wrongly matched, from a hand-checked sample.

A KNOWN LIMIT: AACT holds each record's CURRENT sponsor. A biotech bought after a good readout
often has its trials re-sponsored to the buyer, a public company: matching then follows the
outcome. The outcome rule is the check on it; the record history (D-131, parked) is the fix.
"""
from __future__ import annotations

import math
import random
import re
import unicodedata
from collections import Counter
from typing import Iterable, Mapping, NamedTuple, Optional

CIK_LIST_URL = "https://www.sec.gov/Archives/edgar/cik-lookup-data.txt"
LOCAL_DIR = "data/sec"
CIK_LIST_FILE = "cik-lookup-data.txt"
MANIFEST = "sec.manifest.json"
# SEC's lines are NAME:CIK: with a ten-digit CIK; a name may itself contain colons.
_LINE = re.compile(r"^(.*):(\d{10}):\s*$")
# More malformed lines than this and the file is not the list (an HTML error page, say).
MAX_MALFORMED_SHARE = 0.001
LEAD_FLAG = "lead"
INDUSTRY = "industry"

# ---- name keys ------------------------------------------------------------------------------
# Tier A drops only legal forms and EDGAR's state tags ('/DE/'). Tier B also drops trailing
# industry words ('Novartis Pharmaceuticals' -> 'novartis'): more matches, more mistakes, so it
# is a diagnostic beside tier A and no rule reads it.
LEGAL_WORDS = frozenset({
    "inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "llc",
    "lp", "llp", "plc", "ag", "sa", "nv", "bv", "gmbh", "spa", "kk", "se", "ab", "as", "asa",
    "oy", "oyj", "srl", "pty", "sarl", "kgaa"})
INDUSTRY_WORDS = frozenset({
    "pharmaceutical", "pharmaceuticals", "pharma", "pharmaceutica", "therapeutics",
    "therapeutic", "biosciences", "bioscience", "biotherapeutics", "biotech", "biotechnology",
    "biopharma", "biopharmaceutical", "biopharmaceuticals", "laboratories", "labs",
    "international", "global", "usa", "us", "group", "holdings", "holding"})
_STATE_TAG = re.compile(r"/[a-z]{2,3}/")
_NON_ALNUM = re.compile(r"[^0-9a-z]+")
TIER_A, TIER_B = "A", "B"


def _ascii_fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def name_key(name: Optional[str], tier: str = TIER_A) -> str:
    """A company name -> its match key ('' when nothing is left)."""
    if tier not in (TIER_A, TIER_B):
        raise ValueError(f"tier {tier!r}")
    t = _ascii_fold(name or "").casefold().replace("&", " and ")
    t = _STATE_TAG.sub(" ", t)
    words = _NON_ALNUM.sub(" ", t).split()
    if words and words[0] == "the":
        words = words[1:]
    strip = LEGAL_WORDS | (INDUSTRY_WORDS if tier == TIER_B else frozenset())
    while words and (words[-1] in strip or words[-1] == "and"):   # 'Eli Lilly and Company'
        words.pop()
    return " ".join(words)


# ---- SEC's list -----------------------------------------------------------------------------
def parse_cik_lines(lines: Iterable[str]) -> tuple:
    """-> ([(name, cik)], audit Counter, up to five malformed examples). A line without a name
    is counted, not kept."""
    out, audit, bad = [], Counter(), []
    for line in lines:
        line = line.rstrip("\r\n")
        if not line.strip():
            audit["blank lines"] += 1
            continue
        m = _LINE.match(line)
        if not m:
            audit["malformed lines"] += 1
            if len(bad) < 5:
                bad.append(line[:80])
            continue
        name, cik = m.group(1).strip(), m.group(2)
        if not name:
            audit["lines without a name"] += 1
            continue
        audit["entries"] += 1
        out.append((name, cik))
    return out, audit, bad


def check_parsed(audit: Mapping) -> list:
    """Why the parsed list is not SEC's list (empty = it is)."""
    good, bad = audit.get("entries", 0), audit.get("malformed lines", 0)
    if good == 0:
        return ["no NAME:CIK: line at all (an error page?)"]
    if bad / (good + bad) > MAX_MALFORMED_SHARE:
        return [f"{bad:,} malformed lines of {good + bad:,} (over {MAX_MALFORMED_SHARE:.1%})"]
    return []


class CikIndex(NamedTuple):
    by_key: Mapping          # tier -> {key: frozenset of CIKs}
    names: Mapping           # cik -> sorted names


def cik_index(entries: Iterable[tuple]) -> CikIndex:
    by = {TIER_A: {}, TIER_B: {}}
    names = {}
    for name, cik in entries:
        names.setdefault(cik, set()).add(name)
        for tier in (TIER_A, TIER_B):
            k = name_key(name, tier)
            if k:
                by[tier].setdefault(k, set()).add(cik)
    return CikIndex({t: {k: frozenset(v) for k, v in d.items()} for t, d in by.items()},
                    {c: tuple(sorted(v)) for c, v in names.items()})


# ---- matching a trial ------------------------------------------------------------------------
MATCHED = "matched"
AMBIGUOUS = "refused: the name names more than one CIK"
CONFLICT = "refused: lead sponsors name different CIKs"
UNMATCHED = "no SEC filer by that name"
NOT_INDUSTRY = "lead sponsor not industry"
NO_LEAD = "no lead sponsor row"
STATUSES = (MATCHED, AMBIGUOUS, CONFLICT, UNMATCHED, NOT_INDUSTRY, NO_LEAD)


class TrialMatch(NamedTuple):
    status: str
    cik: Optional[str]
    names: tuple             # the lead sponsor names


def match_name(name: str, idx: CikIndex, tier: str) -> tuple:
    """-> (status, cik or None) for one sponsor name."""
    ciks = idx.by_key[tier].get(name_key(name, tier))
    if not ciks:
        return UNMATCHED, None
    if len(ciks) > 1:
        return AMBIGUOUS, None
    return MATCHED, next(iter(ciks))


def lead_sponsors(rows: Iterable[Mapping]) -> dict:
    """AACT sponsors rows -> {nct_id: ((name, agency class), ...)} for LEAD rows, in file order."""
    from trial_pos.services.population import normalize_agency_class
    out = {}
    for r in rows:
        if (r["lead_or_collaborator"] or "").strip().lower() == LEAD_FLAG:
            out.setdefault(r["nct_id"], []).append(
                ((r["name"] or "").strip(), normalize_agency_class(r["agency_class"])))
    return {k: tuple(v) for k, v in out.items()}


def match_trial(leads: tuple, idx: CikIndex, tier: str = TIER_A) -> TrialMatch:
    """A trial's lead sponsors -> TrialMatch. Industry only; every industry lead that matches must
    name the same CIK; an ambiguous name refuses the trial unless another lead matches."""
    if not leads:
        return TrialMatch(NO_LEAD, None, ())
    names = tuple(n for n, _ in leads)
    industry = [n for n, cls in leads if cls == INDUSTRY]
    if not industry:
        return TrialMatch(NOT_INDUSTRY, None, names)
    found, statuses = set(), set()
    for n in industry:
        s, cik = match_name(n, idx, tier)
        statuses.add(s)
        if cik:
            found.add(cik)
    if len(found) > 1:
        return TrialMatch(CONFLICT, None, names)
    if found:
        return TrialMatch(MATCHED, next(iter(found)), names)
    return TrialMatch(AMBIGUOUS if AMBIGUOUS in statuses else UNMATCHED, None, names)


# ---- the rules -------------------------------------------------------------------------------
CEILING_MIN_SHARE = 1 / 3            # D-134's
LABEL_GAP_MAX = 0.10                 # D-134's
ERA_RATIO_MAX = 2.0                  # D-141: the relative era rule
# An era with fewer trials than this is printed but not judged by the RELATIVE rule: a share
# from a handful of trials can be several times another by chance. The absolute rule keeps
# D-134's behaviour (every era with trials).
ERA_MIN_TRIALS_FOR_RATIO = 50
WRONG_MATCH_MAX = 0.05
VERDICT_PASS = "passes"
PENDING = "pending the hand-checked sample"


def era_ratio(shares: Mapping, min_trials: int = ERA_MIN_TRIALS_FOR_RATIO) -> Optional[float]:
    """Highest era share over the lowest, over eras with at least min_trials trials. inf when the
    lowest is 0 and the highest is not; None with fewer than two such eras or all zero."""
    vals = [k / n for n, k in shares.values() if n >= min_trials]
    if len(vals) < 2 or max(vals) == 0:
        return None
    return math.inf if min(vals) == 0 else max(vals) / min(vals)


def verdict(train: tuple, by_label: Mapping, swing: Optional[float], ratio: Optional[float],
            max_swing: float) -> list:
    """Step 0's coverage rules for one target -> reasons it fails (empty = passes them). The
    wrong-match rule is judged apart (score_review)."""
    n, k = train
    if not n:
        return ["no training-side trials"]
    why = []
    if k / n < CEILING_MIN_SHARE:
        why.append(f"ceiling: {k / n:.1%} of training trials matched, under {CEILING_MIN_SHARE:.1%}")
    (n1, k1), (n0, k0) = by_label.get(1, (0, 0)), by_label.get(0, (0, 0))
    if n1 and n0 and abs(k1 / n1 - k0 / n0) > LABEL_GAP_MAX:
        why.append(f"outcome-following: matched on {k1 / n1:.1%} of label-1 trials, "
                   f"{k0 / n0:.1%} of label-0 (gap over {LABEL_GAP_MAX:.0%})")
    if swing is not None and swing >= max_swing:
        why.append(f"era: the matched share swings {swing:.2f} (limit {max_swing:.2f})")
    if ratio is not None and ratio > ERA_RATIO_MAX:
        why.append(f"era: the highest era's share is {ratio:.2f} times the lowest "
                   f"(limit {ERA_RATIO_MAX:.1f})")
    return why


# ---- what a feature could add, from the printed figures (D-140 RESULT's lesson) --------------
Z95 = 1.959964


class SplitGain(NamedTuple):
    rate_a: float
    rate_b: float
    diff: float
    diff_lo: float
    diff_hi: float
    gain: float
    gain_lo: float
    gain_hi: float


def split_gain(n_total: int, a: tuple, b: tuple) -> Optional[SplitGain]:
    """The Brier gain, in sample and on its own, of splitting one stratum (a + b trials, among
    n_total) into a and b: the share of the stratum times the between-group variance of its
    rates, with the 95% interval of the rate difference carried through. a, b: (n, positives).
    MARGINAL, not a bound: other features can make the conditional gain larger or smaller."""
    (na, ka), (nb, kb) = a, b
    if na == 0 or nb == 0 or n_total == 0:
        return None
    pa, pb = ka / na, kb / nb
    d = pa - pb
    se = math.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    lo, hi = d - Z95 * se, d + Z95 * se
    m = na + nb
    w = (na / m) * (nb / m) * (m / n_total)
    g = lambda x: w * x * x  # noqa: E731
    g_lo = 0.0 if lo <= 0 <= hi else min(g(lo), g(hi))
    return SplitGain(pa, pb, d, lo, hi, g(d), g_lo, max(g(lo), g(hi)))


# ---- the hand-checked sample ------------------------------------------------------------------
SAMPLE_TOP = 25                      # every one of the most-trialled matched sponsors
SAMPLE_RANDOM = 75                   # and a seeded random draw from the rest
SAMPLE_SEED = 20261211
SAMPLE_COLUMNS = ("row", "stratum", "sponsor_name", "edgar_names", "cik", "trials", "correct")
ANSWER_COLUMN = "correct"
STRATUM_TOP, STRATUM_RANDOM = "top", "random"
YES, NO = ("y", "yes"), ("n", "no")


def review_sample(matched: Mapping, idx: CikIndex, top: int = SAMPLE_TOP,
                  n_random: int = SAMPLE_RANDOM, seed: int = SAMPLE_SEED) -> list:
    """matched: {(sponsor name, cik): trials}. -> rows: the top names by trials (ties by name),
    then a seeded draw from the rest, each with every name SEC lists for the CIK."""
    ranked = sorted(matched.items(), key=lambda kv: (-kv[1], kv[0]))
    head, rest = ranked[:top], ranked[top:]
    draw = random.Random(seed).sample(rest, min(n_random, len(rest)))
    rows = []
    for stratum, items in ((STRATUM_TOP, head), (STRATUM_RANDOM, draw)):
        for (name, cik), trials in items:
            rows.append({"row": len(rows) + 1, "stratum": stratum, "sponsor_name": name,
                         "edgar_names": " | ".join(idx.names.get(cik, ())), "cik": cik,
                         "trials": trials, "correct": ""})
    return rows


def score_review(answers: Iterable[str], written: Iterable[tuple], rest_trials: int) -> tuple:
    """The answered sample -> (trial-weighted wrong share, why the rule fails or []).

    Reads ONLY the answers, in row order (a reviewer's spreadsheet may rewrite any other cell,
    Handoff §8); `written` is [(stratum, trials)] as the probe wrote it (its sidecar). The top
    stratum counts exactly; the random stratum's wrong share, by trials, stands for the
    `rest_trials` matched trials outside the top. A row count that differs, or an answer that
    is not y/n, raises."""
    answers, written = list(answers), list(written)
    if len(answers) != len(written):
        raise ValueError(f"{len(answers)} answered rows; the sample has {len(written)}")
    top_n = top_wrong = rand_n = rand_wrong = 0
    for i, (a, (stratum, trials)) in enumerate(zip(answers, written), start=1):
        a = (a or "").strip().lower()
        if a not in YES + NO:
            raise ValueError(f"row {i}: answer {a!r}; expected y or n")
        wrong = trials if a in NO else 0
        if stratum == STRATUM_TOP:
            top_n, top_wrong = top_n + trials, top_wrong + wrong
        elif stratum == STRATUM_RANDOM:
            rand_n, rand_wrong = rand_n + trials, rand_wrong + wrong
        else:
            raise ValueError(f"row {i}: stratum {stratum!r}")
    rest_rate = rand_wrong / rand_n if rand_n else 0.0
    total = top_n + rest_trials
    share = (top_wrong + rest_rate * rest_trials) / total if total else 0.0
    why = [] if share <= WRONG_MATCH_MAX else [
        f"wrong matches on about {share:.1%} of matched trials (over {WRONG_MATCH_MAX:.0%})"]
    return share, why


# ---- pinning the list ---------------------------------------------------------------------------
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PLACEHOLDER_DOMAINS = ("example.com", "example.org", "domain.com")


def contact_problem(contact: Optional[str]) -> Optional[str]:
    """SEC's fair-access policy asks automated requests to declare a contact email in the
    User-Agent. -> why `contact` is not one, or None."""
    c = (contact or "").strip()
    if not _EMAIL.match(c):
        return f"{c!r} is not an email address"
    if c.lower().split("@", 1)[1] in PLACEHOLDER_DOMAINS:
        return f"{c!r} is a placeholder"
    return None


def decode_list(body: bytes) -> tuple:
    """-> (text, encoding): UTF-8 when it decodes strictly, else Latin-1 (every byte maps)."""
    try:
        return body.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return body.decode("latin-1"), "latin-1"
