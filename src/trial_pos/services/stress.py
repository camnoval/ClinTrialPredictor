"""D-215 (2026-12-24): a stress test of R5's book, resampling its real trades and injecting squeezes worse than any seen.
Pure. Each simulated year draws a Poisson number of trades at R5's real rate, each at a random time, its return resampled
from the real trades' returns after costs; a trade is replaced, with probability `tail_prob`, by a loss of `tail_loss` (a
stock going up 5 times is -4.0, i.e. -400% of the position). A position is a fixed `fraction` of the equity it opens with,
held over HOLD_YEARS; overlapping positions draw on the same equity, so the losses of a crowded stretch compound. Equity at
or under 0 is RUIN and stays there. -> each simulated path's growth a year and worst drawdown."""
from __future__ import annotations

from typing import Dict, Sequence

import numpy as np

HOLD_YEARS = 60 / 252


def simulate(returns: Sequence[float], per_year: float, years: int, fraction: float, tail_prob: float, tail_loss: float,
             sims: int, seed: int = 20261224) -> Dict[str, float]:
    r = np.asarray(returns, float)
    rng = np.random.default_rng(seed)
    cagr, mdd, ruined = np.zeros(sims), np.zeros(sims), np.zeros(sims, bool)
    for s in range(sims):
        n = rng.poisson(per_year * years)
        opens = np.sort(rng.uniform(0, years - HOLD_YEARS, n))
        ret = rng.choice(r, n)
        ret = np.where(rng.random(n) < tail_prob, tail_loss, ret)
        events = sorted([(t, 0, i) for i, t in enumerate(opens)] + [(t + HOLD_YEARS, 1, i) for i, t in enumerate(opens)])
        eq, peak, worst, stake = 1.0, 1.0, 0.0, {}
        for _t, kind, i in events:
            if eq <= 0:
                break
            if kind == 0:
                stake[i] = fraction * eq
            else:
                eq += stake.pop(i) * ret[i]
                peak = max(peak, eq)
                worst = min(worst, eq / peak - 1)
        if eq <= 0:
            ruined[s], worst, eq = True, -1.0, 0.0
        cagr[s] = eq ** (1 / years) - 1 if eq > 0 else -1.0
        mdd[s] = worst
    return dict(ruin=float(ruined.mean()), dd50=float(np.mean(mdd <= -0.5)), dd30=float(np.mean(mdd <= -0.3)),
                median_cagr=float(np.median(cagr)), p5_cagr=float(np.quantile(cagr, 0.05)), median_mdd=float(np.median(mdd)))
