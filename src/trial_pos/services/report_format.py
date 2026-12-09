"""Small printing helpers the audit scripts shared as copies (D-121 item 7, 2026-12-07)."""
from __future__ import annotations

from datetime import date

RULE_WIDTH = 78                         # the width every audit report uses for its rules


def rule(title: str) -> None:
    """Print a section title between two rules."""
    print("\n" + "=" * RULE_WIDTH + f"\n{title}\n" + "=" * RULE_WIDTH)


def pct(n, d) -> str:
    """n as a share of d, one decimal; 'undefined' when d is 0 or missing (never a 0.0%)."""
    return "undefined" if not d else f"{100.0 * n / d:.1f}%"


def parse_iso_date(x):
    """An ISO date cell -> date; an empty cell -> None. Anything else raises (fail closed)."""
    x = (x or "").strip()
    return date.fromisoformat(x) if x else None
