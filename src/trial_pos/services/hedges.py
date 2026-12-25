"""D-212 (2026-12-24): the hedges for R5's short, every weight from prices up to day 0 only. Pure.

  H0  XBI, one dollar a dollar shorted (D-210's hedge)
  H1  XBI, scaled by the stock's beta to XBI over the 52 weeks to day 0 (weekly returns: a thin stock's daily prices lag and
      bias beta low), shrunk half way to 1 and kept between 0.5 and 2.5
  H2  XBI and a micro-cap index (IWC), from a two-factor regression over the same weeks, each weight shrunk half way to the
      H0 hedge (1 and 0) and kept between 0 and 2.5: the micro-cap leg absorbs the "junk" co-movement XBI does not carry
A stock with under MIN_WEEKS weeks of prices before day 0 takes H0 (its beta is unknowable then).
"""
from __future__ import annotations

import bisect
from datetime import date, timedelta
from typing import Mapping, Optional, Sequence

import numpy as np

WEEKS = 52
MIN_WEEKS = 26
SHRINK = 0.5
BETA_LO, BETA_HI = 0.5, 2.5
LEG_LO, LEG_HI = 0.0, 2.5
NAMES = ("H0", "H1", "H2")


def weekly(days: Sequence[date], closes: Sequence[float], day0: date, weeks: int = WEEKS) -> dict:
    """{week-ending Friday: the last close of that week} for the weeks ending on or before day 0."""
    out = {}
    for d, c in zip(days, closes):
        if d > day0:
            break
        out[d + timedelta(days=(4 - d.weekday()) % 7)] = c
    keys = sorted(out)[-(weeks + 1):]
    return {k: out[k] for k in keys}


def at_or_before(series: Mapping[date, float], day: date, near: int = 6) -> Optional[float]:
    for k in range(near + 1):
        v = series.get(day - timedelta(days=k))
        if v:
            return v
    return None


def weights(days: Sequence[date], closes: Sequence[float], xbi: Mapping[date, float], iwc: Mapping[date, float], day0: date) -> dict:
    """{'H0': (1, 0), 'H1': (b, 0), 'H2': (bx, bi)}: dollars of XBI and of IWC a dollar shorted."""
    out = {"H0": (1.0, 0.0), "H1": (1.0, 0.0), "H2": (1.0, 0.0)}
    w = weekly(days, closes, day0)
    keys = sorted(w)
    xs = [at_or_before(xbi, k) for k in keys]
    vs = [at_or_before(iwc, k) for k in keys]
    rows = [(w[a], w[b], xa, xb, va, vb) for a, b, xa, xb, va, vb in zip(keys, keys[1:], xs, xs[1:], vs, vs[1:])
            if xa and xb and va and vb and w[a] > 0]
    if len(rows) < MIN_WEEKS:
        return out
    s = np.array([b / a - 1 for a, b, *_ in rows])
    x = np.array([xb / xa - 1 for _a, _b, xa, xb, _v, _w in rows])
    v = np.array([vb / va - 1 for *_r, va, vb in rows])
    if x.var() > 0:
        b = float(np.cov(s, x)[0, 1] / x.var(ddof=1))
        out["H1"] = (float(np.clip(SHRINK * b + (1 - SHRINK), BETA_LO, BETA_HI)), 0.0)
    X = np.column_stack([np.ones_like(x), x, v])
    if np.linalg.matrix_rank(X) == 3:
        _c, bx, bi = np.linalg.lstsq(X, s, rcond=None)[0]
        out["H2"] = (float(np.clip(SHRINK * bx + (1 - SHRINK), LEG_LO, LEG_HI)), float(np.clip(SHRINK * bi, LEG_LO, LEG_HI)))
    return out


def hedged(stock_ret: float, xbi_ret: float, iwc_ret: float, w: tuple) -> float:
    """The short's return with the hedge legs: -(stock) + wx * XBI + wi * IWC."""
    return -stock_ret + w[0] * xbi_ret + w[1] * iwc_ret


def choose(stats: Mapping[str, dict], give: float) -> str:
    """D-212's choice, fixed before the run: the hedge of lowest standard deviation whose mean is no more than `give` below
    H0's; ties to the simpler (H0, then H1, then H2)."""
    base = stats["H0"]["mean"]
    ok = [h for h in NAMES if h in stats and stats[h]["mean"] >= base - give]
    return min(ok, key=lambda h: (round(stats[h]["sd"], 6), NAMES.index(h)))
