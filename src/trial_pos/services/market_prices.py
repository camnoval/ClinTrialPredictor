"""D-165 (2026-12-18): step 3 of the market reaction test, prices (D-154), with D-164's day 0 and
D-165's three legs. Pure: the script (audit/fetch_prices.py) does the fetching and the files.

Day 0 (D-164, condition 3): the release's own date, where the document's opening states one 1 to
DAY0_MAX_LAG_DAYS calendar days before the filing date in a dateline-like context (a newswire
dateline, "On <date>, the Company announced", "press release dated <date>", "Issued: <date>", an
8-K cover's period of report); the earliest such date; else the filing date. Sheet 4 found three
right documents filed 3 to 6 days after their release (rows 3, 4, 37), and D-154's -1 to +1 window
would have missed their reactions. A date in any other context (a balance-sheet date, a meeting
date) never moves day 0.

Prices: Yahoo's daily chart (adjusted closes), one response per symbol. The trading calendar is the
benchmark's (XBI), so a day the stock did not trade is a missing day, never skipped over. Day 0's
index is the first benchmark trading day on or after day 0's date. A leg's abnormal return is the
stock's buy-and-hold return between two closes minus the benchmark's over the same closes.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
BENCHMARK = "XBI"                  # D-154: the biotech index, the headline benchmark
BROAD = "^GSPC"                    # D-154: the S&P 500, printed beside
HISTORY_FROM = date(2015, 1, 1)    # before the earliest run-up of a readout from 2017 on
DAY0_MAX_LAG_DAYS = 14             # an 8-K is due in 4 business days; sheet 4's 6-Ks lagged 6 days

# D-165: the legs, in benchmark trading days relative to day 0 (close of the first offset to close of
# the second). The announcement leg is D-154's days -1 to +1.
RUNUP, ANNOUNCEMENT, AFTER, HOLD = "run-up", "announcement", "after", "hold-through"
LEGS = ((RUNUP, -60, -2), (ANNOUNCEMENT, -2, 1), (AFTER, 1, 20))
HOLD_LEG = (HOLD, -60, 20)         # the three legs together: printed, no verdict of its own
ANNOUNCEMENT_DAYS = (-2, -1, 0, 1)   # D-154: an event lacking any of these closes lacks days -1 to +1
SPAN = (-60, 20)                   # every close any leg uses lies inside this span

# D-154: "a one-day move over 80% reversed the next day is printed and excluded (a split error)"
SPLIT_JUMP = 1.8                   # a close at least 1.8 times, or at most 1/1.8 of, the one before
SPLIT_BACK = 1.25                  # ... and the next close back within 1.25 times of the one before it

_MON = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
        r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
_MDY = _MON + r"\s+(\d{1,2})\s*(?:st|nd|rd|th)?,?\s+(\d{4})"
_DMY = r"(\d{1,2})\s+" + _MON + r",?\s+(\d{4})"
_DATE = rf"(?:{_MDY}|{_DMY})"
_WIRE = (r"(?:globe\s*newswire|prnewswire|pr\s+newswire|business\s*wire|accesswire|marketwired|/cnw/|"
         r"newsfile|access\s+newswire)")
# each context holds exactly one _DATE; the date's groups are read by _date_from
DATELINE_CONTEXTS = tuple(re.compile(p, re.IGNORECASE) for p in (
    _DATE + r"\s*[/(\-–—]*\s*" + _WIRE,                         # "June 06, 2022 (GLOBE NEWSWIRE)"
    _WIRE + r"\)?\s*[\-–—]+\s*" + _DATE,                        # "--(BUSINESS WIRE)--May 6, 2024"
    r"(?:,|;|[–—]|\s-)\s*" + _DATE + r"\s*(?:[–—]|--|\s-\s)",    # "Mass., April 28, 2020 –"
    _DATE + r",?\s*\d{1,2}[.:]\d{2}\s*(?:cet|cest|gmt|bst|et|est|edt)\b",  # "May 30 2018, 22.01 CET"
    r"\bon\s+" + _DATE + r",?\s+[^.]{0,80}?\b(?:announced|issued|released|reported|presented)\b",
    r"press\s+release.{0,60}?\b(?:dated|issued\s+on|issued)\s+" + _DATE,
    r"\bissued:?\s+" + _DATE,                                    # GSK: "Issued: 25 October 2023"
    r"\bfor\s+(?:immediate\s+)?release:?\s+" + _DATE,           # "FOR RELEASE OCTOBER 25, 2023"
))
XBRL_COVER = re.compile(r"\b[a-z]{1,6}-(20\d{2})(\d{2})(\d{2})\b")   # an 8-K cover's "arqt-20220606"
DAY0_RELEASE, DAY0_FILING = "release date", "filing date"

_MONTHS = {m: i + 1 for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}


def _date_from(groups: Sequence[Optional[str]]) -> Optional[date]:
    g = [x for x in groups if x is not None]
    if len(g) != 3:
        return None
    if g[0].isdigit():                       # day month year
        day, mon, year = g
    else:                                    # month day year
        mon, day, year = g
    try:
        return date(int(year), _MONTHS[mon[:3].lower()], int(day))
    except (KeyError, ValueError):
        return None


def stated_dates(text: str) -> list:
    """Every date the text states in a dateline-like context, sorted, without repeats."""
    out = set()
    for pat in DATELINE_CONTEXTS:
        for m in pat.finditer(text):
            d = _date_from(m.groups())
            if d is not None:
                out.add(d)
    for m in XBRL_COVER.finditer(text):
        try:
            out.add(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass
    return sorted(out)


def day0(lead: str, filed: date, max_lag: int = DAY0_MAX_LAG_DAYS) -> tuple:
    """-> (day 0's date, DAY0_RELEASE or DAY0_FILING). The earliest stated date 1 to max_lag days
    before the filing; else the filing date."""
    earlier = [d for d in stated_dates(lead or "") if 1 <= (filed - d).days <= max_lag]
    return (earlier[0], DAY0_RELEASE) if earlier else (filed, DAY0_FILING)


def yahoo_symbol(ticker: str) -> str:
    """'GSK:NYSE' -> 'GSK'; a share class 'BRK.B' -> 'BRK-B' (Yahoo's form); empty stays empty."""
    return (ticker or "").split(":", 1)[0].strip().upper().replace(".", "-")


def chart_params(start: date, end: date) -> dict:
    def ts(d: date) -> int:
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
    return {"period1": ts(start), "period2": ts(end + timedelta(days=1)), "interval": "1d",
            "includeAdjustedClose": "true", "events": "div|split"}


class NoData(Exception):
    """Yahoo answered that it holds no data for the symbol (delisted, unknown)."""


class SourceRefused(Exception):
    """A price source refused the request (a key needed, a limit page): not an answer about the symbol."""


class Series(NamedTuple):
    symbol: str
    name: str                 # Yahoo's longName (else shortName)
    instrument: str           # EQUITY, ETF, INDEX ...
    currency: str
    closes: Mapping           # date -> adjusted close


def parse_chart(body: bytes) -> Series:
    """Yahoo's chart response -> Series. NoData when Yahoo says it holds none; ValueError when the
    body is not a chart response at all (an error page: never cached)."""
    try:
        doc = json.loads(body)
        chart = doc["chart"]
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"not a chart response ({type(e).__name__})")
    err = chart.get("error")
    res = chart.get("result")
    if err or not res:
        desc = (err or {}).get("description") or (err or {}).get("code") or "empty result"
        raise NoData(str(desc))
    r = res[0]
    meta = r.get("meta") or {}
    stamps = r.get("timestamp") or []
    ind = r.get("indicators") or {}
    adj = ((ind.get("adjclose") or [{}])[0] or {}).get("adjclose")
    if adj is None:
        adj = ((ind.get("quote") or [{}])[0] or {}).get("close")
    if adj is None or len(adj) != len(stamps):
        if not stamps:
            raise NoData("no trading days in the range")
        raise ValueError("timestamps and closes differ in length")
    offset = int(meta.get("gmtoffset") or 0)
    closes = {}
    for t, c in zip(stamps, adj):
        if c is None or not (c > 0):
            continue
        closes[datetime.fromtimestamp(int(t) + offset, tz=timezone.utc).date()] = float(c)
    if not closes:
        raise NoData("no closes in the range")
    return Series(str(meta.get("symbol") or ""), str(meta.get("longName") or meta.get("shortName") or ""),
                  str(meta.get("instrumentType") or ""), str(meta.get("currency") or ""), closes)


# ---- the reuse guard: a delisted symbol can now belong to another company --------------------------
NAME_STOP = frozenset("""inc inc. incorporated corp corporation co company plc ltd limited llc lp sa s.a.
ag nv n.v. se ab asa as holding holdings group the and of de pharma pharmaceutical pharmaceuticals
therapeutics therapeutic therapies therapy biotherapeutics bio biotech biotechnology biosciences bioscience sciences
science biopharma biopharmaceutical biopharmaceuticals medical medicine medicines health healthcare
laboratories labs oncology genetics international global ads adr nasdaq nyse until from renamed
bought merger acquired by its with after same ticker owned majority medium status unchecked ipo
in""".split())   # the last two lines: the parent table's own wording, never a company's name


def name_words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) >= 3 and not w.isdigit() and w not in NAME_STOP}


def same_company(yahoo_name: str, our_text: str) -> bool:
    """True when Yahoo's name shares a distinctive word with our row for the company (its parent
    table text, which names renames too). Fail closed: no distinctive word on either side -> False."""
    a, b = name_words(yahoo_name), name_words(our_text)
    return bool(a and b and a & b)


# ---- the calendar and the legs ---------------------------------------------------------------------
class Calendar:
    """The benchmark's trading days, in order."""

    def __init__(self, days: Iterable[date]):
        self.days = sorted(set(days))
        self.index = {d: i for i, d in enumerate(self.days)}

    def on_or_after(self, d: date) -> Optional[int]:
        lo, hi = 0, len(self.days)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.days[mid] < d:
                lo = mid + 1
            else:
                hi = mid
        return lo if lo < len(self.days) else None

    def day(self, i: int) -> Optional[date]:
        return self.days[i] if 0 <= i < len(self.days) else None


def leg_return(stock: Mapping, bench: Mapping, cal: Calendar, i0: int, a: int, b: int) -> Optional[float]:
    """Abnormal return from the close of day a to the close of day b (offsets from day 0's index):
    the stock's return minus the benchmark's. None when either close is missing on either day."""
    da, db = cal.day(i0 + a), cal.day(i0 + b)
    if da is None or db is None:
        return None
    if da not in stock or db not in stock or da not in bench or db not in bench:
        return None
    return (stock[db] / stock[da] - 1.0) - (bench[db] / bench[da] - 1.0)


def has_days(stock: Mapping, cal: Calendar, i0: int, offsets: Iterable[int] = ANNOUNCEMENT_DAYS) -> bool:
    return all(cal.day(i0 + k) is not None and cal.day(i0 + k) in stock for k in offsets)


def split_error(stock: Mapping, cal: Calendar, i0: int, span: tuple = SPAN) -> Optional[date]:
    """The first day inside the span whose close jumps by SPLIT_JUMP times (up or down) from the
    previous close, while the next close comes back within SPLIT_BACK of the previous one: an
    unadjusted split, not a reaction. None when there is none."""
    days = [cal.day(i0 + k) for k in range(span[0], span[1] + 1)]
    have = [d for d in days if d is not None and d in stock]
    for p, d, n in zip(have, have[1:], have[2:]):
        jump = stock[d] / stock[p]
        back = stock[n] / stock[p]
        if (jump >= SPLIT_JUMP or jump <= 1 / SPLIT_JUMP) and 1 / SPLIT_BACK <= back <= SPLIT_BACK:
            return d
    return None
# ---- D-166 (2026-12-18): symbols renamed after the readout, and second sources for delisted ones -----
# A company still trading under a new symbol: Yahoo files its whole history under the new one. Each row
# sourced; the reuse guard still applies (the parent table's text names the new company).
RENAMED = {
    "OCUP": ("IRD", "Nasdaq Equity Corporate Actions Alert #2024-513: Ocuphire Pharma became Opus Genetics, "
                    "symbol IRD from 2024-10-24, same CUSIP 67577R102"),
}
STOOQ_URL = "https://stooq.com/q/d/l/"
TIINGO_META_URL = "https://api.tiingo.com/tiingo/daily/{symbol}"
TIINGO_PRICES_URL = "https://api.tiingo.com/tiingo/daily/{symbol}/prices"
CONTROL_SYMBOLS = ("AXSM", "VRTX")       # listed throughout 2019-2024: a second source must agree with Yahoo
AGREE_FROM, AGREE_TO = date(2019, 1, 1), date(2024, 12, 31)
MIN_AGREEMENT = 0.99                      # correlation of daily returns with Yahoo's on the controls
ENDED_BEFORE = date(2026, 12, 1)          # a delisted symbol's series has ended; a reused one trades on


def price_symbol(symbol: str) -> str:
    """The symbol Yahoo files the company's prices under today."""
    return RENAMED.get(symbol, (symbol, ""))[0]


def parse_stooq(body: bytes) -> dict:
    """Stooq's daily CSV -> {date: close}. NoData for Stooq's 'No data'; ValueError for anything
    else that is not its CSV (a limit page, a key request)."""
    text = body.decode("utf-8", "replace").strip()
    if not text or text.lower().startswith("no data"):
        raise NoData("no data at Stooq")
    lines = text.splitlines()
    head = [h.strip().lower() for h in lines[0].split(",")]
    if "date" not in head or "close" not in head:
        raise ValueError(f"not Stooq's CSV: {' '.join(text.split())[:120]}")
    i_d, i_c = head.index("date"), head.index("close")
    out = {}
    for ln in lines[1:]:
        cells = ln.split(",")
        try:
            d, c = date.fromisoformat(cells[i_d].strip()), float(cells[i_c])
        except (ValueError, IndexError):
            continue
        if c > 0:
            out[d] = c
    if not out:
        raise NoData("no closes at Stooq")
    return out


def parse_tiingo_meta(body: bytes) -> tuple:
    """Tiingo's ticker metadata -> (name, start date or None, end date or None). NoData when Tiingo
    says it does not know the ticker; ValueError for anything else."""
    try:
        doc = json.loads(body)
    except ValueError:
        raise ValueError("not a Tiingo response")
    if isinstance(doc, dict) and "detail" in doc and "ticker" not in doc:
        raise NoData(str(doc["detail"]))
    if not isinstance(doc, dict) or "ticker" not in doc:
        raise ValueError("not Tiingo's metadata")
    def d(x):
        try:
            return date.fromisoformat(str(x)[:10])
        except ValueError:
            return None
    return str(doc.get("name") or ""), d(doc.get("startDate")), d(doc.get("endDate"))


def parse_tiingo_prices(body: bytes) -> dict:
    """Tiingo's daily prices -> {date: adjusted close} (the close when no adjusted one)."""
    try:
        doc = json.loads(body)
    except ValueError:
        raise ValueError("not a Tiingo response")
    if isinstance(doc, dict) and "detail" in doc:
        raise NoData(str(doc["detail"]))
    if not isinstance(doc, list):
        raise ValueError("not Tiingo's price list")
    out = {}
    for r in doc:
        try:
            d = date.fromisoformat(str(r["date"])[:10])
            c = r.get("adjClose") if r.get("adjClose") is not None else r.get("close")
            c = float(c)
        except (KeyError, TypeError, ValueError):
            continue
        if c > 0:
            out[d] = c
    if not out:
        raise NoData("no closes at Tiingo")
    return out


def return_agreement(a: Mapping, b: Mapping, first: date = AGREE_FROM, last: date = AGREE_TO) -> tuple:
    """(correlation of daily returns on the days both hold, days compared); nan with under 100 days."""
    days = sorted(d for d in a if d in b and first <= d <= last)
    ra, rb = [], []
    for p, d in zip(days, days[1:]):
        ra.append(a[d] / a[p] - 1.0)
        rb.append(b[d] / b[p] - 1.0)
    if len(ra) < 100:
        return float("nan"), len(ra)
    n = len(ra)
    ma, mb = sum(ra) / n, sum(rb) / n
    sa = sum((x - ma) ** 2 for x in ra) ** 0.5
    sb = sum((y - mb) ** 2 for y in rb) ** 0.5
    if sa == 0 or sb == 0:
        return float("nan"), n
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / (sa * sb), n


def has_ended(closes: Mapping, before: date = ENDED_BEFORE) -> bool:
    """True when the series stops before `before`: the delisted company, not a later one reusing its symbol."""
    return bool(closes) and max(closes) < before


# ---- D-177 (2026-12-20): daily dollar volume, for the trading test's liquidity floor -----------------
def parse_chart_dollar_volume(body: bytes) -> dict:
    """Yahoo's chart response -> {date: unadjusted close times volume}; {} when it carries no volume.
    NoData and ValueError as parse_chart."""
    parse_chart(body)                                      # the same refusals as the closes
    r = json.loads(body)["chart"]["result"][0]
    offset = int((r.get("meta") or {}).get("gmtoffset") or 0)
    quote_ = ((r.get("indicators") or {}).get("quote") or [{}])[0] or {}
    close, vol = quote_.get("close"), quote_.get("volume")
    stamps = r.get("timestamp") or []
    if close is None or vol is None or len(close) != len(stamps) or len(vol) != len(stamps):
        return {}
    out = {}
    for t, c, v in zip(stamps, close, vol):
        if c is None or v is None or not (c > 0) or not (v > 0):
            continue
        out[datetime.fromtimestamp(int(t) + offset, tz=timezone.utc).date()] = float(c) * float(v)
    return out


def parse_tiingo_dollar_volume(body: bytes) -> dict:
    """Tiingo's daily prices -> {date: close times volume}. NoData and ValueError as parse_tiingo_prices."""
    parse_tiingo_prices(body)
    out = {}
    for r in json.loads(body):
        try:
            d = date.fromisoformat(str(r["date"])[:10])
            c, v = float(r["close"]), float(r["volume"])
        except (KeyError, TypeError, ValueError):
            continue
        if c > 0 and v > 0:
            out[d] = c * v
    return out


# ---- D-198 (2026-12-22): a rolling-hour request window (Tiingo limits per hour and per day, never per minute) -----
class RequestWindow:
    """At most `per_hour` requests in any rolling hour and `per_day` in a run. Tiingo's documentation: "We do not
    rate limit to minute or second"; its free plan allows 50 requests an hour and 1,000 a day. Requests go out back
    to back until the hour's allowance is used; then wait() says how long until the oldest one ages out."""

    def __init__(self, per_hour: int, per_day: int, hour: float = 3600.0):
        self.per_hour, self.per_day, self.hour = per_hour, per_day, hour
        self.times: list = []
        self.total = 0

    def wait(self, now: float) -> float:
        """Seconds to wait before the next request (0 when it may go now)."""
        self.times = [t for t in self.times if now - t < self.hour]
        if len(self.times) < self.per_hour:
            return 0.0
        return self.times[0] + self.hour - now + 1.0

    def day_used(self) -> bool:
        return self.total >= self.per_day

    def record(self, now: float) -> None:
        self.times.append(now)
        self.total += 1
