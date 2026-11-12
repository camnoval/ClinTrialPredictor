"""Tests for D-77: form_approval.drug_first_approvals and services/recalibration.
Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

from trial_pos.services import recalibration as RC
from trial_pos.services.form_approval import (
    DATE_NONE, DATE_ORIGINAL, FIRST_SOURCE_DRUGCENTRAL, FIRST_SOURCE_PRODUCT, Part, Product,
    ProductIndex, drug_first_approvals, first_approval_row, parse_first_approval_row,
    split_form,
)
from trial_pos.services.modeling import brier
from trial_pos.services.trial_features import prior_approval

ROOT = Path(__file__).resolve().parent.parent
OLD, NEW, PARTNER = 1, 2, 3
EARLY, MID, LATE = date(1995, 3, 1), date(2009, 6, 1), date(2018, 2, 1)


def _product(ids, when, form="TABLET;ORAL", brand="x", appl="000001"):
    dosage, items = split_form(form)
    ids = frozenset(ids)
    return Product(appl, "001", "NDA", form, dosage, items, frozenset({brand}),
                   frozenset({brand}), (Part(brand, (), ids, frozenset()),), ids, ids, when,
                   DATE_ORIGINAL if when else DATE_NONE)


# ---- drug_first_approvals: D-69's definition, any form, product or brand ---------------------
def test_the_first_approval_ignores_form_and_brand():
    oral = _product({OLD}, EARLY, "TABLET;ORAL", "oldbrand")
    lipo = _product({OLD}, LATE, "INJECTABLE, LIPOSOMAL;INTRAVENOUS", "newbrand", "000002")
    first = drug_first_approvals(ProductIndex([lipo, oral]))
    assert first[OLD].first == EARLY and first[OLD].source == FIRST_SOURCE_PRODUCT
    assert (first[OLD].n_dated, first[OLD].n_undated) == (2, 0)


def test_a_drug_approved_only_inside_a_combination_counts():
    combo = _product({NEW, PARTNER}, MID)
    first = drug_first_approvals(ProductIndex([combo]))
    assert first[NEW].first == MID and first[PARTNER].first == MID


def test_drugcentral_wins_when_earlier_and_undated_products_add_no_date():
    undated = _product({NEW}, None)
    first = drug_first_approvals(ProductIndex([undated], fda_first={NEW: MID, OLD: EARLY}))
    assert first[NEW].first == MID and first[NEW].source == FIRST_SOURCE_DRUGCENTRAL
    assert (first[NEW].n_dated, first[NEW].n_undated) == (0, 1)
    assert first[OLD].source == FIRST_SOURCE_DRUGCENTRAL
    only_undated = drug_first_approvals(ProductIndex([_product({PARTNER}, None)]))
    assert PARTNER not in only_undated


def test_a_date_tie_names_the_product_source():
    first = drug_first_approvals(ProductIndex([_product({OLD}, MID)], fda_first={OLD: MID}))
    assert first[OLD].source == FIRST_SOURCE_PRODUCT


def test_rows_round_trip_and_a_missing_column_fails_closed():
    a = drug_first_approvals(ProductIndex([_product({OLD}, EARLY)]))[OLD]
    row = {k: str(v) for k, v in first_approval_row(OLD, a).items()}
    assert parse_first_approval_row(row) == (OLD, EARLY)
    del row["source"]
    try:
        parse_first_approval_row(row)
    except ValueError:
        return
    raise AssertionError("a row without its source was accepted")


def test_the_feature_now_reads_a_new_form_of_an_old_drug_as_approved_before():
    lipo_only_dates = [LATE]                     # what the form-level reading saw
    first = drug_first_approvals(ProductIndex([
        _product({OLD}, EARLY), _product({OLD}, LATE, "INJECTABLE, LIPOSOMAL;INTRAVENOUS")]))
    registered = MID
    assert prior_approval(lipo_only_dates, registered) is False
    assert prior_approval([first[OLD].first], registered) is True


# ---- recalibration -------------------------------------------------------------------------
def test_no_drift_means_no_shift_and_the_shift_keeps_the_order():
    assert RC.prior_shift(0.6, 0.6) == 0.0
    p = np.array([0.2, 0.5, 0.7, 0.9])
    q = RC.apply_shift(p, RC.prior_shift(0.632, 0.591))
    assert (np.argsort(q) == np.argsort(p)).all() and (q < p).all()


def test_the_shift_moves_the_fitted_rate_onto_the_recent_rate():
    fitted, recent = 0.30, 0.20
    q = RC.apply_shift(np.array([fitted]), RC.prior_shift(fitted, recent))
    assert abs(float(q[0]) - recent) < 1e-9


def test_rates_of_certainty_or_nothing_fail_closed():
    for a, b in ((0.0, 0.5), (0.5, 1.0), (float("nan"), 0.5)):
        try:
            RC.prior_shift(a, b)
        except ValueError:
            continue
        raise AssertionError(f"rates {a}, {b} accepted")
    try:
        RC.rate([])
    except ValueError:
        return
    raise AssertionError("an empty rate was accepted")


def test_the_recent_window_is_half_open_and_skips_unknown_dates():
    end = date(2015, 1, 1)
    start = date(2013, 1, 1)
    known = {"a": start, "b": date(2014, 12, 31), "c": end, "d": date(2012, 12, 31), "e": None}
    assert RC.recent(["a", "b", "c", "d", "e"], known, end) == ["a", "b"]


def test_adoption_needs_a_strictly_lower_validation_brier():
    rng = np.random.default_rng(1)
    y = (rng.uniform(size=500) < 0.4).astype(int)
    p = np.full(500, 0.6)                         # predicts too high
    assert RC.adopt(p, y, RC.prior_shift(0.6, 0.4))
    assert not RC.adopt(p, y, RC.prior_shift(0.4, 0.6))
    assert not RC.adopt(p, y, 0.0)
    assert brier(RC.apply_shift(p, 0.0), y) == brier(p, y)


_SNIPPET = """
from datetime import date
from trial_pos.services.form_approval import ProductIndex, drug_first_approvals
import sys; sys.path.insert(0, {tests!r})
from test_first_approvals_and_recalibration import _product
ps = [_product({{i, i + 100}}, date(1990 + i % 30, 1 + i % 12, 1), appl=f"{{i:06d}}")
      for i in range(60)]
print(repr(sorted(drug_first_approvals(ProductIndex(ps)).items())))
print(repr(list(drug_first_approvals(ProductIndex(ps)))))
"""


def test_first_approvals_are_the_same_under_every_hash_seed():
    outs = set()
    code = _SNIPPET.format(tests=str(ROOT / "tests"))
    for seed in ("0", "1", "77"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
        outs.add(subprocess.run([sys.executable, "-c", code], env=env, check=True,
                                capture_output=True, text=True).stdout)
    assert len(outs) == 1
