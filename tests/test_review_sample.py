"""Tests for services/review_sample.py (D-106). Synthetic rows; plain asserts."""
from __future__ import annotations

import math

from trial_pos.services import review_sample as S

STRATA = ("a", "b", "c")


def _raises(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def test_draw_interleaves_strata_so_every_prefix_is_balanced():
    pop = {s: [f"{s}{i:03d}" for i in range(50)] for s in STRATA}
    order = S.draw_order(pop, 30, STRATA)
    assert [s for s, _t in order[:6]] == list(STRATA) * 2
    assert all(sum(1 for s, _t in order[:k] if s == x) in (k // 3, k // 3 + 1)
               for k in range(1, 31) for x in STRATA)
    assert len({t for _s, t in order}) == 30


def test_draw_is_deterministic_and_seed_dependent():
    pop = {s: [f"{s}{i:03d}" for i in range(20)] for s in STRATA}
    assert S.draw_order(pop, 12, STRATA) == S.draw_order(
        {s: list(reversed(v)) for s, v in pop.items()}, 12, STRATA)
    assert S.draw_order(pop, 12, STRATA) != S.draw_order(pop, 12, STRATA, seed=S.REVIEW_SEED + 1)


def test_a_short_stratum_is_used_up_and_the_others_fill_in():
    pop = {"a": ["a1"], "b": [f"b{i}" for i in range(5)], "c": [f"c{i}" for i in range(5)]}
    order = S.draw_order(pop, 7, STRATA)
    assert len(order) == 7 and sum(1 for s, _t in order if s == "a") == 1


def test_reviewed_prefix_enforces_order_and_stop_points():
    stop = (2, 4)
    assert S.reviewed_prefix(["y", "n", "", ""], stop) == 2
    assert S.reviewed_prefix(["y", "n", "?", "y"], stop) == 4
    assert S.reviewed_prefix(["y", "y", "y"], stop) == 3                 # end of a short sheet
    assert _raises(S.reviewed_prefix, ["y", "", "n", ""], stop)           # gap
    assert _raises(S.reviewed_prefix, ["y", "", "", ""], stop)            # not a stop point
    assert _raises(S.reviewed_prefix, ["yes", "n", "", ""], stop)         # unknown answer


def test_wilson_interval_contains_the_share_and_stays_in_bounds():
    lo, hi = S.wilson(0, 10)
    assert lo == 0.0 and 0 < hi < 1
    assert S.wilson(10, 10)[1] == 1.0
    lo, hi = S.wilson(5, 10)
    assert lo < 0.5 < hi
    assert all(math.isnan(x) for x in S.wilson(0, 0))


def test_score_weights_strata_by_population_and_skips_unsure():
    rows = [("a", "y"), ("a", "n"), ("b", "y"), ("b", "y"), ("b", "?")]
    got = S.score(rows, {"a": 300, "b": 100})
    assert got["strata"]["a"]["wrong_share"] == 0.5 and got["strata"]["b"]["unsure"] == 1
    assert got["strata"]["b"]["wrong_share"] == 0.0
    assert abs(got["overall"]["wrong_share"] - 0.75 * 0.5) < 1e-12
    lo, hi = got["overall"]["interval"]
    assert lo <= got["overall"]["wrong_share"] <= hi
    none = S.score([("a", "y")], {"a": 1, "b": 1})                     # b never answered
    assert math.isnan(none["overall"]["wrong_share"])
    assert _raises(S.score, [("z", "y")], {"a": 1})


def test_apply_answers_checks_trials_and_never_overwrites_silently():
    rows = [{"row": "1", "nct_id": "A", "drug_right": "", "note": ""},
            {"row": "2", "nct_id": "B", "drug_right": "", "note": ""}]
    n = S.apply_answers(rows, {2: ("B", S.ANSWER_WRONG, {"note": "wrong drug"})},
                        "drug_right", ("note",), S.ANSWER_RIGHT)
    assert n == 2 and [r["drug_right"] for r in rows] == ["y", "n"]
    assert rows[1]["note"] == "wrong drug" and rows[0]["note"] == ""
    assert _raises(S.apply_answers, rows, {}, "drug_right", ("note",), S.ANSWER_RIGHT)
    fresh = [{"row": "1", "nct_id": "A", "drug_right": "", "note": ""}]
    assert _raises(S.apply_answers, fresh, {1: ("Z", "y", {})}, "drug_right", ("note",), "y")
    assert _raises(S.apply_answers, fresh, {1: ("A", "maybe", {})}, "drug_right", (), "y")


def test_edited_labels_compares_the_sheet_with_the_labels_file():
    rows = [{"row": "1", "nct_id": "A", "label_w5": "0"}, {"row": "2", "nct_id": "B", "label_w5": "1"}]
    assert S.edited_labels(rows, {"A": "0", "B": "0"}, "label_w5") == [(2, "1", "0")]
    assert S.edited_labels(rows, {"A": "0", "B": "1"}, "label_w5") == []


def test_carry_answers_keeps_reviews_and_flags_what_changed():
    old = [{"row": "1", "nct_id": "A", "tested_agents": "a->x", "label_w5": "0",
            "drug_right": "y", "label_looks_wrong": "x", "note": "mine"},
           {"row": "2", "nct_id": "B", "tested_agents": "b->y", "label_w5": "0",
            "drug_right": "n", "label_looks_wrong": "", "note": ""},
           {"row": "3", "nct_id": "C", "tested_agents": "c->z", "label_w5": "1",
            "drug_right": "y", "label_looks_wrong": "", "note": ""}]
    new = [{"row": "1", "nct_id": "B", "tested_agents": "b->y", "label_w5": "0",
            "drug_right": "", "label_looks_wrong": "", "note": ""},
           {"row": "2", "nct_id": "A", "tested_agents": "a->x", "label_w5": "1",
            "drug_right": "", "label_looks_wrong": "", "note": ""},
           {"row": "3", "nct_id": "C", "tested_agents": "c->CHANGED", "label_w5": "1",
            "drug_right": "", "label_looks_wrong": "", "note": ""},
           {"row": "4", "nct_id": "D", "tested_agents": "d", "label_w5": "0",
            "drug_right": "", "label_looks_wrong": "", "note": ""}]
    todo = S.carry_answers(new, old, "drug_right", "label_looks_wrong", "note",
                           ("tested_agents",), "label_w5")
    assert [r["drug_right"] for r in new] == ["n", "y", "", ""]
    assert new[1]["label_looks_wrong"] == "x" and new[1]["note"].startswith("re-check")
    assert [n for n, _w in todo] == [2, 3, 4]
    assert new[2]["note"] == S.CARRY_MATCH_CHANGED and new[3]["note"] == S.CARRY_NEW
    assert _raises(S.carry_answers, new, old, "drug_right", "label_looks_wrong", "note",
                   ("tested_agents",), "label_w5")
