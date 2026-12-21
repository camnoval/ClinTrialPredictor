"""D-171 (2026-12-20): the news and release sites probe. Pure; the script is audit/probe_news_sites.py.

The route measured: a site's own sitemaps (listed in its robots.txt, the machine-readable index a
site publishes for crawlers) give every article's address and date; the address's slug carries the
headline ("alnylam-and-sanofi-report-positive-topline-results-from-apollo-..."). So a release or
article can be found by company, date and readout words without opening the page. Each site is
measured against what we already know: the scorer's 333 events (does the site hold an address
naming the company within a few days of the event?), D-167's 13 readouts SEC missed, and whether
what it holds leans toward met or not-met trials.
"""
from __future__ import annotations

import gzip
import re
from datetime import date, datetime
from typing import Iterable, Optional

SITES = (   # (name, home) -- every site is asked for robots.txt first; nothing is fetched it disallows
    ("BioSpace", "https://www.biospace.com"),
    ("Fierce Biotech", "https://www.fiercebiotech.com"),
    ("Fierce Pharma", "https://www.fiercepharma.com"),
    ("GlobeNewswire", "https://www.globenewswire.com"),
    ("PR Newswire", "https://www.prnewswire.com"),
    ("Business Wire", "https://www.businesswire.com"),
    ("Endpoints News", "https://endpts.com"),
    ("STAT", "https://www.statnews.com"),
    ("PMLive", "https://pmlive.com"),
    ("Clinical Leader", "https://www.clinicalleader.com"),
)
FIRST_YEAR, LAST_YEAR = 2016, 2026
MATCH_DAYS = 5                    # an address within this many days of the event (filing lags release)
READOUT_SLUG = re.compile(r"(top-?line|primary-endpoint|met-|meets-|did-not-meet|results|data|phase-(1|2|3|i|ii|iii)"
                          r"|positive|trial|study|readout)", re.IGNORECASE)
_SITEMAP_LINE = re.compile(r"^\s*sitemap:\s*(\S+)", re.IGNORECASE | re.MULTILINE)
_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>(?:\s*<lastmod>\s*([^<\s]+)\s*</lastmod>)?", re.IGNORECASE)
_DATE_IN_URL = re.compile(r"(?<!\d)(20\d{2})[-/_]?(0[1-9]|1[0-2])(?:[-/_]?([0-2]\d|3[01]))?(?!\d)")


def robots_sitemaps(text: str) -> list:
    """The Sitemap: lines of a robots.txt, in order, without repeats."""
    out = []
    for m in _SITEMAP_LINE.finditer(text or ""):
        if m.group(1) not in out:
            out.append(m.group(1))
    return out


def disallowed(robots: str, path: str, agent: str = "*") -> bool:
    """A plain reading of robots.txt for one agent group ('*'): True when a Disallow rule's prefix
    begins the path and no longer Allow rule does. Fail closed on nothing (an empty file allows)."""
    groups, current, rules = [], None, []
    for raw in (robots or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if current is not None and rules:
                groups.append((current, rules))
                current, rules = None, []
            current = (current or []) + [v.lower()]
        elif k in ("allow", "disallow") and current is not None:
            rules.append((k, v))
    if current is not None:
        groups.append((current, rules))
    mine = [r for agents, r in groups if agent in agents] or [r for agents, r in groups if "*" in agents]
    best = None
    for rules in mine:
        for k, v in rules:
            if v and path.startswith(v) and (best is None or len(v) > len(best[1])):
                best = (k, v)
    return best is not None and best[0] == "disallow"


def body_text(raw: bytes) -> str:
    """A sitemap body, gunzipped when it is gzip."""
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            return ""
    return raw.decode("utf-8", "replace")


def parse_sitemap(text: str) -> tuple:
    """-> (is an index, [(address, lastmod date or None)])."""
    index = "<sitemapindex" in text[:2000].lower()
    out = []
    for m in _LOC.finditer(text):
        out.append((m.group(1).replace("&amp;", "&"), _date(m.group(2))))
    return index, out


def _date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.strip().replace("Z", "+00:00")[:25]).date()
    except ValueError:
        try:
            return date.fromisoformat(s.strip()[:10])
        except ValueError:
            return None


def url_month(url: str) -> Optional[tuple]:
    """(year, month) a sitemap's or article's address carries ('sitemap-202607.xml',
    '/news/home/20170920005550/', '/2022/08/08/'); None when it carries none."""
    m = _DATE_IN_URL.search(url)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def in_years(url: str, lastmod: Optional[date], first: int = FIRST_YEAR, last: int = LAST_YEAR) -> bool:
    """Worth following: an address dated inside the years, or undated (it cannot be told)."""
    ym = url_month(url)
    if ym is not None:
        return first <= ym[0] <= last
    if lastmod is not None:
        return lastmod.year >= first
    return True


def slug(url: str) -> str:
    """The address's last meaningful path part, lower case, with separators as hyphens."""
    path = url.split("?", 1)[0].rstrip("/")
    parts = [p for p in path.split("/") if p]
    last = parts[-1] if parts else ""
    if re.fullmatch(r"[\d.]+(html?)?|index\.html?|en", last) and len(parts) > 1:
        last = parts[-2]
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\.html?$", "", last.lower())).strip("-")


def names_company(s: str, word: str) -> bool:
    """The company's address word stands as a whole token of the slug."""
    w = re.sub(r"[^a-z0-9]+", "-", (word or "").lower()).strip("-")
    return bool(w) and re.search(rf"(?:^|-){re.escape(w)}(?:-|$)", s) is not None


def readout_slug(s: str) -> bool:
    return bool(READOUT_SLUG.search(s))


def article_date(url: str, lastmod: Optional[date]) -> Optional[date]:
    """The day an address carries (newswires put it in the path), else the sitemap's lastmod."""
    from trial_pos.services import market_anyfiler as AF          # Business Wire's and GlobeNewswire's forms
    d = AF.address_date(url)
    if d is not None:
        return d
    m = re.search(r"(?<!\d)(20\d{2})[-/](0[1-9]|1[0-2])[-/]([0-2]\d|3[01])(?!\d)", url)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    return lastmod


def near(d: Optional[date], target: date, days: int = MATCH_DAYS) -> bool:
    return d is not None and abs((d - target).days) <= days


def found_share(found: Iterable[bool]) -> tuple:
    f = list(found)
    return sum(f), len(f)
