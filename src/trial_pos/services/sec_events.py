"""D-208 (2026-12-24): filing events from SEC's quarterly form indexes (on disk), for strategies borrowed from other
markets. Pure; audit/registry_events.py runs it. Rules fixed before any return is read.

  LATE_FILING      NT 10-K, NT 10-Q or NT 20-F: a late-filing notice (the earnings-delay literature: a report late
                   against its own schedule carries bad news)                                              short
  SHELF            S-3, S-3ASR, F-3, F-3ASR, S-1 or F-1 (a registration: dilution to come)                short
  FINANCING_PRE    424B1, 424B4 or 424B5 (an offering priced) while the company has an active phase 2 or later
                   trial due within PRE_READOUT_DAYS (management raising before its readout)                short
  FINANCING_OTHER  the same offerings at any other time                                                    short
  SPECIALIST_STAKE an original SC 13D or SC 13G (a new 5% stake; SCHEDULE 13D/13G from December 2024) filed by a
                   fund on SPECIALISTS, a list fixed before any return (the specialist-ownership literature)  long

A 13D or 13G is listed once for each party (the subject company and the filer) under the same accession number; the
filer is the party whose name is on the list. The caller checks that most accessions name two parties before using it.
Day 0 is the filing date. A company's repeats of one kind within DEDUPE_DAYS are one event (the first).
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Dict, Iterable, List, NamedTuple, Optional, Sequence

LATE = frozenset({"NT 10-K", "NT 10-Q", "NT 20-F"})
SHELF = frozenset({"S-3", "S-3ASR", "F-3", "F-3ASR", "S-1", "F-1"})
OFFERING = frozenset({"424B1", "424B4", "424B5"})
CURRENT = frozenset({"8-K", "6-K"})
STAKE = frozenset({"SC 13D", "SC 13G", "SCHEDULE 13D", "SCHEDULE 13G"})
LONG_FORMS = ("SCHEDULE 13D/A", "SCHEDULE 13G/A", "SCHEDULE 13D", "SCHEDULE 13G")     # wider than the form column
WANTED = LATE | SHELF | OFFERING | CURRENT | STAKE | {f + "/A" for f in STAKE}
PRE_READOUT_DAYS = 180
DEDUPE_DAYS = 7
KINDS = ("LATE_FILING", "SHELF", "FINANCING_PRE", "FINANCING_OTHER", "SPECIALIST_STAKE")
DIRECTION = {"LATE_FILING": -1, "SHELF": -1, "FINANCING_PRE": -1, "FINANCING_OTHER": -1, "SPECIALIST_STAKE": +1}
# Biotech specialist funds, matched as words inside the filer's name (upper case). Fixed 2026-12-24, before any
# return; public-equity specialists named in the trade press and 13F trackers, not generalists or venture firms.
SPECIALISTS = ("BAKER BROS", "RA CAPITAL", "PERCEPTIVE ADVISORS", "ORBIMED", "DEERFIELD MANAGEMENT", "ECOR1",
               "REDMILE", "BOXER CAPITAL", "BIOTECHNOLOGY VALUE FUND", "BVF PARTNERS", "CORMORANT", "VENBIO",
               "AVORO", "FAIRMOUNT FUNDS", "RTW INVESTMENTS", "LOGOS GLOBAL", "VIVO CAPITAL", "COMMODORE CAPITAL",
               "SUVRETTA", "ADAR1", "FRAZIER LIFE SCIENCES", "TANG CAPITAL", "STONEPINE", "SAMSARA BIOCAPITAL",
               "DEEP TRACK", "CASDIN", "ARMISTICE CAPITAL", "GREAT POINT PARTNERS", "ROCK SPRINGS CAPITAL",
               "BLACKSTONE LIFE SCIENCES", "SOLEUS CAPITAL", "OCTAGON CAPITAL", "AISLING CAPITAL")
_TAIL = re.compile(r"\s(\d{1,10})\s+(\d{4}-\d{2}-\d{2}|\d{8})\s+(\S+)\s*$")


class Row(NamedTuple):
    form: str
    company: str
    cik: int
    filed: date
    accession: str


class Filing(NamedTuple):
    kind: str
    cik: int
    day0: date
    detail: str


def _d(s: str) -> Optional[date]:
    s = s.replace("-", "")
    try:
        return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    except ValueError:
        return None


def parse_index(lines: Iterable[str], wanted: frozenset = WANTED) -> tuple:
    """A form.idx -> (rows of the wanted forms, {'lines', 'kept', 'malformed'}). Unlike sec_filings.parse_form_index it
    keeps the accession (the file name's last part) and reads the SCHEDULE 13D/13G forms that overflow the column."""
    rows, audit = [], {"lines": 0, "kept": 0, "malformed": 0}
    col, started = None, False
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
        audit["lines"] += 1
        if line[col - 1:col] == " ":
            form = line[:col].strip()
            rest = line[col:]
        else:
            form = next((f for f in LONG_FORMS if line.startswith(f + " ")), "")
            rest = line[len(form):] if form else ""
        if form not in wanted:
            continue
        m = _TAIL.search(rest)
        when = _d(m.group(2)) if m else None
        if not m or when is None:
            audit["malformed"] += 1
            continue
        acc = m.group(3).rsplit("/", 1)[-1]
        acc = acc[:-4] if acc.endswith(".txt") else acc
        rows.append(Row(form, rest[:m.start()].strip(), int(m.group(1)), when, acc))
        audit["kept"] += 1
    if col is None:
        raise ValueError("no 'Form Type ... Company Name' header: not an EDGAR form index")
    return rows, audit


def specialist(name: str) -> Optional[str]:
    up = " " + re.sub(r"[^A-Z0-9]+", " ", (name or "").upper()) + " "
    for s in SPECIALISTS:
        if f" {s} " in up:
            return s
    return None


def stakes(rows: Sequence[Row], subjects: set) -> tuple:
    """(filings of SPECIALIST_STAKE, {'accessions', 'two_parties', 'by_fund': {fund: n}})."""
    by_acc: Dict[str, List[Row]] = {}
    for r in rows:
        if r.form in STAKE:
            by_acc.setdefault(r.accession, []).append(r)
    out, two, by_fund = [], 0, {}
    for acc, rs in by_acc.items():
        ciks = {r.cik for r in rs}
        two += len(ciks) >= 2
        funds = [(specialist(r.company), r) for r in rs]
        funds = [(f, r) for f, r in funds if f]
        if not funds:
            continue
        fund, frow = funds[0]
        for r in rs:
            if r.cik in subjects and r.cik != frow.cik:
                out.append(Filing("SPECIALIST_STAKE", r.cik, r.filed, fund))
                by_fund[fund] = by_fund.get(fund, 0) + 1
    return out, {"accessions": len(by_acc), "two_parties": two, "by_fund": by_fund}


def filings(rows: Sequence[Row], subjects: set, pre_readout) -> List[Filing]:
    """LATE_FILING, SHELF and the offerings for the subject companies; pre_readout(cik, day) -> bool says whether the
    company then had an active phase 2 or later trial due within PRE_READOUT_DAYS."""
    out = []
    for r in rows:
        if r.cik not in subjects:
            continue
        if r.form in LATE:
            out.append(Filing("LATE_FILING", r.cik, r.filed, r.form))
        elif r.form in SHELF:
            out.append(Filing("SHELF", r.cik, r.filed, r.form))
        elif r.form in OFFERING:
            out.append(Filing("FINANCING_PRE" if pre_readout(r.cik, r.filed) else "FINANCING_OTHER", r.cik, r.filed, r.form))
    return out


def dedupe(events: Iterable, key, day, days: int = DEDUPE_DAYS) -> list:
    """Keep the first of each key's events within `days` of the last kept one (events sorted by day)."""
    out, last = [], {}
    for e in sorted(events, key=lambda x: (day(x), str(key(x)))):
        k = key(e)
        if k in last and (day(e) - last[k]).days <= days:
            continue
        last[k] = day(e)
        out.append(e)
    return out


def current_days(rows: Sequence[Row], subjects: set) -> Dict[int, List[date]]:
    """{cik: sorted 8-K and 6-K filing dates}: the "announced" check (a current report around day 0)."""
    out: Dict[int, set] = {}
    for r in rows:
        if r.form in CURRENT and r.cik in subjects:
            out.setdefault(r.cik, set()).add(r.filed)
    return {k: sorted(v) for k, v in out.items()}


def announced(days: Sequence[date], day0: date, width: int = 3) -> bool:
    lo, hi = day0 - timedelta(days=width), day0 + timedelta(days=width)
    return any(lo <= d <= hi for d in days)
