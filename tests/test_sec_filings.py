"""Tests for services/sec_filings.py (D-144 SP and SF, D-147). Real-shaped lines; plain asserts."""
from __future__ import annotations

import gzip
from datetime import date

from trial_pos.services import sec_filings as SEC

HEADER = ["Description:           Master Index of EDGAR Dissemination Feed by Form Type",
          "Last Data Received:    March 31, 2020", "Comments:              webmaster@sec.gov",
          " ", " ",
          "Form Type   Company Name                                                  CIK         "
          "Date Filed  File Name",
          "-" * 141]


def _row(form, name, cik, filed):
    return (f"{form:<12}{name:<62}{cik:<12}{filed:<12}edgar/data/{cik}/0000000000-20-000001.txt")


def test_quarters_run_from_first_to_last_inclusive():
    qs = SEC.quarters((2019, 3), (2020, 2))
    assert qs == [(2019, 3), (2019, 4), (2020, 1), (2020, 2)]


def test_the_form_index_parses_names_with_spaces_and_old_and_new_dates():
    lines = HEADER + [_row("10-K", "ACME BIO, INC.", 1234, "2020-03-05"),
                      _row("SC 13G", "SOME FUND LP", 99, "2020-03-06"),
                      _row("10-KSB", "SMALL CO", 55, "19970115"), ""]
    rows, audit = SEC.parse_form_index(lines)
    assert [r.form for r in rows] == ["10-K", "SC 13G", "10-KSB"]
    assert rows[0].company == "ACME BIO, INC." and rows[0].cik == 1234
    assert rows[2].filed == date(1997, 1, 15) and audit["malformed"] == 0


def test_the_form_filter_keeps_only_the_wanted_forms_and_skips_broken_others():
    lines = HEADER + [_row("10-K", "A", 1, "2020-03-05"), _row("4", "B", 2, "2020-03-05"),
                      _row("8-K", "C", 3, "2020-03-05")[:40]]
    rows, audit = SEC.parse_form_index(lines, SEC.PERIODIC_FORMS)
    assert [r.form for r in rows] == ["10-K"] and audit["lines"] == 1 and audit["malformed"] == 0


def test_a_long_form_type_overflowing_its_column_never_passes_the_filter():
    # D-147 RESULT: 120,513 such lines ("SCHEDULE 13G/A") reached SP's dates on the owner's run
    long = f"{'SCHEDULE 13G/A':<15}{'ACME BIO INC':<59}{1234:<12}{'2024-11-01':<12}edgar/data/1234/x.txt"
    lines = HEADER + [long, _row("10-K", "ACME BIO INC", 1234, "2025-03-01")]
    rows, audit = SEC.parse_form_index(lines, SEC.PERIODIC_FORMS)
    assert [r.form for r in rows] == ["10-K"] and audit["overflow"] == 1
    assert SEC.periodic_dates(rows, {1234}) == {1234: [date(2025, 3, 1)]}
    rows, _ = SEC.parse_form_index(lines)
    assert [r.form for r in rows] == ["SCHEDULE", "10-K"], "without a filter every line is kept"


def test_a_page_that_is_not_an_index_and_a_broken_index_are_refused():
    for lines in (["<html>error</html>"], HEADER + ["garbage line without fields"] * 3):
        try:
            SEC.parse_form_index(lines)
        except ValueError:
            continue
        raise AssertionError(f"accepted {lines[-1]!r}")


def test_gzip_and_plain_bodies_decode_the_same():
    text = "\n".join(HEADER)
    assert SEC.decode_index(gzip.compress(text.encode())) == SEC.decode_index(text.encode())


def test_sp_needs_a_periodic_report_strictly_before_registration():
    lines = HEADER + [_row("10-K/A", "A", 1, "2010-01-01"), _row("NT 10-K", "A", 1, "2010-01-02"),
                      _row("10-Q", "A", 1, "2012-05-01"), _row("8-K", "B", 2, "2009-01-01"),
                      _row("10-K", "C", 3, "2015-01-01")]
    rows, _ = SEC.parse_form_index(lines)
    dates = SEC.periodic_dates(rows, {1, 2})
    assert dates == {1: [date(2012, 5, 1)]}, "amendments, notices, 8-Ks and unwanted CIKs count not"
    assert SEC.sponsor_public(dates.get(1), date(2012, 5, 2)) == SEC.SP_PUBLIC
    assert SEC.sponsor_public(dates.get(1), date(2012, 5, 1)) == SEC.SP_NOT_YET, "same day: not before"
    assert SEC.sponsor_public(dates.get(2), date(2020, 1, 1)) == SEC.SP_NOT_YET
    assert SEC.sponsor_public(dates.get(1), None) == SEC.UNKNOWN


SUB = ["adsh\tcik\tname\tsic\tform\tperiod\tfy\tfp\tfiled",
       "A1\t7\tBIO\t2834\t10-Q\t20190630\t2019\tQ2\t20190805",
       "A2\t7\tBIO\t2834\t10-K\t20191231\t2019\tFY\t20200301",
       "A3\t7\tBIO\t2834\t8-K\t20200101\t2020\t\t20200102",
       "A4\t8\tOTHER\t2834\t10-K\t20191231\t2019\tFY\t20200301"]


def test_the_chosen_filing_is_the_last_before_registration_and_not_stale():
    filings, n, bad = SEC.parse_sub(SUB, {7})
    assert [f.adsh for f in filings] == ["A1", "A2"] and n == 4 and bad == 0
    assert SEC.choose_filing(filings, date(2020, 3, 2)).adsh == "A2"
    assert SEC.choose_filing(filings, date(2020, 3, 1)).adsh == "A1", "filed that day: not before"
    stale = date(2019, 8, 5).toordinal() + SEC.STALE_DAYS + 1
    assert SEC.choose_filing([filings[0]], date.fromordinal(stale)) is None
    assert SEC.choose_filing(filings, None) is None


NUM = ["adsh\ttag\tversion\tddate\tqtrs\tuom\tsegments\tcoreg\tvalue\tfootnote",
       "A2\tCashAndCashEquivalentsAtCarryingValue\tus-gaap/2019\t20191231\t0\tUSD\t\t\t80000000\t",
       "A2\tCashAndCashEquivalentsAtCarryingValue\tus-gaap/2019\t20181231\t0\tUSD\t\t\t1\t",
       "A2\tShortTermInvestments\tus-gaap/2019\t20191231\t0\tUSD\t\t\t20000000\t",
       "A2\tNetCashProvidedByUsedInOperatingActivities\tus-gaap/2019\t20191231\t4\tUSD\t\t\t-40000000\t",
       "A2\tNetCashProvidedByUsedInOperatingActivities\tus-gaap/2019\t20191231\t1\tUSD\t\t\t-12000000\t",
       "A2\tCashAndCashEquivalentsAtCarryingValue\tus-gaap/2019\t20191231\t0\tUSD\tSegX\t\t5\t",
       "A2\tCash\tus-gaap/2019\t20191231\t0\tUSD\t\tSUBCO\t5\t",
       "A9\tCash\tus-gaap/2019\t20191231\t0\tUSD\t\t\t5\t"]


def test_num_keeps_the_period_end_whole_entity_and_the_shortest_flow():
    vals = SEC.parse_num(NUM, {"A2": date(2019, 12, 31)})
    assert set(vals) == {"A2"}, "an unwanted filing was read"
    v = vals["A2"]
    assert v["CashAndCashEquivalentsAtCarryingValue"] == (80000000.0, "USD", 0), "prior period or segment"
    assert "Cash" not in v, "a co-registrant's value was kept"
    assert v["NetCashProvidedByUsedInOperatingActivities"][2] == 1
    f = SEC.financials(v)
    assert f.liquid == 100000000.0 and f.burn_per_quarter == -12000000.0
    assert abs(f.runway_quarters - 100 / 12) < 1e-9
    assert SEC.log10_usd(f) == 8.0


def test_financials_without_cash_are_none_and_a_positive_flow_hits_the_cap():
    assert SEC.financials({"ShortTermInvestments": (1.0, "USD", 0)}) is None
    f = SEC.financials({"Cash": (10.0, "EUR", 0),
                        "CashFlowsFromUsedInOperatingActivities": (4.0, "EUR", 2)})
    assert f.runway_quarters == SEC.RUNWAY_CAP_QUARTERS and SEC.log10_usd(f) is None
    g = SEC.financials({"Cash": (10.0, "USD", 0),
                        "NetCashProvidedByUsedInOperatingActivities": (-4.0, "EUR", 1)})
    assert g.runway_quarters is None, "a flow in another currency is not divided into cash"


# ---- D-149 ------------------------------------------------------------------------------------
def test_sponsor_signals_use_only_filings_before_registration_and_their_windows():
    reg = date(2015, 6, 1)
    groups = {"periodic": [date(2014, 1, 10), date(2015, 5, 1), date(2015, 7, 1)],
              "financing": [date(2014, 6, 2)], "distress": [date(2015, 6, 1)],
              "current": [date(2014, 5, 31), date(2014, 6, 2), date(2015, 1, 1), date(2016, 1, 1)]}
    s = SEC.sponsor_signals(groups, reg)
    assert s["sponsor_state"] == SEC.STATE_NEW and s["newly_public"] == "1"
    assert s["recent_financing"] == "1", "364 days before registration is inside the year"
    assert s["distress_notice"] == "0", "a notice on the registration day is not before it"
    assert s["current_reports_12m"] == "2", "one 366 days before, one after: neither counts"
    assert s["gone_quiet"] == "0" and s["years_public"] == f"{(reg - date(2014, 1, 10)).days / 365.25:.3f}"


def test_sponsor_state_private_quiet_established_and_unknown():
    reg = date(2020, 1, 1)
    assert SEC.sponsor_signals({"periodic": [date(2021, 1, 1)]}, reg)["sponsor_state"] == SEC.STATE_PRIVATE
    assert SEC.sponsor_signals({"periodic": [date(2021, 1, 1)]}, reg)["years_public"] == ""
    quiet = SEC.sponsor_signals({"periodic": [date(2010, 1, 1), date(2018, 1, 1)]}, reg)
    assert quiet["sponsor_state"] == SEC.STATE_QUIET and quiet["gone_quiet"] == "1"
    est = SEC.sponsor_signals({"periodic": [date(2010, 1, 1), date(2019, 11, 1)]}, reg)
    assert est["sponsor_state"] == SEC.STATE_ESTABLISHED and est["newly_public"] == "0"
    assert set(SEC.sponsor_signals(None, reg).values()) == {""}
    assert set(SEC.sponsor_signals({"periodic": []}, None).values()) == {""}


def test_split_manifest_keeps_the_indexes_and_records_what_it_drops():
    m = {"script": "x", "finished_utc": "t", "files": [
        {"group": "sec_index", "path": "a", "url": "u1", "bytes": 1, "sha256": "h1"},
        {"group": "sec_fsds", "path": "b", "url": "u2", "bytes": 2, "sha256": "h2"}]}
    keep, dropped = SEC.split_manifest(m, SEC.FSDS_GROUP)
    assert [f["path"] for f in keep["files"]] == ["a"] and keep["finished_utc"] == "t"
    assert dropped["files"] == [m["files"][1]], "the record must carry url, size and hash"
    for bad in ({"files": [m["files"][0]]}, {"files": [m["files"][1]]}):
        try:
            SEC.split_manifest(bad, SEC.FSDS_GROUP)
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad}")

