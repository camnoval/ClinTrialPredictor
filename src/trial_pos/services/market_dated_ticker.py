"""D-197 (2026-12-22): step 3(d), the ticker dated to the readout, and 3(e), a size for events without SEC
share counts. Pure; the script is audit/price_history_queue.py. No return is computed anywhere in this
step: it decides only whether an event CAN be priced, under which symbol, and how big the company was.

D-192 RESULT showed only 63.7% of history releases state their own ticker (met 64.6%, not met 74.1%), so
D-193's three-way agreement would lose a third of the events and lean by outcome. The rule, fixed before
any history price is read (D-197):

  NAME       the CIK's SEC name on day 0: the company name on its latest line in SEC's quarterly form
             indexes filed on or before day 0 and at most NAME_MAX_AGE_DAYS before it (an SEC filing and a
             BioSpace release alike); none -> unpriced.
  SYMBOL     candidates in order, each once: (1) a US-exchange symbol the release itself states; (2) one the
             SAME company states in another of our documents within NEARBY_DAYS of day 0, nearest first;
             (3) the trial's current ticker (the mapped file).
  RECORD     a candidate is used only when the price source's own record agrees: its company name shares
             a distinctive word with the dated SEC name (market_prices.same_company), and its first and
             last trading days cover day 0 - COVER_BEFORE_DAYS to day 0 + COVER_AFTER_DAYS (the run-up and
             size windows, the announcement window). Yahoo first; Tiingo where Yahoo lacks it or disagrees.
             The first agreeing candidate wins; none -> unpriced, with the reason.
  SIZE       D-180's (SEC share count public on day -5 times the actual close) where it exists; else, by
             3(e), the median daily dollar volume over trading days DV_FROM to DV_TO against a cut fitted on
             events of the SAME era that have both: the cut with the fewest misclassified events (ties to
             the lower cut), used only if, out of fold (DV_FOLDS folds by company), it misclassifies at most
             DV_MAX_ERROR; else size unknown.
"""
from __future__ import annotations

import bisect
import hashlib
import statistics
from datetime import date, timedelta
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

from trial_pos.services import market_prices as MP

NAME_MAX_AGE_DAYS = 400       # a company files at least yearly while listed; older -> not known on the day
NEARBY_DAYS = 365             # another release of the same company stating its symbol
COVER_BEFORE_DAYS = 100       # calendar days: trading day -60 (run-up and dollar volume) with room
COVER_AFTER_DAYS = 5          # calendar days: trading day +1 with room
DV_FROM, DV_TO = -60, -11     # trading days before day 0 for the median dollar volume
DV_MIN_DAYS = 30              # fewer days with volume -> no dollar volume
DV_FOLDS = 5
DV_MAX_ERROR = 0.10
OVER = 10e9                   # D-180 RESULT: over $10 billion a readout does not move the stock
US_EXCHANGES = ("Nasdaq", "NYSE", "NYSE American")

BASIS_RELEASE, BASIS_NEARBY, BASIS_CURRENT = "stated in the release", "stated by the company nearby", "current ticker"
NO_NAME, NO_CANDIDATE, NO_RECORD = "no SEC name on day 0", "no symbol candidate", "no agreeing price record"


def dated_names(rows: Iterable, ciks: Iterable[int]) -> dict:
    """Form-index rows (anything with .cik, .filed, .company) -> {cik: sorted [(filed, name)]} for `ciks`."""
    want, out = set(ciks), {}
    for r in rows:
        if r.cik in want:
            out.setdefault(r.cik, set()).add((r.filed, " ".join(r.company.split())))
    return {c: sorted(v) for c, v in out.items()}


def name_on(names: Sequence, day: date, max_age: int = NAME_MAX_AGE_DAYS) -> Optional[str]:
    """The name on the latest line filed on or before `day`, at most max_age days before; else None."""
    i = bisect.bisect_right([d for d, _n in names], day)
    if i == 0:
        return None
    d, n = names[i - 1]
    return n if (day - d).days <= max_age else None


def candidates(stated_here: Iterable[str], nearby: Iterable[tuple], current: str, day: date,
               days: int = NEARBY_DAYS) -> list:
    """SYMBOL: [(symbol, basis)], each symbol once. nearby: (date, symbol) the same company stated
    elsewhere; within `days` of `day`, nearest first (ties by symbol). Symbols upper-cased."""
    out, seen = [], set()

    def add(s, basis):
        s = (s or "").strip().upper()
        if s and s not in seen:
            seen.add(s)
            out.append((s, basis))
    for s in stated_here:
        add(s, BASIS_RELEASE)
    for _d, s in sorted(((abs((d - day).days), s) for d, s in nearby if abs((d - day).days) <= days)):
        add(s, BASIS_NEARBY)
    add(current, BASIS_CURRENT)
    return out


class Record(NamedTuple):
    source: str
    name: str
    first: Optional[date]
    last: Optional[date]


def agrees(rec: Optional[Record], sec_name: str, day: date, before: int = COVER_BEFORE_DAYS,
           after: int = COVER_AFTER_DAYS) -> tuple:
    """RECORD for one candidate -> (True, '') or (False, why)."""
    if rec is None:
        return False, "no record"
    if not MP.same_company(rec.name, sec_name):
        return False, f"name differs ({rec.name[:40]})"
    if rec.first is None or rec.last is None:
        return False, "no trading dates"
    if rec.first > day - timedelta(days=before) or rec.last < day + timedelta(days=after):
        return False, f"trades {rec.first} to {rec.last}, not around day 0"
    return True, ""


class Choice(NamedTuple):
    symbol: str
    basis: str
    source: str
    why: str                  # '' when priced; else the reason it is not


def choose(cands: Sequence[tuple], records: Mapping, sec_name: Optional[str], day: date) -> Choice:
    """The first candidate whose record (Yahoo's, then Tiingo's) agrees. records: {(symbol, source): Record}."""
    if not sec_name:
        return Choice("", "", "", NO_NAME)
    if not cands:
        return Choice("", "", "", NO_CANDIDATE)
    whys = []
    for sym, basis in cands:
        for source in ("yahoo", "tiingo"):
            ok, why = agrees(records.get((sym, source)), sec_name, day)
            if ok:
                return Choice(sym, basis, source, "")
            whys.append(f"{sym} {source}: {why}")
    return Choice("", "", "", NO_RECORD + " (" + "; ".join(whys)[:200] + ")")


def median_dollar_volume(dv: Mapping, trading_days: Sequence[date], i0: int, a: int = DV_FROM, b: int = DV_TO,
                         min_days: int = DV_MIN_DAYS) -> Optional[float]:
    """Median of close times volume over trading days i0+a .. i0+b (benchmark calendar); None if fewer
    than min_days of them carry a positive value."""
    lo, hi = i0 + a, i0 + b
    if lo < 0 or hi >= len(trading_days):
        return None
    vals = [dv[d] for d in trading_days[lo:hi + 1] if dv.get(d, 0) > 0]
    return statistics.median(vals) if len(vals) >= min_days else None


def fit_cut(points: Sequence[tuple]) -> Optional[float]:
    """points: (dollar volume, over $10 billion?). The cut c ('over' when volume >= c) with the fewest
    errors, tried at every observed volume; ties to the lower cut. None without both kinds."""
    if not points or len({o for _v, o in points}) < 2:
        return None
    best = None
    for c in sorted({v for v, _o in points}):
        err = sum(1 for v, o in points if (v >= c) != o)
        if best is None or err < best[0]:
            best = (err, c)
    return best[1]


def company_fold(company: str, k: int = DV_FOLDS) -> int:
    return int(hashlib.sha256(f"fold|{company}".encode()).hexdigest()[:8], 16) % k


def out_of_fold_error(points: Sequence[tuple], k: int = DV_FOLDS) -> tuple:
    """points: (dollar volume, over?, company). -> (errors, scored): each fold scored by the cut fitted on
    the others (whole companies together); a fold whose training part lacks a kind is not scored."""
    err = n = 0
    for f in range(k):
        train = [(v, o) for v, o, c in points if company_fold(c, k) != f]
        test = [(v, o) for v, o, c in points if company_fold(c, k) == f]
        cut = fit_cut(train)
        if cut is None:
            continue
        err += sum(1 for v, o in test if (v >= cut) != o)
        n += len(test)
    return err, n


def rule_usable(err: int, n: int, max_error: float = DV_MAX_ERROR) -> bool:
    return n > 0 and err / n <= max_error
