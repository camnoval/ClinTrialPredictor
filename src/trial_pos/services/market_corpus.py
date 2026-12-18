"""D-160 (2026-12-17): the readout press-release corpus. Pure; the callers own the network.

D-159 RESULT 3 (the hand-check): searching per trial depended on SEC's loosely specified query
rules, and both forms tried were wrong (AND not recognised; then a drug name not required). So
step 2 is rebuilt in two halves. (1) A CORPUS: for each company and stretch of time its trials
need, every 8-K or 6-K document SEC's full-text search finds for any readout phrase (the phrases
OR'd, nothing else: no operator whose meaning is in doubt); each document's text then fetched
from SEC's documented archive and kept, pinned. (2) A MATCHER (next build), local and testable,
pairing trials with documents by NCT number, drug, condition, phase and timing, with earnings
releases recognised from their opening and set aside. The same corpus, extended month by month,
serves the forward test (Part 4).
"""
from __future__ import annotations

import html
import re
from datetime import date, timedelta
from typing import Iterable, Optional

from trial_pos.services import market_events as ME

SWEEP_QUERY = " OR ".join(f'"{p}"' for p in ME.READOUT_PHRASES)
MAX_SPAN_DAYS = 366          # one sweep query covers at most a year
MIN_SPLIT_DAYS = 14          # a truncated query is split in halves down to two weeks
SWEEP_PAGES = 10             # pages per query before it counts as truncated
LEAD_CHARS = 2000            # the opening kept beside each document
TEXT_SUFFIXES = (".htm", ".html", ".txt")

# The opening of a results release names the period (D-159 RESULT 3: 17 of the 50 sampled
# matches were quarterly or annual results releases).
EARNINGS = re.compile(
    r"\b(first|second|third|fourth)[- ]quarter\b|\bq[1-4]\b|\bfull[- ]year\b|\bhalf[- ]year\b|"
    r"\bfinancial results\b|\bannual report\b|\bquarterly report\b|\bresults of operations\b|"
    r"\b(nine|six|three|twelve) months ended\b|\bearnings\b", re.IGNORECASE)
EARNINGS_WINDOW = 600        # characters of the lead searched for EARNINGS
KIND_EARNINGS, KIND_OTHER, KIND_NOT_TEXT = "results release", "other release", "not text (pdf or image)"


def merge_ranges(ranges: Iterable[tuple]) -> list:
    """(first, last) date ranges -> merged, sorted, non-overlapping ranges (touching ones joined)."""
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + timedelta(days=1):
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def chunk(first: date, last: date, days: int = MAX_SPAN_DAYS) -> list:
    """[first, last] cut into consecutive pieces of at most `days` days."""
    out, a = [], first
    while a <= last:
        b = min(last, a + timedelta(days=days - 1))
        out.append((a, b))
        a = b + timedelta(days=1)
    return out


def halves(first: date, last: date) -> Optional[tuple]:
    """A truncated query's range split in two, or None when it is already two weeks or less."""
    span = (last - first).days + 1
    if span <= MIN_SPLIT_DAYS:
        return None
    mid = first + timedelta(days=span // 2 - 1)
    return (first, mid), (mid + timedelta(days=1), last)


def is_text(file_name: str) -> bool:
    return file_name.lower().endswith(TEXT_SUFFIXES)


_TAG = re.compile(r"<[^>]+>")
_DROP = re.compile(r"<(script|style)\b.*?</\1>", re.IGNORECASE | re.DOTALL)


def clean_text(raw: bytes) -> str:
    """An HTML or text document -> plain text: scripts and styles dropped, tags removed,
    entities decoded, whitespace collapsed."""
    t = raw.decode("utf-8", "replace")
    t = _TAG.sub(" ", _DROP.sub(" ", t))
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


_COVER = re.compile(r"^.*?(Exhibit\s+99\.\d+|FOR IMMEDIATE RELEASE|Press Release|LSE Announcement)\s*",
                    re.IGNORECASE)


def lead(text: str, chars: int = LEAD_CHARS) -> str:
    """The press release's opening: the text after an exhibit or release marker within the first
    third of the document when there is one (6-K and 8-K cover pages come first), else the start."""
    m = _COVER.match(text[: max(len(text) // 3, 4000)])
    start = m.end() if m else 0
    return text[start:start + chars]


def kind(file_name: str, lead_text: str) -> str:
    if not is_text(file_name):
        return KIND_NOT_TEXT
    return KIND_EARNINGS if EARNINGS.search(lead_text[:EARNINGS_WINDOW]) else KIND_OTHER
