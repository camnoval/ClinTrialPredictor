"""D-206: the breadth tickers' name rule (services/breadth_names.py): acceptances and, above all, refusals."""
from __future__ import annotations

from datetime import date

from trial_pos.services import breadth_names as BN
from trial_pos.services.market_dated_ticker import Record

DAY = date(2020, 6, 1)
COUNTS = {"seagen": 2, "seattle": 400, "reddy": 3, "idera": 1, "arena": 60, "acorda": 1, "galapago": 1}


def test_formatting_renames_and_possessives_match_the_same_entity():
    assert BN.same_entity("G1 Therapeutics Inc", ["G1 Therapeutics, Inc."])                     # exact, no counts needed
    assert BN.same_entity("Dr. Reddy's Laboratories Limited", ["DR REDDYS LABORATORIES LTD"], COUNTS)
    assert BN.same_entity("Seagen Inc", ["SEATTLE GENETICS INC /WA", "Seagen Inc."])            # renamed, one SEC entity


def test_funds_other_companies_and_blanks_are_refused():
    assert not BN.same_entity("Allspring Large Cap Core Fund ETF Class", ["ACORDA THERAPEUTICS INC"], COUNTS)
    assert not BN.same_entity("Corgi ONTO 2x Daily ETF", ["Onconova Therapeutics, Inc."], COUNTS)
    assert not BN.same_entity("Pfizer Inc.", ["GLAXOSMITHKLINE PLC"], COUNTS)
    assert not BN.same_entity("Seagen Inc", ["SEATTLE GENETICS INC /WA"], COUNTS)              # no later SEC name: no
    assert not BN.same_entity("", ["IDERA PHARMACEUTICALS, INC."], COUNTS)


def test_a_shared_word_counts_only_when_rare_and_never_without_secs_counts():
    assert not BN.same_entity("Arena Group Holdings Inc", ["ARENA PHARMACEUTICALS INC"], COUNTS)   # 'arena': 60 SEC names
    assert not BN.same_entity("Idera Inc", ["IDERA PHARMACEUTICALS, INC."])                         # no counts: path off
    assert BN.same_entity("Idera Inc", ["IDERA PHARMACEUTICALS, INC."], COUNTS)
    assert not BN.same_entity("Seattle Bancorp", ["SEATTLE GENETICS INC /WA"], COUNTS)                # common place name
    assert not BN.same_entity("AB Corp", ["AB SCIENCE"], COUNTS)                                      # under MIN_EXACT, no rare word


def test_a_blank_name_needs_the_dominant_stated_ticker_and_one_listing():
    rec = Record("tiingo", "", date(2010, 1, 4), date(2022, 12, 30))
    one = [(date(2010, 1, 4), date(2022, 12, 30), "NASDAQ", "Stock")]
    own = [(date(2019, 3, 1), "IDRA"), (date(2019, 11, 2), "IDRA"), (date(2020, 2, 1), "IDRA"), (date(2020, 3, 5), "PFE")]
    assert BN.accept(rec, ["IDERA PHARMACEUTICALS"], DAY, own, "IDRA", one, COUNTS)[0]
    partner = BN.accept(rec, ["IDERA PHARMACEUTICALS"], DAY, own, "PFE", one, COUNTS)             # a partner named once
    assert not partner[0] and "dominant" in partner[1]
    assert not BN.accept(rec, ["IDERA"], DAY, [(date(2020, 1, 1), "IDRA")], "IDRA", one, COUNTS)[0]   # one mention only
    two = one + [(date(2023, 3, 1), date(2026, 1, 1), "NYSE", "Stock")]
    assert not BN.accept(rec, ["IDERA"], DAY, own, "IDRA", two, COUNTS)[0]                          # reused later
    late = [(date(2020, 5, 20), date(2026, 1, 1), "NASDAQ", "Stock")]
    assert not BN.accept(rec, ["IDERA"], DAY, own, "IDRA", late, COUNTS)[0]                         # not trading before
    stale = [(date(2015, 1, 1), "IDRA"), (date(2015, 6, 1), "IDRA")]
    assert not BN.accept(rec, ["IDERA"], DAY, stale, "IDRA", one, COUNTS)[0]                        # mentions too old
    gone = Record("tiingo", "Idera Pharmaceuticals Inc", date(2010, 1, 4), date(2020, 6, 3))
    assert not BN.accept(gone, ["IDERA PHARMACEUTICALS"], DAY, own, "IDRA", one, COUNTS)[0]         # stopped at day 0
    named = Record("yahoo", "Idera Pharmaceuticals Inc", date(2010, 1, 4), date(2022, 12, 30))
    assert BN.accept(named, ["IDERA PHARMACEUTICALS, INC."], DAY, [], "IDRA", None, COUNTS) == (True, "D-206 name rule")


def test_word_counts_count_each_name_once():
    c = BN.word_counts(["Arena Pharmaceuticals", "Arena Group", "Arena Arena Holdings", "Idera Pharmaceuticals"])
    assert c["arena"] == 3 and c["idera"] == 1 and "pharmaceuticals" not in c
