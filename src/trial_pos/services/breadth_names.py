"""D-206 (2026-12-24): the breadth tickers' name rule, tried only after D-197's own chain refuses.

D-197 keeps a company's distinctive words only (generic ones such as 'therapeutics' and words under three
letters dropped) and fails closed, which refuses 'G1 Therapeutics, Inc.' against 'G1 Therapeutics Inc' and
'DR REDDYS LABORATORIES LTD' against "Dr. Reddy's Laboratories Limited". This rule accepts a source's name when
  1. its full name, normalised (legal suffixes, punctuation, possessives and state tags dropped; generic words
     KEPT), equals one of the company's SEC names, any date (the same SEC entity, renamed: 'Seagen Inc.'); or
  2. it shares a distinctive word, stemmed, with one of those names, the word RARE: in at most RARE_CAP of SEC's
     company names (without SEC's name list this path is off: fail closed); or
  3. it is blank, the symbol is the company's DOMINANT stated ticker (at least DOMINANT_SHARE of the tickers its
     own documents state within DOMINANT_DAYS, in at least DOMINANT_MIN documents: a partner named once cannot
     pass), and Tiingo's list shows exactly one listing of the symbol, trading around the readout (no reuse).
An ETF, a fund or another company's name still fails; the caller adds a placebo check against other companies.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Iterable, Optional, Sequence

from trial_pos.services import market_prices as MP

LEGAL = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "llc", "lp", "sa", "nv",
         "ag", "se", "ab", "as", "asa", "spa", "bv", "gmbh", "kk", "the", "holdings", "holding", "group", "ord", "ads",
         "adr", "new", "del", "de"}
FUNDS = re.compile(r"\b(etf|fund|trust|portfolio|index|shares|daily|2x|3x|leveraged)\b", re.I)
STATE_TAG = re.compile(r"\s/[a-z]{2,3}/?\s*$", re.I)
BEFORE, AFTER = 30, 7                    # D-197's span around day 0 (trading at least this long before and after)
RARE_CAP = 25                            # a shared word counts only if at most this many SEC company names use it
MIN_EXACT = 6                            # an exact-name match needs at least this many characters once normalised
DOMINANT_SHARE, DOMINANT_DAYS, DOMINANT_MIN = 2 / 3, 730, 2


def normal(name: str) -> str:
    s = STATE_TAG.sub(" ", (name or "").lower())
    s = re.sub(r"['’]s\b", "s", s)
    words = [w for w in re.findall(r"[a-z0-9]+", s) if w not in LEGAL]
    return " ".join(words)


def stems(name: str) -> set:
    out = set()
    for w in MP.name_words(re.sub(r"['’]s\b", "s", name or "")):
        out.add(w[:-1] if len(w) >= 5 and w.endswith("s") else w)
    return out


def word_counts(names: Iterable[str]) -> dict:
    """{stem: how many of these company names use it}, each name counted once per stem (SEC's whole list)."""
    out = {}
    for n in names:
        for w in stems(n):
            out[w] = out.get(w, 0) + 1
    return out


def same_entity(source_name: str, sec_names: Iterable[str], counts: Optional[dict] = None, cap: int = RARE_CAP) -> bool:
    """Rule 1 (exact normalised name, at least MIN_EXACT characters) always; rule 2 (a shared rare stem) only with
    SEC's word counts."""
    if not source_name or FUNDS.search(source_name):
        return False
    n, st = normal(source_name), stems(source_name)
    rare = {w for w in st if counts is not None and counts.get(w, 0) <= cap}
    for s in sec_names:
        if not s:
            continue
        if n and len(n.replace(" ", "")) >= MIN_EXACT and n == normal(s):
            return True
        if rare and rare & stems(s):
            return True
    return False


def dominant(stated: Sequence[tuple], symbol: str, day: date, days: int = DOMINANT_DAYS) -> tuple:
    """stated: [(filed, symbol)] from the company's own documents -> (share of mentions that are `symbol`, mentions of it)
    within `days` of day 0."""
    near = [s.upper() for d, s in stated if abs((d - day).days) <= days]
    if not near:
        return 0.0, 0
    k = sum(1 for s in near if s == symbol.upper())
    return k / len(near), k


def single_listing(listings: Sequence[tuple], day: date) -> bool:
    """Tiingo's list: exactly one listing of the symbol, trading from BEFORE days before day 0 to AFTER days after."""
    if len(listings) != 1:
        return False
    first, last = listings[0][0], listings[0][1]
    return first <= day - timedelta(days=BEFORE) and last >= day + timedelta(days=AFTER)


def accept(rec, sec_names: Sequence[str], day: date, stated: Sequence[tuple], symbol: str,
           listings: Optional[Sequence[tuple]], counts: Optional[dict] = None) -> tuple:
    """(True, basis) when this rule accepts the record (its dates must span day 0, as D-197's); else (False, why).
    stated: the company's own documents' (filed, symbol) list."""
    if rec is None or rec.first is None or rec.last is None:
        return False, "no record"
    if rec.first > day - timedelta(days=BEFORE) or rec.last < day + timedelta(days=AFTER):
        return False, "not trading around day 0"
    if rec.name:
        return (True, "D-206 name rule") if same_entity(rec.name, sec_names, counts) else (False, f"name differs ({rec.name[:40]})")
    share, k = dominant(stated, symbol, day)
    if share < DOMINANT_SHARE or k < DOMINANT_MIN:
        return False, f"source name blank; not the company's dominant stated ticker ({share:.0%} of mentions, {k})"
    if listings is None or not single_listing(listings, day):
        return False, "source name blank; not one listing around day 0 in Tiingo's list"
    return True, "D-206: the company's dominant stated ticker, one listing, source name blank"
