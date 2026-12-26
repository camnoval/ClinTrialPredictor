"""D-210: the six rules are frozen (their digest is in docs/Handoff.md), Holm is right, the confirmation runs once,
and the book honours the volume cap."""
from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from trial_pos.services import financing_paths as F
from trial_pos.services import financing_rules as FR

ROOT = Path(__file__).resolve().parent.parent


def test_the_rules_are_the_ones_logged():
    m = re.search(r"D-210 rules SHA-256:\s+([0-9a-f]{64})", (ROOT / "docs" / "Handoff.md").read_text(encoding="utf-8"))
    assert m, "docs/Handoff.md must record the D-210 rules' digest"
    assert FR.digest() == m.group(1), "services/financing_rules.py changed after D-210 logged it: that is a new decision"
    assert [r.name for r in FR.RULES] == ["R1", "R2", "R3", "R4", "R5", "R6"]


def test_holm_steps_down():
    assert FR.holm({"a": 0.001, "b": 0.006, "c": 0.02}, 0.025) == {"a": True, "b": True, "c": True}
    assert FR.holm({"a": 0.001, "b": 0.02, "c": 0.003}, 0.025) == {"a": True, "c": True, "b": True}
    assert FR.holm({"a": 0.005, "b": 0.013, "c": 0.5}, 0.025) == {"a": True, "b": False, "c": False}   # 0.013 > 0.025 / 2


def test_the_book_caps_positions_at_the_volume_share_and_skips_tiny_ones():
    cal = [date(2023, 1, 2) + timedelta(days=i) for i in range(40)]
    t = dict(start=0, stock=np.array([10.0, 9.0]), bench=np.array([100.0, 100.0]), sign=-1, vanished=False)
    full = F.book([t], cal, slots=10, borrow=0.0, round_trip=0.0, equity0=100_000.0)
    capped = F.book([dict(t, cap=2_500.0)], cal, slots=10, borrow=0.0, round_trip=0.0, equity0=100_000.0)
    tiny = F.book([dict(t, cap=1_000.0)], cal, slots=10, borrow=0.0, round_trip=0.0, equity0=100_000.0, min_position=2_000.0)
    assert full.annual > capped.annual > 0 and tiny.taken == 0 and tiny.skipped == 1
    assert F.deployed([dict(t, cap=2_500.0, stock=np.ones(11))], cal, 10, 100_000.0) == 2_500.0 * 11 / 40


def test_reverse_splits_and_lockup_entries():
    ds = [date(2019, 1, 2) + timedelta(days=i) for i in range(400) if (date(2019, 1, 2) + timedelta(days=i)).weekday() < 5]
    adj = {d: 1.0 for d in ds}
    bars = {d: (np.nan, adj[d], 1.0 if i < 100 else 10.0, 1e5) for i, d in enumerate(ds)}
    p = F.build(bars, {d: 100.0 for d in ds}, ds[-1])
    assert F.reverse_splits(p) == [100]
    real = F.build({d: (np.nan, 1.0 if i < 100 else 10.0, 1.0 if i < 100 else 10.0, 1e5) for i, d in enumerate(ds)},
                   {d: 100.0 for d in ds}, ds[-1])
    assert F.reverse_splits(real) == []                                # a real tenfold rise is no split
    j = F.lockup_entry(p, ds[0])
    assert (p.days[j + 5] - ds[0]).days >= 180 and (p.days[j + 4] - ds[0]).days < 180


def test_the_confirmation_runs_once():
    for q in (ROOT / "audit", ROOT / "scripts"):
        if str(q) not in sys.path:
            sys.path.insert(0, str(q))
    import tempfile
    import confirm_financing as CF
    live = Path(tempfile.mkdtemp())
    (live / CF.MARKER).write_text("{}", encoding="utf-8")
    argv = sys.argv
    try:
        sys.argv = ["c", "--events", "x", "--mapped", "x", "--census", "x", "--out-dir", str(live / "o"), "--live-dir", str(live)]
        assert CF.main() == 2                                          # refused: it has run
    finally:
        sys.argv = argv


def test_the_book_stops_at_ruin_and_jumps_are_flagged():
    cal = [date(2023, 1, 2) + timedelta(days=i) for i in range(30)]
    squeeze = dict(start=0, stock=np.array([1.0, 30.0, 30.0]), bench=np.array([100.0] * 3), sign=-1, vanished=False)
    bk = F.book([squeeze], cal, slots=1, borrow=0.0, round_trip=0.0)
    assert bk.ruined and bk.annual == -1.0 and bk.max_dd == -1.0           # never below zero
    ds = [date(2025, 1, 2) + timedelta(days=i) for i in range(10)]
    cl = [1.0] * 5 + [25.0] * 5                                            # adjusted AND actual jump together
    p = F.build({d: (np.nan, c, c, 1e5) for d, c in zip(ds, cl)}, {d: 100.0 for d in ds}, ds[-1])
    assert not F.split_flag(p, 0, 9) and F.jumps(p, 0, 9) == [5]
    assert F.jumps(F.build({d: (np.nan, 1.0 + 0.1 * i, 1.0, 1e5) for i, d in enumerate(ds)}, {d: 100.0 for d in ds}, ds[-1]), 0, 9) == []


def test_hedge_weights_recover_beta_from_weekly_prices_and_shrink():
    from trial_pos.services import hedges as H
    rng = np.random.default_rng(4)
    days = [date(2024, 1, 1) + timedelta(days=i) for i in range(500)]
    days = [d for d in days if d.weekday() < 5]
    x = np.cumprod(1 + rng.normal(0, 0.01, len(days)))
    v = np.cumprod(1 + rng.normal(0, 0.01, len(days)))
    s = np.cumprod(1 + 2.0 * (np.r_[0, x[1:] / x[:-1] - 1]) + rng.normal(0, 0.002, len(days)))
    xb, iv = dict(zip(days, x)), dict(zip(days, v))
    w = H.weights(days, s, xb, iv, days[-1])
    assert abs(w["H1"][0] - 1.5) < 0.15 and w["H0"] == (1.0, 0.0)              # beta 2 shrunk half way to 1
    assert abs(w["H2"][0] - 1.5) < 0.2 and w["H2"][1] < 0.15                    # no micro-cap exposure planted
    assert H.weights(days[:40], s[:40], xb, iv, days[39]) == {"H0": (1.0, 0.0), "H1": (1.0, 0.0), "H2": (1.0, 0.0)}   # too few weeks
    late = H.weights(days, s, xb, {d: c * (1 + 50 * (d > days[-30])) for d, c in iv.items()}, days[-60])
    assert late == H.weights(days, s, xb, iv, days[-60])                       # nothing after day 0 is read
    assert H.choose({"H0": {"mean": 0.10, "sd": 0.40}, "H1": {"mean": 0.09, "sd": 0.30}, "H2": {"mean": 0.05, "sd": 0.20}}, 0.02) == "H1"


def test_ibkr_borrow_file_and_the_execution_guard():
    from trial_pos.services import borrow as B
    b = B.parse(["#BOF|2026.12.24", "#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|", "ACME|USD|A|1|x|-55|58.5|12000|",
                 "HTB|USD|H|2|x|-300|310.2|5000|", "BIG|USD|B|3|x|3|0.25|>10000000|", "BAD|USD|B|4|x|3|NaN||", "#EOF|4"])
    assert b["BIG"].available == 10_000_000 and b["ACME"].fee == 58.5 and b["BAD"].fee is None
    assert B.executable(b["ACME"], 1000) == (True, "")
    assert not B.executable(b["ACME"], 20000)[0] and not B.executable(b["HTB"], 10)[0] and not B.executable(None, 10)[0]
    try:
        B.parse(["no header"])
        raise AssertionError("a file without its header was read")
    except ValueError:
        pass


def test_the_stated_symbol_is_the_companys_own_listed_stock():
    from trial_pos.services import stated_symbol as S
    assert S.own_symbol('<p>Our common stock is listed on The NASDAQ Capital Market under the symbol &#8220;ACME.&#8221;</p>') == "ACME"
    assert S.own_symbol('We have applied to list our common stock on the Nasdaq Global Market under the symbol "NEWC".') is None
    assert S.own_symbol('Our ADSs are quoted on the OTCQB under the symbol "XYZY"; our warrants trade as XYZYW.') == "XYZY"
    assert S.own_symbol("Nothing about a listing here.") is None


def test_history_prices_take_the_cached_copy_that_covers_the_filing_and_offline_asks_nobody():
    import json as _json
    import tempfile
    for q in (ROOT / "audit", ROOT / "scripts"):
        if str(q) not in sys.path:
            sys.path.insert(0, str(q))
    import history_powered as HP
    d = Path(tempfile.mkdtemp())

    def chart(start, name):
        ds = [start + timedelta(days=i) for i in range(0, 900)]
        ts = [int(__import__("datetime").datetime(x.year, x.month, x.day).timestamp()) for x in ds]
        return _json.dumps({"chart": {"result": [{"meta": {"gmtoffset": 0, "longName": name}, "timestamp": ts,
                            "indicators": {"quote": [{"close": [5.0] * len(ts), "open": [5.0] * len(ts), "volume": [1e5] * len(ts)}],
                                           "adjclose": [{"adjclose": [5.0] * len(ts)}]}}]}}).encode()
    (d / "new").mkdir()
    (d / "old").mkdir()
    (d / "new" / "ACME.json").write_bytes(chart(date(2015, 1, 5), "Acme Bio Inc"))
    (d / "old" / "ACME.json").write_bytes(chart(date(2010, 1, 4), "Acme Bio Inc"))
    caches = [("yahoo 2015-", "y", lambda s: d / "new" / f"{s}.json"), ("yahoo 2008-", "y", lambda s: d / "old" / f"{s}.json")]
    v = HP.Vendors(offline=True, caches=caches)
    bars, name, src = v.get("ACME", date(2012, 6, 1))
    assert src == "cache yahoo 2008-" and min(bars) < date(2011, 1, 1) and name == "Acme Bio Inc"      # not the 2015 copy
    assert v.get("ACME", date(2016, 6, 1))[2] == "cache yahoo 2015-"                                  # the 2010 copy ended in 2012
    assert v.get("NONE", date(2012, 6, 1)) == ({}, "", "not in the caches (offline)") and v.q is None   # nobody asked


def test_the_book_charges_each_days_own_fee_and_keeps_its_curve():
    cal = [date(2025, 1, 6) + timedelta(days=i) for i in range(10)]
    t = dict(start=0, stock=np.array([10.0, 10.0, 10.0]), bench=np.array([100.0] * 3), sign=-1, vanished=False)
    flat = F.book([dict(t)], cal, slots=1, borrow=0.0, round_trip=0.0)
    priced = F.book([dict(t, fees=[0.0, 360.0, 720.0], gaps=[0, 1, 1])], cal, slots=1, borrow=0.0, round_trip=0.0)
    assert flat.curve[-1] == 1.0 and len(priced.curve) == len(cal)
    assert abs(priced.curve[-1] - (1 - 0.01 - 0.02)) < 1e-12               # 360% for one day = 1%, 720% = 2% (over 360)


def test_the_stress_test_and_the_squeeze_rule():
    from trial_pos.services import squeeze as SQ
    from trial_pos.services import stress as ST
    calm = ST.simulate([0.1, 0.2, -0.1], 20, 5, 1 / 20, 0.0, 0.0, 300)
    harsh = ST.simulate([0.1, 0.2, -0.3], 20, 5, 1 / 5, 0.05, -9.0, 300)
    assert calm["ruin"] == 0.0 and calm["median_cagr"] > 0 and harsh["ruin"] > 0.5
    assert ST.simulate([0.1], 20, 5, 1 / 20, 0.0, 0.0, 50) == ST.simulate([0.1], 20, 5, 1 / 20, 0.0, 0.0, 50)   # the same seed
    d0 = date(2026, 3, 2)
    trials = [("N1", date(2026, 7, 1), "RECRUITING"), ("N2", date(2026, 4, 15), "ACTIVE_NOT_RECRUITING"), ("N3", date(2026, 1, 1), "Terminated")]
    assert SQ.near_readout(trials, d0) == ("N2", date(2026, 4, 15), "ACTIVE_NOT_RECRUITING")         # inside 90 back, 60 ahead
    assert SQ.near_readout(trials[:1], d0) is None and SQ.near_readout(trials[2:], d0) is None        # too far; stopped
    assert SQ.decide([0.2, 0.1, -0.8, 0.3] * 5, [0.2, 0.1, 0.3] * 5)[0] is True
    assert SQ.decide([0.2, 0.1, -0.8, 0.3] * 5, [0.0, -0.1, -0.7] * 5)[0] is False                    # the mean falls
