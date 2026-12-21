"""D-172 (2026-12-20): BioSpace selection and page reading (services/market_biospace.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import market_biospace as BS


def test_strict_readout_slugs():
    yes = ("alnylam-and-sanofi-report-positive-topline-results-from-apollo-phase-3-study",
           "axsome-announces-axs-05-achieves-primary-endpoint-in-the-advance-1-trial",
           "takeda-s-pevonedistat-misses-primary-endpoint-in-panther",
           "company-reports-results-from-phase-2-study")
    no = ("alnylam-reports-first-quarter-2017-financial-results-and-highlights",
          "abbvie-to-present-new-data-from-18-abstracts-at-the-international-congress",
          "wave-life-sciences-fourth-quarter-and-full-year-2023-financial-results-scheduled",
          "company-announces-inducement-grants", "company-appoints-new-cfo")
    assert all(BS.readout_slug(s) for s in yes), [s for s in yes if not BS.readout_slug(s)]
    assert not any(BS.readout_slug(s) for s in no), [s for s in no if BS.readout_slug(s)]


def test_one_sponsor_named_in_the_headline_opening():
    words = BS.unique_words({1: {"alnylam"}, 2: {"wave", "life"}, 3: {"life"}, 4: {"abc"}})
    assert words == {"alnylam": 1, "wave": 2}                 # 'life' is shared; 'abc' is too short
    assert BS.company_of("alnylam-reports-positive-topline-results", words) == 1
    assert BS.company_of("wave-and-alnylam-announce-results", words) is None          # two sponsors
    assert BS.company_of("xyz-corp-announces-results-from-trial-run-with-alnylam", words) is None   # not the opening
    assert BS.in_any_window(date(2020, 5, 1), [(date(2020, 1, 1), date(2020, 12, 31))])
    assert not BS.in_any_window(date(2021, 5, 1), [(date(2020, 1, 1), date(2020, 12, 31))])


def test_page_date_and_article():
    page = ('<nav>BioSpace Jobs OtherCo DRUG9X results</nav><script>{"datePublished":"2017-09-20T07:00:00-04:00"}</script>'
            '<h1>Alnylam and Sanofi Report <b>Positive</b> Topline Results</h1><article>APOLLO met its primary endpoint.</article>')
    assert BS.published(page) == date(2017, 9, 20)
    head, body = BS.article(page, "x")
    assert head == "Alnylam and Sanofi Report Positive Topline Results" and "OtherCo" not in body and "APOLLO" in body
    assert BS.published('<meta property="article:published_time" content="2019-01-02">') == date(2019, 1, 2)
    assert BS.published("<p>no date</p>") is None
    assert BS.article("<p>no heading</p>", "a-b-c")[0] == "a b c"
