"""D-198 (2026-12-22): the rolling-hour request window for Tiingo (services/market_prices.RequestWindow)."""
from __future__ import annotations

from trial_pos.services import market_prices as MP


def test_requests_go_back_to_back_until_the_hour_is_used_then_wait_for_the_oldest():
    w = MP.RequestWindow(per_hour=3, per_day=100)
    for t in (0.0, 1.0, 2.0):
        assert w.wait(t) == 0.0
        w.record(t)
    assert w.wait(3.0) == 3600.0 - 3.0 + 1.0            # the first ages out at 3,600 s
    assert w.wait(3601.0) == 0.0                         # one slot free again
    w.record(3601.0)
    assert w.wait(3601.5) == 0.0                         # 1.0 has aged out: 2.0 and 3601.0 inside
    w.record(3601.5)
    assert abs(w.wait(3601.6) - (2.0 + 3600.0 - 3601.6 + 1.0)) < 1e-9   # full again: wait for 2.0


def test_the_day_allowance_stops_and_counts_every_request():
    w = MP.RequestWindow(per_hour=10, per_day=2)
    assert not w.day_used()
    w.record(0.0)
    w.record(1.0)
    assert w.day_used() and w.total == 2
