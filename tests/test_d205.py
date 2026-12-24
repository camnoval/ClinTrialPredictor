"""D-205: the three levers' pure rules (services/d205.py)."""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np

from trial_pos.services import d205 as D


def test_a_readout_is_scored_by_its_release_year_never_before_the_frozen_fit():
    assert D.origin_of(date(2016, 12, 30)) == 2017 and D.origin_of(date(2018, 6, 1)) == 2017
    assert D.origin_of(date(2023, 1, 1)) == 2022 and D.origin_of(date(2026, 2, 1)) == 2025      # a year's buffer


def test_the_small_sponsor_slice():
    t = D.slice_threshold(list(range(100)))
    assert abs(t - 89.1) < 1e-9 and D.slice_threshold([1, 2]) is None
    assert D.in_slice("Industry", 3, 10, t) and not D.in_slice("industry", 3, 95, t)
    assert not D.in_slice("other", 3, 10, t) and not D.in_slice("industry", 1, 10, t)
    assert not D.in_slice("industry", 3, None, t) and not D.in_slice("industry", 3, 10, None)


def _series(n, vol, seed):
    rng = np.random.default_rng(seed)
    days = [date(2010, 1, 1) + timedelta(days=i) for i in range(n)]
    bench = dict(zip(days, 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))))
    stock = {d: bench[d] * math.exp(x) for d, x in zip(days, np.cumsum(rng.normal(0, vol, n)))}
    return days, stock, bench


def test_pre_entry_volatility_recovers_a_planted_one_and_refuses_thin_history():
    days, stock, bench = _series(400, 0.04, 1)
    v = D.pre_entry_vol(stock, bench, days, 300)
    assert abs(v - 0.04 * math.sqrt(3)) < 0.012
    assert D.pre_entry_vol(stock, bench, days, 100) is None             # window starts before the series
    thin = {d: p for k, (d, p) in enumerate(stock.items()) if k % 4 == 0}
    assert D.pre_entry_vol(thin, bench, days, 300) is None              # under VOL_MIN_DAYS usable returns


def test_inverse_variance_weights_are_capped_median_scaled_and_missing_gets_one():
    w = D.inverse_variance_weights([0.1, 0.2, 0.4, None, 0.01, 0.3], ["a"] * 6)   # median of the five: 0.2's
    assert w[3] == 1.0 and w[4] == D.WEIGHT_CAP and abs(w[1] - 1.0) < 1e-12 and w[0] > w[1] > w[2]


def test_the_giveback_finds_a_planted_slope_and_reads_zero_without_one():
    rng = np.random.default_rng(3)
    ru = rng.normal(0, 50, 4000)
    z = (ru - ru.mean()) / ru.std()
    era = ["x"] * 4000
    ann = -6 * z + rng.normal(0, 60, 4000)
    assert abs(D.giveback(ann, ru, era)["x"] + 6) < 2.5
    assert abs(D.giveback(rng.normal(0, 60, 4000), ru, era)["x"]) < 2.5
    res = D.residual(ann, ru, era, D.giveback(ann, ru, era))
    assert abs(np.corrcoef(res, ru)[0, 1]) < 0.01


def _trades(n, edge, seed):
    rng = np.random.default_rng(seed)
    score = rng.normal(0, 1, n)
    era = ["r" if i % 4 else "h" for i in range(n)]
    ru = rng.normal(0, 50, n)
    ann = edge * score + rng.normal(0, 60, n)
    keys = [f"N{i}" for i in range(n)]
    groups = [f"c{i % (n // 2)}" for i in range(n)]
    return score, era, ru, ann, keys, groups


def test_the_confirmatory_look_finds_a_planted_edge_and_not_noise():
    score, era, ru, ann, keys, groups = _trades(800, 25.0, 4)
    wl, ws = D.books(score, keys, era)
    look = D.confirmatory(ann, ru, era, groups, wl, ws, reps=400)
    assert look.verdict == D.EDGE and look.lower > 0 and look.without_top > 0
    score0, *_ = _trades(800, 0.0, 5)
    wl0, ws0 = D.books(score0, keys, era)
    null = D.confirmatory(np.random.default_rng(9).normal(0, 60, 800), ru, era, groups, wl0, ws0, reps=400)
    assert null.verdict == D.NOT_SHOWN
    assert D.confirmatory(ann, ru, era, groups, wl, ws, reps=400) == look          # seed-stable


def test_one_huge_move_cannot_carry_an_edge():
    score, era, ru, ann, keys, groups = _trades(800, 0.0, 6)
    wl, ws = D.books(score, keys, era)
    top = int(np.argmax(wl))
    ann = np.random.default_rng(7).normal(0, 20, 800)
    ann[top] = 50_000.0                                                       # a single extreme long winner
    look = D.confirmatory(ann, ru, era, groups, wl, ws, reps=300)
    assert look.spread > 0 and look.without_top <= 5 and look.verdict == D.NOT_SHOWN


def test_adoption_needs_all_three():
    assert D.adopt(0.01, 0.0, 0.002) == D.ADOPTED
    assert D.adopt(0.0, 0.01, 0.01) == D.NOT_ADOPTED and D.adopt(0.01, -0.001, 0.01) == D.NOT_ADOPTED
    assert D.adopt(0.01, 0.01, -0.001) == D.NOT_ADOPTED and D.adopt(0.01, 0.01, float("nan")) == D.NOT_ADOPTED


def test_events_needed_follows_the_formula_and_the_design_factor_its_definition():
    n = D.events_needed(46.0, 0.304, 59.2, 5.3, level=0.95)
    assert 560 < n < 620                                                      # D-182 RESULT's 591
    assert abs(D.events_needed(46.0, 0.194, 59.2, 5.3, level=0.95) / n - (0.304 / 0.194) ** 2) < 1e-9
    wl, ws = np.r_[np.ones(50), np.zeros(50)], np.r_[np.zeros(50), np.ones(50)]
    assert abs(D.design_factor(wl, ws) - 4.0) < 1e-12
