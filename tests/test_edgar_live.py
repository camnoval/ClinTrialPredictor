"""D-209: the live monitor (services/edgar_live.py, audit/edgar_monitor.py): calendar, feed, signals, the ledger."""
from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

from trial_pos.services import edgar_live as EL

FEED = """<?xml version="1.0" encoding="ISO-8859-1" ?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Latest Filings</title>
<entry><title>S-1 - Acme Bio Inc (0000001111) (Filer)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/1111/000000111126000001/0000001111-26-000001-index.htm"/>
<summary type="html"> &lt;b&gt;Filed:&lt;/b&gt; 2026-12-23 &lt;b&gt;AccNo:&lt;/b&gt; 0000001111-26-000001 &lt;b&gt;Size:&lt;/b&gt; 2 MB</summary>
<updated>2026-12-23T16:31:04-05:00</updated><category scheme="https://www.sec.gov/" label="form type" term="S-1"/>
<id>urn:tag:sec.gov,2008:accession-number=0000001111-26-000001</id></entry>
<entry><title>S-1 - Other Co (0000002222) (Filer)</title>
<summary type="html"> &lt;b&gt;Filed:&lt;/b&gt; 2026-12-23 &lt;b&gt;AccNo:&lt;/b&gt; 0000002222-26-000001</summary>
<updated>2026-12-23T10:00:00-05:00</updated><category term="S-1"/><id>urn:tag:sec.gov,2008:accession-number=0000002222-26-000001</id></entry>
<entry><title>broken entry</title></entry>
</feed>"""
CLOCK = lambda: datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)          # noqa: E731  (6 pm in New York)


NOBORROW = lambda today: []                                                  # noqa: E731  (never the network in a test


class NoPrices:
    def __init__(self, cache_dir):
        pass

    def get(self, symbol, today):
        return {}, ""


PRICING = FEED.replace("S-1 - Acme", "424B4 - Acme").replace('term="S-1"', 'term="424B4"').replace("26-000001", "26-000009")


def test_the_nyse_calendar():
    h = EL.holidays(2026)
    assert {date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25), date(2026, 6, 19),
            date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)} == h
    assert date(2027, 12, 31) not in EL.holidays(2027) and date(2022, 1, 1) not in EL.holidays(2021)   # Saturday New Year
    assert EL.next_trading(date(2026, 12, 24)) == date(2026, 12, 28) and EL.next_trading(date(2026, 4, 2)) == date(2026, 4, 6)
    assert EL.next_trading(date(2026, 12, 28), 20) == date(2027, 1, 27)


def test_the_feed_gives_form_company_cik_filing_date_and_accession():
    fs = EL.parse_atom(FEED)
    assert [(f.form, f.cik, f.filing_date, f.accession) for f in fs] == [
        ("S-1", 1111, date(2026, 12, 23), "0000001111-26-000001"), ("S-1", 2222, date(2026, 12, 23), "0000002222-26-000001")]
    assert fs[0].company == "Acme Bio Inc" and fs[0].accepted.startswith("2026-12-23T16:31")


def test_signals_for_the_universe_only_once_and_covers_only_open_shorts():
    uni = {1111: {"ticker": "ACME"}}
    now = datetime(2026, 12, 23, 22, 0, tzinfo=timezone.utc)
    seen = set()
    rows = EL.signals(EL.parse_atom(FEED), uni, 20, "draft-R1", True, {}, seen, now, "current feed")
    assert [(r["signal"], r["ticker"], r["entry_date"], r["exit_date"]) for r in rows] == [("SHORT", "ACME", "2026-12-24", "2027-01-26")]
    assert EL.signals(EL.parse_atom(FEED), uni, 20, "draft-R1", True, {}, seen, now, "current feed") == []   # once
    assert EL.signals(EL.parse_atom(PRICING), uni, 20, "r", True, {}, set(), now, "x") == []               # no open short
    cov = EL.signals(EL.parse_atom(PRICING), uni, 20, "r", True, {1111: date(2026, 12, 1)}, set(), now, "x")
    assert [(r["signal"], r["exit_date"]) for r in cov] == [("COVER", "2026-12-24")]
    assert EL.signals(EL.parse_atom(PRICING), uni, 20, "r", False, {1111: date(2026, 12, 1)}, set(), now, "x") == []


def test_the_ledger_only_grows_and_knows_its_open_shorts():
    p = Path(tempfile.mkdtemp()) / "live" / "signals_log.csv"
    now = datetime(2026, 12, 23, 22, 0, tzinfo=timezone.utc)
    a = EL.signals(EL.parse_atom(FEED), {1111: {}, 2222: {}}, 20, "r", False, {}, set(), now, "feed")
    assert EL.append_ledger(p, a[:1]) == 1 and EL.append_ledger(p, a[1:]) == 1 and EL.append_ledger(p, []) == 0
    rows = EL.read_ledger(p)
    assert [r["cik"] for r in rows] == ["1111", "2222"] and p.read_text(encoding="utf-8").count("first_seen_utc") == 1
    assert set(EL.open_shorts(rows, date(2026, 12, 30))) == {1111, 2222} and EL.open_shorts(rows, date(2027, 2, 1)) == {}
    rows.append(dict(rows[0], signal="COVER"))
    assert set(EL.open_shorts(rows, date(2026, 12, 30))) == {2222}


def test_the_monitor_end_to_end_against_a_fake_sec():
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import edgar_monitor as M
    d = Path(tempfile.mkdtemp())
    (d / "u.csv").write_text("cik,ticker,ticker_seen\n1111,ACME,2025\n", encoding="utf-8")

    class Fake:
        def __init__(self, contact):
            self.urls = []

        def get(self, url):
            self.urls.append(url)
            return FEED if "type=S-1&" in url else None
    argv = sys.argv
    try:
        sys.argv = ["m", "--contact", "x@y.z", "--universe", str(d / "u.csv"), "--ledger", str(d / "l.csv"), "--sizing", str(d / "s.csv")]
        assert M.main(Fake, NoPrices, CLOCK, NOBORROW) == 0 and M.main(Fake, NoPrices, CLOCK, NOBORROW) == 0
    finally:
        sys.argv = argv
    rows = EL.read_ledger(d / "l.csv")
    assert len(rows) == 1 and rows[0]["ticker"] == "ACME" and rows[0]["source"] == "current feed" and rows[0]["signal"] == "SHORT"
    s = EL.read_ledger(d / "s.csv")
    assert len(s) == 1 and s[0]["qualifies"] == "False" and "check by hand" in s[0]["why"]


def test_new_york_dates_and_an_unpublished_daily_index_is_skipped():
    assert EL.ny_today(datetime(2026, 12, 25, 0, 58, tzinfo=timezone.utc)) == date(2026, 12, 24)    # evening in New York
    assert EL.ny_today(datetime(2026, 7, 1, 3, 30, tzinfo=timezone.utc)) == date(2026, 6, 30)
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import edgar_monitor as M
    d = Path(tempfile.mkdtemp())
    (d / "u.csv").write_text("cik,ticker,ticker_seen\n1111,ACME,2025\n", encoding="utf-8")

    class Fake:
        def __init__(self, contact):
            pass

        def get(self, url, missing=(404,)):
            if "daily-index" in url:
                assert 403 in missing                                  # the monitor asks to skip unpublished days
                return None
            return FEED if "type=S-1&" in url else None
    argv = sys.argv
    try:
        sys.argv = ["m", "--contact", "x@y.z", "--universe", str(d / "u.csv"), "--ledger", str(d / "l.csv"), "--backfill-days", "5",
                    "--sizing", str(d / "s.csv")]
        assert M.main(Fake, NoPrices, CLOCK, NOBORROW) == 0
    finally:
        sys.argv = argv
    assert len(EL.read_ledger(d / "l.csv")) == 1


def test_the_live_dedupe_is_the_backtests_and_late_signals_are_missed():
    F = EL.Filing
    uni = {7: {"ticker": "X"}}
    now = datetime(2026, 3, 20, 23, 0, tzinfo=timezone.utc)
    fs = [F("S-3", "X", 7, "", date(2026, 3, 2), "a1"), F("S-1", "X", 7, "", date(2026, 3, 6), "a2"),     # 4 days after a shelf
          F("S-1", "X", 7, "", date(2026, 3, 11), "a3"), F("S-1", "X", 7, "", date(2026, 3, 18), "a4")]  # 9 days after the last kept
    rows = EL.signals(fs, uni, 60, "r", False, {}, set(), now, "feed", date(2026, 3, 20), {})
    assert [(r["accession"], r["signal"]) for r in rows] == [("a1", "SHELF_SEEN"), ("a2", "DUPLICATE"), ("a3", "MISSED"),
                                                             ("a4", "DUPLICATE")]
    late = EL.signals([F("S-1", "X", 7, "", date(2026, 3, 19), "b1")], uni, 60, "r", False, {}, set(), now, "feed",
                      date(2026, 3, 20), EL.last_kept(rows))
    assert late[0]["signal"] == "SHORT" and late[0]["entry_date"] == "2026-03-20"              # 8 days after a3: kept
    assert EL.last_kept(rows + late) == {7: date(2026, 3, 19)}


def test_r5_sizing_filters_on_the_prior_return_and_caps_by_volume():
    from datetime import timedelta
    from trial_pos.services import financing_paths as FPS
    ds = [date(2026, 1, 2) + timedelta(days=i) for i in range(60)]
    ds = [d for d in ds if d.weekday() < 5]
    up = FPS.build({d: (10.0, 10.0 + 0.01 * i, 10.0 + 0.01 * i, 50_000.0) for i, d in enumerate(ds)}, {d: 100.0 for d in ds}, ds[-1])
    s = EL.sizing(up, ds[-1], 100_000.0, -0.1268)
    assert s["qualifies"] and s["position"] == 5_000.0 and s["shares"] == int(5_000.0 / s["last_close"])   # 10% of $50k a day
    down = FPS.build({d: (10.0, 10.0 * 0.98 ** i, 10.0, 1e6) for i, d in enumerate(ds)}, {d: 100.0 for d in ds}, ds[-1])
    assert not EL.sizing(down, ds[-1], 100_000.0, -0.1268)["qualifies"]
    thin = FPS.build({d: (10.0, 10.0, 10.0, 10_000.0) for d in ds}, {d: 100.0 for d in ds}, ds[-1])
    t = EL.sizing(thin, ds[-1], 100_000.0, -0.1268)
    assert t["qualifies"] and t["position"] == 0.0 and "minimum" in t["why"]


def test_the_page_shows_every_signal_as_first_seen_and_results_from_closes():
    from datetime import timedelta
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import publish_signals as P
    ds = [date(2026, 1, 2) + timedelta(days=i) for i in range(200)]
    ds = [d for d in ds if EL.is_trading(d)]
    stock = {d: (10.0, 10.0 if d <= date(2026, 1, 6) else 8.0, 10.0, 1e5) for d in ds}     # falls 20% after entry

    class Px:
        def __init__(self, cache_dir):
            pass

        def get(self, symbol, today):
            return ({d: (100.0, 100.0, 100.0, 1e9) for d in ds} if symbol == "XBI" else stock), "Acme Bio Inc"
    d = Path(tempfile.mkdtemp())
    base = dict(first_seen_utc="2026-01-05T23:00:00+00:00", source="feed", form="S-1", company="Acme Bio Inc", ticker="ACME",
                accepted="", rule="D-210 R5")
    EL.append_ledger(d / "l.csv", [dict(base, accession="a1", cik=1, filing_date="2026-01-05", signal="SHORT", entry_date="2026-01-06",
                                        exit_date=EL.next_trading(date(2026, 1, 6), 60).isoformat()),
                                   dict(base, accession="a2", cik=2, filing_date="2026-02-02", signal="MISSED", entry_date="2026-02-03",
                                        exit_date="2026-05-01"),
                                   dict(base, accession="a3", cik=3, filing_date="2026-03-02", signal="SHORT", entry_date="2026-03-03",
                                        exit_date="2026-06-01"),
                                   dict(base, accession="a4", cik=4, filing_date="2026-03-09", signal="DUPLICATE", entry_date="", exit_date="")])
    with (d / "s.csv").open("w", newline="", encoding="utf-8") as h:
        h.write("accession,qualifies,why\na1,True,\na3,False,prior 20-day return at or under the floor\n")
    argv = sys.argv
    try:
        sys.argv = ["p", "--ledger", str(d / "l.csv"), "--sizing", str(d / "s.csv"), "--confirmation", str(d / "none.json"), "--out", str(d / "site")]
        assert P.main(Px, lambda: datetime(2026, 6, 30, 22, 0, tzinfo=timezone.utc)) == 0
    finally:
        sys.argv = argv
    page = (d / "site" / "index.html").read_text(encoding="utf-8")
    rows = list(__import__("csv").DictReader((d / "site" / "signals.csv").open(encoding="utf-8")))
    assert [r["status"] for r in sorted(rows, key=lambda r: r["filing_date"])] == [
        "closed", "missed (first seen after its entry day)", "skipped: prior 20-day return at or under the floor"]
    assert abs(float(rows[[r["filing_date"] for r in rows].index("2026-01-05")]["result"]) - 0.20) < 1e-9
    assert "not investment advice" in page and "DUPLICATE" not in page


def test_the_monitor_checks_the_borrow_and_logs_it():
    from datetime import timedelta
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import edgar_monitor as M
    ds = [date(2026, 9, 1) + timedelta(days=i) for i in range(120)]
    ds = [x for x in ds if EL.is_trading(x)]

    class Px:
        def __init__(self, cache_dir):
            pass

        def get(self, symbol, today):
            if symbol == "XBI":
                return {x: (100.0, 100.0, 100.0, 1e9) for x in ds}, "XBI"
            return {x: (10.0, 10.0, 10.0, 600_000.0) for x in ds}, "Acme Bio Inc"

    class Fake:
        def __init__(self, contact):
            pass

        def get(self, url, missing=(404,)):
            return FEED if "type=S-1&" in url else None
    for fee, want in (("58.5", "True"), ("310.0", "False")):
        d = Path(tempfile.mkdtemp())
        (d / "u.csv").write_text("cik,ticker,ticker_seen\n1111,ACME,2025\n", encoding="utf-8")
        lines = lambda today, fee=fee: ["#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|", f"ACME|USD|A|1|x|-1|{fee}|100000|"]  # noqa: E731
        argv = sys.argv
        try:
            sys.argv = ["m", "--contact", "x@y.z", "--universe", str(d / "u.csv"), "--ledger", str(d / "l.csv"), "--sizing", str(d / "s.csv"),
                        "--borrow-log", str(d / "b.csv"), "--hedge", str(d / "none.json")]
            assert M.main(Fake, Px, CLOCK, lines) == 0
        finally:
            sys.argv = argv
        b = EL.read_ledger(d / "b.csv")
        assert len(b) == 1 and b[0]["executable"] == want and b[0]["fee"] == fee and b[0]["shares"] == "1000"


def test_the_borrow_test_on_ib_fees_covers_judges_and_refuses():
    from datetime import timedelta
    root = Path(__file__).resolve().parent.parent
    for q in (root / "audit", root / "scripts"):
        if str(q) not in sys.path:
            sys.path.insert(0, str(q))
    import borrow_history as BH
    days = [date(2024, 1, 1) + timedelta(days=i) for i in range(900)]

    class Fees:
        def __init__(self, host, port, cid):
            pass

        def get(self, sym):
            if sym == "GONE":
                return {}, "IB knows no such stock (delisted?)"
            if sym == "OTHR":
                return {d: 10.0 for d in days}, "Totally Different Corp"
            return {d: (300.0 if sym == "HTB" else 36.0) for d in days}, f"{sym.title()} Bio Inc"
    d = Path(tempfile.mkdtemp())
    with (d / "t.csv").open("w", newline="", encoding="utf-8") as h:
        w = __import__("csv").writer(h)
        w.writerow(["look", "rule", "cik", "day0", "gross", "days", "why"])
        for i in range(35):
            w.writerow(["2022-25", "R5", 100 + i, (date(2024, 3, 1) + timedelta(days=7 * i)).isoformat(), "0.30", 60, "held"])
        w.writerow(["2022-25", "R5", 900, "2024-05-01", "0.10", 60, "held"])     # HTB: 300%, not executable
        w.writerow(["2022-25", "R5", 901, "2024-05-01", "0.90", 60, "held"])     # delisted: uncovered
        w.writerow(["2022-25", "R5", 902, "2024-05-01", "0.20", 60, "held"])     # another company's symbol
        w.writerow(["2022-25", "R1", 100, "2024-03-01", "0.30", 20, "held"])     # not R5: ignored
    with (d / "k.csv").open("w", newline="", encoding="utf-8") as h:
        h.write("cik,year,symbol,why,sec_name\n" + "".join(f"{100 + i},2024,AC{chr(65 + i % 26)}{chr(65 + i // 26)},,Ac{chr(65 + i % 26).lower()}{chr(65 + i // 26).lower()} Bio Inc\n" for i in range(35))
                + "900,2024,HTB,,Htb Bio Inc\n901,2024,GONE,,Gone Bio Inc\n902,2024,OTHR,,Othr Bio Inc\n")
    argv = sys.argv
    try:
        sys.argv = ["b", "--trades", str(d / "t.csv"), "--tickers", str(d / "k.csv"), "--out-dir", str(d / "o")]
        assert BH.main(Fees) == 0
    finally:
        sys.argv = argv
    out = __import__("json").loads((d / "o" / "borrow_history.json").read_text(encoding="utf-8"))
    assert out["trades"] == 38 and out["covered"] == 36 and out["executable"] == 35
    assert out["why"].get("IB's company is another (refused)") == 1 and any("delisted" in k for k in out["why"])
    cost = 36.0 / 100 / 360 * (EL.next_trading(EL.next_trading(date(2024, 3, 1)), 60) - EL.next_trading(date(2024, 3, 1))).days
    assert abs(out["net"] - (0.30 - 0.01 - cost)) < 0.002 and out["verdict"] == "HOLDS ON REAL FEES"


def test_upcoming_forecasts_are_selected_matched_and_fingerprinted_on_the_page():
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import publish_signals as P
    import upcoming_predictions as U
    d = Path(tempfile.mkdtemp())
    (d / "fw").mkdir()
    (d / "fw" / "forward_freeze.json").write_text('{"as_of": "2026-10-01", "predictions": {"sha256": "ab' + "0" * 62 + '", "rows": 3}}', encoding="utf-8")
    (d / "fw" / "forward_predictions.csv").write_text(
        "nct_id,tier,phase,primary_completion_date,primary_completion_date_type,overall_status,registration_only_prediction,training_phase_rate,score\n"
        "NCT1,primary completion still to come,PHASE2,2027-02-28,estimated,RECRUITING,0.71,0.52,0.19\n"
        "NCT2,primary completion still to come,PHASE3,2029-01-31,estimated,RECRUITING,0.80,0.72,0.08\n"           # too far ahead
        "NCT3,primary completion still to come,PHASE2,2027-01-31,estimated,RECRUITING,0.40,0.52,-0.12\n", encoding="utf-8")   # unlisted sponsor
    (d / "ent.csv").write_text("nct_id,lead_sponsor_name\nNCT1,Acme Bio Inc.\nNCT2,Acme Bio Inc.\nNCT3,University Hospital\n", encoding="utf-8")
    (d / "u.csv").write_text("cik,ticker,ticker_seen\n7,ACME,2026\n", encoding="utf-8")
    (d / "k.csv").write_text("cik,year,symbol,why,sec_name\n7,2026,ACME,,ACME BIO INC\n", encoding="utf-8")
    argv = sys.argv
    try:
        sys.argv = ["u", "--forward", str(d / "fw"), "--tickers", str(d / "k.csv"), "--entities", str(d / "ent.csv"), "--universe",
                    str(d / "u.csv"), "--out", str(d / "live" / "up.csv")]
        assert U.main(lambda: datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc)) == 0
    finally:
        sys.argv = argv
    up = EL.read_ledger(d / "live" / "up.csv")
    assert [(r["nct_id"], r["ticker"]) for r in up] == [("NCT1", "ACME")]
    html_ = P.predictions_section(up, {"as_of": "2026-10-01", "sha256": "ab" + "0" * 62})
    assert "71%" in html_ and "NOT trading signals" in html_ and "ab" + "0" * 62 in html_ and "NCT1" in html_


def test_ib_fee_history_is_a_fraction_and_a_cached_rerun_needs_no_connection():
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import borrow_history as BH
    d = Path(tempfile.mkdtemp())
    keep = BH.CACHE
    try:
        BH.CACHE = d
        (d / "ACXP.json").write_text('{"fees": {"2026-12-24": 0.301}, "name": "Acurx Pharmaceuticals"}', encoding="utf-8")
        src = BH.IBFees("127.0.0.1", 1, 1)                                  # nothing listens on port 1
        fees, name = src.get("ACXP")
        assert abs(fees[date(2026, 12, 24)] - 30.1) < 1e-9 and name == "Acurx Pharmaceuticals" and src.ib is None
    finally:
        BH.CACHE = keep


def test_the_monitor_flags_a_readout_inside_the_hold():
    root = Path(__file__).resolve().parent.parent
    if str(root / "audit") not in sys.path:
        sys.path.insert(0, str(root / "audit"))
    import edgar_monitor as M
    up = [dict(ticker="ACME", nct_id="NCT9", primary_completion_date="2027-01-15", overall_status="RECRUITING"),
          dict(ticker="OTHR", nct_id="NCT8", primary_completion_date="2027-01-15", overall_status="RECRUITING")]
    assert M.squeeze_risk("ACME", date(2026, 12, 23), up)[0] == "NCT9"
    assert M.squeeze_risk("ACME", date(2026, 6, 1), up) is None
