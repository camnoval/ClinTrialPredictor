"""D-208 (2026-12-24): registry-change events, read from consecutive AACT monthly slices. Pure; audit/registry_events.py
runs it. The rules are fixed here before any return is read.

A trial's history is its records in slice order (a slice that lacks the trial is skipped: the next record is compared
with the last one present). An EVENT is a material change between two records, dated by the update that published it:
the new record's last_update_posted_date (last_changed_date in the archives made before ClinicalTrials.gov's 2017
renaming), which must be later than the previous record's and no later than the new slice. A change without a newer
update date is not dated and not an event (counted). Day 0 is a public date: the registry showed the change that day.
When a month holds several updates only the last is seen, so day 0 can be late, never early.

Slices reused from the quarterly set (the owner, 2026-12-24: no second download of what is held) lack the D-208 columns
(enrolment, why stopped, results, title): their records carry those fields forward and are marked not observed (extra
False). Status, completion and sponsor compare record to record; the D-208 fields compare against the last record that
OBSERVED them, and such a change is dated by the new record's update only when that update is later than the observing
record's: the change was published at some update in between, the new record's is the latest possible, never early.

Event kinds (DIRECTION: the side a trade would take, fixed before any return):
  SLIP             the anticipated primary completion moved later by at least MIN_MOVE_DAYS          short
  LATE_SLIP        a slip of a date that was due within LATE_DAYS of the update (or already past)     short
  SLIP_6M          a slip of at least BIG_SLIP_DAYS                                                    short
  PULLED_EARLIER   the anticipated primary completion moved earlier by at least MIN_MOVE_DAYS         long
  STOPPED          status to terminated, suspended or withdrawn                                        short
  ANR              status from recruiting (or not yet, or by invitation) to active, not recruiting    long
  COMPLETION_ACTUAL the primary completion marked actual (data in hand; the topline is coming)          long
  ENROLL_CUT       the anticipated enrolment target cut by ENROLL_STEP or more                         short
  ENROLL_RAISE     the anticipated enrolment target raised by ENROLL_STEP or more                      long
  RESULTS_POSTED   results first posted on the registry (day 0: the posting date itself)               long
  SPONSOR_CHANGE   the lead sponsor changed (the caller decides who it concerns)                       long
  BIG_EDIT         BIG_EDIT_FIELDS or more material fields changed in one update ("lazy prices")       short
  STALE            no update for STALE_AGE_DAYS while the anticipated completion is within
                   STALE_NEAR_DAYS ahead (day 0: the day the record turned that old)                   short
"""
from __future__ import annotations

import re
import zlib
from datetime import date, datetime, timedelta
from typing import Callable, Iterable, List, Mapping, NamedTuple, Optional, Sequence

MIN_MOVE_DAYS = 28          # under a month is a format effect (a month-only date written as its last day)
LATE_DAYS = 183             # "close to its due date": due within six months of the update
BIG_SLIP_DAYS = 183
ENROLL_STEP = 0.10
BIG_EDIT_FIELDS = 3
STALE_AGE_DAYS = 183
STALE_NEAR_DAYS = 91
STOP = frozenset({"TERMINATED", "SUSPENDED", "WITHDRAWN"})
RECRUITING = frozenset({"RECRUITING", "NOT_YET_RECRUITING", "ENROLLING_BY_INVITATION"})
ACTIVE = RECRUITING | {"ACTIVE_NOT_RECRUITING"}
ANTICIPATED, ACTUAL = "ANTICIPATED", "ACTUAL"
POSTED, CHANGED = "posted", "changed"          # which column dated the update

KINDS = ("SLIP", "LATE_SLIP", "SLIP_6M", "PULLED_EARLIER", "STOPPED", "ANR", "COMPLETION_ACTUAL", "ENROLL_CUT",
         "ENROLL_RAISE", "RESULTS_POSTED", "SPONSOR_CHANGE", "BIG_EDIT", "STALE")
DIRECTION = {"SLIP": -1, "LATE_SLIP": -1, "SLIP_6M": -1, "PULLED_EARLIER": +1, "STOPPED": -1, "ANR": +1,
             "COMPLETION_ACTUAL": +1, "ENROLL_CUT": -1, "ENROLL_RAISE": +1, "RESULTS_POSTED": +1, "SPONSOR_CHANGE": +1,
             "BIG_EDIT": -1, "STALE": -1}


class Rec(NamedTuple):
    slice: date
    status: str
    pc: Optional[date]
    pc_type: str
    enroll: Optional[int]
    enroll_type: str
    sponsor: str
    updated: Optional[date]
    updated_by: str             # POSTED or CHANGED or ""
    results: Optional[date]
    why: str
    title: str
    phase: str
    extra: bool = True          # the D-208 columns were read from this slice (False: carried from an earlier record)


class Event(NamedTuple):
    kind: str
    day0: date
    nct: str
    detail: str


def pdate(s) -> Optional[date]:
    """ISO dates (the first 10 characters); 'Month YYYY' or 'Month D, YYYY' (older layouts) as the month's last day
    or the day given; anything else None."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        pass
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    for fmt in ("%B %Y", "%b %Y"):
        try:
            d = datetime.strptime(s, fmt).date()
            nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
            return nxt - timedelta(days=1)
        except ValueError:
            pass
    return None


def norm_status(s: str) -> str:
    """'Active, not recruiting' and 'ACTIVE_NOT_RECRUITING' -> 'ACTIVE_NOT_RECRUITING' (both AACT layouts)."""
    return re.sub(r"[^A-Z]+", "_", (s or "").upper()).strip("_")


def norm_type(s: str) -> str:
    t = (s or "").strip().upper()
    return ANTICIPATED if t in ("ANTICIPATED", "ESTIMATED") else t


def norm_phase(s: str) -> str:
    """'Phase 1/Phase 2' -> 'PHASE1/PHASE2'; 'N/A' -> 'NA'."""
    t = re.sub(r"\s+", "", (s or "").upper())
    return "NA" if t in ("N/A", "NA", "") else t


def pint(s) -> Optional[int]:
    try:
        v = int(float((s or "").strip()))
    except ValueError:
        return None
    return v if v > 0 else None


def record(row: Mapping, slice_date: date, extra: bool = True) -> Rec:
    up, by = pdate(row.get("last_update_posted_date")), POSTED
    if up is None:
        up, by = pdate(row.get("last_changed_date")), CHANGED
    if up is None:
        by = ""
    pc = pdate(row.get("primary_completion_date")) or pdate(row.get("primary_completion_month_year"))
    res = pdate(row.get("results_first_posted_date")) or pdate(row.get("first_received_results_date"))
    return Rec(slice_date, norm_status(row.get("overall_status", "")), pc, norm_type(row.get("primary_completion_date_type", "")),
               pint(row.get("enrollment")), norm_type(row.get("enrollment_type", "")), (row.get("lead_sponsor_name") or "").strip(),
               up, by, res, (row.get("why_stopped") or "").strip(), title_key(row.get("brief_title")),
               norm_phase(row.get("phase", "")), extra)


def carry(rec: Rec, prev: Optional[Rec]) -> Rec:
    """A record from a slice without the D-208 columns: those fields carried from the previous record, not observed."""
    if prev is None:
        return rec._replace(extra=False)
    return rec._replace(enroll=prev.enroll, enroll_type=prev.enroll_type, results=prev.results, why=prev.why,
                        title=prev.title, extra=False)


def title_key(title) -> str:
    """The title as a checksum of its words (case and spacing ignored): only compared for equality."""
    t = " ".join((title or "").split()).casefold()
    return f"{zlib.crc32(t.encode('utf-8')):08x}" if t else ""


def same_content(a: Rec, b: Rec) -> bool:
    """Every field but the slice date and the observed flag equal: the trial did not change between the two slices."""
    return a[1:-1] == b[1:-1]


CORE = ("status", "pc", "pc_type")
EXTRA = ("enroll", "enroll_type", "why", "title")


def changed_fields(a: Rec, b: Rec, names: Sequence[str] = CORE + EXTRA) -> List[str]:
    """The material fields that differ (a field blank on either side is not compared: layouts differ)."""
    out = []
    for name in names:
        x, y = getattr(a, name), getattr(b, name)
        if x in (None, "") or y in (None, ""):
            if name == "why" and not x and y:               # a reason for stopping appearing is a change
                out.append(name)
            continue
        if x != y:
            out.append(name)
    return out


def later(b: Rec, base: Rec) -> bool:
    """b's update is datable against base: known, after base's, and no later than b's own slice."""
    return b.updated is not None and (base.updated is None or b.updated > base.updated) and b.updated <= b.slice


def update_events(nct: str, a: Rec, b: Rec, same_sponsor: bool, a_obs: Optional[Rec] = None) -> tuple:
    """(events, reason): the events between consecutive records a -> b of one trial. a_obs: the last record before b
    that observed the D-208 columns (default a); those fields compare against it, and only when b observes them."""
    ax = a if a_obs is None else a_obs
    core = changed_fields(a, b, CORE)
    ext = changed_fields(ax, b, EXTRA) if b.extra and ax.extra else []
    sponsor_moved = not same_sponsor
    results_new = b.extra and ax.extra and b.results is not None and ax.results is None and b.results <= b.slice
    if not core and not ext and not sponsor_moved and not results_new:
        return [], "no material change"
    out = []
    if results_new:
        out.append(Event("RESULTS_POSTED", b.results, nct, ""))
    if not core and not ext and not sponsor_moved:
        return out, "results only"
    if b.updated is None:
        return out, "undated"
    core_ok, ext_ok = later(b, a), later(b, ax)
    if not ((core or sponsor_moved) and core_ok) and not (ext and ext_ok):
        return out, "changed without a newer update date"
    d = b.updated
    if core_ok:
        if a.pc and b.pc and a.pc_type == ANTICIPATED and b.pc_type == ANTICIPATED:
            move = (b.pc - a.pc).days
            if move >= MIN_MOVE_DAYS:
                out.append(Event("SLIP", d, nct, f"{a.pc}>{b.pc}"))
                if (a.pc - d).days <= LATE_DAYS:
                    out.append(Event("LATE_SLIP", d, nct, f"due {a.pc}"))
                if move >= BIG_SLIP_DAYS:
                    out.append(Event("SLIP_6M", d, nct, f"{move} days"))
            elif move <= -MIN_MOVE_DAYS:
                out.append(Event("PULLED_EARLIER", d, nct, f"{a.pc}>{b.pc}"))
        if a.status and b.status and a.status != b.status:
            if b.status in STOP and a.status not in STOP:
                out.append(Event("STOPPED", d, nct, f"{b.status}: {b.why[:60]}"))
            elif b.status == "ACTIVE_NOT_RECRUITING" and a.status in RECRUITING:
                out.append(Event("ANR", d, nct, a.status))
        if b.pc_type == ACTUAL and a.pc_type and a.pc_type != ACTUAL and b.status not in STOP:
            out.append(Event("COMPLETION_ACTUAL", d, nct, str(b.pc)))
        if sponsor_moved:
            out.append(Event("SPONSOR_CHANGE", d, nct, f"{a.sponsor} > {b.sponsor}"))
    if ext_ok and ext and ax.enroll and b.enroll and ax.enroll_type == ANTICIPATED and b.enroll_type == ANTICIPATED:
        r = b.enroll / ax.enroll
        if r <= 1 - ENROLL_STEP:
            out.append(Event("ENROLL_CUT", d, nct, f"{ax.enroll}>{b.enroll}"))
        elif r >= 1 + ENROLL_STEP:
            out.append(Event("ENROLL_RAISE", d, nct, f"{ax.enroll}>{b.enroll}"))
    if core_ok and ax is a and len(core) + len(ext) >= BIG_EDIT_FIELDS:
        out.append(Event("BIG_EDIT", d, nct, ",".join(core + ext)))
    return out, "dated"


def stale_events(nct: str, recs: Sequence[Rec], seen_until: Optional[Sequence[date]] = None) -> List[Event]:
    """STALE: the record unchanged STALE_AGE_DAYS after its last update (day s), known so because a slice dated on or
    after s still shows that update, while (as of s) the trial is active with an anticipated completion 0 to
    STALE_NEAR_DAYS ahead. seen_until[i]: the last slice still showing recs[i] (default: its own slice, when every
    slice's record is listed)."""
    until = list(seen_until) if seen_until is not None else [r.slice for r in recs]
    out, done = [], set()
    for r in recs:
        if r.updated is None or r.updated in done:
            continue
        done.add(r.updated)
        s = r.updated + timedelta(days=STALE_AGE_DAYS)
        x = next((x for x, u in zip(recs, until) if x.updated == r.updated and x.slice <= s <= u), None)
        if x is None:
            x = next((x for x, u in zip(recs, until) if x.updated == r.updated and x.slice >= s), None)
            if x is None or any(y.slice < x.slice and y.updated != r.updated and y.slice >= r.slice for y in recs):
                continue
        if x.status in ACTIVE and x.pc and x.pc_type == ANTICIPATED and 0 <= (x.pc - s).days <= STALE_NEAR_DAYS:
            out.append(Event("STALE", s, nct, f"last update {r.updated}"))
    return out


def trial_events(nct: str, recs: Sequence[Rec], same: Callable[[str, str], bool],
                 seen_until: Optional[Sequence[date]] = None) -> tuple:
    """(events, {reason: count}) over one trial's records in slice order (consecutive equal records may be merged,
    with seen_until giving each one's last slice)."""
    out, reasons = [], {}
    obs = recs[0] if recs and recs[0].extra else None
    for a, b in zip(recs, recs[1:]):
        if a.extra:
            obs = a
        ev, why = update_events(nct, a, b, same(a.sponsor, b.sponsor) if a.sponsor and b.sponsor else True,
                                obs if obs is not None else a._replace(extra=False))
        out += ev
        reasons[why] = reasons.get(why, 0) + 1
    out += stale_events(nct, recs, seen_until)
    return out, reasons


def as_of(recs: Sequence[Rec], day: date) -> Optional[Rec]:
    """The latest record whose slice is on or before `day`."""
    last = None
    for r in recs:
        if r.slice <= day:
            last = r
        else:
            break
    return last


def bridge(pairs: Iterable[tuple]) -> dict:
    """The old update column (last_changed_date) against the new layout's, on the same update: pairs are
    (old slice date, old last_changed, new last_update_posted, new last_update_submitted) for one trial; a pair counts
    only when the new record's posted date is on or before the old slice (no update in between, so both columns
    describe one update). -> {'n', 'posted_exact', 'posted_within3', 'submitted_exact'} (shares of n)."""
    n = pe = p3 = se = 0
    for old_slice, changed, posted, submitted in pairs:
        if changed is None or posted is None or posted > old_slice:
            continue
        n += 1
        pe += posted == changed
        p3 += abs((posted - changed).days) <= 3
        se += submitted is not None and submitted == changed
    nan = float("nan")
    return {"n": n, "posted_exact": pe / n if n else nan, "posted_within3": p3 / n if n else nan,
            "submitted_exact": se / n if n else nan}
