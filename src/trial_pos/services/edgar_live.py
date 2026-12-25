"""D-209 (2026-12-24): the live monitor for the financing rules. Pure; audit/edgar_monitor.py owns the network.

SEC's current-filings feed (Atom, one form type a request) lists each filing as accepted, with its filing date and accession.
A filing of a universe company becomes a SIGNAL:
  S-1 or F-1 (original)              -> SHORT at the close of the first trading day after the FILING DATE, hedged long XBI,
                                        cover after HOLD trading days (or at the cover rule, if the logged rule has one)
  424B1, 424B4 or 424B5 (a pricing)  -> COVER of an open short in that company, if the rule covers at pricing
The filing date, not the acceptance time, sets the entry: the backtest's day 0 is the index's filing date, so the live rule
is the same rule (a filing accepted after 5:30 pm ET carries the next business day's date).
The LEDGER is append-only: a signal is written once, with the time it was first seen; nothing is ever rewritten, so the
forward test reads exactly what was known when.

D-211 (2026-12-24): the live rule is now the backtest's rule exactly. D-208 kept ONE shelf-kind filing (S-1, F-1, S-3, S-3ASR,
F-3, F-3ASR) a company within 7 days of the last one kept, so an S-1 days after an S-3 was never a backtest trade: the monitor
watches the shelves too and marks such an S-1 DUPLICATE (as it does a second S-1). A signal whose entry day has passed
when first seen is MISSED, never a late entry. R5 (the confirmed rule) is the action; sizing() gives its filter and size.
"""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, NamedTuple, Optional, Sequence

FEED = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={form}&company=&dateb=&owner=include"
        "&start={start}&count=100&output=atom")
DAILY_INDEX = "https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/form.{d:%Y%m%d}.idx"
SHORT_FORMS = ("S-1", "F-1")
SHELF_ONLY = ("S-3", "S-3ASR", "F-3", "F-3ASR")
SHELF_KIND = SHORT_FORMS + SHELF_ONLY
PRICING_FORMS = ("424B1", "424B4", "424B5")
WATCH = SHORT_FORMS + SHELF_ONLY + PRICING_FORMS
DEDUPE_DAYS = 7
KEPT = ("SHORT", "MISSED", "SHELF_SEEN")
LEDGER_FIELDS = ("first_seen_utc", "source", "accession", "form", "cik", "company", "ticker", "accepted", "filing_date",
                 "signal", "entry_date", "exit_date", "rule")
_NS = {"a": "http://www.w3.org/2005/Atom"}


class Filing(NamedTuple):
    form: str
    company: str
    cik: int
    accepted: str            # ISO time as SEC gives it ('' from the daily index)
    filing_date: date
    accession: str


# ---- the NYSE calendar -------------------------------------------------------------------------------------------------
def _easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    return date(y, month, (h + l_ - 7 * m + 114) % 31 + 1)


def _nth(y, month, weekday, n):
    d = date(y, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last(y, month, weekday):
    d = date(y + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


def holidays(y: int) -> set:
    """NYSE full-day closures (a New Year's Day on a Saturday is not moved back into December)."""
    h = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _easter(y) - timedelta(days=2), _last(y, 5, 0), _nth(y, 9, 0, 1),
         _nth(y, 11, 3, 4), _observed(date(y, 7, 4)), _observed(date(y, 12, 25))}
    ny = date(y, 1, 1)
    if ny.weekday() != 5:
        h.add(_observed(ny))
    if y >= 2022:
        h.add(_observed(date(y, 6, 19)))
    return h


def is_trading(d: date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


def next_trading(d: date, n: int = 1) -> date:
    """The n-th trading day strictly after d."""
    while n > 0:
        d += timedelta(days=1)
        if is_trading(d):
            n -= 1
    return d


def ny_today(now: datetime) -> date:
    """The date in New York (SEC's and the market's calendar): America/New_York when the zone database is there, else
    US Eastern by the 2007 rule (second Sunday of March to the first Sunday of November)."""
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/New_York")).date()
    except Exception:  # noqa: BLE001
        u = now.astimezone(timezone.utc)
        y = u.year
        start = datetime(y, 3, 8 + (6 - date(y, 3, 8).weekday()) % 7, 7, tzinfo=timezone.utc)
        end = datetime(y, 11, 1 + (6 - date(y, 11, 1).weekday()) % 7, 6, tzinfo=timezone.utc)
        return (u - timedelta(hours=4 if start <= u < end else 5)).date()


# ---- the feeds -----------------------------------------------------------------------------------------------------------
def parse_atom(text: str) -> List[Filing]:
    """SEC's getcurrent Atom feed -> filings (entries that cannot be read are skipped)."""
    out = []
    root = ET.fromstring(text)
    for e in root.findall("a:entry", _NS):
        title = (e.findtext("a:title", "", _NS) or "").strip()
        summ = e.findtext("a:summary", "", _NS) or ""
        upd = (e.findtext("a:updated", "", _NS) or "").strip()
        ident = e.findtext("a:id", "", _NS) or ""
        cat = e.find("a:category", _NS)
        form = (cat.get("term") if cat is not None else "") or title.split(" - ", 1)[0].strip()
        m = re.search(r"\((\d{10})\)", title)
        filed = re.search(r"Filed:\s*(?:</?b>|&lt;/?b&gt;|\s)*\s*(\d{4}-\d{2}-\d{2})", summ)
        acc = re.search(r"accession-number=([\d-]+)", ident) or re.search(r"AccNo:\s*(?:</?b>|&lt;/?b&gt;|\s)*\s*([\d-]+)", summ)
        if not (m and filed and acc and form):
            continue
        name = re.sub(r"\s*\(\d{10}\).*$", "", title.split(" - ", 1)[-1]).strip()
        out.append(Filing(form, name, int(m.group(1)), upd, date.fromisoformat(filed.group(1)), acc.group(1)))
    return out


def daily_filings(rows: Iterable) -> List[Filing]:
    """Rows of sec_events.parse_index over a daily index -> filings (no acceptance time)."""
    return [Filing(r.form, r.company, r.cik, "", r.filed, r.accession) for r in rows]


# ---- signals and the ledger ----------------------------------------------------------------------------------------------
def last_kept(ledger: Sequence[dict]) -> Dict[int, date]:
    """{cik: the latest filing date of a shelf-kind filing the 7-day rule KEPT} (the backtest's dedupe, across runs)."""
    out: Dict[int, date] = {}
    for r in ledger:
        if r.get("signal") in KEPT and r.get("filing_date"):
            d = date.fromisoformat(r["filing_date"])
            c = int(r["cik"])
            out[c] = max(out.get(c, d), d)
    return out


def signals(filings: Iterable[Filing], universe: Mapping[int, dict], hold: int, rule: str, cover_at_pricing: bool,
            open_shorts: Mapping[int, date], seen: set, now: datetime, source: str, today: Optional[date] = None,
            kept: Optional[Mapping[int, date]] = None) -> List[dict]:
    """New ledger rows. Shelf-kind filings of universe companies pass the 7-day rule (last_kept); a kept S-1/F-1 is a SHORT
    (MISSED when its entry day is before `today`), a kept shelf is SHELF_SEEN, a dropped one DUPLICATE; pricings of a
    company with an open short are COVERs when the rule covers."""
    out = []
    kept = dict(kept or {})
    for f in sorted(filings, key=lambda f: (f.filing_date, f.accession)):
        if f.accession in seen or f.cik not in universe:
            continue
        u = universe[f.cik]
        base = dict(first_seen_utc=now.astimezone(timezone.utc).isoformat(timespec="seconds"), source=source,
                    accession=f.accession, form=f.form, cik=f.cik, company=f.company, ticker=u.get("ticker", ""),
                    accepted=f.accepted, filing_date=f.filing_date.isoformat(), rule=rule)
        if f.form in SHELF_KIND:
            lk = kept.get(f.cik)
            if lk is not None and 0 <= (f.filing_date - lk).days <= DEDUPE_DAYS:
                out.append(dict(base, signal="DUPLICATE", entry_date="", exit_date=""))
            elif f.form in SHORT_FORMS:
                kept[f.cik] = f.filing_date
                e = next_trading(f.filing_date)
                sig = "MISSED" if today is not None and e < today else "SHORT"
                out.append(dict(base, signal=sig, entry_date=e.isoformat(), exit_date=next_trading(e, hold).isoformat()))
            else:
                kept[f.cik] = f.filing_date
                out.append(dict(base, signal="SHELF_SEEN", entry_date="", exit_date=""))
        elif f.form in PRICING_FORMS and cover_at_pricing and f.cik in open_shorts and f.filing_date >= open_shorts[f.cik]:
            out.append(dict(base, signal="COVER", entry_date="", exit_date=next_trading(f.filing_date).isoformat()))
        else:
            continue
        seen.add(f.accession)
    return out


def read_ledger(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def append_ledger(path: Path, rows: Sequence[dict]) -> int:
    """Append rows (never rewrite); the header is written once."""
    if not rows:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=LEDGER_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in LEDGER_FIELDS})
    return len(rows)


def sizing(px, filing_date: date, equity: float, prior_floor: float, slots: int = 10, adv_share: float = 0.10,
           min_position: float = 2_000.0) -> dict:
    """R5's day-0 checks from prices to the filing date: the prior 20-day return less XBI (the filter), the 20-day median
    dollar volume, the position (equity / slots, cut to adv_share of that volume; none under min_position), the shares at
    the last close and the XBI hedge of equal value. px: financing_paths.Px."""
    from trial_pos.services import financing_paths as FPS
    prior = FPS.prior(px, filing_date)
    adv = FPS.adv(px, filing_date)
    last = FPS.last_actual(px, filing_date)
    cap = adv_share * adv if adv else 0.0
    pos = min(equity / slots, cap)
    ok = prior is not None and prior > prior_floor
    return dict(prior20=prior, adv20=adv, last_close=last, cap=cap, qualifies=ok,
                position=pos if ok and pos >= min_position else 0.0,
                shares=int(pos / last) if ok and pos >= min_position and last else 0,
                why="" if ok and pos >= min_position else ("prior 20-day return at or under the floor" if not ok
                                                           else "the volume cap leaves under the minimum position"))


def open_shorts(ledger: Sequence[dict], today: date) -> Dict[int, date]:
    """{cik: entry date} of shorts whose exit has not come and that no COVER row has closed."""
    out: Dict[int, date] = {}
    for r in ledger:
        if r["signal"] == "SHORT" and date.fromisoformat(r["exit_date"]) > today:
            out[int(r["cik"])] = date.fromisoformat(r["entry_date"])
        elif r["signal"] == "COVER":
            out.pop(int(r["cik"]), None)
    return out
