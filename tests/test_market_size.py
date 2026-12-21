"""D-180 (2026-12-20): company size at a readout (services/market_size.py)."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import numpy as np

from trial_pos.services import market_size as MS


def _facts(rows, concept=("dei", "EntityCommonStockSharesOutstanding"), unit="shares"):
    return json.dumps({"cik": 1, "facts": {concept[0]: {concept[1]: {"units": {unit: rows}}}}}).encode()


def _ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def test_a_share_count_is_used_only_once_filed_and_while_fresh():
    body = _facts([{"end": "2020-03-31", "filed": "2020-05-10", "val": 100, "form": "10-Q"},
                   {"end": "2020-06-30", "filed": "2020-08-05", "val": 120, "form": "10-Q"},
                   {"end": "2020-06-30", "filed": "2020-08-20", "val": 125, "form": "10-Q/A"}])
    f = MS.shares(body)
    assert MS.value_as_of(f, date(2020, 7, 15))[0] == 100            # the June count was not filed yet
    assert MS.value_as_of(f, date(2020, 8, 25))[0] == 125            # latest end, latest filing
    assert MS.value_as_of(f, date(2020, 5, 1))[0] is None            # nothing filed by then
    assert MS.value_as_of(f, date(2021, 9, 1))[0] is None            # over 400 days old
    foreign = MS.shares(_facts([{"end": "2020-12-31", "filed": "2021-04-01", "val": 9e8, "form": "20-F"}]))
    assert MS.value_as_of(foreign, date(2021, 5, 1))[0] is None


def test_the_gaap_count_stands_in_and_no_facts_is_sec_s_answer():
    body = _facts([{"end": "2020-03-31", "filed": "2020-05-10", "val": 7, "form": "10-Q"}],
                  concept=("us-gaap", "CommonStockSharesOutstanding"))
    assert MS.shares(body)[0].value == 7
    try:
        MS.parse_facts(json.dumps({"cik": 5, "nofacts": True}).encode(), MS.CONCEPTS[0], "shares")
        raise AssertionError("SEC's no-facts answer must raise NoFacts")
    except MS.NoFacts:
        pass
    try:
        MS.parse_facts(b"<html>error</html>", MS.CONCEPTS[0], "shares")
        raise AssertionError("an error page must be refused")
    except ValueError:
        pass


def test_yahoo_closes_have_later_splits_undone():
    days = [date(2021, 1, 4), date(2021, 1, 5), date(2021, 1, 6)]
    chart = {"chart": {"result": [{"meta": {"gmtoffset": 0}, "timestamp": [_ts(d) for d in days],
             "indicators": {"quote": [{"close": [20.0, 20.0, 2.0]}]},
             "events": {"splits": {"x": {"date": _ts(days[2]), "numerator": 1, "denominator": 10}}}}]}}
    # Yahoo's quote closes before a 1-for-10 reverse split are scaled up by 10; the actual ones are not
    out = MS.yahoo_actual_closes(json.dumps(chart).encode())
    assert out == {days[0]: 2.0, days[1]: 2.0, days[2]: 2.0}
    chart["chart"]["result"][0]["events"] = {}
    assert MS.yahoo_actual_closes(json.dumps(chart).encode())[days[0]] == 20.0
    tiingo = [{"date": "2021-01-04T00:00:00Z", "close": 3.5, "adjClose": 1.0}]
    assert MS.tiingo_actual_closes(json.dumps(tiingo).encode()) == {days[0]: 3.5}


def test_bands_and_the_control():
    assert MS.band(299e6) == MS.BANDS[0][1] and MS.band(300e6) == MS.BANDS[1][1]
    assert MS.band(2e9) == MS.BANDS[2][1] and MS.band(5e10) == MS.BANDS[3][1]
    assert MS.band(None) == MS.UNKNOWN and MS.band(float("nan")) == MS.UNKNOWN and MS.band(0) == MS.UNKNOWN
    assert MS.log_ratio_within(1.0, 2.9) and not MS.log_ratio_within(1.0, 3.1)


def test_the_ceiling_against_the_phase_rate_ignores_what_phase_explains():
    met = np.array([1, 1, 0, 0], dtype=float)
    pr = np.array([1.0, 1.0, 0.0, 0.0])              # phase explains every outcome
    wl, ws = np.array([1, 1, 0, 0.0]), np.array([0, 0, 1, 1.0])
    assert abs(MS.split_ceiling_vs_phase(False, wl, ws, met, pr, 1.0)) < 1e-12
    pr2 = np.full(4, 0.5)                             # phase says nothing: the plain gap returns
    assert abs(MS.split_ceiling_vs_phase(False, wl, ws, met, pr2, 1.0) - 1.0) < 1e-12
    assert abs(MS.split_ceiling_vs_phase(True, wl, ws, met, pr2, 1.0) - 0.5) < 1e-12
    assert MS.split_ceiling_vs_phase(True, np.zeros(4), ws, met, pr2, 1.0) != \
        MS.split_ceiling_vs_phase(True, np.zeros(4), ws, met, pr2, 1.0)
