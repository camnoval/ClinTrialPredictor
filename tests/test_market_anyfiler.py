"""D-168 (2026-12-18): the overnight run's pure logic (services/market_anyfiler.py)."""
from __future__ import annotations

import json
from datetime import date

from trial_pos.services import market_anyfiler as AF


def test_drug_codes_keep_coded_names_only():
    names = ["Ser-287", "SER-287", "Vancomycin Pre-Treatment", "BMS-986012", "ANAVEX2-73", "Nivolumab", "AB 123"]
    assert AF.drug_codes(names) == ["Ser-287", "BMS-986012"]              # a repeat dropped, at most two
    assert AF.drug_codes(["Placebo", "Keytruda", "2020"]) == []


def test_trial_queries_strongest_first_and_capped():
    qs = AF.trial_queries("NCT01234567", ("SERES-201", "seres 201", 'X"Y-12345'), ("SER-287", "BMS-986012"))
    assert [q.kind for q in qs] == [AF.KIND_NCT, AF.KIND_CODE, AF.KIND_CODE, AF.KIND_DRUG_CODE]
    assert qs[0].q == '"NCT01234567"' and qs[1].value == "SERES-201" and qs[2].value == "XY-12345"   # quotes stripped
    assert len(AF.trial_queries("NCT01234567", (), ())) == 1


def test_all_filer_params_have_no_company_filter():
    p = AF.all_filer_params('"NCT01234567"', date(2020, 1, 1), date(2021, 6, 30), 100)
    assert "ciks" not in p and "forms" not in p and p["startdt"] == "2020-01-01" and p["from"] == "100"   # D-168 RESULT
    a, b = AF.wide_window(date(2020, 6, 1))
    assert (date(2020, 6, 1) - a).days == AF.WIDE_BEFORE_DAYS and (b - date(2020, 6, 1)).days == AF.WIDE_AFTER_DAYS


def test_keep_docs_puts_other_filers_first_and_skips_held():
    hits = [(date(2020, 3, 1), "u1", "100"), (date(2020, 2, 1), "u2", "200"), (date(2020, 1, 1), "u3", "100"),
            (date(2020, 4, 1), "u4", "300"), (date(2020, 4, 1), "u4", "300")]
    got = AF.keep_docs(hits, 100, held={"u4"}, cap=10)
    assert [u for _f, u, _c in got] == ["u2", "u3", "u1"]       # another filer first, then the sponsor's by date
    assert len(AF.keep_docs(hits, 100, held=set(), cap=2)) == 2


def test_months_and_slug_word():
    assert AF.months(date(2019, 11, 20), date(2020, 2, 1)) == [(2019, 11), (2019, 12), (2020, 1), (2020, 2)]
    assert AF.slug_word("Alnylam Pharmaceuticals, Inc.") == "Alnylam"
    assert AF.slug_word("Intra-Cellular Therapies, Inc.") == "Cellular"
    assert AF.slug_word("Pharmaceuticals Holding Inc") is None


def test_cdx_round_trip_and_addresses():
    p = AF.cdx_params("businesswire.com/news/home/201709", "Alnylam")
    assert p["matchType"] == "prefix" and p["filter"] == "original:(?i).*Alnylam.*" and "from" not in p
    body = json.dumps([["timestamp", "original", "statuscode"],
                       ["20170920120000", "https://www.businesswire.com/news/home/20170920005550/en/Alnylam-Sanofi-Report-Positive-Topline-Results-APOLLO", "200"]]).encode()
    rows = AF.parse_cdx(body)
    assert rows == [("20170920120000", "https://www.businesswire.com/news/home/20170920005550/en/Alnylam-Sanofi-Report-Positive-Topline-Results-APOLLO")]
    assert AF.address_date(rows[0][1]) == date(2017, 9, 20) and AF.readout_slug(rows[0][1])
    assert AF.address_date("https://www.globenewswire.com/news-release/2022/08/08/2493/0/en/X.html") == date(2022, 8, 8)
    assert AF.address_date("https://www.prnewswire.com/news-releases/x-301606.html") is None
    assert not AF.readout_slug("https://www.businesswire.com/news/home/20170920005550/en/Alnylam-Appoints-New-CFO")
    assert AF.parse_cdx(b"") == []
    try:
        AF.parse_cdx(b"<html>Too many requests</html>")
    except ValueError:
        pass
    else:
        raise AssertionError("an error page was read as CDX")


def test_controls_one_per_trial_and_the_pass_share():
    pairs = [("NCT2", "u2"), ("NCT1", "u1b"), ("NCT1", "u1a"), ("NCT3", "u3")]
    got = AF.control_draw(pairs, n=10)
    assert sorted(got) == [("NCT1", "u1a"), ("NCT2", "u2"), ("NCT3", "u3")]
    assert AF.control_draw(list(reversed(pairs)), n=10) == got                 # order-free
    assert AF.control_passes(15, 20) and not AF.control_passes(14, 20) and not AF.control_passes(0, 0)
