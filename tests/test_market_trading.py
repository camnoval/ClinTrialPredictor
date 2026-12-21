"""D-177 (2026-12-20): the trading test's rules (services/market_trading.py) and the dollar-volume
parsers it reads (services/market_prices.py)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np

from trial_pos.services import market_prices as MP
from trial_pos.services import market_trading as T


def _cal(first: date, n: int) -> MP.Calendar:
    days, d = [], first
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return MP.Calendar(days)


def test_rank_fractions_ignore_the_input_order_and_break_ties_by_id():
    vals, keys = [0.5, 0.1, 0.5, 0.9], ["NCT3", "NCT1", "NCT2", "NCT4"]
    q = T.rank_fractions(vals, keys)
    assert list(q) == [0.625, 0.125, 0.375, 0.875]
    perm = [2, 0, 3, 1]
    q2 = T.rank_fractions([vals[i] for i in perm], [keys[i] for i in perm])
    assert all(q2[j] == q[i] for j, i in enumerate(perm))


def test_books_take_their_share_and_the_halves_meet_only_at_the_median():
    q = T.rank_fractions(list(range(10)), [f"N{i:02d}" for i in range(10)])
    assert T.selected(T.TOP5, q).sum() == 2 and T.selected(T.BOTTOM5, q).sum() == 2
    assert T.selected(T.TOP10, q).sum() == 1 and T.selected(T.NOT_BOTTOM5, q).sum() == 8
    assert not (T.selected(T.UPPER, q) & T.selected(T.LOWER, q)).any()
    assert T.selected(T.NONE, q).sum() == 0 and T.selected(T.ALL, q).sum() == 10
    q20 = T.rank_fractions(list(range(20)), [f"N{i:02d}" for i in range(20)])
    assert [int(T.selected(s, q20).sum()) for s in (T.TOP5, T.TOP10, T.BOTTOM5, T.NOT_BOTTOM5)] == [4, 2, 4, 16]
    w = T.book_weights(T.UPPER, q, T.RANKED)
    assert w[q < 0.5].sum() == 0 and w.argmax() == q.argmax()


def test_risk_weights_are_capped_and_skip_a_missing_volatility():
    q = np.array([0.9, 0.95, 0.85, 0.82, 0.88, 0.99, 0.1])
    vol = np.array([0.001, 0.05, 0.05, 0.05, 0.05, np.nan, 0.05])
    w = T.book_weights(T.TOP5, q, T.RISK, vol)
    assert w[5] == 0 and w[6] == 0                                   # no volatility; not in the book
    raw = np.array([1000.0, 20.0, 20.0, 20.0, 20.0])
    assert abs(w[0] - T.WEIGHT_CAP * raw.mean()) < 1e-9 and np.allclose(w[1:5], 20.0)


def test_costs_and_borrow_take_from_both_sides():
    r, days = np.array([0.10, -0.20]), np.array([365.0, 365.0])
    assert np.allclose(T.long_net(r), [0.09, -0.21])
    assert np.allclose(T.short_net(r, days, 0.10), [-0.21, 0.09])
    wl, ws = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    assert abs(T.institutional_profit(r, days, wl, ws, 0.10) - (0.09 + 0.09)) < 1e-12
    assert abs(T.institutional_profit(r, days, np.zeros(2), ws, 0.0) - 0.19) < 1e-12      # short only
    assert abs(T.retail_edge(r, wl, np.ones(2)) - (0.09 - (-0.06))) < 1e-12


def test_a_verdict_needs_every_interval_above_zero():
    assert T.verdict([(0.01, 0.2), (0.001, 0.3)]) == T.EDGE
    assert T.verdict([(0.01, 0.2), (-0.001, 0.3)]) == T.NO_EDGE
    assert T.verdict([(float("nan"), 0.2)]) == T.NO_EDGE and T.verdict([]) == T.NO_EDGE


def test_sizing_compares_what_could_be_seen_with_what_an_ignoring_market_leaves():
    w = np.ones(100)
    det = T.detectable_edge(0.5, [w, w])
    assert abs(det - T.z_needed() * 0.5 * (2 / 100) ** 0.5) < 1e-12
    assert T.sizing_passes(0.1, 0.2) and not T.sizing_passes(0.3, 0.2) and not T.sizing_passes(0.1, -0.1)
    assert not T.sizing_passes(float("nan"), 0.2)
    assert abs(T.needed_scale(0.4, 0.2) - 4.0) < 1e-12
    # the ignoring edge on a scored set where the top fifth all met and the rest half did
    q = T.rank_fractions(list(range(10)), [f"N{i:02d}" for i in range(10)])
    met = np.array([0, 1, 0, 1, 0, 1, 0, 1, 1, 1], dtype=float)
    r1 = next(s for s in T.STRATEGIES if s.key == "R1")
    assert abs(T.ignoring_edge(r1, q, met, jump=1.0) - (1.0 - 0.6)) < 1e-12
    i3 = next(s for s in T.STRATEGIES if s.key == "I3")
    assert abs(T.ignoring_edge(i3, q, met, jump=1.0) - (0.6 - 0.5)) < 1e-12


def test_the_choice_takes_the_best_eligible_exploration_estimate():
    est = {"R1": 0.05, "R2": 0.09, "R3": float("nan"), "R4": 0.20}
    assert T.choose(est, ["R1", "R2", "R3"]) == "R2"
    assert T.choose(est, ["R3"]) is None and T.choose(est, []) is None
    assert T.choose({"R1": 0.1, "R2": 0.1}, ["R2", "R1"]) == "R1"


def test_a_leg_enters_after_completion_and_exits_after_the_readout_or_at_six_months():
    cal = _cal(date(2021, 1, 4), 400)
    bench = {d: 100.0 for d in cal.days}
    stock = {d: 10.0 + i * 0.01 for i, d in enumerate(cal.days)}
    done = date(2021, 2, 5)                                         # a Friday
    fixed = T.leg(stock, bench, cal, done, None, T.EXIT_FIXED)
    assert fixed.status == T.OK and fixed.entry == date(2021, 2, 8) and fixed.exit >= date(2021, 8, 7)
    ro = T.leg(stock, bench, cal, done, date(2021, 4, 1), T.EXIT_READOUT)
    i_r = cal.on_or_after(date(2021, 4, 1))
    assert ro.exit == cal.day(i_r + T.READOUT_EXIT_LAG) and not ro.ended_early
    assert abs(ro.r - (stock[ro.exit] / stock[ro.entry] - 1.0)) < 1e-12
    # a readout before entry, or one too late, leaves the six-month exit
    assert T.leg(stock, bench, cal, done, date(2021, 1, 20), T.EXIT_READOUT).exit == fixed.exit
    assert T.leg(stock, bench, cal, done, date(2021, 12, 1), T.EXIT_READOUT).exit == fixed.exit
    # the fixed rule ignores a readout
    assert T.leg(stock, bench, cal, done, date(2021, 4, 1), T.EXIT_FIXED).exit == fixed.exit


def test_a_series_that_ends_inside_the_hold_exits_at_its_last_close():
    cal = _cal(date(2021, 1, 4), 400)
    bench = {d: 100.0 * (1 + 0.001 * i) for i, d in enumerate(cal.days)}
    stock = {d: 10.0 for d in cal.days[:60]}
    stock[cal.days[59]] = 2.0                                        # the last close, then delisted
    lg = T.leg(stock, bench, cal, date(2021, 1, 10), None, T.EXIT_FIXED)
    assert lg.status == T.OK and lg.ended_early and lg.exit == cal.days[59]
    expect = (2.0 / 10.0 - 1.0) - (bench[cal.days[59]] / bench[lg.entry] - 1.0)
    assert abs(lg.r - expect) < 1e-12
    gone = {d: 10.0 for d in cal.days[:3]}
    assert T.leg(gone, bench, cal, date(2021, 1, 10), None, T.EXIT_FIXED).status == T.NO_ENTRY_CLOSE
    assert T.leg(stock, bench, cal, cal.days[-2], None, T.EXIT_FIXED).status in (T.NO_EXIT_DAY, T.NO_ENTRY_CLOSE)


def test_liquidity_volatility_isolation_and_the_halves():
    cal = _cal(date(2021, 1, 4), 200)
    dv = {d: 2_000_000.0 for d in cal.days[:100]}
    assert T.mean_dollar_volume(dv, cal, 100) == 2_000_000.0
    assert T.mean_dollar_volume({d: 1.0 for d in cal.days[:30]}, cal, 100) is None      # too few days
    closes = {d: 10.0 * (1.01 if i % 2 else 1.0) for i, d in enumerate(cal.days)}
    v = T.volatility(closes, cal, 100)
    assert v is not None and v > 0 and T.volatility({}, cal, 100) is None
    by = {"1": [("A", date(2021, 1, 1)), ("B", date(2021, 6, 1)), ("C", date(2022, 6, 1))]}
    assert not T.isolated("1", date(2021, 1, 1), "A", by) and T.isolated("1", date(2022, 6, 1), "C", by)
    assert T.isolated("2", date(2021, 1, 1), "Z", by)
    assert T.half(date(2021, 12, 31)) == T.EXPLORATION and T.half(T.SPLIT_DATE) == T.CONFIRMATION
    qs = T.quarter_starts(2017, date(2017, 9, 30))
    assert qs == [date(2017, 1, 1), date(2017, 4, 1), date(2017, 7, 1)]
    assert T.worst_drawdown([1.0, -0.5, -1.0, 2.0, -0.2]) == 1.5


def test_every_strategy_is_named_and_uses_known_parts():
    keys = [s.key for s in T.STRATEGIES]
    assert len(keys) == len(set(keys)) == 10
    for s in T.STRATEGIES:
        assert s.version in T.VERSIONS and s.exit in (T.EXIT_READOUT, T.EXIT_FIXED)
        assert s.long or s.short
        if s.version == T.RETAIL:
            assert s.short == T.NONE                                  # retail never shorts
        T.selected(s.long, np.array([0.5])), T.selected(s.short, np.array([0.5]))


def test_dollar_volume_parsers_read_close_times_volume():
    chart = {"chart": {"error": None, "result": [{
        "meta": {"symbol": "X", "gmtoffset": 0, "instrumentType": "EQUITY", "currency": "USD"},
        "timestamp": [1609804800, 1609891200],
        "indicators": {"quote": [{"close": [10.0, 11.0], "volume": [1000, None]}],
                       "adjclose": [{"adjclose": [9.0, 10.0]}]}}]}}
    dv = MP.parse_chart_dollar_volume(json.dumps(chart).encode())
    assert dv == {date(2021, 1, 5): 10000.0}
    del chart["chart"]["result"][0]["indicators"]["quote"][0]["volume"]
    assert MP.parse_chart_dollar_volume(json.dumps(chart).encode()) == {}
    tiingo = [{"date": "2021-01-05T00:00:00.000Z", "close": 4.0, "adjClose": 4.0, "volume": 500},
              {"date": "2021-01-06T00:00:00.000Z", "close": 4.0, "adjClose": 4.0, "volume": 0}]
    assert MP.parse_tiingo_dollar_volume(json.dumps(tiingo).encode()) == {date(2021, 1, 5): 2000.0}
    try:
        MP.parse_chart_dollar_volume(b"<html>")
        raise AssertionError("an error page must be refused")
    except ValueError:
        pass


# ---- D-178: the splits' sizing and the forward freeze ---------------------------------------------------
def test_rule_weights_follow_their_cut_offs():
    raw = np.array([0.30, 0.45, 0.50, 0.79, 0.80, 0.95])
    score = raw - 0.6
    q = T.rank_fractions(raw, [f"N{i}" for i in range(6)])
    w = lambda rl: list(T.rule_weights(rl, q, raw, score))                       # noqa: E731
    assert w(T.R_PASS) == [0, 0, 1, 1, 1, 1] and w(T.R_FAIL) == [1, 1, 0, 0, 0, 0]
    assert w(T.R_CPASS) == [0, 0, 0, 0, 1, 1] and w(T.R_CFAIL) == [1, 1, 0, 0, 0, 0]
    assert w(T.R_ABOVE) == [0, 0, 0, 1, 1, 1] and w(T.R_BELOW) == [1, 1, 1, 0, 0, 0]
    assert np.allclose(w(T.R_ABOVE_W), [0, 0, 0, 0.19, 0.20, 0.35])
    assert np.allclose(w(T.R_BELOW_W), [0.30, 0.15, 0.10, 0, 0, 0])
    assert sum(w("")) == 0
    try:
        T.rule_weights("no such rule", q, raw, score)
        raise AssertionError("an unknown rule must be refused")
    except ValueError:
        pass


def test_split_ceiling_and_variance_factor():
    met = np.array([0, 0, 1, 1, 1, 1], dtype=float)
    wl, ws = np.array([0, 0, 0, 0, 1, 1.0]), np.array([1, 1, 0, 0, 0, 0.0])
    assert abs(T.split_ceiling(T.RETAIL, wl, ws, met, jump=1.0) - (1.0 - 4 / 6)) < 1e-12   # short book ignored
    assert abs(T.split_ceiling(T.INSTITUTIONAL, wl, ws, met, jump=1.0) - 1.0) < 1e-12
    assert abs(T.split_ceiling(T.INSTITUTIONAL, wl, np.zeros(6), met, jump=1.0) - (1.0 - 4 / 6)) < 1e-12
    assert T.split_ceiling(T.RETAIL, np.zeros(6), ws, met) != T.split_ceiling(T.RETAIL, np.zeros(6), ws, met)
    # equal books of k among n: factor n/k (+1 for retail's baseline)
    assert abs(T.variance_factor(T.RETAIL, wl, ws) - (6 / 2 + 1)) < 1e-12
    assert abs(T.variance_factor(T.INSTITUTIONAL, wl, ws) - (6 / 2 + 6 / 2)) < 1e-12
    unequal = np.array([0, 0, 0, 0, 1, 3.0])
    assert T.variance_factor(T.INSTITUTIONAL, unequal, ws) > T.variance_factor(T.INSTITUTIONAL, wl, ws)
    assert T.variance_factor(T.RETAIL, np.zeros(6), ws) != T.variance_factor(T.RETAIL, np.zeros(6), ws)
    need = T.trades_needed(4.0, 0.5, 0.1)
    assert abs(need - 4.0 * (T.z_needed() * 5) ** 2) < 1e-9
    assert T.trades_needed(4.0, 0.5, 0.0) != T.trades_needed(4.0, 0.5, 0.0)          # no ceiling -> nan


def test_every_split_is_one_version_and_retail_never_shorts():
    keys = [s.key for s in T.SPLITS]
    assert len(keys) == len(set(keys))
    q = np.array([0.5])
    for s in T.SPLITS:
        assert s.version in T.VERSIONS
        if s.version == T.RETAIL:
            assert s.short == ""
        T.rule_weights(s.long, q, q, q), T.rule_weights(s.short, q, q, q)
    assert [h for _l, h in T.HOLDS] == sorted(h for _l, h in T.HOLDS)


def test_the_forward_freeze_takes_only_what_can_still_read_out_after_the_snapshot():
    snap = T.FORWARD_FROM
    ok = dict(is_drug=True, phase_later=True, registered=date(2024, 1, 1), status="RECRUITING",
              completion=date(2027, 3, 1), completion_actual=False, has_features=True)
    assert T.forward_reason(**ok) == ("", T.TIER_COMING)
    recent = dict(ok, status="COMPLETED", completion=snap - timedelta(days=T.RECENT_DAYS), completion_actual=True)
    assert T.forward_reason(**recent) == ("", T.TIER_RECENT)
    assert T.forward_reason(**dict(recent, completion=snap - timedelta(days=T.RECENT_DAYS + 1)))[0] == T.F_OLD
    assert T.forward_reason(**dict(ok, completion=snap + timedelta(days=1), completion_actual=True))[0] == T.F_DATA
    assert T.forward_reason(**dict(ok, is_drug=None))[0] == T.F_NOT_DRUG
    assert T.forward_reason(**dict(ok, phase_later=False))[0] == T.F_EARLY
    assert T.forward_reason(**dict(ok, registered=None))[0] == T.F_NO_REG
    assert T.forward_reason(**dict(ok, status="terminated"))[0] == T.F_STOPPED
    assert T.forward_reason(**dict(ok, completion_actual=None))[0] == T.F_NO_DATE
    assert T.forward_reason(**dict(ok, registered=snap + timedelta(days=1)))[0] == T.F_LATE_REG
    assert T.forward_reason(**dict(recent, registered=recent["completion"] + timedelta(days=1)))[0] == T.F_LATE_REG
    assert T.forward_reason(**dict(ok, has_features=False))[0] == T.F_NO_FEATURES
