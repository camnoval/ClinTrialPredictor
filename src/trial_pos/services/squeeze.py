"""D-215 (2026-12-24, the owner: "lets implement that squeeze risk filter thats a good idea"): R5's squeeze-risk filter, fixed
before any return is read. Pure.

A signal carries SQUEEZE RISK when the company has a phase 2 or later trial, not stopped, whose primary completion (as the
registry showed it on the filing date) falls from BEFORE days before the filing to AFTER days after it: its topline then
likely lands inside R5's 60-trading-day hold (D-208: a topline follows the completion by a median 56 days), and good
data is the classic squeeze. The filter SKIPS such signals; it is ADOPTED only by D-215's pre-registered test.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, Optional

BEFORE, AFTER = 90, 60
STOPPED = frozenset({"TERMINATED", "SUSPENDED", "WITHDRAWN"})


def near_readout(trials: Iterable[tuple], day0: date, before: int = BEFORE, after: int = AFTER) -> Optional[tuple]:
    """trials: (trial id, primary completion date, status) as known on day 0; -> the first in the window, or None."""
    lo, hi = day0 - timedelta(days=before), day0 + timedelta(days=after)
    for t in sorted(trials, key=lambda t: (t[1] or date.max, t[0])):
        nct, pc, status = t
        if pc is not None and lo <= pc <= hi and (status or "").upper().replace(", ", "_").replace(" ", "_") not in STOPPED:
            return t
    return None


def decide(all_net, kept_net, give: float = 0.02) -> tuple:
    """D-215's rule: ADOPT when the kept trades' mean is no more than `give` below all trades', their share losing more than
    50% is lower, and their worst 5% better. -> (adopted?, the three checks)."""
    import numpy as np
    a, k = np.asarray(all_net, float), np.asarray(kept_net, float)
    if len(k) < 10:
        return False, dict(reason="too few kept trades")
    checks = dict(mean_kept=float(k.mean()), mean_all=float(a.mean()), lose50_kept=float(np.mean(k < -0.5)),
                  lose50_all=float(np.mean(a < -0.5)), p5_kept=float(np.quantile(k, 0.05)), p5_all=float(np.quantile(a, 0.05)))
    ok = (checks["mean_kept"] >= checks["mean_all"] - give and checks["lose50_kept"] < checks["lose50_all"]
          and checks["p5_kept"] > checks["p5_all"])
    return bool(ok), checks
