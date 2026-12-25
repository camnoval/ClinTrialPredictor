"""D-208: the event study (services/event_study.py): returns, the worst case, placebos, intervals and the luck line."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from trial_pos.services import event_study as ES


def days(n, start=date(2019, 1, 1)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def test_series_stop_at_the_cutoff_and_know_when_a_name_vanished():
    ds = days(300)
    closes = {d: 10.0 + i for i, d in enumerate(ds)}
    bench = {d: 100.0 for d in ds}
    s = ES.make_series(closes, bench, ds[200])
    assert s.days[-1] == ds[200] and not s.ended                      # the cutoff, not the end of the data
    gone = ES.make_series({d: 1.0 for d in ds[:50]}, bench, ds[200])
    assert gone.ended
    assert ES.make_series({ds[0]: 1.0}, bench, ds[200]) is None


def test_windows_entries_and_the_worst_case():
    ds = days(60)
    s = ES.make_series({d: 10.0 * (1.01 ** i) for i, d in enumerate(ds)}, {d: 100.0 for d in ds}, ds[-1] + timedelta(days=400))
    i = ES.entry_index(s, ds[10] + timedelta(days=1))                 # a Saturday or a weekday: the last close on or before
    assert s.days[i] <= ds[10] + timedelta(days=1)
    assert ES.entry_index(s, ds[0] - timedelta(days=10)) is None
    v, st = ES.window(s, 10, 5)
    assert st == ES.OK and abs(v - (1.01 ** 5 - 1)) < 1e-9
    v, st = ES.window(s, 50, 20)
    assert v is None and st == ES.VANISHED and s.ended
    assert ES.trade(None, ES.VANISHED, +1) == -1.0 and ES.trade(None, ES.VANISHED, -1) == 0.0
    assert ES.trade(None, ES.BEYOND, +1) is None and ES.trade(0.05, ES.OK, -1) == -0.05
    assert abs(ES.pre(s, 30, 20) - (1.01 ** 20 - 1)) < 1e-9 and ES.pre(s, 5, 20) is None
    assert ES.cost(20, +1) == ES.ROUND_TRIP and ES.cost(252, -1) == ES.ROUND_TRIP + ES.BORROW_A_YEAR


def test_placebos_stay_near_day_zero_and_away_from_every_event():
    ds = days(400)
    s = ES.make_series({d: 10.0 for d in ds}, {d: 100.0 for d in ds}, ds[-1])
    day0 = ds[200]
    blocked = [200, 220]
    p = ES.placebo_entries(s, day0, blocked, np.random.default_rng(1), 500)
    assert len(p) == 500
    assert all(abs((s.days[i] - day0).days) <= ES.PLACEBO_SPAN_DAYS for i in p)
    assert all(abs(i - b) > ES.GAP_TRADING_DAYS for i in p for b in blocked)


def test_intervals_group_by_company_and_the_top_companies_come_out():
    rng = np.random.default_rng(3)
    groups = [g for g in range(40) for _ in range(5)]
    v = rng.normal(0.02, 0.05, len(groups))
    lo, hi = ES.cluster_interval(v, groups)
    assert lo < v.mean() < hi and lo > 0
    w = np.zeros(20)
    w[:3] = 10.0
    assert ES.without_top(w, list(range(20))) == 0.0
    assert ES.mde(0.3, 900, 1.96) == (1.96 + 0.8416) * 0.3 / 30


def test_the_luck_line_flags_a_planted_cell_and_not_the_noise():
    rng = np.random.default_rng(7)
    n = 600
    pl = [rng.normal(0, 0.1, ES.PLACEBOS) for _ in range(n)]
    actual = np.array([rng.normal(0, 0.1) - p.mean() for p in pl])
    planted = np.arange(n) < 200
    actual[planted] += 0.06                                            # +6% on a third of the events
    members = {20: np.column_stack([planted, (np.arange(n) >= 200) & (np.arange(n) < 400)])}
    line, p, maxes = ES.luck(members, {20: actual}, {20: ES.pack(pl)}, reps=200)
    assert p[20][0] < 0.01 and p[20][1] > 0.05 and 1.5 < line < 4.0 and len(maxes) == 200
    null = ES.null_draw(ES.pack(pl), actual, np.random.default_rng(2))
    assert np.isfinite(null).all() and abs(null.mean()) < 0.02            # under the null the plant is gone
    assert (ES.family_p(ES.cell_t(members[20], null), maxes) > 0.05).all()
    m, cnt = ES.pack([np.array([1.0, 2.0]), None])
    assert cnt.tolist() == [2, 0] and np.isnan(m[1]).all()
