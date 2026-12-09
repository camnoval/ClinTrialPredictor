"""Market's survival framing: the interval rows, their cutoffs and the leakage guard."""
from __future__ import annotations

from datetime import date

from trial_pos.services import survival_framing as S


def test_rows_respect_each_intervals_own_known_date_and_the_cutoff():
    readout = {"A": date(2010, 6, 1), "B": date(2013, 6, 1), "C": date(2013, 6, 1),
               "D": date(2015, 6, 1)}
    label3 = {"A": 0, "B": 1, "C": 0, "D": 0}
    label5 = {"A": 1}                         # B, C, D: 5-year window not closed by the cutoff
    rows = S.interval_rows(label3, label5, readout, readout, date(2017, 1, 1))
    assert rows.first == (("A", 0), ("B", 1), ("C", 0))       # D's 3 years end 2018
    assert rows.second == (("A", 1),)                          # only A's 5 years end in time


def test_a_trial_being_scored_contributes_no_rows():
    readout = {"A": date(2010, 6, 1), "B": date(2010, 6, 1)}
    label3, label5 = {"A": 0, "B": 0}, {"A": 0, "B": 1}
    rows = S.interval_rows(label3, label5, readout, readout, date(2017, 1, 1), exclude={"B"})
    assert [n for n, _ in rows.first + rows.second] == ["A", "A"]


def test_only_allowed_trials_train():
    readout = {"A": date(2010, 6, 1), "T": date(2010, 6, 1)}
    rows = S.interval_rows({"A": 1, "T": 1}, {}, readout, {"A"}, date(2017, 1, 1))
    assert rows.first == (("A", 1),)


def test_five_year_probability_combines_the_hazards():
    p = S.five_year_probability([0.5, 0.0, 1.0], [0.5, 0.2, 0.3])
    assert [round(x, 12) for x in p] == [0.75, 0.2, 1.0]
    try:
        S.five_year_probability([1.2], [0.1])
    except ValueError:
        return
    raise AssertionError("a hazard outside [0, 1] must be refused")


def test_contradictory_labels_are_found():
    assert S.consistent({"A": 1, "B": 1, "C": 0}, {"A": 0, "B": 1}) == ["A"]


def test_the_adoption_rule_is_no_worse_on_both_looks():
    today = {"valid": 0.24, "early": 0.23}
    assert S.adopt_survival(today, {"valid": 0.23, "early": 0.22}) is True
    assert S.adopt_survival(today, {"valid": 0.24, "early": 0.23}) is True     # a tie adopts
    assert S.adopt_survival(today, {"valid": 0.23, "early": 0.24}) is False
    assert S.adopt_survival(today, {"valid": 0.25, "early": 0.22}) is False
    assert S.adopt_survival(today, {"valid": 0.23}) is None


def test_a_trial_without_a_readout_gives_no_rows_and_no_error():
    rows = S.interval_rows({"A": 1}, {"A": 1}, {"A": None}, {"A"}, date(2017, 1, 1))
    assert rows == S.Intervals((), ())
