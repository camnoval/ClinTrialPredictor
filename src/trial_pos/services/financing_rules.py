"""D-210 (2026-12-24, the owner: "yes do them all as long as its realistic to use"): the S-1/F-1 short's rules, FIXED
before any return of 2022-25 is read. Nothing here may change: tests/test_financing_rules.py checks RULES against the
SHA-256 that docs/Handoff.md records. A change is a new decision with a new number, never an edit.

Common to every rule (realistic to use: each part is known, or doable, on the trading day):
  - the event: an original S-1 or F-1 (EDGAR form index; one a company within 7 days) filed by a company in the universe as
    it stood that day (a mapped phase 2 or later trial completed between 2017-01-01 and the filing date)
  - entry: the first trading day AFTER the EDGAR filing date, at the close (R6: the open); a short of fixed shares, hedged by
    a long of XBI of equal value
  - exit: after HOLD trading days, or earlier where the rule covers at pricing (the close of the first trading day after the
    company's next 424B1/4/5)
  - a name that vanishes before its exit counts 0; costs: 1% a round trip, borrow at 50% a year (stress: 100%)
  - sizing (the book): equity / 10 a position, never above 10% of the stock's median dollar volume over the 20 trading days
    before day 0, and skipped when that cap is under $2,000
"""
from __future__ import annotations

import hashlib
import json
from typing import NamedTuple, Optional

PRIOR_FLOOR = -0.1268271248731193            # D-209's lower third of the prior 20-day return (stock less XBI), frozen
ROUND_TRIP = 0.01
BORROW, BORROW_STRESS = 0.50, 1.00
SLOTS = 10
ADV_SHARE = 0.10
MIN_POSITION = 2_000.0
CONFIRM_FIRST, CONFIRM_LAST = "2022-01-01", "2025-12-31"
CONFIRM_PRICES_TO = "2026-04-30"             # the 60-day exits of December 2025's events
FORWARD_FIRST, FORWARD_LAST = "2026-01-01", "2026-09-30"
FORWARD_PRICES_TO = "2026-12-15"
ALPHA = 0.025                                # one-sided, Holm over the six; the family test beside it
ALPHA_FORWARD = 0.05                         # one-sided for each confirmed rule, 2026


class Rule(NamedTuple):
    name: str
    hold: int
    mode: str                                # "close+1" or "open+1"
    cover_at_pricing: bool
    prior_floor: Optional[float]


RULES = (
    Rule("R1", 20, "close+1", False, None),
    Rule("R2", 20, "close+1", True, None),
    Rule("R3", 60, "close+1", True, None),
    Rule("R4", 20, "close+1", False, PRIOR_FLOOR),
    Rule("R5", 60, "close+1", False, PRIOR_FLOOR),
    Rule("R6", 20, "open+1", False, None),
)


def canonical() -> str:
    common = dict(ROUND_TRIP=ROUND_TRIP, BORROW=BORROW, BORROW_STRESS=BORROW_STRESS, SLOTS=SLOTS, ADV_SHARE=ADV_SHARE,
                  MIN_POSITION=MIN_POSITION, CONFIRM=[CONFIRM_FIRST, CONFIRM_LAST, CONFIRM_PRICES_TO],
                  FORWARD=[FORWARD_FIRST, FORWARD_LAST, FORWARD_PRICES_TO], ALPHA=ALPHA, ALPHA_FORWARD=ALPHA_FORWARD)
    return json.dumps(dict(rules=[r._asdict() for r in RULES], common=common), sort_keys=True)


def digest() -> str:
    return hashlib.sha256(canonical().encode("utf-8")).hexdigest()


def holm(pvals: dict, alpha: float = ALPHA) -> dict:
    """{name: rejected?} by Holm's step-down at alpha."""
    out, k = {}, len(pvals)
    for i, (name, p) in enumerate(sorted(pvals.items(), key=lambda x: x[1])):
        if p <= alpha / (k - i):
            out[name] = True
        else:
            for n, _p in sorted(pvals.items(), key=lambda x: x[1])[i:]:
                out[n] = False
            break
    return out
