"""D-165 (2026-12-18): step 4's statistics (services/market_reading.py) and the hand-verified pairs
file D-164's second look reads."""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from trial_pos.services import market_reading as RD

DOCS = Path(__file__).resolve().parent.parent / "docs" / "market_reaction"


def test_ranks_share_ties_and_spearman_reads_order_only():
    assert list(RD.ranks([3, 1, 3, 2])) == [3.5, 1.0, 3.5, 2.0]
    x = np.array([0.1, 0.5, 0.3, 0.9, 0.7])
    assert abs(RD.spearman(x, x ** 3) - 1.0) < 1e-12
    assert abs(RD.spearman(x, -x) + 1.0) < 1e-12
    assert RD.spearman(x, np.ones(5)) != RD.spearman(x, np.ones(5))         # constant -> nan
    assert RD.spearman([1, 2], [2, 1]) != RD.spearman([1, 2], [2, 1])        # under 3 points -> nan


def test_quarters_do_not_rest_on_the_input_order():
    pred = np.array([0.5, 0.5, 0.5, 0.5, 0.2, 0.9, 0.1, 0.8])
    keys = ["NCT8", "NCT2", "NCT5", "NCT1", "NCT3", "NCT4", "NCT6", "NCT7"]
    ret = np.arange(8, dtype=float)
    perm = [3, 0, 7, 1, 6, 2, 5, 4]
    a = RD.quarter_gap(pred, ret, keys)
    b = RD.quarter_gap(pred[perm], ret[perm], [keys[i] for i in perm])
    assert a == b
    lo, hi = RD.quarters(pred, keys)
    assert sorted(pred[lo]) == [0.1, 0.2] and sorted(pred[hi]) == [0.8, 0.9]
    tied = np.array([0.2, 0.3, 0.2, 0.6, 0.5, 0.2, 0.9, 0.1])   # three tie for the bottom quarter's second place
    tkeys = ["NCT5", "NCT9", "NCT1", "NCT4", "NCT8", "NCT3", "NCT7", "NCT6"]
    gaps = {RD.quarter_gap(tied[q], ret[q], [tkeys[i] for i in q]) for q in ([0, 1, 2, 3, 4, 5, 6, 7],
                                                                           [5, 2, 0, 7, 6, 4, 3, 1],
                                                                           [2, 0, 5, 1, 3, 4, 6, 7])}
    assert len(gaps) == 1, gaps                       # the tie goes to the lowest NCT ID whatever the order
    assert abs(RD.quarter_gap(pred, ret, keys) - ((ret[5] + ret[7]) / 2 - (ret[6] + ret[4]) / 2)) < 1e-12
    assert abs(RD.predicted_gap(pred, keys) - (0.85 - 0.15)) < 1e-12


def test_met_gap():
    assert abs(RD.met_gap([0.10, 0.20, -0.30], [1, 1, 0]) - (0.15 + 0.30)) < 1e-12
    assert RD.met_gap([0.1, 0.2], [1, 1]) != RD.met_gap([0.1, 0.2], [1, 1])  # one class only -> nan


def test_the_bootstrap_resamples_whole_companies_and_is_deterministic():
    rng = np.random.default_rng(0)
    x = rng.normal(size=60)
    cl = [f"c{i % 6}" for i in range(60)]
    a = RD.cluster_bootstrap(np.mean, cl, (x,), replicates=300)
    assert a == RD.cluster_bootstrap(np.mean, cl, (x,), replicates=300)
    assert a[0] < x.mean() < a[1]
    # one company's events moving together: clustering must widen the interval over the naive one
    y = np.repeat(rng.normal(size=6), 10)
    cl2 = [f"c{i // 10}" for i in range(60)]
    wide = RD.cluster_bootstrap(np.mean, cl2, (y,), replicates=300)
    naive = RD.cluster_bootstrap(np.mean, [str(i) for i in range(60)], (y,), replicates=300)
    assert wide[1] - wide[0] > 1.5 * (naive[1] - naive[0])


def test_verdicts():
    assert RD.verdict((0.01, 0.05), 0.03) == RD.NOT_PRICED
    assert RD.verdict((-0.02, 0.01), 0.03) == RD.PRICED                       # rules out the unpriced gap
    assert RD.verdict((-0.02, 0.04), 0.03) == RD.INCONCLUSIVE
    assert RD.verdict((-0.02, 0.01), -0.01) == RD.INCONCLUSIVE                # no positive benchmark to rule out
    assert RD.verdict((-0.05, -0.02), -0.01) == RD.INCONCLUSIVE               # ... even below a negative one
    assert RD.verdict((-0.02, 0.01), float("nan")) == RD.INCONCLUSIVE         # no labelled events, no benchmark
    assert RD.verdict((float("nan"), float("nan")), 0.03) == RD.INCONCLUSIVE
    assert RD.VERDICT_LEVEL > RD.CI_LEVEL
    assert RD.excludes_zero((0.1, 0.2)) and RD.excludes_zero((-0.2, -0.1)) and not RD.excludes_zero((-0.1, 0.1))
    assert RD.same_sign(0.1, 0.2) and not RD.same_sign(0.1, -0.2) and RD.same_sign(float("nan"), 1) is None


def test_wilson_contains_the_rate_and_narrows_with_n():
    lo, hi = RD.wilson(14, 50)
    assert lo < 0.28 < hi
    lo2, hi2 = RD.wilson(140, 500)
    assert hi2 - lo2 < hi - lo


def _answers(path):
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    q = next(k for k in rows[0] if k.startswith("is this"))
    return {(int(r["row"]), r["nct_id"]): (r[q].strip().lower(), r.get("document_url", "")) for r in rows}


def test_every_verified_pair_is_a_yes_on_its_sheet():
    pairs = list(csv.DictReader((DOCS / "verified_pairs.csv").open(encoding="utf-8")))
    sheets = {2: _answers(DOCS / "handcheck_2_owner.csv"), 3: _answers(DOCS / "handcheck_3_assistant.csv"),
              4: _answers(DOCS / "handcheck_4_assistant.csv")}
    yes = {(s, k) for s, a in sheets.items() for k, v in a.items() if v[0] == "yes"}
    got = {(int(p["sheet"]), (int(p["row"]), p["nct_id"])) for p in pairs}
    assert got == yes, sorted(got ^ yes)[:5]
    for p in pairs:                       # sheet 2's answers carry their documents: they must agree
        if p["sheet"] == "2":
            assert sheets[2][(int(p["row"]), p["nct_id"])][1] == p["document_url"], p["nct_id"]
    assert all(p["document_url"].startswith("https://www.sec.gov/Archives/") for p in pairs)
