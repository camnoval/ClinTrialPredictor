"""D-180 (2026-12-20): a company's size at a readout, from SEC's company facts and the day's actual
close. Pure logic; the scripts are audit/fetch_company_facts.py and audit/size_by_company.py.

Shares outstanding: dei EntityCommonStockSharesOutstanding (each filing's cover), else us-gaap
CommonStockSharesOutstanding; the value used on a day is the one with the latest period end among
those FILED on or before that day (public then), refused when that end is over MAX_STALE_DAYS old.
A foreign filer's count (20-F, 40-F, 6-K) is refused: its shares are ordinary shares, its US price an
ADS's, and the ratio is not in the facts. The price is the ACTUAL close: Yahoo's quote close is
split-adjusted, so every split after the day is undone (a 1-for-10 reverse split multiplies the
earlier adjusted closes by 10); Tiingo's 'close' is already the actual one. Fail closed: unknown,
never guessed.
"""
from __future__ import annotations

import bisect
import json
import math
from datetime import date, datetime, timezone
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
MAX_STALE_DAYS = 400              # a share count over this old on the day is refused
FOREIGN_FORMS = frozenset(("20-F", "20-F/A", "40-F", "40-F/A", "6-K", "6-K/A"))
CONCEPTS = (("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding"))
FLOAT_CONCEPT = ("dei", "EntityPublicFloat")
# D-180, fixed before the run: the bands (US dollars of market value at day -5)
BANDS = ((300e6, "under $300 million"), (2e9, "$300 million to $2 billion"), (10e9, "$2 billion to $10 billion"),
         (float("inf"), "over $10 billion"))
UNKNOWN = "size unknown"
BAND_NAMES = tuple(b for _c, b in BANDS) + (UNKNOWN,)


class Fact(NamedTuple):
    end: date
    filed: date
    value: float
    form: str


class NoFacts(Exception):
    """SEC answered that it holds no company facts for the CIK."""


def _d(x) -> Optional[date]:
    try:
        return date.fromisoformat(str(x)[:10])
    except ValueError:
        return None


def parse_facts(body: bytes, concept: tuple, unit: str) -> list:
    """Company facts JSON -> [Fact] for one concept and unit; [] when absent. NoFacts for SEC's
    'not found' answer; ValueError for anything that is not company facts at all."""
    try:
        doc = json.loads(body)
    except ValueError:
        raise ValueError("not a company-facts response")
    if not isinstance(doc, dict):
        raise ValueError("not a company-facts response")
    if "facts" not in doc:
        if "cik" in doc or doc.get("message") or doc.get("error"):
            raise NoFacts(str(doc.get("message") or doc.get("error") or "no facts"))
        raise ValueError("not a company-facts response")
    rows = (((doc.get("facts") or {}).get(concept[0]) or {}).get(concept[1]) or {}).get("units", {}).get(unit) or []
    out = []
    for r in rows:
        end, filed = _d(r.get("end")), _d(r.get("filed"))
        try:
            v = float(r.get("val"))
        except (TypeError, ValueError):
            continue
        if end and filed and v > 0:
            out.append(Fact(end, filed, v, str(r.get("form") or "")))
    return sorted(out)


def shares(body: bytes) -> list:
    """The first concept of CONCEPTS that holds any share count."""
    for c in CONCEPTS:
        f = parse_facts(body, c, "shares")
        if f:
            return f
    return []


def value_as_of(facts: Sequence[Fact], day: date, max_stale: int = MAX_STALE_DAYS) -> tuple:
    """-> (value, Fact) public on `day`, or (None, reason)."""
    seen = [f for f in facts if f.filed <= day and f.end <= day]
    if not seen:
        return None, "nothing filed by then"
    end = max(f.end for f in seen)
    pick = max((f for f in seen if f.end == end), key=lambda f: (f.filed, f.value))
    if (day - pick.end).days > max_stale:
        return None, "the latest count is over 400 days old"
    if pick.form.upper() in FOREIGN_FORMS:
        return None, "a foreign filer's count (ordinary shares against an ADS price)"
    return pick.value, pick


def yahoo_actual_closes(body: bytes) -> dict:
    """Yahoo's chart response -> {date: actual close}: the quote close with every later split undone."""
    doc = json.loads(body)
    res = (doc.get("chart") or {}).get("result") or []
    if not res:
        return {}
    r = res[0]
    offset = int((r.get("meta") or {}).get("gmtoffset") or 0)
    stamps = r.get("timestamp") or []
    close = (((r.get("indicators") or {}).get("quote") or [{}])[0] or {}).get("close") or []
    if len(close) != len(stamps):
        return {}
    day = lambda t: datetime.fromtimestamp(int(t) + offset, tz=timezone.utc).date()      # noqa: E731
    splits = []
    for s in ((r.get("events") or {}).get("splits") or {}).values():
        try:
            num, den = float(s["numerator"]), float(s["denominator"])
        except (KeyError, TypeError, ValueError):
            continue
        if num > 0 and den > 0:
            splits.append((day(s["date"]), num / den))
    splits.sort()
    days = [d for d, _r in splits]
    # cumulative factor of the splits strictly after each day
    suffix = [1.0] * (len(splits) + 1)
    for i in range(len(splits) - 1, -1, -1):
        suffix[i] = suffix[i + 1] * splits[i][1]
    out = {}
    for t, c in zip(stamps, close):
        if c is None or not (c > 0):
            continue
        d = day(t)
        out[d] = float(c) * suffix[bisect.bisect_right(days, d)]
    return out


def tiingo_actual_closes(body: bytes) -> dict:
    out = {}
    for r in json.loads(body):
        try:
            d, c = date.fromisoformat(str(r["date"])[:10]), float(r["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if c > 0:
            out[d] = c
    return out


def band(market_value: Optional[float]) -> str:
    if market_value is None or not (market_value > 0) or market_value != market_value:
        return UNKNOWN
    for cap, name in BANDS:
        if market_value < cap:
            return name
    return BANDS[-1][1]


def log_ratio_within(a: float, b: float, factor: float = 3.0) -> bool:
    """The control: two sizes of one company agree within a factor."""
    return a > 0 and b > 0 and abs(math.log(a / b)) <= math.log(factor)


def split_ceiling_vs_phase(version_is_retail: bool, wl: Iterable[float], ws: Iterable[float], met: Iterable[float],
                           phase_rate: Iterable[float], jump: float) -> float:
    """D-178 RESULT's correction: the ceiling against a market that knows each trial's phase rate.
    The excess (met minus phase rate) of the long book over every trial's (retail), or over the
    short book's (institutional; every trial's when it has no short book)."""
    import numpy as np
    ex = np.asarray(list(met), dtype=float) - np.asarray(list(phase_rate), dtype=float)
    wl, ws = np.asarray(list(wl), dtype=float), np.asarray(list(ws), dtype=float)
    if wl.sum() <= 0 and (version_is_retail or ws.sum() <= 0):
        return float("nan")
    base = float(ex.mean())
    hi = float((wl * ex).sum() / wl.sum()) if wl.sum() > 0 else base
    lo = float((ws * ex).sum() / ws.sum()) if (not version_is_retail and ws.sum() > 0) else base
    return jump * (hi - lo)
