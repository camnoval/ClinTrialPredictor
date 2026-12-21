"""D-165 (2026-12-18): step 3's pure logic (services/market_prices.py): day 0 by D-164's rule, Yahoo's
chart responses, the reuse guard, the calendar, the legs and the split check."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

from trial_pos.services import market_prices as MP


def test_day0_takes_the_release_date_from_the_three_shapes_sheet_4_found():
    cases = [  # (opening, filed, release date): sheet 4's rows 3, 4 and 37, shortened
        ("Item 8.01. Other Events. On June 13, 2018, the Company announced top-line data from its NO-BRO "
         "Pilot Study. 99.2 Press Release issued on June 13, 2018", date(2018, 6, 19), date(2018, 6, 13)),
        ("GILEAD AND GALAPAGOS ANNOUNCE RESULTS ... Foster City, Calif. and Mechelen, Belgium; May 30 2018, "
         "22.01 CET; Regulated information", date(2018, 6, 5), date(2018, 5, 30)),
        ("Arcutis Announces Positive Topline Results ... WESTLAKE VILLAGE, Calif., June 06, 2022 (GLOBE "
         "NEWSWIRE) -- Arcutis", date(2022, 6, 9), date(2022, 6, 6)),
    ]
    for lead, filed, want in cases:
        assert MP.day0(lead, filed) == (want, MP.DAY0_RELEASE), lead[:40]


def test_day0_reads_other_dateline_shapes():
    cases = [
        ("ROCKVILLE, Md.--(BUSINESS WIRE) – May 3, 2024-- GlycoMimetics", date(2024, 5, 6), date(2024, 5, 3)),
        ("CAMBRIDGE, Mass., April 24, 2020 – Blueprint Medicines", date(2020, 4, 28), date(2020, 4, 24)),
        ("Issued: 20 October 2023, London UK New data for Arexvy", date(2023, 10, 25), date(2023, 10, 20)),
        ("SAN DIEGO, August 7 th 2020 — AnaptysBio", date(2020, 8, 10), date(2020, 8, 7)),
        ("Exhibit 99.1 Press release of Vanda Pharmaceuticals Inc. dated February 25, 2020.", date(2020, 2, 26),
         date(2020, 2, 25)),
        ("arqt-20220606 0001787306 FALSE FORM 8-K CURRENT REPORT", date(2022, 6, 9), date(2022, 6, 6)),
    ]
    for lead, filed, want in cases:
        assert MP.day0(lead, filed) == (want, MP.DAY0_RELEASE), lead[:40]


def test_day0_keeps_the_filing_date_when_it_must():
    filed = date(2021, 1, 4)
    cases = [
        "cash, cash equivalents and investments of approximately $115 million at December 31, 2020",  # a balance date
        "On January 4, 2021, Calithera also announced in the press release a reduction in force",      # the same day
        "CAMBRIDGE, Mass., January 6, 2021 – a date after the filing",
        "CAMBRIDGE, Mass., December 1, 2020 – more than 14 days before",
        "Topline results are expected on December 30, 2020 in a webcast",                               # no dateline
        "",
    ]
    for lead in cases:
        assert MP.day0(lead, filed) == (filed, MP.DAY0_FILING), lead[:40]


def test_day0_takes_the_earliest_of_two_stated_dates():
    lead = "99.1 Press Release issued on June 14, 2018 99.2 Press Release issued on June 13, 2018"
    assert MP.day0(lead, date(2018, 6, 19))[0] == date(2018, 6, 13)


def test_yahoo_symbols():
    assert MP.yahoo_symbol("GSK:NYSE") == "GSK"
    assert MP.yahoo_symbol(" sgen ") == "SGEN"
    assert MP.yahoo_symbol("BRK.B:NYSE") == "BRK-B"
    assert MP.yahoo_symbol("") == "" and MP.yahoo_symbol(None) == ""


def _chart(days, closes, name="Axsome Therapeutics, Inc.", offset=-18000, kind="EQUITY", adj=True):
    stamps = [int(datetime(d.year, d.month, d.day, 14, 30, tzinfo=timezone.utc).timestamp()) for d in days]
    ind = {"quote": [{"close": [c * 2 if c else c for c in closes]}]}
    if adj:
        ind["adjclose"] = [{"adjclose": closes}]
    return json.dumps({"chart": {"result": [{"meta": {"symbol": "AXSM", "longName": name, "instrumentType": kind,
                                                       "currency": "USD", "gmtoffset": offset},
                                              "timestamp": stamps, "indicators": ind}], "error": None}}).encode()


def test_parse_chart_reads_adjusted_closes_by_exchange_date_and_skips_nulls():
    days = [date(2024, 3, 21), date(2024, 3, 22), date(2024, 3, 25)]
    s = MP.parse_chart(_chart(days, [10.0, None, 12.0]))
    assert s.closes == {days[0]: 10.0, days[2]: 12.0}
    assert (s.name, s.instrument, s.currency) == ("Axsome Therapeutics, Inc.", "EQUITY", "USD")
    assert MP.parse_chart(_chart(days, [10.0, 11.0, 12.0], adj=False)).closes[days[0]] == 20.0   # close when no adjclose
    late = json.loads(_chart(days[:1], [10.0]))                 # 02:00 UTC is the evening before in New York
    late["chart"]["result"][0]["timestamp"] = [int(datetime(2024, 3, 22, 2, 0, tzinfo=timezone.utc).timestamp())]
    assert list(MP.parse_chart(json.dumps(late).encode()).closes) == [date(2024, 3, 21)]


def test_parse_chart_tells_no_data_from_an_error_page():
    nodata = json.dumps({"chart": {"result": None, "error": {"code": "Not Found",
                                                             "description": "No data found, symbol may be delisted"}}})
    for body, exc in ((nodata.encode(), MP.NoData), (b"<html>Too Many Requests</html>", ValueError),
                      (b'{"finance": {"error": "x"}}', ValueError)):
        try:
            MP.parse_chart(body)
        except exc:
            continue
        raise AssertionError(f"{body[:30]!r} was not refused as {exc.__name__}")


def test_the_reuse_guard():
    assert MP.same_company("Intra-Cellular Therapies, Inc.", "Intra-Cellular, Nasdaq ITCI, until Johnson & Johnson")
    assert MP.same_company("Opus Genetics, Inc.", "Ocuphire, Nasdaq OCUP (renamed Opus Genetics 2024)")
    assert not MP.same_company("Calamos Global Fund", "Calithera Biosciences, Nasdaq CALA, until 2023")
    assert not MP.same_company("", "Calithera Biosciences")                       # fail closed
    assert not MP.same_company("Therapeutics Inc.", "Pharmaceuticals Holding")    # only generic words
    assert not MP.same_company("Fund 2023 Trust", "Calithera, Nasdaq CALA, until 2023")   # a year is not a name


def _cal(n=40, start=date(2024, 1, 1)):
    days, d = [], start
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d = date.fromordinal(d.toordinal() + 1)
    return MP.Calendar(days), days


def test_calendar_moves_a_weekend_day_0_to_the_next_trading_day():
    cal, days = _cal()
    sat = date(2024, 1, 6)
    assert cal.day(cal.on_or_after(sat)) == date(2024, 1, 8)
    assert cal.on_or_after(date(2030, 1, 1)) is None


def test_leg_return_is_the_stock_minus_the_benchmark_between_two_closes():
    cal, days = _cal()
    stock = {d: 10.0 + i for i, d in enumerate(days)}
    bench = {d: 100.0 for d in days}
    i0 = 10
    want = stock[days[i0 + 1]] / stock[days[i0 - 2]] - 1.0
    assert abs(MP.leg_return(stock, bench, cal, i0, -2, 1) - want) < 1e-12
    bench2 = dict(bench)
    bench2[days[i0 + 1]] = 110.0
    assert abs(MP.leg_return(stock, bench2, cal, i0, -2, 1) - (want - 0.10)) < 1e-12
    del stock[days[i0 - 2]]                                   # a halted day is missing, never skipped
    assert MP.leg_return(stock, bench, cal, i0, -2, 1) is None
    assert not MP.has_days(stock, cal, i0)
    assert MP.leg_return(stock, bench, cal, i0, -60, -2) is None      # before the calendar starts


def test_split_check_catches_a_reversed_jump_and_leaves_a_real_crash():
    cal, days = _cal()
    i0 = 20
    flat = {d: 10.0 for d in days}
    split = dict(flat)
    split[days[i0 - 3]] = 30.0                                # up threefold, back the next day
    assert MP.split_error(split, cal, i0, (-10, 5)) == days[i0 - 3]
    crash = {d: (10.0 if i < i0 else 2.0) for i, d in enumerate(days)}   # a failed readout: down 80%, stays
    assert MP.split_error(crash, cal, i0, (-10, 5)) is None
    assert MP.split_error(flat, cal, i0, (-10, 5)) is None


def test_the_legs_are_d165s_and_the_announcement_is_d154s():
    legs = {n: (a, b) for n, a, b in MP.LEGS}
    assert legs[MP.ANNOUNCEMENT] == (-2, 1)                   # the closes around days -1, 0 and +1
    assert legs[MP.RUNUP][1] == legs[MP.ANNOUNCEMENT][0] and legs[MP.AFTER][0] == legs[MP.ANNOUNCEMENT][1]
    assert MP.HOLD_LEG[1:] == (legs[MP.RUNUP][0], legs[MP.AFTER][1])
    assert MP.SPAN == MP.HOLD_LEG[1:]


# ---- D-166: renames and second sources -----------------------------------------------------------
def test_a_renamed_symbol_is_fetched_under_its_new_one():
    assert MP.price_symbol("OCUP") == "IRD" and MP.price_symbol("ITCI") == "ITCI"
    assert all(why for _new, why in MP.RENAMED.values())           # every rename carries its source


def test_parse_stooq():
    body = b"Date,Open,High,Low,Close,Volume\n2019-01-02,1,1,1,10.5,100\n2019-01-03,1,1,1,x,100\n2019-01-04,1,1,1,11,9\n"
    assert MP.parse_stooq(body) == {date(2019, 1, 2): 10.5, date(2019, 1, 4): 11.0}
    for body, exc in ((b"No data", MP.NoData), (b"Date,Open,Close\n", MP.NoData),
                      (b"<html>Get your apikey</html>", ValueError), (b"Exceeded the daily hits limit", ValueError)):
        try:
            MP.parse_stooq(body)
        except exc:
            continue
        raise AssertionError(f"{body[:30]!r} not refused as {exc.__name__}")


def test_parse_tiingo():
    meta = json.dumps({"ticker": "itci", "name": "Intra-Cellular Therapies Inc", "startDate": "2014-02-06",
                       "endDate": "2025-04-01"}).encode()
    assert MP.parse_tiingo_meta(meta) == ("Intra-Cellular Therapies Inc", date(2014, 2, 6), date(2025, 4, 1))
    prices = json.dumps([{"date": "2019-07-08T00:00:00.000Z", "close": 20.0, "adjClose": 19.5},
                         {"date": "2019-07-09T00:00:00.000Z", "close": 21.0, "adjClose": None}]).encode()
    assert MP.parse_tiingo_prices(prices) == {date(2019, 7, 8): 19.5, date(2019, 7, 9): 21.0}
    for fn, body, exc in ((MP.parse_tiingo_meta, b'{"detail": "Not found."}', MP.NoData),
                          (MP.parse_tiingo_prices, b'{"detail": "Not found."}', MP.NoData),
                          (MP.parse_tiingo_meta, b"<html>error</html>", ValueError),
                          (MP.parse_tiingo_prices, b"[]", MP.NoData),
                          (MP.parse_tiingo_prices, b'{"x": 1}', ValueError)):
        try:
            fn(body)
        except exc:
            continue
        raise AssertionError(f"{fn.__name__} {body[:30]!r} not refused as {exc.__name__}")


def test_return_agreement_and_an_ended_series():
    cal, days = _cal(300, date(2020, 1, 1))
    import random
    rnd = random.Random(1)
    a, b, c, p = {}, {}, {}, 10.0
    for d in days:
        p *= 1 + rnd.gauss(0, 0.02)
        a[d], b[d] = p, p * 3                                # the same returns at another price level
        c[d] = 10.0 * (1 + rnd.gauss(0, 0.02))               # unrelated
    r, n = MP.return_agreement(a, b, days[0], days[-1])
    assert abs(r - 1.0) < 1e-9 and n == len(days) - 1
    assert MP.return_agreement(a, c, days[0], days[-1])[0] < 0.5
    assert MP.return_agreement(a, b, days[0], days[50])[0] != MP.return_agreement(a, b, days[0], days[50])[0]  # nan
    assert MP.has_ended({date(2025, 4, 1): 1.0}) and not MP.has_ended({date(2026, 12, 14): 1.0})
    assert not MP.has_ended({})


def test_read_leads_merges_document_files_first_wins():
    import csv as _csv
    import sys as _sys
    import tempfile
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for p in (root / "audit", root / "scripts"):
        if str(p) not in _sys.path:
            _sys.path.insert(0, str(p))
    import fetch_prices as FP
    d = Path(tempfile.mkdtemp())
    for name, rows in (("a.csv", [("u1", "2020-01-02", "first")]), ("b.csv", [("u1", "2021-01-01", "second"), ("u2", "2020-03-04", "x")])):
        with (d / name).open("w", newline="", encoding="utf-8") as fh:
            w = _csv.writer(fh)
            w.writerow(("url", "filed", "lead"))
            w.writerows(rows)
    got = FP.read_leads([d / "a.csv", d / "missing.csv", d / "b.csv"])
    assert got == {"u1": ("first", date(2020, 1, 2)), "u2": ("x", date(2020, 3, 4))}
