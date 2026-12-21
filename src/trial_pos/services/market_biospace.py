"""D-172 (2026-12-20): BioSpace as a source of readout releases (D-171 RESULT: the one open, complete,
dated archive; it carries the newswires' releases verbatim). Pure; the script is
audit/fetch_biospace.py.

Selection, before any page is fetched, from the sitemaps' addresses alone:
  STRICT    the slug reads as a readout (topline, primary endpoint, met or missed, results or data
            from, statistically significant ...) and not as anything else (quarterly results, an
            upcoming presentation, a conference, an inducement grant ...): D-171 RESULT's correction;
  COMPANY   the slug names exactly one of our sponsors by its distinctive name word (a word two
            sponsors share selects neither);
  WINDOW    the address's date lies in a wide window of one of that sponsor's trials.
A selected page is read for its headline and body (the article after its first heading) and its
publication date (the page's own, else the sitemap's).
"""
from __future__ import annotations

import html as _html
import re
from datetime import date, datetime
from typing import Iterable, Mapping, Optional

STRICT = re.compile(r"(top-?line|primary-(efficacy-)?endpoint|co-primary|-met-|-meets-|achieves|achieved|did-not-meet|"
                    r"misses|missed|fails-to|failed-to|positive-(phase|results|data|pivotal)|negative-(results|data)|"
                    r"results-from|data-from|readout|statistically-significant|pivotal-(phase|trial|study)-.*-(results|data))")
NOT_READOUT = re.compile(r"(financial-results|quarter|full-year|to-report|to-present|to-host|to-announce|to-participate|"
                         r"conference-call|webcast|fireside|investor|annual-meeting|inducement|abstracts?-accepted|"
                         r"will-present|upcoming|appoint|offering|pricing|agm|shareholder)")
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
_PUBLISHED = (re.compile(r'"datePublished"\s*:\s*"([^"]+)"'),
              re.compile(r'<meta[^>]+(?:property|name)="(?:article:published_time|og:published_time|date|pubdate)"[^>]+content="([^"]+)"',
                         re.IGNORECASE),
              re.compile(r'<time[^>]+datetime="([^"]+)"', re.IGNORECASE))
_TAG = re.compile(r"<[^>]+>")


def readout_slug(slug: str) -> bool:
    return bool(STRICT.search(slug)) and not NOT_READOUT.search(slug)


def unique_words(words_by_cik: Mapping) -> dict:
    """{word: cik} for name words that belong to exactly one sponsor (lower case)."""
    owners = {}
    for cik, words in words_by_cik.items():
        for w in words:
            owners.setdefault(w.lower(), set()).add(cik)
    return {w: next(iter(c)) for w, c in owners.items() if len(c) == 1 and len(w) >= 4}


HEAD_TOKENS = 6        # a release's headline opens with the company's name


def company_of(slug: str, words: Mapping, head_tokens: int = HEAD_TOKENS) -> Optional[int]:
    """The one sponsor the slug's opening names, else None (none, or two different sponsors)."""
    hits = {words[t] for t in slug.split("-")[:head_tokens] if t in words}
    return next(iter(hits)) if len(hits) == 1 else None


def in_any_window(d: date, windows: Iterable) -> bool:
    return any(a <= d <= b for a, b in windows)


def published(page: str) -> Optional[date]:
    """The page's own publication date (structured data, meta, or a time element)."""
    for pat in _PUBLISHED:
        m = pat.search(page or "")
        if m:
            s = m.group(1).strip()
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00")[:25]).date()
            except ValueError:
                try:
                    return date.fromisoformat(s[:10])
                except ValueError:
                    continue
    return None


def article(page: str, slug: str) -> tuple:
    """-> (headline, body html): the first <h1> and what follows it; without one, the slug's words
    and the whole page."""
    m = _H1.search(page or "")
    if m:
        head = " ".join(_html.unescape(_TAG.sub(" ", m.group(1))).split())
        return head, page[m.end():]
    return slug.replace("-", " "), page or ""
