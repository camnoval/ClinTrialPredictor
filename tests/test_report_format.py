"""D-121 item 7: the audit scripts' shared printing helpers."""
from __future__ import annotations

import contextlib
import io
from datetime import date

from trial_pos.services import report_format as R


def test_pct_is_undefined_without_a_denominator():
    assert R.pct(1, 4) == "25.0%"
    assert R.pct(0, 0) == "undefined" and R.pct(3, None) == "undefined"


def test_parse_iso_date_reads_dates_and_blanks_and_refuses_the_rest():
    assert R.parse_iso_date(" 2019-02-28 ") == date(2019, 2, 28)
    assert R.parse_iso_date("") is None and R.parse_iso_date(None) is None
    for bad in ("28/02/2019", "2019-02-30"):          # what Excel writes, and no such day
        try:
            R.parse_iso_date(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_rule_prints_the_title_between_two_rules():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        R.rule("Section")
    assert buf.getvalue() == "\n" + "=" * R.RULE_WIDTH + "\nSection\n" + "=" * R.RULE_WIDTH + "\n"
