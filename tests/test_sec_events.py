"""D-208: filing events from SEC's form indexes (services/sec_events.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import sec_events as SE

HEAD = ["Description:           Master Index of EDGAR Dissemination Feed by Form Type", "",
        "Form Type   Company Name                                                  CIK         Date Filed  File Name",
        "-" * 140]


def line(form, company, cik, filed, acc):
    return f"{form:<12}{company:<62}{cik:<12}{filed:<12}edgar/data/{cik}/{acc}.txt"


def index():
    return HEAD + [
        line("10-K", "ACME BIO INC", 111, "2019-03-01", "0001-19-000001"),
        line("424B5", "ACME BIO INC", 111, "2019-05-02", "0001-19-000002"),
        line("424B5", "ACME BIO INC", 111, "2019-05-03", "0001-19-000003"),
        line("NT 10-K", "ACME BIO INC", 111, "2019-04-01", "0001-19-000004"),
        line("S-3", "ACME BIO INC", 111, "2019-06-01", "0001-19-000005"),
        line("8-K", "ACME BIO INC", 111, "2019-06-03", "0001-19-000006"),
        line("SC 13G", "ACME BIO INC", 111, "2019-07-01", "0009-19-000007"),
        line("SC 13G", "BAKER BROS. ADVISORS LP", 999, "2019-07-01", "0009-19-000007"),
        line("SC 13G/A", "ACME BIO INC", 111, "2019-08-01", "0009-19-000008"),
        line("SC 13G/A", "BAKER BROS. ADVISORS LP", 999, "2019-08-01", "0009-19-000008"),
        line("SC 13D", "ACME BIO INC", 111, "2019-09-01", "0009-19-000009"),
        line("SC 13D", "BAKER HUGHES CO", 888, "2019-09-01", "0009-19-000009"),
        "SCHEDULE 13G ACME BIO INC                                                    111         2025-01-10  edgar/data/111/0009-25-000010.txt",
        "SCHEDULE 13G RA CAPITAL MANAGEMENT, L.P.                                     777         2025-01-10  edgar/data/777/0009-25-000010.txt",
        "SCHEDULE 13G/A ACME BIO INC                                                  111         2025-02-10  edgar/data/111/0009-25-000011.txt",
        line("424B5", "OTHER CO", 222, "2019-05-02", "0002-19-000001"),
    ]


def test_the_index_keeps_accessions_and_the_long_schedule_forms():
    rows, audit = SE.parse_index(index())
    forms = [r.form for r in rows]
    assert "10-K" not in forms and forms.count("SCHEDULE 13G") == 2 and "SCHEDULE 13G/A" in forms
    r = next(r for r in rows if r.form == "424B5" and r.cik == 111)
    assert r.accession == "0001-19-000002" and r.filed == date(2019, 5, 2) and r.company == "ACME BIO INC"
    assert audit["malformed"] == 0
    try:
        SE.parse_index(["no header here"])
        raise AssertionError("a file without the header was read")
    except ValueError:
        pass


def test_specialists_by_word_and_stakes_by_accession():
    assert SE.specialist("BAKER BROS. ADVISORS LP") == "BAKER BROS" and SE.specialist("Baker Hughes Co") is None
    assert SE.specialist("RA CAPITAL MANAGEMENT, L.P.") == "RA CAPITAL" and SE.specialist("TERRA CAPITAL") is None
    rows, _a = SE.parse_index(index())
    st, info = SE.stakes(rows, {111})
    assert sorted((f.day0, f.detail) for f in st) == [(date(2019, 7, 1), "BAKER BROS"), (date(2025, 1, 10), "RA CAPITAL")]
    assert info["accessions"] == 3 and info["two_parties"] == 3       # amendments are not new stakes


def test_filings_offerings_before_a_readout_and_dedupe():
    rows, _a = SE.parse_index(index())
    out = SE.filings(rows, {111}, lambda cik, d: d < date(2019, 5, 3))
    kinds = sorted((f.kind, f.day0) for f in out)
    assert ("FINANCING_PRE", date(2019, 5, 2)) in kinds and ("FINANCING_OTHER", date(2019, 5, 3)) in kinds
    assert ("LATE_FILING", date(2019, 4, 1)) in kinds and ("SHELF", date(2019, 6, 1)) in kinds
    assert all(f.cik == 111 for f in out)
    two = [SE.Filing("SHELF", 1, date(2019, 1, 1), ""), SE.Filing("SHELF", 1, date(2019, 1, 5), ""),
           SE.Filing("SHELF", 1, date(2019, 2, 1), ""), SE.Filing("SHELF", 2, date(2019, 1, 2), "")]
    kept = SE.dedupe(two, key=lambda f: (f.cik, f.kind), day=lambda f: f.day0)
    assert [(f.cik, f.day0.day, f.day0.month) for f in kept] == [(1, 1, 1), (2, 2, 1), (1, 1, 2)]
    cur = SE.current_days(rows, {111})
    assert cur[111] == [date(2019, 6, 3)]
    assert SE.announced(cur[111], date(2019, 6, 1)) and not SE.announced(cur[111], date(2019, 6, 10))
