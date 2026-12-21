"""D-171 (2026-12-20): the news and release sites probe's pure logic (services/market_newsites.py)."""
from __future__ import annotations

import gzip
from datetime import date

from trial_pos.services import market_newsites as NS

ROBOTS = """User-agent: *
Disallow: /search
Allow: /search/help
Disallow: /private/
Sitemap: https://www.example.com/sitemap.xml
Sitemap: https://www.example.com/news-sitemap.xml
Sitemap: https://www.example.com/sitemap.xml

User-agent: BadBot
Disallow: /
"""


def test_robots_sitemaps_and_rules():
    assert NS.robots_sitemaps(ROBOTS) == ["https://www.example.com/sitemap.xml", "https://www.example.com/news-sitemap.xml"]
    assert NS.disallowed(ROBOTS, "/search?q=x") and not NS.disallowed(ROBOTS, "/search/help")
    assert NS.disallowed(ROBOTS, "/private/a") and not NS.disallowed(ROBOTS, "/sitemap-202607.xml")
    assert NS.disallowed(ROBOTS, "/anything", agent="badbot")
    assert not NS.disallowed("", "/x")


def test_parse_sitemaps_index_and_urlset_gzipped():
    index = """<?xml version="1.0"?><sitemapindex><sitemap><loc>https://x.com/sitemap-201709.xml</loc></sitemap>
    <sitemap><loc>https://x.com/sitemap-201501.xml</loc></sitemap></sitemapindex>"""
    is_index, locs = NS.parse_sitemap(index)
    assert is_index and [u for u, _d in locs] == ["https://x.com/sitemap-201709.xml", "https://x.com/sitemap-201501.xml"]
    assert [NS.in_years(u, d) for u, d in locs] == [True, False]
    urlset = ("<urlset><url><loc>https://x.com/press-releases/alnylam-and-sanofi-report-positive-topline-results-from-apollo</loc>"
              "<lastmod>2017-09-20T07:00:00-04:00</lastmod></url></urlset>")
    is_index, locs = NS.parse_sitemap(NS.body_text(gzip.compress(urlset.encode())))
    assert not is_index and locs == [("https://x.com/press-releases/alnylam-and-sanofi-report-positive-topline-results-from-apollo",
                                      date(2017, 9, 20))]


def test_slugs_dates_and_matching():
    bw = "https://www.businesswire.com/news/home/20220808005231/en/Karuna-Therapeutics-Announces-Positive-Results"
    gn = "https://www.globenewswire.com/news-release/2024/06/25/2903685/0/en/Wave-Life-Sciences-Announces-Positive-Results.html"
    assert NS.slug(bw) == "karuna-therapeutics-announces-positive-results"
    assert NS.slug(gn) == "wave-life-sciences-announces-positive-results"
    assert NS.article_date(bw, None) == date(2022, 8, 8) and NS.article_date(gn, None) == date(2024, 6, 25)
    assert NS.article_date("https://x.com/a-b", date(2020, 1, 2)) == date(2020, 1, 2)
    assert NS.url_month("https://x.com/sitemap-202607.xml") == (2026, 7) and NS.url_month("https://x.com/a") is None
    s = "secondwave-systems-demonstrates-reduction"
    assert not NS.names_company(s, "Wave") and NS.names_company("wave-life-sciences-x", "Wave")   # D-168 RESULT's loose match
    assert NS.readout_slug("alnylam-reports-positive-topline-results") and not NS.readout_slug("alnylam-appoints-cfo")
    assert NS.near(date(2020, 1, 6), date(2020, 1, 1)) and not NS.near(date(2020, 1, 7), date(2020, 1, 1))
    assert NS.found_share([True, False, True]) == (2, 3)
