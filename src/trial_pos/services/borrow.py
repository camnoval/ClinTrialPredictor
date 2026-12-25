"""D-212 (2026-12-24): Interactive Brokers' public short-stock file (ftp2.interactivebrokers.com, user "shortstock", no
password; usa.txt), read for each signal's borrow fee and shares available. Pure; the monitor owns the network and keeps
each day's file (data\\live\\borrow\\usa_<date>.txt): from the first run on, the record holds real borrow costs.

R5's EXECUTION GUARD (not a rule change: R5's own record stays every signal): a signal is executable when IBKR shows at
least the position's shares available and a fee no higher than FEE_CAP, the level near which R5 broke even in 2022-25.
"""
from __future__ import annotations

from typing import Dict, Iterable, NamedTuple, Optional

FEE_CAP = 100.0          # % a year
FTP_HOST, FTP_USER, FTP_FILE = "ftp2.interactivebrokers.com", "shortstock", "usa.txt"


class Borrow(NamedTuple):
    symbol: str
    fee: Optional[float]          # % a year
    available: Optional[int]      # shares; '>10000000' read as 10000000


def parse(lines: Iterable[str]) -> Dict[str, Borrow]:
    """The file's '#SYM|...' header names its columns; rows follow until '#EOF'. Unreadable rows are skipped."""
    cols, out = None, {}
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith("#SYM"):
            cols = [c.strip("#").strip().upper() for c in line.split("|")]
            continue
        if line.startswith("#") or cols is None or not line.strip():
            continue
        f = dict(zip(cols, line.split("|")))
        sym = (f.get("SYM") or "").strip().upper()
        if not sym:
            continue
        try:
            fee = float(f.get("FEERATE", "") or "nan")
            fee = None if fee != fee else fee
        except ValueError:
            fee = None
        av = (f.get("AVAILABLE") or "").strip().lstrip(">").replace(",", "")
        out[sym] = Borrow(sym, fee, int(av) if av.isdigit() else None)
    if cols is None:
        raise ValueError("no '#SYM|' header: not IBKR's short-stock file")
    return out


def executable(b: Optional[Borrow], shares: int, cap: float = FEE_CAP) -> tuple:
    """(executable?, why not)."""
    if b is None:
        return False, "not in IBKR's short-stock file (no shares to lend)"
    if b.available is None or b.available < max(shares, 1):
        return False, f"IBKR shows {b.available or 0:,} shares to lend, under the {shares:,} needed"
    if b.fee is None:
        return False, "IBKR gives no fee"
    if b.fee > cap:
        return False, f"borrow fee {b.fee:.0f}% a year, above the {cap:.0f}% cap"
    return True, ""


# ---- D-213 (2026-12-24): the borrow test on IBKR's historical fee rates ------------------------------------------------
NEAR_DAYS = 5


def fee_on(series: dict, day, near: int = NEAR_DAYS) -> Optional[float]:
    """The fee (% a year) in force on `day`: the last one dated on or before it, at most `near` calendar days back."""
    from datetime import timedelta
    for k in range(near + 1):
        v = series.get(day - timedelta(days=k))
        if v is not None:
            return v
    return None


def accrued(series: dict, entry, exit_) -> Optional[float]:
    """The borrow cost of a short held from entry to exit, as a fraction of its value: each calendar day at the fee then in
    force, over 360 (IBKR's convention); None when a day's fee is unknown."""
    from datetime import timedelta
    total, d, last = 0.0, entry, None
    while d < exit_:
        f = series.get(d)
        last = f if f is not None else last
        if last is None:
            last = fee_on(series, d)
            if last is None:
                return None
        total += last / 100 / 360
        d += timedelta(days=1)
    return total
