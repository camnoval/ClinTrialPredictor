"""D-208: registry-change events (services/registry_events.py): each rule on what it must catch and what it must leave."""
from __future__ import annotations

from datetime import date

from trial_pos.services import aact_slices as A
from trial_pos.services import registry_events as RE


def row(**kw):
    base = dict(nct_id="N1", overall_status="RECRUITING", primary_completion_date="2020-06-30",
                primary_completion_date_type="ANTICIPATED", enrollment="100", enrollment_type="ANTICIPATED",
                lead_sponsor_name="Acme", last_update_posted_date="2019-01-10", brief_title="A Study", phase="PHASE2")
    base.update(kw)
    return base


def rec(sl, **kw):
    return RE.record(row(**kw), sl)


def kinds(a, b, same=True):
    ev, why = RE.update_events("N1", a, b, same)
    return sorted(e.kind for e in ev), why, ev


def test_dates_statuses_and_phases_read_both_layouts():
    assert RE.pdate("2019-08-31") == date(2019, 8, 31)
    assert RE.pdate("August 2019") == date(2019, 8, 31) and RE.pdate("February 2020") == date(2020, 2, 29)
    assert RE.pdate("March 3, 2018") == date(2018, 3, 3) and RE.pdate("soon") is None and RE.pdate("") is None
    assert RE.norm_status("Active, not recruiting") == RE.norm_status("ACTIVE_NOT_RECRUITING") == "ACTIVE_NOT_RECRUITING"
    assert RE.norm_type("Estimated") == RE.norm_type("Anticipated") == RE.ANTICIPATED and RE.norm_type("Actual") == RE.ACTUAL
    assert RE.norm_phase("Phase 1/Phase 2") == "PHASE1/PHASE2" and RE.norm_phase("N/A") == "NA"


def test_the_update_date_falls_back_to_the_old_column_and_says_so():
    a = RE.record(row(last_update_posted_date="", last_changed_date="2017-05-02"), date(2017, 6, 1))
    b = RE.record(row(), date(2019, 2, 1))
    assert (a.updated, a.updated_by) == (date(2017, 5, 2), RE.CHANGED) and b.updated_by == RE.POSTED
    assert RE.record(row(last_update_posted_date=""), date(2019, 2, 1)).updated is None


def test_slips_are_late_when_due_soon_and_big_when_six_months():
    a = rec(date(2019, 1, 1), last_update_posted_date="2018-12-01")
    late = rec(date(2020, 5, 1), primary_completion_date="2020-12-31", last_update_posted_date="2020-04-20")
    k, why, ev = kinds(a, late)
    assert why == "dated" and k == ["LATE_SLIP", "SLIP", "SLIP_6M"] and all(e.day0 == date(2020, 4, 20) for e in ev)
    early_notice = rec(date(2019, 3, 1), primary_completion_date="2020-09-30", last_update_posted_date="2019-02-20")
    assert kinds(a, early_notice)[0] == ["SLIP"]                         # due 16 months after the update: not late, 3 months
    tiny = rec(date(2019, 3, 1), primary_completion_date="2020-07-15", last_update_posted_date="2019-02-20")
    assert kinds(a, tiny)[0] == []                                      # under a month: a format effect
    assert kinds(a, rec(date(2019, 3, 1), primary_completion_date="2020-01-31", last_update_posted_date="2019-02-20"))[0] == ["PULLED_EARLIER"]


def test_status_changes_completion_enrolment_and_edits():
    a = rec(date(2019, 1, 1), last_update_posted_date="2018-12-01")
    k, _w, ev = kinds(a, rec(date(2019, 3, 1), overall_status="Terminated", why_stopped="futility", last_update_posted_date="2019-02-02"))
    assert "STOPPED" in k and "futility" in ev[0].detail
    assert kinds(a, rec(date(2019, 3, 1), overall_status="Active, not recruiting", last_update_posted_date="2019-02-02"))[0] == ["ANR"]
    assert kinds(a, rec(date(2019, 3, 1), overall_status="Recruiting", last_update_posted_date="2019-02-02"))[1] == "no material change"
    done = rec(date(2020, 8, 1), primary_completion_type="", primary_completion_date_type="Actual", primary_completion_date="2020-06-30",
               last_update_posted_date="2020-07-15")
    assert kinds(a, done)[0] == ["COMPLETION_ACTUAL"]
    assert kinds(a, rec(date(2019, 3, 1), enrollment="80", last_update_posted_date="2019-02-02"))[0] == ["ENROLL_CUT"]
    assert kinds(a, rec(date(2019, 3, 1), enrollment="95", last_update_posted_date="2019-02-02"))[0] == []
    assert kinds(a, rec(date(2019, 3, 1), enrollment="130", last_update_posted_date="2019-02-02"))[0] == ["ENROLL_RAISE"]
    actual_count = rec(date(2019, 3, 1), enrollment="60", enrollment_type="Actual", last_update_posted_date="2019-02-02")
    assert "ENROLL_CUT" not in kinds(a, actual_count)[0]                # a count at completion is not a target cut
    big = rec(date(2019, 3, 1), overall_status="Active, not recruiting", enrollment="60", brief_title="Another",
              last_update_posted_date="2019-02-02")
    assert "BIG_EDIT" in kinds(a, big)[0]
    assert kinds(a, rec(date(2019, 3, 1), lead_sponsor_name="Bigco", last_update_posted_date="2019-02-02"), same=False)[0] == ["SPONSOR_CHANGE"]


def test_undated_changes_are_not_events_and_results_are_dated_by_their_posting():
    a = rec(date(2019, 1, 1), last_update_posted_date="2018-12-01")
    assert kinds(a, rec(date(2019, 3, 1), overall_status="Terminated", last_update_posted_date=""))[1] == "undated"
    assert kinds(a, rec(date(2019, 3, 1), overall_status="Terminated", last_update_posted_date="2018-12-01"))[1] == \
        "changed without a newer update date"
    assert kinds(a, rec(date(2019, 3, 1), overall_status="Terminated", last_update_posted_date="2019-04-01"))[1] == \
        "changed without a newer update date"                           # an update after its own slice is not believed
    k, why, ev = kinds(a, rec(date(2019, 3, 1), results_first_posted_date="2019-02-11", last_update_posted_date="2018-12-01"))
    assert k == ["RESULTS_POSTED"] and ev[0].day0 == date(2019, 2, 11) and why == "results only"


def test_stale_records_near_their_due_date_and_only_those():
    recs = [rec(date(2019, 1, 1), primary_completion_date="2019-08-31", last_update_posted_date="2018-12-01"),
            rec(date(2019, 7, 1), primary_completion_date="2019-08-31", last_update_posted_date="2018-12-01")]
    ev = RE.stale_events("N1", recs)
    assert [e.kind for e in ev] == ["STALE"] and ev[0].day0 == date(2019, 6, 2)
    merged = RE.stale_events("N1", recs[:1], [date(2019, 7, 1)])        # one merged record seen until July
    assert [e.day0 for e in merged] == [date(2019, 6, 2)]
    far = [rec(date(2019, 1, 1), primary_completion_date="2021-08-31", last_update_posted_date="2018-12-01"),
           rec(date(2019, 7, 1), primary_completion_date="2021-08-31", last_update_posted_date="2018-12-01")]
    assert RE.stale_events("N1", far) == []
    unseen = [rec(date(2019, 1, 1), primary_completion_date="2019-08-31", last_update_posted_date="2018-12-01")]
    assert RE.stale_events("N1", unseen) == []                          # no slice shows it still unchanged on day s
    updated = recs[:1] + [rec(date(2019, 5, 1), primary_completion_date="2019-08-31", last_update_posted_date="2019-04-20"),
                          rec(date(2019, 7, 1), primary_completion_date="2019-08-31", last_update_posted_date="2019-04-20")]
    assert RE.stale_events("N1", updated) == []


def test_a_trial_history_and_the_as_of_record():
    recs = [rec(date(2019, 1, 1), last_update_posted_date="2018-12-01"),
            rec(date(2019, 3, 1), overall_status="Terminated", last_update_posted_date="2019-02-02")]
    ev, why = RE.trial_events("N1", recs, lambda a, b: a == b)
    assert [e.kind for e in ev] == ["STOPPED"] and why == {"dated": 1}
    assert RE.as_of(recs, date(2019, 2, 1)) == recs[0] and RE.as_of(recs, date(2018, 1, 1)) is None
    assert RE.same_content(recs[0], rec(date(2019, 2, 1), last_update_posted_date="2018-12-01"))
    assert RE.title_key("A  study") == RE.title_key("a study") != RE.title_key("another")


def test_the_bridge_compares_one_update_only():
    d = date
    pairs = [(d(2018, 1, 11), d(2017, 12, 1), d(2017, 12, 1), d(2017, 11, 30)),     # same update, posted equal
             (d(2018, 1, 11), d(2017, 12, 1), d(2017, 12, 3), d(2017, 12, 1)),      # posted 2 days later; submitted equal
             (d(2018, 1, 11), d(2017, 12, 1), d(2018, 2, 20), d(2018, 2, 19))]      # updated since: not comparable
    b = RE.bridge(pairs)
    assert b["n"] == 2 and b["posted_exact"] == 0.5 and b["posted_within3"] == 1.0 and b["submitted_exact"] == 0.5


def test_monthly_archives_and_the_header_recorded():
    links = [(date(2019, 1, 3), "a"), (date(2019, 2, 25), "late"), (date(2019, 3, 1), "b"), (date(2019, 3, 2), "c")]
    m = A.monthly(links, 2019, 2019)
    assert m[date(2019, 1, 1)] == (date(2019, 1, 3), "a") and m[date(2019, 3, 1)] == (date(2019, 3, 1), "b")
    assert date(2019, 2, 1) not in m                                    # 25 February is over 20 days into February
    _rows, info = A.slice_table(["nct_id|last_changed_date|x", "N1|2017-05-02|y"], {"N1"}, A.STUDY_COLUMNS)
    assert info["header"] == ["nct_id", "last_changed_date", "x"] and "last_changed_date" in info["found"]


def test_a_reused_slice_carries_the_new_columns_and_changes_compare_with_the_last_observed():
    mar = rec(date(2019, 3, 1), last_update_posted_date="2019-02-01")                       # monthly: enrolment 100 seen
    apr = RE.carry(RE.record(row(enrollment="", enrollment_type="", last_update_posted_date="2019-03-20"),
                             date(2019, 4, 1), extra=False), mar)                        # reused quarterly: carried
    assert apr.extra is False and apr.enroll == 100 and RE.same_content(apr, mar._replace(updated=apr.updated, updated_by=apr.updated_by))
    may = rec(date(2019, 5, 1), enrollment="70", last_update_posted_date="2019-03-20")      # the cut, posted on 20 March
    ev, why = RE.trial_events("N1", [mar, apr, may], lambda a, b: True)
    assert [(e.kind, e.day0) for e in ev] == [("ENROLL_CUT", date(2019, 3, 20))]
    assert why == {"no material change": 1, "dated": 1}
    later = rec(date(2019, 5, 1), enrollment="70", last_update_posted_date="2019-04-25")     # another update after April
    ev, _w = RE.trial_events("N1", [mar, apr, later], lambda a, b: True)
    assert [(e.kind, e.day0) for e in ev] == [("ENROLL_CUT", date(2019, 4, 25))]            # the latest possible: never early
    jun = rec(date(2019, 6, 1), overall_status="Terminated", last_update_posted_date="2019-03-20")
    assert RE.update_events("N1", apr, jun, True, mar)[1] == "changed without a newer update date"   # status: record to record
    assert RE.carry(mar, None).extra is False
    big = rec(date(2019, 5, 1), overall_status="Active, not recruiting", enrollment="70", brief_title="New",
              last_update_posted_date="2019-04-25")
    kinds_ = [e.kind for e in RE.trial_events("N1", [mar, apr, big], lambda a, b: True)[0]]
    assert "BIG_EDIT" not in kinds_ and "ANR" in kinds_                  # an edit's size only between two observed slices


def test_held_quarterly_slices_are_copied_not_fetched_when_they_date_updates():
    import csv as _csv
    import gzip as _gzip
    import json as _json
    import sys as _sys
    import tempfile
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for p in (root / "audit", root / "scripts"):
        if str(p) not in _sys.path:
            _sys.path.insert(0, str(p))
    import fetch_aact_slices as FA
    q, out = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())

    def put(name, cols):
        with _gzip.open(q / name, "wt", newline="", encoding="utf-8") as h:
            _csv.writer(h).writerows([cols, ["N1"] + ["x"] * (len(cols) - 1)])
    good = ["nct_id", "overall_status", "primary_completion_date_type", "last_update_posted_date"]
    put("20180401.csv.gz", good)
    put("20170403.csv.gz", ["nct_id", "overall_status", "primary_completion_date_type"])     # no update date: fetch it
    (out / "20180701.csv.gz").write_bytes(b"already here")
    put("20180701.csv.gz", good)
    chosen = {date(2018, 4, 1): (date(2018, 4, 1), "api:1"), date(2017, 4, 1): (date(2017, 4, 3), "api:2"),
              date(2018, 7, 1): (date(2018, 7, 1), "api:3"), date(2018, 5, 1): (date(2018, 5, 1), "api:4")}
    assert FA.reuse_slices(chosen, out, q) == ["2018-04-01"]
    assert (out / "20180401.csv.gz").read_bytes() == (q / "20180401.csv.gz").read_bytes()
    assert not (out / "20170403.csv.gz").exists() and (out / "20180701.csv.gz").read_bytes() == b"already here"
    line = _json.loads((out / "manifest.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert line["reused_from"].endswith("20180401.csv.gz") and line["header"] == good
    assert A.reusable(good) and not A.reusable(good[:3])
