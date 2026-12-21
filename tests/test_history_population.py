"""D-187 (2026-12-21): the history population, readouts of 2009 to 2016 (services/market_reaction.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import market_reaction as MR


def _row(start, pc, pc_type="ACTUAL", start_type="ACTUAL", drug="true"):
    return {"is_drug_trial": drug, "start_date": start, "start_date_type": start_type,
            "primary_completion_date": pc, "primary_completion_date_type": pc_type}


def test_a_readout_of_2009_to_2016_is_in_and_its_edges_hold():
    reg = date(2005, 1, 1)
    assert MR.population_reason_history(_row("2006-01-01", "2009-01-01"), reg, True) == MR.IN_POPULATION
    assert MR.population_reason_history(_row("2006-01-01", "2016-12-31"), reg, True) == MR.IN_POPULATION
    assert MR.population_reason_history(_row("2006-01-01", "2008-12-31"), reg, True) == MR.COMPLETED_OUTSIDE_HISTORY
    assert MR.population_reason_history(_row("2006-01-01", "2017-01-01"), reg, True) == MR.COMPLETED_OUTSIDE_HISTORY


def test_the_history_population_keeps_the_pre_readout_rules():
    reg = date(2010, 1, 1)
    assert MR.population_reason_history(_row("2009-01-01", "2012-01-01", drug="false"), reg, True) == MR.NOT_DRUG
    assert MR.population_reason_history(_row("2009-01-01", "2012-01-01"), None, True) == MR.NO_REGISTRATION
    assert MR.population_reason_history(_row("2009-01-01", "2009-06-01"), reg, True) == MR.REGISTERED_LATE
    assert MR.population_reason_history(_row("", "2012-01-01"), reg, True) == MR.START_ABSENT
    assert MR.population_reason_history(_row("2009-01-01", "2012-01-01", pc_type="ANTICIPATED"), reg,
                                        True) == MR.COMPLETION_NOT_ACTUAL
    assert MR.population_reason_history(_row("2009-01-01", "2012-01-01"), reg, False) == MR.NO_FEATURES
    assert MR.population_reason_history(_row("2009-01-01", "2012-01-01", start_type="ANTICIPATED"), reg,
                                        True) == MR.IN_POPULATION      # the start's type does not matter here


def test_the_history_option_is_listed_and_its_reasons_cover_every_outcome():
    assert MR.POPULATION_HISTORY in MR.POPULATIONS
    assert len(set(MR.HISTORY_REASONS)) == len(MR.HISTORY_REASONS)
    assert MR.COMPLETED_OUTSIDE_HISTORY in MR.HISTORY_REASONS
