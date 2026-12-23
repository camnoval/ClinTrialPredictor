"""D-194 (2026-12-22): the training-side importance report (services/importance.py)."""
from __future__ import annotations

from collections import namedtuple

import numpy as np

from trial_pos.services import importance as IM


def test_seeds_follow_the_name_and_repeat_not_the_order():
    assert IM.seed_for("a", 0) == IM.seed_for("a", 0)
    assert len({IM.seed_for("a", 0), IM.seed_for("a", 1), IM.seed_for("b", 0)}) == 3


def test_a_group_moves_together_and_nothing_else_moves():
    rows = [{"x": str(i), "y": str(10 * i), "z": str(-i)} for i in range(40)]
    p = IM.permuted(rows, ("x", "y"), seed=5)
    assert sorted(r["x"] for r in p) == sorted(r["x"] for r in rows)              # same values
    assert any(a["x"] != b["x"] for a, b in zip(p, rows))                           # moved
    assert all(int(r["y"]) == 10 * int(r["x"]) for r in p)                          # jointly
    assert [r["z"] for r in p] == [r["z"] for r in rows]                            # the rest untouched
    assert rows[0]["x"] == "0" and IM.permuted(rows, ("x",), 5) == IM.permuted(rows, ("x",), 5)


def test_groups_keep_spec_order():
    S = namedtuple("S", "name group")
    g = IM.groups_of([S("a", "design"), S("b", "disease"), S("c", "design")])
    assert g == {"design": ("a", "c"), "disease": ("b",)} and list(g) == ["design", "disease"]


def test_drop_is_base_minus_permuted():
    d = IM.drop_table({"auroc": 0.70, "sep": 0.30}, [{"auroc": 0.65, "sep": 0.31}, {"auroc": 0.60, "sep": 0.29}])
    assert np.allclose(d["auroc"], (0.075, 0.05, 0.10)) and np.allclose(d["sep"], (0.0, -0.01, 0.01))


def test_paired_interval_brackets_a_real_drop_and_straddles_none():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 400).astype(float)
    good = y * 0.6 + rng.random(400) * 0.4
    ids = [f"N{k}" for k in range(400)]
    stat = lambda p, yy, _ids: float(np.corrcoef(p, yy)[0, 1])                     # noqa: E731
    lo, hi = IM.paired_interval(stat, y, good, [rng.random(400) for _ in range(3)], ids, reps=100)
    assert 0 < lo < hi
    lo0, hi0 = IM.paired_interval(stat, y, good, [good.copy()], ids, reps=50)
    assert lo0 == hi0 == 0.0
