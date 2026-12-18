"""D-160 (2026-12-17): the readout press-release corpus (services/market_corpus.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import market_corpus as MC


def test_the_sweep_query_is_the_phrases_alone():
    assert MC.SWEEP_QUERY == '"topline" OR "top-line" OR "primary endpoint" OR "results from the Phase"'
    assert " AND " not in MC.SWEEP_QUERY and "(" not in MC.SWEEP_QUERY


def test_ranges_merge_chunk_and_split():
    d = date
    assert MC.merge_ranges([(d(2020, 5, 1), d(2020, 6, 1)), (d(2020, 1, 1), d(2020, 2, 1)),
                            (d(2020, 6, 2), d(2020, 7, 1))]) == \
        [(d(2020, 1, 1), d(2020, 2, 1)), (d(2020, 5, 1), d(2020, 7, 1))]
    parts = MC.chunk(d(2020, 1, 1), d(2021, 6, 30))
    assert parts[0] == (d(2020, 1, 1), d(2020, 12, 31)) and parts[-1] == (d(2021, 1, 1), d(2021, 6, 30))
    a, b = MC.halves(d(2020, 1, 1), d(2020, 1, 31))
    assert a[0] == d(2020, 1, 1) and b[1] == d(2020, 1, 31) and a[1] + __import__("datetime").timedelta(days=1) == b[0]
    assert MC.halves(d(2020, 1, 1), d(2020, 1, 14)) is None


def test_text_is_cleaned_and_the_release_opening_found():
    raw = (b"<html><style>x{}</style><body>FORM 6-K cover ... Exhibit 99.1 <b>Minerva Announces "
           b"Results</b> from Phase&nbsp;3 trial &amp; more</body></html>")
    t = MC.clean_text(raw)
    assert "x{}" not in t and "&amp;" not in t and "<b>" not in t
    assert MC.lead(t).startswith("Minerva Announces Results from Phase 3 trial & more")
    assert MC.lead("No marker here at all").startswith("No marker")


def test_results_releases_are_recognised_from_their_opening():
    assert MC.kind("ex99.htm", "Sanofi Delivers Robust Q1 2017 Financial Results") == MC.KIND_EARNINGS
    assert MC.kind("ex99.htm", "Bristol Myers Squibb Reports Third Quarter Financial Results") == MC.KIND_EARNINGS
    assert MC.kind("ex99.htm", "Minerva announces results from Phase 3 trial of roluperidone") == MC.KIND_OTHER
    assert MC.kind("report.pdf", "anything") == MC.KIND_NOT_TEXT
    # past the opening window, a period named in passing does not make a results release
    assert MC.kind("ex99.htm", "Aerie reports topline result " + "x" * 700 + " second quarter") == MC.KIND_OTHER
