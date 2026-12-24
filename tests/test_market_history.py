"""D-192 (2026-12-22): the history assignment and its queue sheets (services/market_history.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import market_history as H


def test_reproduction_needs_every_figure_exactly():
    ref = {"events at 0.50": 848, "precision at 0.50": 0.82}
    assert H.reproduction_diffs({"events at 0.50": 848, "precision at 0.50": 0.8213}, ref) == []
    d = H.reproduction_diffs({"events at 0.50": 847, "precision at 0.50": 0.8213}, ref)
    assert len(d) == 1 and d[0].startswith("events at 0.50: observed 847")
    assert len(H.reproduction_diffs({"precision at 0.50": 0.8261}, ref)) == 2      # 0.83 and a missing figure
    assert len(H.reproduction_diffs({"events at 0.50": 848, "precision at 0.50": float("nan")}, ref)) == 1


def test_the_history_population_is_refused_outside_2009_to_2016():
    c = {"A": date(2009, 1, 1), "B": date(2016, 12, 31), "C": date(2017, 1, 1), "D": date(2008, 12, 31), "E": None}
    assert H.outside_history(c) == ["C", "D", "E"]


def test_held_hit_rows_take_only_hits_no_history_source_holds():
    corpus = [{"url": "u1"}, {"url": "u2"}, {"url": "u3"}, {"url": "u2"}]
    assert H.held_hit_rows({"u2", "u3", "u9"}, corpus, have={"u3"}) == [{"url": "u2"}]
    assert H.held_hit_rows(set(), corpus, have=()) == []


def test_lean_gap_is_met_share_minus_not_met_share():
    labels = {"a": "met", "b": "met", "c": "not met", "d": "not met", "e": "met"}
    assert abs(H.lean_gap({"a", "c", "x"}, labels, "abcd", "met", "not met") - 0.0) < 1e-12
    assert abs(H.lean_gap({"a", "b"}, labels, "abcd", "met", "not met") - 1.0) < 1e-12
    g = H.lean_gap({"a"}, labels, "ab", "met", "not met")
    assert g != g                                                       # no not-met trial: nan


def test_threshold_rule_takes_the_proposed_or_the_lowest_passing_above():
    lean = {0.30: 0.12, 0.35: 0.11, 0.40: 0.09, 0.45: 0.05, 0.25: 0.0}
    assert H.choose_threshold(lean, 0.30) == 0.40                       # never below the proposed
    assert H.choose_threshold({0.30: -0.10, 0.35: 0.0}, 0.30) == 0.30   # within, either sign
    assert H.choose_threshold({0.30: float("nan"), 0.35: 0.2}, 0.30) is None


def test_queues_are_in_filing_order_once_per_pair():
    a = [("N1", date(2012, 5, 1), "u2", 0.4, 3), ("N1", date(2012, 3, 1), "u9", 0.6, 6),
         ("N1", date(2012, 5, 1), "u1", 0.5, 3), ("N1", date(2012, 3, 1), "u9", 0.6, 6), ("N2", date(2013, 1, 1), "u3", 0.9, 6)]
    q = H.build_queues(a)
    assert [i.url for i in q["N1"]] == ["u9", "u1", "u2"] and len(q["N2"]) == 1
    assert list(H.build_queues(a, keep={"N2"})) == ["N2"]
    order = H.sheet_order(q)
    assert sorted(order) == [("N1", 1, 3), ("N1", 2, 3), ("N1", 3, 3), ("N2", 1, 1)]
    i1 = [k for k, x in enumerate(order) if x[0] == "N1"]
    assert i1 == list(range(i1[0], i1[0] + 3)) and [order[k][1] for k in i1] == [1, 2, 3]   # contiguous, in order
    assert H.sheet_order(dict(reversed(list(q.items())))) == order      # the order follows the hash, not the input
    many = {f"NCT0{k:07d}": (H.Item(date(2012, 1, 1), f"u{k}", 0.5, 3),) for k in range(12)}
    by_hash = [n for n, _p, _l in H.sheet_order(many)]
    assert by_hash == sorted(many, key=H.trial_order_key) and by_hash != sorted(many)   # by hash, not by NCT number


def test_queue_event_is_the_earliest_yes_and_fails_closed():
    q = {"A": ("a1", "a2", "a3"), "B": ("b1", "b2"), "C": ("c1", "c2"), "D": ("d1", "d2"), "E": ("e1", "e2")}
    ans = {("A", "a1"): "no", ("A", "a2"): "Yes ", ("B", "b1"): "no", ("B", "b2"): "no",
           ("C", "c1"): "", ("C", "c2"): "yes", ("D", "d1"): "yes", ("D", "d2"): "no", ("E", "e1"): "maybe"}
    r = H.queue_events(q, ans)
    assert r.events == {"A": "a2", "D": "d1"}
    assert r.state == {"A": H.STATE_EVENT, "B": H.STATE_NONE, "C": H.STATE_OPEN, "D": H.STATE_EVENT, "E": H.STATE_OPEN}
    assert sorted(r.problems) == [("C", "c2", "answered after an unanswered earlier release"),
                                  ("D", "d2", "answered after the first yes")]
    assert H.labelled_rows(q, ans) == [("A", "a1"), ("A", "a2"), ("B", "b1"), ("B", "b2"), ("C", "c1"), ("C", "c2"),
                                       ("D", "d1"), ("E", "e1"), ("E", "e2")]


def test_labelling_scope_is_a_priced_release_of_known_size_under_10_billion():
    over, unk = "over $10 billion", "size unknown"
    rows = [{"sheet": "history", "nct_id": "A", "symbol": "AAA", "size": "under $300 million"},
            {"sheet": "history", "nct_id": "A", "symbol": "AAA", "size": over},           # another release of A
            {"sheet": "history", "nct_id": "B", "symbol": "BBB", "size": over},
            {"sheet": "history", "nct_id": "C", "symbol": "CCC", "size": unk},
            {"sheet": "history", "nct_id": "D", "symbol": "", "size": "under $300 million"},  # unpriced
            {"sheet": "extension", "nct_id": "A", "symbol": "AAA", "size": "under $10 billion"},
            {"sheet": "extension", "nct_id": "E", "symbol": " ", "size": "under $10 billion"}]
    assert H.labelling_scope(rows, (over, unk)) == {("history", "A"), ("extension", "A")}
    assert H.labelling_scope([], (over, unk)) == set()


def test_scope_queues_keep_the_scope_and_fail_closed_on_either_side():
    q = {"A": ("a1", "a2"), "B": ("b1",), "C": ("c1", "c2")}
    ans = {("A", "a1"): "no", ("A", "a2"): "yes", ("C", "c2"): " no "}
    kept, problems = H.scope_queues(q, ans, {"A", "B"})
    assert kept == {"A": ("a1", "a2"), "B": ("b1",)} and problems == [("C", "c2", "answered outside the labelling scope")]
    kept, problems = H.scope_queues(q, {("A", "a2"): "yes"}, {"A", "Z"})
    assert sorted(kept) == ["A"] and problems == [("Z", "", "in the labelling scope but has no queue")]
    assert H.scope_queues(q, {}, set(q)) == (q, [])
    assert H.queue_events(H.scope_queues(q, ans, {"A"})[0], ans).state == {"A": H.STATE_EVENT}   # out of scope never open


def test_extension_keeps_d184_labels_and_drops_excluded_trials():
    I = lambda u: H.Item(date(2020, 1, 1), u, 0.5, 3)                    # noqa: E731
    q = {"Y": (I("y1"), I("y2")), "N": (I("n1"), I("n2")), "X": (I("x1"),), "P1": (I("p1"),), "Z": (I("z1"),),
         "E": (I("e1"),)}
    known = {("Y", "y1"): "yes", ("N", "n1"): "no", ("E", "e1"): "no"}
    out = H.extension_queues(q, known, excluded={"X"}, later={"Y", "N", "X", "Z", "E"})
    assert sorted(out) == ["N", "Z"]                                    # Y has a yes; X excluded; P1 phase 1; E emptied
    assert [i.url for i in out["N"]] == ["n2"]


def test_stated_tickers_read_the_release_and_leave_prose_alone():
    t = ("Acme Bio (NASDAQ: ACME) announced ... Beta Corp. (Nasdaq Global Select Market: BETA; TSX: BTA) and "
         "(NYSE American: GAM), (NYSE MKT: OLD), (AMEX: AMX), (OTCQB: SMLL) and (NYSE: BIG). Again (NASDAQ: ACME).")
    assert H.stated_tickers(t) == (("Nasdaq", "ACME"), ("Nasdaq", "BETA"), ("NYSE American", "GAM"),
                                   ("NYSE American", "OLD"), ("NYSE American", "AMX"), ("OTC", "SMLL"), ("NYSE", "BIG"))
    assert H.stated_tickers("listed on the Nasdaq since 2012; NYSE rules apply; nasdaq: lower") == ()
    assert H.stated_tickers("") == ()
