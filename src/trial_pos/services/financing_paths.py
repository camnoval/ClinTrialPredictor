"""D-209 (2026-12-24): the S-1/F-1 short and its relatives, as TRADES: every rule uses only what is known on the trading day.
Pure; audit/financing_paths.py runs it on discovery prices (to 2021-12-31). Rules fixed here before the run.

ENTRY: the close (or the open) of the first trading day AFTER the EDGAR filing date (a filing is public by 10 pm of its filing
date at the latest), or the close of the second. A SHORT of fixed shares hedged by a LONG of XBI of equal value at entry; the
trade's return is -(S_t / S_0 - 1) + (B_t / B_0 - 1). EXIT: after HOLD trading days, or earlier at a STOP (the trade down by the
stop), or at a COVER (the trading day after the company's next priced offering, 424B1/4/5, as filed). A name that VANISHES
before its exit counts 0 (D-207's worst case for shorts). COSTS: a round trip, and borrow at a yearly rate for the days held.

A trade's daily returns also feed a daily BOOK: at most SLOTS positions, each opened at equity / SLOTS, fixed shares, its own
XBI hedge; borrow accrues daily on the short's value; a vanished name's whole trade is reversed out on the day it vanishes.

ARTEFACTS: a window holding a day whose adjusted close moves by more than SPLIT_MOVE while the actual-to-adjusted ratio moves
by more than SPLIT_RATIO is flagged (a split the adjusted series may have mishandled).
"""
from __future__ import annotations

import bisect
import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Mapping, NamedTuple, Optional, Sequence

import numpy as np

HORIZON = 120
ROUND_TRIP = 0.01
BORROWS = (0.20, 0.50, 1.00, 1.50)
BORROW_MAIN, BORROW_STRESS = 0.50, 1.00
SLOTS = 10
SPLIT_MOVE, SPLIT_RATIO = 0.60, 0.40
CLOSE1, OPEN1, CLOSE2 = "close+1", "open+1", "close+2"


class Px(NamedTuple):
    days: List[date]
    close: np.ndarray          # adjusted
    open: np.ndarray           # adjusted (NaN when the cache has none)
    actual: np.ndarray         # actual close (NaN when none)
    dvol: np.ndarray           # actual close x volume (NaN when none)
    bench: np.ndarray          # XBI's adjusted close on the same days
    ended: bool


def _ts(t, offset):
    return datetime.fromtimestamp(int(t) + offset, tz=timezone.utc).date()


def ohlcv_yahoo(body: bytes) -> dict:
    """{date: (adjusted open, adjusted close, actual close, dollar volume)} from a Yahoo chart response ({} if unreadable)."""
    try:
        r = json.loads(body)["chart"]["result"][0]
    except (ValueError, KeyError, TypeError, IndexError):
        return {}
    off = int((r.get("meta") or {}).get("gmtoffset") or 0)
    st = r.get("timestamp") or []
    ind = r.get("indicators") or {}
    q = ((ind.get("quote") or [{}])[0]) or {}
    adj = (((ind.get("adjclose") or [{}])[0]) or {}).get("adjclose") or q.get("close")
    cl, op, vo = q.get("close"), q.get("open"), q.get("volume")
    out = {}
    for i, t in enumerate(st):
        a = adj[i] if adj and i < len(adj) else None
        if not a or a <= 0:
            continue
        c = cl[i] if cl and i < len(cl) else None
        o = op[i] if op and i < len(op) else None
        v = vo[i] if vo and i < len(vo) else None
        f = a / c if c else float("nan")
        out[_ts(t, off)] = (o * f if o and c else float("nan"), float(a), float(c) if c else float("nan"),
                            float(c) * float(v) if c and v else float("nan"))
    return out


def ohlcv_tiingo(body: bytes) -> dict:
    try:
        rows = json.loads(body)
    except ValueError:
        return {}
    if not isinstance(rows, list):
        return {}
    out = {}
    for r in rows:
        try:
            d = date.fromisoformat(str(r["date"])[:10])
        except (KeyError, ValueError):
            continue
        a = r.get("adjClose") or r.get("close")
        if not a or a <= 0:
            continue
        o, c, v = r.get("adjOpen"), r.get("close"), r.get("volume")
        out[d] = (float(o) if o else float("nan"), float(a), float(c) if c else float("nan"),
                  float(c) * float(v) if c and v else float("nan"))
    return out


def build(bars: Mapping[date, tuple], bench: Mapping[date, float], cutoff: date, near: int = 5) -> Optional[Px]:
    """Bars up to `cutoff` (nothing later is kept) with XBI's close on or just before each day."""
    days = sorted(d for d in bars if d <= cutoff)
    bdays = sorted(d for d in bench if d <= cutoff)
    keep, b = [], []
    for d in days:
        i = bisect.bisect_right(bdays, d) - 1
        if i >= 0 and (d - bdays[i]).days <= near:
            keep.append(d)
            b.append(bench[bdays[i]])
    if len(keep) < 2:
        return None
    arr = lambda j: np.array([bars[d][j] for d in keep], float)          # noqa: E731
    return Px(keep, arr(1), arr(0), arr(2), arr(3), np.array(b, float), keep[-1] < cutoff - timedelta(days=10))


def first_after(px: Px, day: date) -> Optional[int]:
    """Index of the first trading day strictly after `day` (within 10 days)."""
    i = bisect.bisect_right(px.days, day)
    return i if i < len(px.days) and (px.days[i] - day).days <= 10 else None


def entry(px: Px, day0: date, mode: str = CLOSE1) -> Optional[tuple]:
    """(index, stock price, XBI price) of the entry; None when there is no such day (or no open)."""
    i = first_after(px, day0)
    if i is None:
        return None
    if mode == CLOSE2:
        i += 1
        if i >= len(px.days):
            return None
    s = px.open[i] if mode == OPEN1 else px.close[i]
    if not (s > 0):
        return None
    return i, float(s), float(px.bench[i])


def path(px: Px, e: tuple, horizon: int = HORIZON) -> tuple:
    """(cumulative short-and-hedge return after each of days 1..horizon, NaN past the data; vanished: the name ended
    inside the horizon before the cutoff)."""
    i, s0, b0 = e
    out = np.full(horizon, np.nan)
    j = np.arange(i + 1, min(i + 1 + horizon, len(px.days)))
    out[:len(j)] = -(px.close[j] / s0 - 1) + (px.bench[j] / b0 - 1)
    return out, bool(len(j) < horizon and px.ended)


def prior(px: Px, day0: date, k: int = 20) -> Optional[float]:
    """The stock's return less XBI's over the k trading days up to the last close on or before day 0 (known on day 0)."""
    i = bisect.bisect_right(px.days, day0) - 1
    if i - k < 0 or (day0 - px.days[i]).days > 5:
        return None
    return float(px.close[i] / px.close[i - k] - 1 - (px.bench[i] / px.bench[i - k] - 1))


def adv(px: Px, day0: date, k: int = 20) -> Optional[float]:
    i = bisect.bisect_right(px.days, day0)
    v = px.dvol[max(0, i - k):i]
    v = v[np.isfinite(v)]
    return float(np.median(v)) if len(v) else None


def last_actual(px: Px, day0: date) -> Optional[float]:
    i = bisect.bisect_right(px.days, day0) - 1
    return float(px.actual[i]) if i >= 0 and np.isfinite(px.actual[i]) else None


def split_flag(px: Px, lo: int, hi: int) -> bool:
    lo, hi = max(lo, 1), min(hi, len(px.days) - 1)
    for t in range(lo, hi + 1):
        r = px.close[t] / px.close[t - 1] - 1
        if abs(r) <= SPLIT_MOVE or not (np.isfinite(px.actual[t]) and np.isfinite(px.actual[t - 1])):
            continue
        ra, rb = px.actual[t - 1] / px.close[t - 1], px.actual[t] / px.close[t]
        if abs(rb / ra - 1) > SPLIT_RATIO:
            return True
    return False


def trade(p: np.ndarray, vanished: bool, hold: int, stop: Optional[float] = None, cover: Optional[int] = None) -> tuple:
    """(gross return, days held, why it ended) for a path; None as the return when the exit day lies past the data."""
    end = hold if cover is None else min(hold, cover)
    seg = p[:end]
    if stop is not None:
        hit = np.where(seg <= -stop)[0]
        if len(hit):
            return float(seg[hit[0]]), int(hit[0]) + 1, "stop"
    if np.isnan(seg).any():
        return (0.0, int(np.argmax(np.isnan(seg))), "vanished") if vanished else (None, end, "beyond")
    return float(seg[-1]), end, "cover" if cover is not None and cover < hold else "held"


def net(gross: float, days: int, borrow: float, round_trip: float = ROUND_TRIP, short: bool = True) -> float:
    return gross - round_trip - (borrow * days / 252 if short else 0.0)


class Book(NamedTuple):
    annual: float
    vol: float
    sharpe: float
    max_dd: float
    worst_20d: float
    by_year: Dict[int, float]
    taken: int
    skipped: int
    mean_open: float
    invested: float
    ruined: bool = False          # equity reached 0: the book stopped there (shorts can lose more than they hold)
    curve: tuple = ()             # D-214: equity at each day's close (equity0 = 1), for correlations and mixes


def book(trades: Sequence[dict], calendar: Sequence[date], slots: int = SLOTS, borrow: float = BORROW_MAIN,
         round_trip: float = ROUND_TRIP, equity0: float = 1.0, min_position: float = 0.0) -> Book:
    """A daily book. trades: dicts with 'start' (entry index into calendar), 'stock' and 'bench' (price arrays from the entry
    day through the exit day), 'sign' (-1 short, +1 long), 'vanished' (bool), and optionally 'cap' (the most a position may
    hold, in dollars: D-210's share of daily volume) and 'fees' with 'gaps' (D-214: the borrow fee in % a year in force on
    each of those days and the calendar days since the one before; the day's borrow is then fee / 100 x gap / 360,
    IBKR's convention, instead of the flat `borrow` / 252). Equity starts at equity0 dollars; a position is equity / slots, cut to
    its cap, and skipped when under min_position dollars. Fixed shares from entry; one slot each."""
    n = len(calendar)
    eq = np.ones(n + 1)
    opens: List[dict] = []
    order = sorted(trades, key=lambda t: t["start"])
    k = taken = skipped = 0
    open_count = np.zeros(n)
    for d in range(n):
        e = eq[d]
        while k < len(order) and order[k]["start"] == d:
            t = order[k]
            k += 1
            if len(opens) >= slots:
                skipped += 1
                continue
            N = min(e / slots, t.get("cap", float("inf")) / equity0)
            if N * equity0 < min_position:
                skipped += 1
                continue
            opens.append(dict(t=t, q=N / t["stock"][0], h=N / t["bench"][0], pos=0, pnl=-N * round_trip / 2))
            e -= N * round_trip / 2
            taken += 1
        pnl, keep = 0.0, []
        for o in opens:
            t, j = o["t"], o["pos"] + 1
            if j < len(t["stock"]):
                ds, db = t["stock"][j] - t["stock"][j - 1], t["bench"][j] - t["bench"][j - 1]
                x = t["sign"] * o["q"] * ds - t["sign"] * o["h"] * db
                if t["sign"] < 0:
                    rate = t["fees"][j] / 100 * t["gaps"][j] / 360 if "fees" in t else borrow / 252
                    x -= rate * o["q"] * t["stock"][j]
                o["pnl"] += x
                pnl += x
                o["pos"] = j
            if o["pos"] >= len(t["stock"]) - 1:
                if t["vanished"]:
                    pnl -= o["pnl"]                       # the worst case: the whole trade counts 0
                else:
                    x = o["q"] * t["stock"][o["pos"]] * round_trip / 2
                    pnl -= x
            else:
                keep.append(o)
        opens = keep
        open_count[d] = len(opens)
        eq[d + 1] = e + pnl
        if eq[d + 1] <= 0:                                 # ruin: nothing is left to trade with
            eq[d + 1:] = 0.0
            ruined = True
            break
    else:
        ruined = False
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(eq[:-1] > 0, eq[1:] / np.where(eq[:-1] > 0, eq[:-1], 1) - 1, 0.0)
    ann = -1.0 if ruined else float(eq[-1] ** (252 / max(n, 1)) - 1)
    vol = float(np.std(r) * math.sqrt(252))
    peak = np.maximum.accumulate(eq)
    dd = float(np.min(eq / peak - 1))
    with np.errstate(invalid="ignore", divide="ignore"):
        w20 = float(np.nanmin(np.where(eq[:-20] > 0, eq[20:] / np.where(eq[:-20] > 0, eq[:-20], 1) - 1, -1.0))) if n > 20 else float("nan")
    years: Dict[int, float] = {}
    for y in sorted({c.year for c in calendar}):
        ix = [i for i, c in enumerate(calendar) if c.year == y]
        years[y] = float(eq[ix[-1] + 1] / eq[ix[0]] - 1) if eq[ix[0]] > 0 else -1.0
    return Book(ann, vol, float(np.mean(r) / np.std(r) * math.sqrt(252)) if np.std(r) > 0 else float("nan"), dd, w20, years,
                taken, skipped, float(np.mean(open_count)), float(np.mean(open_count > 0)), ruined, tuple(float(v) for v in eq[1:]))


def deployed(trades: Sequence[dict], calendar: Sequence[date], slots: int, equity0: float) -> float:
    """The average dollars at work under the caps (first-come slots, the equity held at equity0): the capacity in use."""
    n = len(calendar)
    use = np.zeros(n)
    busy = np.zeros(n, int)
    for t in sorted(trades, key=lambda t: t["start"]):
        s, e = t["start"], min(t["start"] + len(t["stock"]) - 1, n - 1)
        if busy[s:e + 1].max(initial=0) >= slots:
            continue
        use[s:e + 1] += min(equity0 / slots, t.get("cap", float("inf")))
        busy[s:e + 1] += 1
    return float(use.mean())


def jumps(px: Px, lo: int, hi: int, factor: float = 3.0) -> List[int]:
    """Days in lo..hi whose ADJUSTED close moves by `factor` or more in one day, up or down to 1/factor (D-210 RESULT: a
    reverse split left unadjusted moves the adjusted AND the actual close together, which split_flag cannot see; a real
    one-day threefold move is rare enough to check by hand)."""
    lo, hi = max(lo, 1), min(hi, len(px.days) - 1)
    out = []
    for t in range(lo, hi + 1):
        r = px.close[t] / px.close[t - 1]
        if r >= factor or r <= 1 / factor:
            out.append(t)
    return out


def reverse_splits(px: Px, min_factor: float = 1.8) -> List[int]:
    """Indices of days on which the actual close jumps by min_factor or more against the adjusted close (a reverse split
    taking effect: the actual price is multiplied while the adjusted series runs on)."""
    out = []
    for t in range(1, len(px.days)):
        a0, a1 = px.actual[t - 1], px.actual[t]
        if not (np.isfinite(a0) and np.isfinite(a1) and a0 > 0):
            continue
        if (a1 / a0) / (px.close[t] / px.close[t - 1]) >= min_factor:
            out.append(t)
    return out


def lockup_entry(px: Px, listed: date, days: int = 180, before: int = 5) -> Optional[int]:
    """The entry index for a lockup short: `before` trading days ahead of the first trading day on or after listed + days."""
    target = listed + timedelta(days=days)
    j = bisect.bisect_left(px.days, target)
    if j >= len(px.days) or j - before < 1 or (px.days[j] - target).days > 7:
        return None
    return j - before


def cluster_interval(v: np.ndarray, groups: Sequence, reps: int = 2000, seed: int = 20261224) -> tuple:
    keys = sorted(set(groups))
    if len(keys) < 2:
        return float("nan"), float("nan")
    idx = {k: [i for i, g in enumerate(groups) if g == k] for k in keys}
    s = np.array([v[idx[k]].sum() for k in keys])
    c = np.array([len(idx[k]) for k in keys])
    p = np.random.default_rng(seed).integers(0, len(keys), (reps, len(keys)))
    m = s[p].sum(1) / c[p].sum(1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def without_top(v: np.ndarray, groups: Sequence, k: int = 3) -> float:
    tot: Dict = {}
    for x, g in zip(v, groups):
        tot[g] = tot.get(g, 0.0) + abs(x)
    drop = set(sorted(tot, key=lambda g: (-tot[g], str(g)))[:k])
    keep = [x for x, g in zip(v, groups) if g not in drop]
    return float(np.mean(keep)) if keep else float("nan")
