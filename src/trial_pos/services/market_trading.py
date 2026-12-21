"""D-177 (2026-12-20): the trading test of the frozen registration-only endpoint met model (D-176).
Pure logic; the script is audit/trade_backtest.py, the runner scripts/run_trading.ps1.

A trade enters at the close of the first trading day after a trial's ACTUAL primary completion and
holds through its readout: out READOUT_EXIT_LAG trading days after the readout's first trading day
(the scorer's release date, used only to time the exit) when that falls inside HOLD_DAYS, else at
the close HOLD_DAYS calendar days after entry. A return is the stock's buy-and-hold return minus
XBI's over the same closes; a series that ends inside the hold (a delisting, an acquisition) exits
at its last close. Ten strategies for two investors (the owner: retail buys, holds and sells;
institutional can also short), each ranked by the model's view beyond the base rate (the
prediction minus the training-side phase rate) unless it says otherwise.

Rules fixed before any price is read (D-177):
  sizing      a strategy may carry a verdict only if the edge it could detect on the confirmation
              half (VERDICT_LEVEL, POWER) is no larger than the edge a market ignoring the model
              would leave there (READOUT_JUMP_SMALL times the strategy's gap in met rates on
              endpoint met's scored test side);
  the choice  per version, among the strategies that pass sizing, the one with the highest point
              estimate on the exploration half (entries before SPLIT_DATE);
  the verdict that one strategy, once, on the confirmation half: EDGE only if every interval it
              needs lies wholly above 0 at VERDICT_LEVEL (retail: the edge over buying every trade
              AND its own mean after costs; institutional: its profit after costs and borrow);
              else NO EDGE SHOWN. Everything else is printed with no verdict, beside the luck
              line (the best of the version's strategies when predictions are shuffled).
The backtest is indicative only: the model's design followed three attempts on this test side
(D-77). The forward freeze (Part 4) is the verdict (D-176).
"""
from __future__ import annotations

import bisect
import math
from datetime import date, timedelta
from statistics import NormalDist
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

RETAIL, INSTITUTIONAL = "retail", "institutional"
VERSIONS = (RETAIL, INSTITUTIONAL)
EXIT_READOUT, EXIT_FIXED = "out after the readout", "hold six months"
RANK_SCORE, RANK_RAW = "prediction minus phase rate", "raw prediction"
EQUAL, RISK, RANKED = "equal", "risk-weighted", "rank-weighted"
TOP5, TOP10, NOT_BOTTOM5, BOTTOM5, UPPER, LOWER, NONE, ALL = (
    "top fifth", "top tenth", "all but the bottom fifth", "bottom fifth", "upper half", "lower half", "",
    "every trade")

HOLD_DAYS = 180                  # calendar days: D-167 put readouts a median 60 days after completion, p90 176
READOUT_EXIT_LAG = 5             # trading days after the readout's first trading day
READOUT_MIN_PROBABILITY = 0.80   # D-173 RESULT: the scorer's pairs at 0.80 or more, 81% right on the sheet
OVERLAP_DAYS = 180               # another phase 2+ trial of the company completing this close: not isolated
LIQUIDITY_DAYS, LIQUIDITY_MIN_DAYS = 60, 40      # trading days before entry; days needed with a volume
MIN_DOLLAR_VOLUME = {RETAIL: 1_000_000.0, INSTITUTIONAL: 5_000_000.0}
VOL_DAYS, VOL_MIN_RETURNS = 60, 40
ROUND_TRIP_COST = 0.01           # an assumption (spread and commission), printed
BORROW_PER_YEAR = (0.0, 0.10, 0.30)   # assumptions: no free source gives small biotechs' borrow fees
BORROW_DECIDING = 0.10
WEIGHT_CAP = 3.0                 # a risk weight at most this many times its book's mean weight
SPLIT_DATE = date(2022, 1, 1)    # entries before it: exploration; on or after: confirmation
EXPLORATION, CONFIRMATION, WHOLE = "exploration", "confirmation", "whole period"
VERDICT_LEVEL = 0.975            # 95% shared between the two versions (the owner's false-positive preference)
POWER = 0.80
READOUT_JUMP_SMALL = 0.483       # D-170 RESULT: small sponsors' met minus not met on the announcement
PERMUTATIONS = 1000
SEED = 20261220
EDGE, NO_EDGE, NOT_SIZED = "EDGE", "NO EDGE SHOWN", "NOT DECIDABLE AT THIS SIZE"


class Strategy(NamedTuple):
    key: str
    name: str
    version: str
    long: str          # the selection held long (NONE: no long book)
    short: str         # the selection held short (NONE: no short book)
    rank: str
    exit: str
    weights: str


STRATEGIES = (
    Strategy("R1", "buy the top fifth, out after the readout", RETAIL, TOP5, NONE, RANK_SCORE, EXIT_READOUT, EQUAL),
    Strategy("R2", "buy the top fifth, hold six months", RETAIL, TOP5, NONE, RANK_SCORE, EXIT_FIXED, EQUAL),
    Strategy("R3", "skip the bottom fifth, buy the rest", RETAIL, NOT_BOTTOM5, NONE, RANK_SCORE, EXIT_READOUT, EQUAL),
    Strategy("R4", "buy the top fifth by the raw prediction", RETAIL, TOP5, NONE, RANK_RAW, EXIT_READOUT, EQUAL),
    Strategy("R5", "buy the top tenth", RETAIL, TOP10, NONE, RANK_SCORE, EXIT_READOUT, EQUAL),
    Strategy("I1", "long the top fifth, short the bottom fifth", INSTITUTIONAL, TOP5, BOTTOM5, RANK_SCORE,
             EXIT_READOUT, EQUAL),
    Strategy("I2", "long top, short bottom, risk-weighted", INSTITUTIONAL, TOP5, BOTTOM5, RANK_SCORE,
             EXIT_READOUT, RISK),
    Strategy("I3", "short the bottom fifth only", INSTITUTIONAL, NONE, BOTTOM5, RANK_SCORE, EXIT_READOUT, EQUAL),
    Strategy("I4", "every trade, long above the median, short below, by rank", INSTITUTIONAL, UPPER, LOWER,
             RANK_SCORE, EXIT_READOUT, RANKED),
    Strategy("I5", "long top, short bottom, hold six months", INSTITUTIONAL, TOP5, BOTTOM5, RANK_SCORE,
             EXIT_FIXED, EQUAL),
)


# ---- ranks and books ---------------------------------------------------------------------------------
def rank_fractions(values: Sequence[float], keys: Sequence[str]) -> np.ndarray:
    """Mid-rank fractions in (0, 1): ((rank from 0) + 0.5) / n, ascending by value, ties by key, so
    the result never rests on the input order."""
    n = len(values)
    order = sorted(range(n), key=lambda i: (float(values[i]), str(keys[i])))
    q = np.empty(n, dtype=float)
    for r, i in enumerate(order):
        q[i] = (r + 0.5) / n
    return q


def selected(sel: str, q: np.ndarray) -> np.ndarray:
    q = np.asarray(q, dtype=float)
    if sel == TOP5:
        return q > 0.8
    if sel == TOP10:
        return q > 0.9
    if sel == NOT_BOTTOM5:
        return q > 0.2
    if sel == BOTTOM5:
        return q < 0.2
    if sel == UPPER:
        return q > 0.5
    if sel == LOWER:
        return q < 0.5
    if sel == ALL:
        return np.ones(len(q), dtype=bool)
    if sel == NONE:
        return np.zeros(len(q), dtype=bool)
    raise ValueError(f"unknown selection {sel!r}")


def book_weights(sel: str, q: np.ndarray, weights: str, vol: Optional[np.ndarray] = None) -> np.ndarray:
    """Weights of one book: 0 outside the selection. Equal: 1. Rank-weighted: the distance of the
    mid-rank fraction from 0.5. Risk-weighted: 1 / volatility, capped at WEIGHT_CAP times the book's
    mean; a trade without a volatility gets 0."""
    mask = selected(sel, q)
    if weights == EQUAL:
        return mask.astype(float)
    if weights == RANKED:
        return np.where(mask, np.abs(np.asarray(q, dtype=float) - 0.5), 0.0)
    if weights == RISK:
        v = np.asarray(vol, dtype=float)
        ok = mask & np.isfinite(v) & (v > 0)
        w = np.zeros(len(q), dtype=float)
        w[ok] = 1.0 / v[ok]
        if ok.any():
            w = np.minimum(w, WEIGHT_CAP * w[ok].mean())
        return w
    raise ValueError(f"unknown weights {weights!r}")


def weighted_mean(x: np.ndarray, w: np.ndarray) -> float:
    x, w = np.asarray(x, dtype=float), np.asarray(w, dtype=float)
    s = w.sum()
    return float((w * x).sum() / s) if s > 0 else float("nan")


def long_net(r: np.ndarray) -> np.ndarray:
    return np.asarray(r, dtype=float) - ROUND_TRIP_COST


def short_net(r: np.ndarray, days: np.ndarray, borrow: float) -> np.ndarray:
    """A short against a long XBI hedge: minus the abnormal return, the round trip and the borrow."""
    return -np.asarray(r, dtype=float) - ROUND_TRIP_COST - borrow * np.asarray(days, dtype=float) / 365.0


def retail_edge(r, wl, wbase) -> float:
    """The book's mean after costs minus buying every trade's."""
    return weighted_mean(long_net(r), wl) - weighted_mean(long_net(r), wbase)


def retail_book(r, wl) -> float:
    return weighted_mean(long_net(r), wl)


def institutional_profit(r, days, wl, ws, borrow: float = BORROW_DECIDING) -> float:
    """$1 in each book that exists: the long book's mean after costs plus the short book's."""
    lw, sw = np.asarray(wl, dtype=float), np.asarray(ws, dtype=float)
    parts = []
    if lw.sum() > 0:
        parts.append(weighted_mean(long_net(r), lw))
    if sw.sum() > 0:
        parts.append(weighted_mean(short_net(r, days, borrow), sw))
    return float(sum(parts)) if parts else float("nan")


def verdict(intervals: Sequence[tuple]) -> str:
    """EDGE only when every needed interval lies wholly above 0."""
    if not intervals:
        return NO_EDGE
    for lo, hi in intervals:
        if not (lo == lo and hi == hi and lo > 0):
            return NO_EDGE
    return EDGE


# ---- sizing (before any trade's return is read) --------------------------------------------------------
def z_needed(level: float = VERDICT_LEVEL, power: float = POWER) -> float:
    nd = NormalDist()
    return nd.inv_cdf(1 - (1 - level) / 2) + nd.inv_cdf(power)


def trade_spread(placebo_sd: float, base_rate: float, jump: float = READOUT_JUMP_SMALL) -> float:
    """A trade's spread: the stock's own over the hold (placebo windows) plus the readout's jump."""
    return math.sqrt(placebo_sd ** 2 + jump ** 2 * base_rate * (1 - base_rate))


def detectable_edge(spread: float, books: Sequence[np.ndarray]) -> float:
    """The smallest edge the strategy's books detect at VERDICT_LEVEL with POWER: each book's weighted
    mean has variance spread^2 * sum(w^2) / sum(w)^2, the books' variances add."""
    var = 0.0
    for w in books:
        w = np.asarray(w, dtype=float)
        s = w.sum()
        if s <= 0:
            return float("nan")
        var += (w ** 2).sum() / s ** 2
    return z_needed() * spread * math.sqrt(var)


def ignoring_edge(st: Strategy, q: np.ndarray, met: np.ndarray, jump: float = READOUT_JUMP_SMALL) -> float:
    """The edge a market ignoring the model would leave: jump times the strategy's gap in met rates
    on a scored set (q: its rank fractions there; risk weights read as equal: no prices there)."""
    met = np.asarray(met, dtype=float)
    w_kind = EQUAL if st.weights == RISK else st.weights
    wl = book_weights(st.long, q, w_kind)
    ws = book_weights(st.short, q, w_kind)
    base = weighted_mean(met, np.ones(len(met)))
    if st.version == RETAIL:
        return jump * (weighted_mean(met, wl) - base)
    gap = 0.0
    if wl.sum() > 0:
        gap += weighted_mean(met, wl) - base
    if ws.sum() > 0:
        gap += base - weighted_mean(met, ws)
    return jump * gap


def sizing_passes(detectable: float, ignoring: float) -> bool:
    return detectable == detectable and ignoring == ignoring and ignoring > 0 and detectable <= ignoring


def needed_scale(detectable: float, ignoring: float) -> float:
    """How many times today's trades a pass would need (the detectable edge falls with the square root)."""
    if not (detectable == detectable and ignoring == ignoring) or ignoring <= 0:
        return float("nan")
    return (detectable / ignoring) ** 2


def choose(estimates: Mapping[str, float], eligible: Sequence[str]) -> Optional[str]:
    """The eligible strategy with the highest exploration estimate; ties to the first key; None if none."""
    best = None
    for k in sorted(eligible):
        v = estimates.get(k, float("nan"))
        if v == v and (best is None or v > estimates[best]):
            best = k
    return best


# ---- trades ---------------------------------------------------------------------------------------------
class Leg(NamedTuple):
    status: str
    entry: Optional[date]
    exit: Optional[date]
    ended_early: bool
    r: Optional[float]
    days: Optional[int]


OK = "ok"
NO_ENTRY_DAY, NO_ENTRY_CLOSE, NO_EXIT_DAY, NO_LATER_CLOSE = (
    "entry after the price history", "no close at entry", "exit after the price history", "no close after entry")


def _close_on_or_before(days_sorted: list, d: date) -> Optional[date]:
    i = bisect.bisect_right(days_sorted, d)
    return days_sorted[i - 1] if i else None


def leg(stock: Mapping, bench: Mapping, cal, completion: date, readout: Optional[date], exit_kind: str,
        hold_days: int = HOLD_DAYS, lag: int = READOUT_EXIT_LAG) -> Leg:
    """One trade's leg. Entry: the close of the first benchmark trading day after completion. Exit:
    READOUT -> lag trading days after the readout's first trading day when the readout is after entry
    and that exit is no later than the fixed one; else (and for FIXED) the first trading day at least
    hold_days after entry. The stock's last close on or before the exit day is used; when its series
    ended before the exit day, that last close is the exit (ended_early)."""
    i0 = cal.on_or_after(completion + timedelta(days=1))
    if i0 is None:
        return Leg(NO_ENTRY_DAY, None, None, False, None, None)
    d0 = cal.day(i0)
    if d0 not in stock or d0 not in bench:
        return Leg(NO_ENTRY_CLOSE, d0, None, False, None, None)
    i_fix = cal.on_or_after(d0 + timedelta(days=hold_days))
    if i_fix is None:
        return Leg(NO_EXIT_DAY, d0, None, False, None, None)
    i_ex = i_fix
    if exit_kind == EXIT_READOUT and readout is not None and readout > d0:
        i_r = cal.on_or_after(readout)
        if i_r is not None and i_r + lag <= i_fix:
            i_ex = i_r + lag
    target = cal.day(i_ex)
    days = sorted(stock)
    d1 = _close_on_or_before(days, target)
    if d1 is None or d1 <= d0:
        return Leg(NO_LATER_CLOSE, d0, None, False, None, None)
    bench_days = sorted(bench)
    b1 = _close_on_or_before(bench_days, d1)
    ended = d1 < target and days[-1] < target
    r = (stock[d1] / stock[d0] - 1.0) - (bench[b1] / bench[d0] - 1.0)
    return Leg(OK, d0, d1, ended, r, (d1 - d0).days)


def mean_dollar_volume(dv: Mapping, cal, i0: int, days: int = LIQUIDITY_DAYS,
                       min_days: int = LIQUIDITY_MIN_DAYS) -> Optional[float]:
    """Mean daily dollar volume over the `days` benchmark trading days before index i0; None with
    fewer than min_days holding one."""
    vals = [dv[cal.day(i)] for i in range(max(0, i0 - days), i0) if cal.day(i) in dv]
    return sum(vals) / len(vals) if len(vals) >= min_days else None


def volatility(closes: Mapping, cal, i0: int, days: int = VOL_DAYS, min_returns: int = VOL_MIN_RETURNS
               ) -> Optional[float]:
    """Standard deviation of daily log returns between consecutive held days in the window before i0."""
    held = [closes[cal.day(i)] for i in range(max(0, i0 - days), i0) if cal.day(i) in closes]
    rets = [math.log(b / a) for a, b in zip(held, held[1:]) if a > 0 and b > 0]
    if len(rets) < min_returns:
        return None
    m = sum(rets) / len(rets)
    return math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1))


def isolated(cik: str, completion: date, nct: str, completions_by_cik: Mapping, days: int = OVERLAP_DAYS) -> bool:
    """True when no other phase 2 or later trial of the company completes within `days` either side."""
    for other, d in completions_by_cik.get(cik, ()):
        if other != nct and abs((d - completion).days) <= days:
            return False
    return True


def half(entry: date) -> str:
    return EXPLORATION if entry < SPLIT_DATE else CONFIRMATION


def quarter_starts(first_year: int, last: date) -> list:
    """First days of the calendar quarters from first_year to `last` (placebo entries)."""
    out, y = [], first_year
    while True:
        for m in (1, 4, 7, 10):
            d = date(y, m, 1)
            if d > last:
                return out
            out.append(d)
        y += 1


def worst_drawdown(pnl_in_exit_order: Sequence[float]) -> float:
    """The largest fall of the cumulative profit from a previous peak, in stakes (one stake a trade)."""
    peak = cum = 0.0
    worst = 0.0
    for x in pnl_in_exit_order:
        cum += x
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return worst


# ---- D-178 (2026-12-20): ways of dividing the trades, and holding lengths, sized before any ---------
# forward price is read. A split's ceiling is the edge a market ignoring the model would leave (the
# readout jump times its gap in met rates on the scored test side); its variance factor is per trade
# on the trade universe; trades needed = factor * (z * spread / ceiling)^2.
CUT_PASS = 0.5                  # the plain call: a prediction of 0.5 or more reads 'pass'
CUT_CONFIDENT_PASS = 0.80
CUT_CONFIDENT_FAIL = 0.45
(R_TOP5, R_TOP10, R_BOTTOM5, R_UPPER, R_LOWER, R_PASS, R_FAIL, R_CPASS, R_CFAIL, R_ABOVE, R_BELOW,
 R_ABOVE_W, R_BELOW_W) = (
    "top fifth", "top tenth", "bottom fifth", "upper half, by rank", "lower half, by rank",
    "predicted pass (0.5 or more)", "predicted fail (under 0.5)", "confident pass (0.80 or more)",
    "confident fail (0.45 or less)", "above the phase rate", "below the phase rate",
    "above the phase rate, by how far", "below the phase rate, by how far")
HOLDS = (("a few days around the readout", 9), ("six months", 182), ("one year", 365),
         ("two years", 730), ("three years", 1095))


class Split(NamedTuple):
    key: str
    version: str
    long: str
    short: str            # "" for none


SPLITS = (
    Split("S1", RETAIL, R_TOP5, ""), Split("S2", RETAIL, R_TOP10, ""), Split("S3", RETAIL, R_PASS, ""),
    Split("S4", RETAIL, R_CPASS, ""), Split("S5", RETAIL, R_ABOVE, ""), Split("S6", RETAIL, R_ABOVE_W, ""),
    Split("S7", INSTITUTIONAL, R_TOP5, R_BOTTOM5), Split("S8", INSTITUTIONAL, R_PASS, R_FAIL),
    Split("S9", INSTITUTIONAL, R_CPASS, R_CFAIL), Split("S10", INSTITUTIONAL, R_ABOVE, R_BELOW),
    Split("S11", INSTITUTIONAL, R_UPPER, R_LOWER), Split("S12", INSTITUTIONAL, R_ABOVE_W, R_BELOW_W),
)


def rule_weights(rule: str, q: np.ndarray, raw: np.ndarray, score: np.ndarray) -> np.ndarray:
    """One book's weights under a rule: q the score's rank fractions, raw the predictions, score
    the prediction minus the phase rate."""
    q, raw, score = (np.asarray(a, dtype=float) for a in (q, raw, score))
    if rule == "":
        return np.zeros(len(q))
    if rule in (R_TOP5, R_TOP10, R_BOTTOM5):
        return selected({R_TOP5: TOP5, R_TOP10: TOP10, R_BOTTOM5: BOTTOM5}[rule], q).astype(float)
    if rule in (R_UPPER, R_LOWER):
        return book_weights(UPPER if rule == R_UPPER else LOWER, q, RANKED)
    if rule == R_PASS:
        return (raw >= CUT_PASS).astype(float)
    if rule == R_FAIL:
        return (raw < CUT_PASS).astype(float)
    if rule == R_CPASS:
        return (raw >= CUT_CONFIDENT_PASS).astype(float)
    if rule == R_CFAIL:
        return (raw <= CUT_CONFIDENT_FAIL).astype(float)
    if rule == R_ABOVE:
        return (score > 0).astype(float)
    if rule == R_BELOW:
        return (score < 0).astype(float)
    if rule == R_ABOVE_W:
        return np.where(score > 0, score, 0.0)
    if rule == R_BELOW_W:
        return np.where(score < 0, -score, 0.0)
    raise ValueError(f"unknown rule {rule!r}")


def split_ceiling(version: str, wl: np.ndarray, ws: np.ndarray, met: np.ndarray,
                  jump: float = READOUT_JUMP_SMALL) -> float:
    """The edge a market ignoring the model leaves: retail, the long book's met rate over every
    trial's; institutional, the long book's over the short book's (or over every trial's when one
    book is empty)."""
    met = np.asarray(met, dtype=float)
    wl, ws = np.asarray(wl, dtype=float), np.asarray(ws, dtype=float)
    base = float(met.mean()) if len(met) else float("nan")
    hi = weighted_mean(met, wl) if wl.sum() > 0 else base
    lo = weighted_mean(met, ws) if (version == INSTITUTIONAL and ws.sum() > 0) else base
    if version == RETAIL and wl.sum() <= 0:
        return float("nan")
    return jump * (hi - lo)


def variance_factor(version: str, wl: np.ndarray, ws: np.ndarray) -> float:
    """Per-trade variance factor: n times the summed sum(w^2)/sum(w)^2 of the books, plus 1 for the
    retail baseline (buying every trade). nan when a needed book is empty."""
    wl, ws = np.asarray(wl, dtype=float), np.asarray(ws, dtype=float)
    n = len(wl)
    v = 0.0
    books = [wl] + ([ws] if version == INSTITUTIONAL and ws.any() else [])
    for w in books:
        s = w.sum()
        if s <= 0:
            return float("nan")
        v += (w ** 2).sum() / s ** 2
    if version == RETAIL:
        v += 1.0 / n
    return n * v


def trades_needed(factor: float, spread: float, ceiling: float) -> float:
    if not (factor == factor and spread == spread and ceiling == ceiling) or ceiling <= 0:
        return float("nan")
    return factor * (z_needed() * spread / ceiling) ** 2


# ---- D-178: the forward freeze, as of the AACT snapshot ------------------------------------------------
FORWARD_FROM = date(2026, 10, 1)   # aact_snapshot.PINNED.date: every prediction from it is as of this day
RECENT_DAYS = 180                  # completed this recently: its readout may still be to come
TIER_COMING, TIER_RECENT = "primary completion still to come", "completed in the 180 days before, readout not known"
STOPPED_STATUSES = frozenset(("TERMINATED", "SUSPENDED", "WITHDRAWN"))
F_NOT_DRUG, F_EARLY, F_NO_REG, F_STOPPED, F_NO_DATE, F_DATA, F_OLD, F_LATE_REG, F_NO_FEATURES = (
    "not a drug trial", "phase 1 or none", "no registration date", "stopped as of the snapshot",
    "primary completion date or its type unknown", "an actual completion after the snapshot (a data error)",
    "completed over 180 days before the snapshot", "registered after its primary completion", "no features row")


def forward_reason(is_drug: Optional[bool], phase_later: bool, registered: Optional[date], status: str,
                   completion: Optional[date], completion_actual: Optional[bool], has_features: bool,
                   as_of: date = FORWARD_FROM) -> tuple:
    """-> (reason, tier): ('', tier) when the trial is in the forward freeze, else (reason, '').
    Every input is the snapshot's value, so nothing after `as_of` is read."""
    if is_drug is not True:
        return F_NOT_DRUG, ""
    if not phase_later:
        return F_EARLY, ""
    if registered is None:
        return F_NO_REG, ""
    if (status or "").upper() in STOPPED_STATUSES:
        return F_STOPPED, ""
    if completion is None or completion_actual is None:
        return F_NO_DATE, ""
    if completion_actual:
        if completion > as_of:
            return F_DATA, ""
        if (as_of - completion).days > RECENT_DAYS:
            return F_OLD, ""
        tier = TIER_RECENT
    else:
        tier = TIER_COMING
    if registered > (completion if completion_actual else as_of):
        return F_LATE_REG, ""
    if not has_features:
        return F_NO_FEATURES, ""
    return "", tier
