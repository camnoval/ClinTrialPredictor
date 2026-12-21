"""D-169 (2026-12-20): the release-to-trial scorer (services/market_scorer.py)."""
from __future__ import annotations

from datetime import date

import numpy as np

from trial_pos.services import market_linking as L
from trial_pos.services import market_scorer as SC


def test_release_head_reads_past_an_8k_cover():
    cover = "8-K 1 d795858d8k.htm FORM 8-K CURRENT REPORT Pursuant to Section 13 OR 15(d) ... "
    full = cover + " Item 8.01 Other Events. On September 3, 2019, Ardelyx announced positive topline results from AMPLIFY."
    head = SC.release_head(cover, full)
    assert head.startswith("Item 8.01") and "topline results" in head
    assert SC.release_head("Company Announces Topline Results", "anything") == "Company Announces Topline Results"
    assert SC.release_head(cover, cover) == cover                       # no Item in the text: the opening stays


def test_features_are_named_and_one_day_bin_is_set():
    e = L.Evidence(L.T_NCT, True, "", False, True, True, "words", False, False, False, False)
    v = SC.features(e, True, False, True, 3, 1, False, 45)
    assert len(v) == len(SC.FEATURES)
    bins = v[-len(SC.DAY_BINS):]
    assert sum(bins) == 1 and bins[SC.day_bin(45)] == 1 and SC.day_bin(45) == 1
    assert SC.day_bin(-5) == 0 and SC.day_bin(400) == len(SC.DAY_BINS) - 1
    assert all(" " in f for f in SC.FEATURES)                              # named in full, no short codes


def test_group_folds_keep_a_release_together_and_are_order_free():
    g = ["u3", "u1", "u2", "u1", "u4", "u3"]
    f = SC.group_folds(g, k=2)
    assert f[1] == f[3] and f[0] == f[5]
    assert f == [SC.group_folds(["u1", "u2", "u3", "u4"], k=2)[["u1", "u2", "u3", "u4"].index(x)] for x in g]
    assert SC.group_folds(list(reversed(g)), k=2) == list(reversed(f))


def test_accept_needs_threshold_and_margin_except_identifiers():
    p = np.array([0.95, 0.90, 0.40, 0.80, 0.20, 0.91, 0.92])
    groups = ["a", "a", "a", "b", "b", "c", "c"]
    strong = [False, False, False, False, False, True, True]
    acc = SC.accepted(p, groups, strong, t=0.5, margin=0.2)
    assert not acc[0] and not acc[1]                     # release a: two close candidates, no identifier
    assert acc[3] and not acc[4]                         # release b: clear winner
    assert acc[5] and acc[6]                             # release c: two trials named by their identifiers
    assert not SC.accepted(p, groups, strong, t=0.96).any()


def test_fit_picks_the_lowest_threshold_reaching_the_target():
    rng = np.random.default_rng(0)
    n = 400
    x = rng.normal(size=(n, 3))
    y = (x[:, 0] + 0.3 * rng.normal(size=n) > 0).astype(int)
    groups = [f"r{i}" for i in range(n)]
    f = SC.fit(x, y, groups, [False] * n)
    assert f.threshold is not None
    ok = [t for t, prec, _r, k in f.table if k and prec >= SC.TARGET_PRECISION]
    assert f.threshold == min(ok)
    assert SC.coefficients(f)[0][0] == SC.FEATURES[0]                  # the informative input leads
    f0 = SC.fit(rng.normal(size=(60, 3)), rng.integers(0, 2, 60), [f"r{i}" for i in range(60)], [False] * 60)
    assert f0.threshold is None                                          # noise: nothing reaches 90%


def test_each_trial_takes_its_earliest_release():
    rows = [("NCT1", date(2020, 5, 1), "u2"), ("NCT1", date(2020, 3, 1), "u9"), ("NCT2", date(2021, 1, 1), "u1")]
    ev = SC.earliest_events(rows)
    assert ev["NCT1"][2] == "u9" and ev["NCT2"][2] == "u1"
