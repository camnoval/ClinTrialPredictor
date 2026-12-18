"""D-158 (2026-12-16): the dated parent table (services/market_parents.py)."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from trial_pos.services import market_parents as MP

CENSUS = (Path(__file__).resolve().parent.parent / "docs" / "market_reaction"
          / "sponsor_census_classified.csv")
US_CLASS = "on NYSE or Nasdaq, itself or its parent"
OTC_CLASS = "listed outside the US, with a US OTC ADR"


def _census():
    with CENSUS.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_the_table_parses_with_no_overlapping_rows():
    table = MP.parse()
    assert len(table) == 110 and sum(len(v) for v in table.values()) == 131


def test_every_us_listed_or_otc_census_sponsor_has_a_row_or_a_reason():
    # D-155 rule 2: each census sponsor gets a sourced fix or a stated reason
    table, left = MP.parse(), {(kt, k) for kt, k, _ in MP.LEFT}
    need = {(r["key_type"], r["key"]) for r in _census() if r["class"] in (US_CLASS, OTC_CLASS)}
    assert need == set(table) | left, sorted(need ^ (set(table) | left))[:5]
    assert not set(table) & left


def test_every_table_key_is_a_census_key_of_a_matching_class():
    cls = {(r["key_type"], r["key"]): r["class"] for r in _census()}
    for key, rows in MP.parse().items():
        assert key in cls, key
        routes = {r.route for r in rows}
        if cls[key] == US_CLASS:
            assert MP.ROUTE_US in routes, key
        else:
            assert cls[key] == OTC_CLASS and MP.ROUTE_OTC in routes, key


def test_malformed_rows_are_refused():
    good = ("name", "X", "us", "ticker", "XX", "XX", "", "", "")
    bad = (good[:8],
           ("name", "X", "us", "ticker", "", "XX", "", "", ""),
           ("name", "X", "us", "cik", "12a", "XX", "", "", ""),
           ("name", "X", "otc", "ticker", "XX", "XX", "", "", ""),
           ("name", "X", "us", "ticker", "XX", "xx", "", "", ""),
           ("name", "X", "us", "ticker", "XX", "XX", "2020-01-01", "2020-01-01", ""),
           ("isin", "X", "us", "ticker", "XX", "XX", "", "", ""),
           ("name", "X", "ferry", "ticker", "XX", "XX", "", "", ""))
    assert MP.parse((good,))
    for t in bad:
        try:
            MP.parse((t,))
        except ValueError:
            continue
        raise AssertionError(t)


def test_overlapping_dates_for_one_sponsor_are_refused():
    a = ("name", "X", "us", "ticker", "AA", "AA", "", "2020-01-01", "")
    b = ("name", "X", "us", "ticker", "BB", "BB", "2020-01-01", "", "")
    assert MP.parse((a, b))
    for later in (("name", "X", "us", "ticker", "BB", "BB", "2019-12-31", "", ""),
                  ("name", "X", "us", "ticker", "BB", "BB", "", "", "")):
        try:
            MP.parse((a, later))
        except ValueError:
            continue
        raise AssertionError(later)


def test_the_row_for_a_day_is_half_open():
    rows = MP.parse((("cik", "1", "us", "cik", "1", "CELG", "", "2019-11-20", ""),
                     ("cik", "1", "us", "ticker", "BMY", "BMY", "2019-11-20", "", "")))[("cik", "1")]
    assert MP.row_on(rows, date(2019, 11, 19)).ticker == "CELG"
    assert MP.row_on(rows, date(2019, 11, 20)).ticker == "BMY"
    assert MP.row_on(rows, None) is None
    only_later = MP.parse((("cik", "2", "us", "ticker", "M", "M", "2018-12-07", "", ""),))[("cik", "2")]
    assert MP.row_on(only_later, date(2018, 1, 1)) is None


def test_the_ticker_index_keeps_only_unique_tickers():
    assert MP.ticker_index({1: (("AAA", "NYSE"),), 2: (("BBB", "Nasdaq"), ("AAA", "OTC"))}) == {"BBB": 2}


def test_resolution_by_ticker_name_and_cik():
    names = {"Gone Co": {"0000000042"}, "Twin Co": {"0000000007", "0000000003"},
             "GENFIT S.A.": {"0001757064"}}
    def cands(n):
        return names.get(n)
    r = MP.Row("us", "ticker", "BMY", "BMY", None, None, "")
    assert MP.resolve(r, {"BMY": 14272}, cands)[0] == (14272,)
    assert MP.resolve(r, {}, cands)[0] == ()
    assert MP.resolve(r._replace(resolve="name", value="Gone Co"), {}, cands)[0] == (42,)
    assert MP.resolve(r._replace(resolve="name", value="Twin Co"), {}, cands)[0] == (3, 7)
    assert MP.resolve(r._replace(resolve="name", value="Other"), {}, cands)[0] == ()
    # alternates are tried in order; the first that names any CIK wins
    assert MP.resolve(r._replace(resolve="name", value="Nothing ; GENFIT S.A. ; Gone Co"), {},
                      cands)[0] == (1757064,)
    assert MP.resolve(r._replace(resolve="cik", value="816284"), {}, cands)[0] == (816284,)
    assert MP.resolve(MP.Row("otc", "-", "-", "RHHBY", None, None, ""), {}, cands)[0] == ()


def test_the_kenvue_row_ends_when_its_stock_ceased():
    rows = MP.parse()[("name", "Johnson & Johnson Consumer Inc. (J&JCI)")]
    assert MP.row_on(rows, date(2023, 5, 3)).ticker == "JNJ"
    assert MP.row_on(rows, date(2023, 5, 4)).ticker == "KVUE"
    assert MP.row_on(rows, date(2026, 11, 2)) is None
