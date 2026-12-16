"""D-144 SP and SF / D-147 (2026-12-15): a sponsor's SEC filings, dated by the FILING date.

SP: the lead sponsor's CIK (tier-A name match, sponsor_coverage) filed a periodic report
before the trial registered, from SEC's quarterly form indexes (1994Q3 on). Periodic reports
are the annual and quarterly forms in PERIODIC_FORMS: D-144 names 10-K, 10-Q and 20-F; D-147
adds their small-business, transition, pre-2003 and Canadian forms (10-KSB was the small
company's 10-K until 2008, so leaving it out would make SP an era artefact). Amendments and
late-filing notices are not reports.
SF: from SEC's Financial Statement Data Sets (2009Q2 on), the last periodic filing before
registration, at most STALE_DAYS before it: cash and short-term investments at the period end,
and the cash runway in quarters from the operating cash flow. Dated by `filed`, never the
period end. Values are the filing's own (as first reported), taken at its own period end.
Pure: parsers over lines, rules over parsed rows.
"""
from __future__ import annotations

import gzip
import math
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Mapping, NamedTuple, Optional

INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{q}/{name}"
INDEX_NAMES = ("form.gz", "form.idx")        # the first one the server has, per quarter
FSDS_URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{year}q{q}.zip"
FIRST_INDEX_QUARTER = (1994, 3)              # EDGAR's indexes begin here
FIRST_FSDS_QUARTER = (2009, 2)               # D-144: the data sets, 2009Q2 on
# The last quarter closed before the pinned AACT snapshot (2026-10-01): no labelled trial
# registered later, and an open quarter's index is still being written.
LAST_QUARTER = (2026, 3)
LOCAL_DIR = "data/sec"
INDEX_DIR = f"{LOCAL_DIR}/full_index"
FSDS_DIR = f"{LOCAL_DIR}/fsds"
LATE_MANIFEST = "late_sources.manifest.json"
INDEX_ENCODING = "latin-1"                   # EDGAR's indexes are ASCII; latin-1 never fails
MAX_MALFORMED_SHARE = 0.001

PERIODIC_FORMS = frozenset({
    "10-K", "10-K405", "10-KSB", "10-KSB40", "10-KT", "10-KT405",
    "10-Q", "10-QSB", "10-QT",
    "20-F", "40-F",
})
SP_PUBLIC, SP_NOT_YET, UNKNOWN = "1", "0", ""

# SF: a filing older than this at registration is stale (an annual cadence plus a quarter's
# filing delay); the sponsor's state at registration is then unknown.
STALE_DAYS = 456
CASH_TAGS = ("CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",   # ASU 2016-18
             "Cash", "CashAndCashEquivalents")                                   # last: IFRS
SHORT_TERM_TAGS = ("ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
                   "AvailableForSaleSecuritiesCurrent", "MarketableSecuritiesCurrent",
                   "CurrentInvestments")
OPERATING_CASH_TAGS = ("NetCashProvidedByUsedInOperatingActivities",
                       "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
                       "CashFlowsFromUsedInOperatingActivities")
BALANCE_TAGS = frozenset(CASH_TAGS + SHORT_TERM_TAGS)
FLOW_TAGS = frozenset(OPERATING_CASH_TAGS)
RUNWAY_CAP_QUARTERS = 40.0                   # ten years; cash-generating sponsors sit here too
USD = "USD"


def quarters(first: tuple, last: tuple = LAST_QUARTER) -> list:
    out, (y, q) = [], first
    while (y, q) <= last:
        out.append((y, q))
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def index_local(year: int, q: int, name: str) -> str:
    return f"{INDEX_DIR}/{year}QTR{q}_{name}"


def fsds_local(year: int, q: int) -> str:
    return f"{FSDS_DIR}/{year}q{q}.zip"


def decode_index(body: bytes) -> str:
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return body.decode(INDEX_ENCODING)


def _date8(text: str) -> Optional[date]:
    t = text.strip().replace("-", "")
    if len(t) != 8 or not t.isdigit():
        return None
    try:
        return date(int(t[:4]), int(t[4:6]), int(t[6:]))
    except ValueError:
        return None


class IndexRow(NamedTuple):
    form: str
    company: str
    cik: int
    filed: date


def parse_form_index(lines: Iterable[str], forms: Optional[frozenset] = None) -> tuple:
    """A form.idx -> (rows, audit). Columns are found from the header line; the form type is
    the text before the company column, the CIK, date and file the last three fields.
    `forms`: keep only these form types, skipped before the line is split (an index holds
    hundreds of thousands of lines; the malformed share is then over the kept forms). With
    `forms`, a form type overflowing its column is counted and skipped: no wanted form is that
    long (12 characters or more).
    Raises ValueError without a header or with over MAX_MALFORMED_SHARE malformed lines."""
    rows, audit = [], {"lines": 0, "malformed": 0, "overflow": 0}
    col, started, bad = None, False, []
    for line in lines:
        line = line.rstrip("\r\n")
        if col is None:
            if line.startswith("Form Type") and "Company Name" in line:
                col = line.index("Company Name")
            continue
        if not started:
            started = set(line.strip()) == {"-"}
            continue
        if not line.strip():
            continue
        fits = line[col - 1:col] == " "
        if not fits:                          # a form type longer than its column
            audit["overflow"] += 1
            if forms is not None:
                # D-147 RESULT: these ("SCHEDULE 13G/A", "SEC STAFF ACTION") passed the filter
                # and reached SP's dates; no wanted form type is that long, so skip them all.
                continue
        elif forms is not None and line[:col].strip() not in forms:
            continue
        audit["lines"] += 1
        if fits:
            form, rest = line[:col].strip(), line[col:].split()
        else:
            parts = line.split()
            form, rest = parts[0], parts[1:]
        when = _date8(rest[-2]) if len(rest) >= 4 else None
        if when is None or not rest[-3].isdigit():
            audit["malformed"] += 1
            if len(bad) < 3:
                bad.append(line[:120])
            continue
        rows.append(IndexRow(form, " ".join(rest[:-3]), int(rest[-3]), when))
    if col is None:
        raise ValueError("no 'Form Type ... Company Name' header: not an EDGAR form index")
    if audit["lines"] and audit["malformed"] / audit["lines"] > MAX_MALFORMED_SHARE:
        raise ValueError(f"{audit['malformed']:,} of {audit['lines']:,} lines malformed: {bad}")
    return rows, audit


def periodic_dates(rows: Iterable[IndexRow], ciks: Iterable[int]) -> dict:
    """{cik: sorted periodic filing dates} for the wanted CIKs."""
    want = set(ciks)
    out = defaultdict(list)
    for r in rows:
        if r.cik in want and r.form in PERIODIC_FORMS:
            out[r.cik].append(r.filed)
    return {k: sorted(v) for k, v in out.items()}


def sponsor_public(dates: Optional[list], registration: Optional[date]) -> str:
    """SP for a MATCHED trial: SP_PUBLIC when a periodic report was filed strictly before
    registration, SP_NOT_YET when none was, UNKNOWN without a registration date."""
    if registration is None:
        return UNKNOWN
    return SP_PUBLIC if dates and dates[0] < registration else SP_NOT_YET


def still_reporting(dates: Optional[list], registration: Optional[date],
                    stale_days: int = STALE_DAYS) -> bool:
    """A diagnostic: some periodic report within stale_days before registration."""
    if not dates or registration is None:
        return False
    floor = registration - timedelta(days=stale_days)
    return any(floor <= d < registration for d in dates)


# ---- the Financial Statement Data Sets ------------------------------------------------------
class Filing(NamedTuple):
    adsh: str
    cik: int
    form: str
    period: date
    filed: date


def parse_sub(lines: Iterable[str], ciks: Iterable[int]) -> tuple:
    """sub.txt (tab-separated, with a header) -> (periodic filings of the wanted CIKs, rows
    read, rows malformed). Raises ValueError when a needed column is missing."""
    want = set(ciks)
    it = iter(lines)
    head = next(it, "").rstrip("\r\n").split("\t")
    need = ("adsh", "cik", "form", "period", "filed")
    if any(c not in head for c in need):
        raise ValueError(f"sub.txt lacks {[c for c in need if c not in head]}")
    at = {c: head.index(c) for c in need}
    out, n, bad = [], 0, 0
    for line in it:
        f = line.rstrip("\r\n").split("\t")
        n += 1
        try:
            cik = int(f[at["cik"]])
        except (ValueError, IndexError):
            bad += 1
            continue
        if cik not in want or f[at["form"]] not in PERIODIC_FORMS:
            continue
        period, filed = _date8(f[at["period"]]), _date8(f[at["filed"]])
        if period is None or filed is None:
            bad += 1
            continue
        out.append(Filing(f[at["adsh"]], cik, f[at["form"]], period, filed))
    return out, n, bad


def choose_filing(filings: Iterable[Filing], registration: Optional[date],
                  stale_days: int = STALE_DAYS) -> Optional[Filing]:
    """The last filing before registration and no more than stale_days before it; ties on
    the date broken by accession number (deterministic)."""
    if registration is None:
        return None
    floor = registration - timedelta(days=stale_days)
    ok = [f for f in filings if floor <= f.filed < registration]
    return max(ok, key=lambda f: (f.filed, f.adsh)) if ok else None


def parse_num(lines: Iterable[str], wanted: Mapping) -> dict:
    """num.txt -> {adsh: {tag: (value, uom, qtrs)}} for the wanted filings ({adsh: period}),
    the tags SF reads, at the filing's own period end, the whole entity (no co-registrant, no
    segment). Balance tags at qtrs 0; flow tags at the SHORTEST duration of 1 to 4 quarters."""
    it = iter(lines)
    head = next(it, "").rstrip("\r\n").split("\t")
    need = ("adsh", "tag", "ddate", "qtrs", "uom", "value")
    if any(c not in head for c in need):
        raise ValueError(f"num.txt lacks {[c for c in need if c not in head]}")
    at = {c: head.index(c) for c in need}
    extra = [head.index(c) for c in ("coreg", "segments") if c in head]
    tags = BALANCE_TAGS | FLOW_TAGS
    out = defaultdict(dict)
    for line in it:
        adsh, _, rest = line.partition("\t")
        if adsh not in wanted:
            continue
        f = line.rstrip("\r\n").split("\t")
        tag = f[at["tag"]]
        if tag not in tags or any(i < len(f) and f[i] for i in extra):
            continue
        if _date8(f[at["ddate"]]) != wanted[adsh] or f[at["value"]] == "":
            continue
        try:
            qtrs, value = int(f[at["qtrs"]]), float(f[at["value"]])
        except ValueError:
            continue
        if tag in BALANCE_TAGS and qtrs != 0:
            continue
        if tag in FLOW_TAGS and not 1 <= qtrs <= 4:
            continue
        old = out[adsh].get(tag)
        if old is None or (tag in FLOW_TAGS and qtrs < old[2]):
            out[adsh][tag] = (value, f[at["uom"]], qtrs)
    return dict(out)


class Financials(NamedTuple):
    liquid: float                    # cash + short-term investments, in `uom`
    uom: str
    cash_tag: str
    short_term_tag: str              # "" when none was reported (counted as 0)
    burn_per_quarter: Optional[float]   # operating cash flow per quarter; None unreported
    runway_quarters: Optional[float]    # None when the flow is unreported


def _first(values: Mapping, tags: Iterable[str]):
    for t in tags:
        if t in values:
            return t, values[t]
    return "", None


def financials(values: Mapping) -> Optional[Financials]:
    """One filing's tags -> Financials, or None without a cash tag."""
    ct, cash = _first(values, CASH_TAGS)
    if cash is None:
        return None
    st, short = _first(values, SHORT_TERM_TAGS)
    liquid = cash[0] + (short[0] if short is not None and short[1] == cash[1] else 0.0)
    ot, flow = _first(values, OPERATING_CASH_TAGS)
    burn = runway = None
    if flow is not None and flow[1] == cash[1]:
        burn = flow[0] / flow[2]
        runway = RUNWAY_CAP_QUARTERS if burn >= 0 else min(RUNWAY_CAP_QUARTERS,
                                                           max(liquid, 0.0) / -burn)
    return Financials(liquid, cash[1], ct, st if short is not None else "", burn, runway)


def log10_usd(f: Optional[Financials]) -> Optional[float]:
    if f is None or f.uom != USD or f.liquid <= 0:
        return None
    return math.log10(f.liquid)


# ---- D-149: sponsor signals derived from the form indexes and the data sets ----------------------
FINANCING_FORMS = frozenset({"S-1", "F-1", "S-3", "S-3ASR", "F-3", "F-3ASR",   # registrations
                             "424B1", "424B4", "424B5"})                       # offering prospectuses
DISTRESS_FORMS = frozenset({"NT 10-K", "NT 10-Q", "NT 20-F"})                # late-filing notices
CURRENT_FORMS = frozenset({"8-K", "6-K"})                                    # current reports
FORM_GROUPS = {"periodic": PERIODIC_FORMS, "financing": FINANCING_FORMS,
               "distress": DISTRESS_FORMS, "current": CURRENT_FORMS}
FINANCING_DAYS = 365
NEWLY_PUBLIC_DAYS = 1096                     # three years
DISTRESS_DAYS = 730
CURRENT_DAYS = 365
STATE_PRIVATE, STATE_NEW = "private", "newly_public"
STATE_ESTABLISHED, STATE_QUIET = "established_public", "gone_quiet"
# SF seen differently (D-149): only trials registered from the date every filer, the smallest
# included, reported in XBRL, so the data sets' start cannot become an era signal.
XBRL_ALL_FILERS = date(2011, 7, 1)
SIGNALS = ("sponsor_state", "recent_financing", "newly_public", "distress_notice", "gone_quiet",
           "years_public", "current_reports_12m")


def in_window(dates: Iterable[date], registration: date, days: int) -> list:
    """The dates d with registration - days <= d < registration."""
    floor = registration - timedelta(days=days)
    return [d for d in dates if floor <= d < registration]


def sponsor_signals(groups: Optional[Mapping], registration: Optional[date]) -> dict:
    """A matched sponsor's filings by group ({group: sorted dates}) and the registration date
    -> SIGNALS' values as the features hold them: "" (unknown) for an unmatched sponsor
    (groups None) or no registration date; "1"/"0" flags; numbers as text; years_public ""
    while the sponsor has never filed a periodic report."""
    if groups is None or registration is None:
        return {s: UNKNOWN for s in SIGNALS}
    periodic = [d for d in groups.get("periodic", ()) if d < registration]
    flag = lambda b: SP_PUBLIC if b else SP_NOT_YET  # noqa: E731
    if not periodic:
        state = STATE_PRIVATE
    elif not in_window(periodic, registration, STALE_DAYS):
        state = STATE_QUIET
    elif periodic[0] >= registration - timedelta(days=NEWLY_PUBLIC_DAYS):
        state = STATE_NEW
    else:
        state = STATE_ESTABLISHED
    years = f"{(registration - periodic[0]).days / 365.25:.3f}" if periodic else UNKNOWN
    return {"sponsor_state": state,
            "recent_financing": flag(in_window(groups.get("financing", ()), registration,
                                               FINANCING_DAYS)),
            "newly_public": flag(state == STATE_NEW),
            "distress_notice": flag(in_window(groups.get("distress", ()), registration,
                                              DISTRESS_DAYS)),
            "gone_quiet": flag(state == STATE_QUIET),
            "years_public": years,
            "current_reports_12m": str(len(in_window(groups.get("current", ()), registration,
                                                     CURRENT_DAYS)))}


# ---- D-150: dropping a pinned group without breaking verification -------------------------------
DROPPED_MANIFEST = "late_sources.dropped.json"
FSDS_GROUP = "sec_fsds"


def split_manifest(manifest: Mapping, group: str) -> tuple:
    """-> (the manifest without `group`'s files, a record of those files: url, path, bytes and
    SHA-256 each, enough to download and verify them again). Raises ValueError when the group
    has no files (nothing to drop) or every file is in it (the manifest would be empty)."""
    keep = [f for f in manifest["files"] if f["group"] != group]
    drop = [f for f in manifest["files"] if f["group"] == group]
    if not drop:
        raise ValueError(f"no {group} files in the manifest: nothing to drop")
    if not keep:
        raise ValueError(f"every file is {group}: dropping them would empty the manifest")
    rest = {k: v for k, v in manifest.items() if k != "files"}
    return {**rest, "files": keep}, {"dropped_group": group, "from_manifest": rest, "files": drop}

