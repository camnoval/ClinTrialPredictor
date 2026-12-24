"""D-207: the breadth trade's rules (services/breadth_trade.py), with planted and null controls."""
from __future__ import annotations

from datetime import date

import numpy as np

from trial_pos.services import breadth_trade as BT


def test_bands_weight_by_jump_over_spread_squared_and_unknown_takes_the_small_mean():
    assert BT.band_weight(1e8)[0] == "under $300 million" and abs(BT.band_weight(1e8)[1] - 19.9 / 48.5 ** 2) < 1e-12
    assert BT.band_weight(5e10)[0] == "over $10 billion" and BT.band_weight(5e10)[1] < BT.band_weight(5e9)[1]
    assert BT.band_weight(None)[0] == "size unknown"


def test_the_window_opens_and_closes_on_the_as_of_date_and_never_before_the_first_sighting():
    a, seen = date(2020, 6, 15), date(2019, 1, 1)
    assert not BT.active(date(2020, 2, 28), a, False, seen) and BT.active(date(2020, 3, 31), a, False, seen)
    assert BT.active(date(2020, 12, 14), a, False, seen) and not BT.active(date(2021, 1, 31), a, False, seen)
    assert not BT.active(date(2020, 5, 31), a, False, date(2020, 6, 1))          # not yet registered
    assert BT.active(date(2020, 11, 30), a, True, seen) and not BT.active(date(2021, 1, 31), a, True, seen)
    assert BT.active(date(2020, 5, 31), a, False, seen, window=(1, 3)) and not BT.active(date(2020, 4, 30), a, False, seen, window=(1, 3))


def test_slips_count_later_moves_inside_the_year_only():
    h = [(date(2018, 1, 1), date(2019, 1, 1)), (date(2019, 4, 1), date(2019, 6, 1)), (date(2019, 7, 1), date(2019, 9, 1)),
         (date(2019, 10, 1), date(2019, 8, 1)), (date(2020, 1, 1), date(2020, 3, 1))]
    assert BT.slips(h, date(2020, 1, 31)) == 2                   # Jun->Sep and Aug->Mar later; Sep->Aug earlier
    assert BT.slips(h, date(2019, 3, 31)) == 0


def test_books_net_a_company_and_missing_returns_take_the_worst_case():
    w = BT.rank_weights([0.3, -0.2, 0.1, -0.4], ["a", "b", "c", "d"])
    assert w[0] > 0 and w[3] < 0 and abs(w.sum()) < 1e-12
    lo, sh = BT.books({"A": 0.3, "B": -0.1, "C": 0.1, "D": -0.3})
    assert abs(sum(lo.values()) - 1) < 1e-12 and abs(sum(sh.values()) - 1) < 1e-12
    r, c = BT.month_return(lo, sh, {"A": 0.1, "B": None, "C": None, "D": -0.2})
    assert abs(c["C"] - lo["C"] * -1.0) < 1e-12 and c["B"] == 0.0          # a vanished long loses all; a short gains nothing
    r_long, _ = BT.month_return(lo, sh, {"A": 0.1, "C": 0.0, "B": 0.5, "D": 0.5}, long_only=True)
    assert abs(r_long - lo["A"] * 0.1) < 1e-12


def test_the_verdict_finds_a_planted_edge_and_not_noise_or_one_company():
    rng = np.random.default_rng(1)
    good = rng.normal(0.02, 0.03, 100)
    contribs = [{f"c{k}": v / 5 for k in range(5)} for v in good]
    luck = rng.normal(0, 0.003, 200)
    assert BT.verdict(good, contribs, luck, BT.LEVEL).verdict == BT.EDGE
    noise = rng.normal(0.0, 0.03, 100)
    assert BT.verdict(noise, [{"c": v} for v in noise], luck, BT.LEVEL).verdict == BT.NOT_SHOWN
    lucky = rng.normal(0.0, 0.01, 100)
    lucky[7] += 3.0                                                   # one company's one huge month
    cs = [{"x": 3.0 if i == 7 else 0.0, "rest": v - (3.0 if i == 7 else 0.0)} for i, v in enumerate(lucky)]
    assert BT.verdict(lucky, cs, luck, BT.LEVEL).verdict == BT.NOT_SHOWN
    assert BT.LEVEL_VARIANT > 0.996
