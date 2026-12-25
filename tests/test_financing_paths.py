"""D-209: the financing trades (services/financing_paths.py): entries, paths, exits, costs, artefacts and the book."""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np

from trial_pos.services import financing_paths as F


def days(n, start=date(2019, 1, 2)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def bars(closes, start=date(2019, 1, 2), actual=None, vol=1000.0):
    ds = days(len(closes), start)
    act = actual or closes
    return {d: (c * 0.99, c, a, a * vol) for d, c, a in zip(ds, closes, act)}, ds


def test_yahoo_bars_give_adjusted_opens_and_dollar_volume():
    body = json.dumps({"chart": {"result": [{"meta": {"gmtoffset": 0}, "timestamp": [1546430400, 1546516800],
                       "indicators": {"quote": [{"open": [10.0, 11.0], "close": [10.0, 12.0], "volume": [100, 200]}],
                                      "adjclose": [{"adjclose": [5.0, 6.0]}]}}]}}).encode()
    got = F.ohlcv_yahoo(body)
    d = sorted(got)
    assert got[d[0]] == (5.0, 5.0, 10.0, 1000.0) and got[d[1]][0] == 5.5 and got[d[1]][3] == 2400.0
    assert F.ohlcv_yahoo(b"not json") == {}
    t = F.ohlcv_tiingo(json.dumps([{"date": "2019-01-02T00:00:00", "adjClose": 5, "adjOpen": 4.9, "close": 10, "volume": 3}]).encode())
    assert t[date(2019, 1, 2)] == (4.9, 5.0, 10.0, 30.0)


def test_entries_after_the_filing_date_and_nothing_past_the_cutoff():
    b, ds = bars([10.0 + i for i in range(40)])
    px = F.build(b, {d: 100.0 for d in ds}, ds[30])
    assert px.days[-1] == ds[30] and not px.ended
    e = F.entry(px, ds[5])
    assert e[0] == 6 and e[1] == px.close[6]                       # the close of the first trading day after
    assert F.entry(px, ds[5], F.CLOSE2)[0] == 7 and F.entry(px, ds[5], F.OPEN1)[1] == px.open[6]
    sat = ds[4] + timedelta(days=(5 - ds[4].weekday()) % 7)        # a filing dated on a weekend: the next session
    assert px.days[F.entry(px, sat)[0]] > sat
    assert F.entry(px, ds[30]) is None


def test_paths_trades_stops_covers_and_the_worst_case():
    cl = [10.0] * 5 + [10.0 * (1 - 0.01 * k) for k in range(1, 31)]   # falls 1% a day after day 4
    b, ds = bars(cl)
    px = F.build(b, {d: 100.0 for d in ds}, ds[-1] + timedelta(days=100))
    assert px.ended
    p, gone = F.path(px, F.entry(px, ds[3]))
    assert abs(p[0] - 0.01) < 1e-12 and gone and np.isnan(p[-1])
    g, n, why = F.trade(p, gone, 10)
    assert why == "held" and n == 10 and abs(g - 0.10) < 1e-12
    assert F.trade(p, gone, 10, cover=3)[1:] == (3, "cover")
    assert F.trade(p, gone, 60) == (0.0, 30, "vanished")            # the name ended: a short counts 0
    up = F.build(bars([10.0 * (1.02 ** k) for k in range(40)])[0], {d: 100.0 for d in ds + days(60)}, date(2030, 1, 1))
    q, _g = F.path(up, F.entry(up, up.days[0]))
    g, n, why = F.trade(q, False, 30, stop=0.25)
    assert why == "stop" and g <= -0.25 and n < 30
    live = F.build(b, {d: 100.0 for d in ds}, ds[-1])
    lp, lg = F.path(live, F.entry(live, ds[20]))
    assert not lg and F.trade(lp, lg, 60)[2] == "beyond"
    assert F.net(0.10, 21, 0.5) == 0.10 - 0.01 - 0.5 * 21 / 252


def test_prior_return_liquidity_price_and_split_artefacts():
    b, ds = bars([10.0] * 25 + [12.0] * 10)
    px = F.build(b, {d: 100.0 for d in ds}, ds[-1])
    assert abs(F.prior(px, ds[30]) - 0.2) < 1e-12 and F.prior(px, ds[5]) is None
    assert F.adv(px, ds[10]) == 10000.0 and F.last_actual(px, ds[10]) == 10.0
    assert not F.split_flag(px, 0, 34)
    cl = [10.0] * 10 + [1.0] * 10                                  # adjusted falls 90% while the actual close stays: a bad split
    act = [10.0] * 20
    bad = F.build(bars(cl, actual=act)[0], {d: 100.0 for d in days(20)}, date(2030, 1, 1))
    assert F.split_flag(bad, 0, 19)
    real = F.build(bars(cl, actual=cl)[0], {d: 100.0 for d in days(20)}, date(2030, 1, 1))
    assert not F.split_flag(real, 0, 19)                            # a real collapse is kept


def test_the_book_books_a_short_its_costs_the_slots_and_a_vanished_name():
    cal = days(30)
    stock = np.array([10.0, 9.0])
    t = dict(start=0, stock=stock, bench=np.array([100.0, 100.0]), sign=-1, vanished=False)
    bk = F.book([t], cal, slots=10, borrow=0.0, round_trip=0.0)
    assert abs(bk.annual - (1.01 ** (252 / 30) - 1)) < 1e-9         # 1/10 of equity short a 10% fall
    many = [dict(t, start=0) for _ in range(12)]
    assert F.book(many, cal, slots=10).skipped == 2
    gone = F.book([dict(t, vanished=True)], cal, borrow=0.0, round_trip=0.0)
    assert abs(gone.annual) < 1e-9                                  # the whole trade counts 0
    lo, hi = F.cluster_interval(np.array([0.1] * 10 + [0.2] * 10), list(range(20)))
    assert 0.1 <= lo < hi <= 0.2 and F.without_top(np.array([5.0, 1.0, 1.0, 1.0, 1.0]), [1, 2, 3, 4, 5], 1) == 1.0
