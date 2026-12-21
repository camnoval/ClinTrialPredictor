"""D-168 (2026-12-18): the overnight run's pure logic. Two parts.

1. Any filer (SEC only). D-167 RESULT found readouts no sponsor filing holds: Alnylam's APOLLO
   topline was dated by Arbutus's 8-K (its licensor), Karuna's EMERGENT-2 by Zai Lab's (its partner).
   For every trial, SEC's full-text search is asked for the trial's own distinctive strings across
   ALL filers' 8-Ks and 6-Ks in a wide window: its NCT number, its study codes, its drug code names
   (letters with digits, e.g. "SER-287"). A hit from any filer can date the readout; the stock stays
   the sponsor's at the time (D-154). Nothing is matched or read for outcomes here.
2. The web archive probe. Newswire copies of releases outlive the companies (Karuna's EMERGENT-2
   release is still on Business Wire, the date in its address). The Internet Archive's documented
   CDX index lists archived addresses with their capture times; newswire addresses carry the
   company's name in their slug. The probe asks it, for a few dozen trials, whether a newswire
   release of the company exists in the trial's window: a measurement of the route, not a build.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

from trial_pos.services import market_linking as L

WIDE_BEFORE_DAYS = 120     # an early stop announced before primary completion (D-167 RESULT: CASCADE)
WIDE_AFTER_DAYS = 540      # a final topline after the corpus's 365 days (D-167 RESULT: Annamycin)
MAX_QUERIES_PER_TRIAL = 4  # the NCT number, then codes, then drug codes
MAX_DRUG_CODES = 2
MAX_DOCS_PER_TRIAL = 25    # documents fetched per trial, other filers first, earliest first
EVENT_FORMS_NOTE = "8-K, 8-K/A, 6-K, 6-K/A (filtered locally on each hit)"
KIND_NCT, KIND_CODE, KIND_DRUG_CODE = "NCT number", "study code", "drug code"
_DRUG_CODE = re.compile(r"^[A-Za-z]{1,6}[\s\-]?\d{2,7}[A-Za-z0-9\-]*$")


def wide_window(primary_completion: date) -> tuple:
    return (primary_completion - timedelta(days=WIDE_BEFORE_DAYS),
            primary_completion + timedelta(days=WIDE_AFTER_DAYS))


def drug_codes(names: Iterable[str]) -> list:
    """Drug names that are codes (letters then digits: 'SER-287', 'BMS-986012', 'ANAVEX2-73'),
    distinct ignoring case, at most MAX_DRUG_CODES, in the order given."""
    out, seen = [], set()
    for n in names:
        v = (n or "").strip()
        if not _DRUG_CODE.match(v) or not L.usable_code(v):
            continue
        k = re.sub(r"[^A-Za-z0-9]", "", v).upper()
        if k in seen:
            continue
        seen.add(k)
        out.append(v)
        if len(out) >= MAX_DRUG_CODES:
            break
    return out


class Query(NamedTuple):
    nct: str
    kind: str
    value: str
    q: str


def trial_queries(nct: str, codes: Sequence[str], names: Sequence[str]) -> list:
    """The trial's queries, strongest first, at most MAX_QUERIES_PER_TRIAL: the NCT number, its
    study codes, its drug codes. Each value searched as one quoted phrase."""
    out = [Query(nct, KIND_NCT, nct, f'"{nct}"')]
    seen = {nct.upper()}
    for kind, values in ((KIND_CODE, codes), (KIND_DRUG_CODE, drug_codes(names))):
        for v in values:
            clean = v.replace('"', "").strip()
            key = re.sub(r"[^A-Za-z0-9]", "", clean).upper()
            if not clean or key in seen:
                continue
            seen.add(key)
            out.append(Query(nct, kind, clean, f'"{clean}"'))
    return out[:MAX_QUERIES_PER_TRIAL]


def all_filer_params(q: str, first: date, last: date, offset: int = 0) -> dict:
    """SEC full-text search parameters with no company filter (every filer) and NO forms filter:
    D-159 RESULT 3 found SEC's forms parameter drops what it should keep (17 of 19 controls found
    without it, 0 with it), and D-168 RESULT repeated the loss (6 of 266). The forms are filtered
    here, on each hit's root forms (market_events.EVENT_FORMS)."""
    return {"q": q, "dateRange": "custom", "startdt": first.isoformat(), "enddt": last.isoformat(),
            "from": str(offset)}


CONTROL_TRIALS = 20        # D-168 RESULT: a bulk search starts only after it finds what is known to exist
CONTROL_MIN_SHARE = 0.75
CONTROL_SEED = 20261219


def control_draw(pairs: Iterable, n: int = CONTROL_TRIALS, seed: int = CONTROL_SEED) -> list:
    """Positive controls: (nct, document url) pairs where the trial's NCT number is known to stand in
    the document's text; one per trial, drawn from the sorted pairs."""
    import random
    first = {}
    for nct, url in sorted(set(pairs)):
        first.setdefault(nct, url)
    keys = sorted(first)
    random.Random(seed).shuffle(keys)
    return [(k, first[k]) for k in keys[:n]]


def control_passes(found: int, tried: int, share: float = CONTROL_MIN_SHARE) -> bool:
    return tried > 0 and found / tried >= share


def keep_docs(hits: Iterable, sponsor_cik: int, held: set, cap: int = MAX_DOCS_PER_TRIAL) -> list:
    """The hits worth fetching for one trial: not already held; other filers' first (the new
    information), then the sponsor's; each group earliest first; at most `cap`. Hits are
    (filed, url, cik) tuples."""
    fresh = {}
    for filed, url, cik in hits:
        if url not in held and url not in fresh:
            fresh[url] = (filed, url, cik)
    rows = sorted(fresh.values(), key=lambda h: (int(h[2] or 0) == int(sponsor_cik), h[0], h[1]))
    return rows[:cap]


# ---- the web archive probe -------------------------------------------------------------------------
CDX_URL = "https://web.archive.org/cdx/search/cdx"
WIRES = (   # (name, address prefix for a month, whether the address carries the publication date)
    ("Business Wire", "businesswire.com/news/home/{y}{m:02d}", True),
    ("GlobeNewswire", "globenewswire.com/news-release/{y}/{m:02d}/", True),
    ("PR Newswire", "prnewswire.com/news-releases/", False),
)
READOUT_SLUG = re.compile(r"(top-?line|primary-endpoint|phase-[1-3i]+|results|data|met-|positive|trial|study)",
                          re.IGNORECASE)
_BW_DATE = re.compile(r"/news/home/(\d{8})\d*/")
_GN_DATE = re.compile(r"/news-release/(\d{4})/(\d{2})/(\d{2})/")


def months(first: date, last: date) -> list:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def slug_word(name: str) -> Optional[str]:
    """The company's most distinctive name word for an address filter: the longest of
    name_words (ties: the first), at least 4 letters; None when there is none."""
    words = [w for w in re.findall(r"[A-Za-z0-9]+", name or "") if w.lower() in _words(name)]
    words = [w for w in words if len(w) >= 4 and not w.isdigit()]
    if not words:
        return None
    return max(words, key=len)


def _words(name: str) -> set:
    from trial_pos.services import market_prices as MP
    return MP.name_words(name)


def cdx_params(prefix: str, word: str, first: Optional[date] = None, last: Optional[date] = None) -> dict:
    """A CDX query: archived addresses under the prefix whose address holds the word (any case)."""
    p = {"url": prefix, "matchType": "prefix", "output": "json", "fl": "timestamp,original,statuscode",
         "filter": f"original:(?i).*{re.escape(word)}.*", "collapse": "urlkey", "limit": "2000"}
    if first is not None:
        p["from"] = first.strftime("%Y%m%d")
    if last is not None:
        p["to"] = last.strftime("%Y%m%d")
    return p


def parse_cdx(body: bytes) -> list:
    """CDX JSON -> [(capture timestamp, address)], the header row dropped. ValueError when the
    body is not CDX JSON (an error page: never cached)."""
    text = body.decode("utf-8", "replace").strip()
    if not text:
        return []
    try:
        rows = json.loads(text)
    except ValueError:
        raise ValueError(f"not CDX JSON: {' '.join(text.split())[:120]}")
    if not isinstance(rows, list):
        raise ValueError("CDX JSON is not a list")
    out = []
    for r in rows[1:] if rows and rows[0] and rows[0][0] == "timestamp" else rows:
        if isinstance(r, list) and len(r) >= 2:
            out.append((str(r[0]), str(r[1])))
    return out


def address_date(address: str) -> Optional[date]:
    """The publication date a newswire address carries (Business Wire, GlobeNewswire); None else."""
    m = _BW_DATE.search(address)
    if m:
        try:
            s = m.group(1)
            return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
        except ValueError:
            return None
    m = _GN_DATE.search(address)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def readout_slug(address: str) -> bool:
    return bool(READOUT_SLUG.search(address.rsplit("/", 1)[-1] or address))
