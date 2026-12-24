"""D-206: AACT archive slices (services/aact_slices.py), against a fake server."""
from __future__ import annotations

import io
import random
import zipfile
from datetime import date

from trial_pos.services import aact_slices as A


class R:
    def __init__(self, code, content=b"", headers=None):
        self.status_code, self.content, self.headers = code, content, headers or {}


class Server:
    def __init__(self, blob, ranges=True):
        self.blob, self.ranges, self.gets = blob, ranges, 0

    def head(self, url):
        return R(200, headers={"Content-Length": str(len(self.blob))})

    def get(self, url, headers=None):
        self.gets += 1
        rg = (headers or {}).get("Range")
        if rg and self.ranges:
            a, b = (int(x) for x in rg.split("=")[1].split("-"))
            return R(206, self.blob[a:b + 1])
        return R(200, self.blob)


def _archive(layout_dir=""):
    studies = "nct_id|overall_status|primary_completion_date|primary_completion_date_type|other\n" + \
              "".join(f"NCT{i:08d}|COMPLETED|2019-0{1 + i % 9}-01|{'ACTUAL' if i % 2 else 'ANTICIPATED'}|x\n" for i in range(3000))
    studies += "NCT99999999|broken\n"
    sponsors = "id|nct_id|agency_class|lead_or_collaborator|name\n" + \
               "".join(f"{i}|NCT{i:08d}|INDUSTRY|lead|Co {i}\n{i}b|NCT{i:08d}|OTHER|collaborator|Uni\n" for i in range(3000))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(layout_dir + "studies.txt", studies)
        z.writestr(layout_dir + "sponsors.txt", sponsors)
        z.writestr(layout_dir + "outcomes.txt", random.Random(1).randbytes(3_000_000))    # incompressible: 3 MB to skip
    return b.getvalue()


def test_links_are_flat_file_zips_with_dates_and_quarters_pick_the_first_in_time():
    html = ('<a href="/static/20190101_pipe-delimited-export.zip">a</a><a href="20190103_clinical_trials.zip">dump</a>'
            '<a href="https://x/20190402_export_ctgov.zip">b</a><a href="20190915_export_ctgov.zip">late</a><a href="nodate.zip">n</a>')
    links = A.archive_links(html, "https://aact.example")
    assert [d for d, _u in links] == [date(2019, 1, 1), date(2019, 4, 2), date(2019, 9, 15)]
    assert links[0][1] == "https://aact.example/static/20190101_pipe-delimited-export.zip"
    q = A.quarterly(links, 2019, 2019)
    assert set(q) == {date(2019, 1, 1), date(2019, 4, 1)}                     # July has none within 45 days


def test_a_table_is_read_through_ranges_without_the_rest_of_the_archive():
    for layout in ("", "export/"):
        blob = _archive(layout)
        srv = Server(blob)
        size, ok = A.supports_ranges(srv, "u")
        assert ok and size == len(blob)
        f = A.RangeFile(srv, "u", size, chunk=64 * 1024)
        with zipfile.ZipFile(f) as z:
            name = A.member(z.namelist(), "studies.txt")
            with z.open(name) as m:
                rows, info = A.slice_table(io.TextIOWrapper(m, encoding="utf-8"), {"NCT00000003", "NCT00000004"}, A.STUDY_COLUMNS)
        assert [r["nct_id"] for r in rows] == ["NCT00000003", "NCT00000004"]
        assert rows[0]["primary_completion_date_type"] == "ACTUAL" and rows[1]["primary_completion_date_type"] == "ANTICIPATED"
        assert info["skipped"] == 1 and "other" not in rows[0]
        assert f.bytes < len(blob) / 2                                        # the 3 MB outcomes table was never fetched


def test_a_server_without_ranges_is_detected_and_refused_by_the_range_reader():
    srv = Server(_archive(), ranges=False)
    _size, ok = A.supports_ranges(srv, "u")
    assert not ok
    f = A.RangeFile(srv, "u", len(srv.blob))
    try:
        f.read(10)
        raise AssertionError("a 200 answer was taken as a range")
    except IOError:
        pass


def test_sponsors_keep_the_lead_and_join_onto_studies():
    sp, _ = A.slice_table(["id|nct_id|agency_class|lead_or_collaborator|name", "1|N1|INDUSTRY|lead|Acme",
                           "2|N1|OTHER|collaborator|Uni"], {"N1"}, A.SPONSOR_COLUMNS, lead_only=True)
    out = A.join([{"nct_id": "N1", "overall_status": "COMPLETED"}, {"nct_id": "N2"}], sp)
    assert out[0]["lead_sponsor_name"] == "Acme" and out[0]["lead_sponsor_class"] == "INDUSTRY" and out[1]["lead_sponsor_name"] == ""
    try:
        A.slice_table(["a|b", "1|2"], {"N1"}, A.STUDY_COLUMNS)
        raise AssertionError("a table without nct_id was accepted")
    except ValueError:
        pass


def test_the_sign_in_form_is_found_with_its_hidden_fields():
    html = ('<form action="/search"><input name="q" type="text"></form>'
            '<form class="x" action="/users/sign_in" method="post"><input type="hidden" name="authenticity_token" value="T0K">'
            '<input type="email" name="user[email]"><input type="password" name="user[password]">'
            '<input type="checkbox" name="user[remember_me]" value="1"><input type="submit" value="Log in"></form>')
    action, fields, user, pw = A.login_form(html)
    assert action == "/users/sign_in" and fields == {"authenticity_token": "T0K"}
    assert user == "user[email]" and pw == "user[password]"
    assert A.login_form('<form action="/q"><input name="q"></form>') is None


class Expiring(Server):
    """A signed link that dies after `life` range requests; a new one comes from resign()."""

    def __init__(self, blob, life):
        super().__init__(blob)
        self.life, self.used, self.token = life, 0, 0

    def get(self, url, headers=None):
        if not url.endswith(f"t{self.token}"):
            return R(403)
        self.used += 1
        if self.used > self.life:
            self.token += 1
            self.used = 0
            return R(403)
        return super().get(url, headers)


def test_an_expired_signed_link_is_renewed_mid_read_and_the_table_is_complete():
    blob = _archive()
    srv = Expiring(blob, life=1)                          # every link dies after one request
    f = A.RangeFile(srv, "u?t0", len(blob), chunk=32 * 1024, resign=lambda: f"u?t{srv.token}")
    with zipfile.ZipFile(f) as z:
        with z.open(A.member(z.namelist(), "studies.txt")) as m:
            rows, _ = A.slice_table(io.TextIOWrapper(m, encoding="utf-8"), {f"NCT{i:08d}" for i in range(3000)}, A.STUDY_COLUMNS)
    assert len(rows) == 3000 and f.resigned >= 2
    dead = A.RangeFile(Expiring(blob, life=1), "u?t9", len(blob), chunk=32 * 1024, resign=lambda: "u?t9")
    try:
        dead.read(10)
        raise AssertionError("a link that never renews was read")
    except IOError:
        pass


def test_the_apis_monthly_list_becomes_dated_entries():
    got = A.api_archive([{"id": 4299, "type": "flat", "created_at": "2026-09-01T06:11:03Z", "size_bytes": 25},
                         {"id": 7, "created_at": "bad"}, {"id": 4255, "created_at": "2026-08-03T06:09:47Z", "size_bytes": 24}])
    assert got == [(date(2026, 8, 3), "api:4255", 24), (date(2026, 9, 1), "api:4299", 25)]
