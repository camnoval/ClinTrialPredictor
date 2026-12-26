"""D-209/D-211 (2026-12-24): the live monitor for D-210's confirmed rule, R5 (services/edgar_live.py holds the rules). Run once
a trading day, best after 5:30 pm New York. Every run appends new signals to data\\live\\signals_log.csv with the time each was
FIRST SEEN, and R5's day-0 checks to data\\live\\sizing_log.csv; nothing is ever rewritten: the two files are the forward
test's record (and what audit\\publish_signals.py publishes).

R5: SHORT an original S-1/F-1 filer of the universe at the close of the first trading day after the filing date, only when
its prior 20-day return less XBI is above -12.68%; hedge long XBI of equal value; cover after 60 trading days. Size: equity /
10, never above 10% of the 20-day median dollar volume, none under $2,000. The 7-day rule over shelf filings is the
backtest's; a signal first seen after its entry day is MISSED.

D-212: each run reads Interactive Brokers' public short-stock file (borrow fee, shares to lend), keeps the day's copy in
data\\live\\borrow, and logs each signal's borrow in data\\live\borrow_log.csv (append-only). A signal is EXECUTABLE when the
shares are there and the fee is at most 100% a year (services/borrow.py); open shorts' fees are rechecked each day. When
audit\\hedge_study.py put a hedge live (data\\live\\hedge_D-212.json), its legs are printed; otherwise the hedge is XBI 1:1.

  .venv\\Scripts\\python.exe audit\\edgar_monitor.py --contact you@example.com [--backfill-days 10] [--equity 100000]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services import borrow as BW  # noqa: E402
from trial_pos.services import edgar_live as EL  # noqa: E402
from trial_pos.services import hedges as HG  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services import sec_events as SE  # noqa: E402
from trial_pos.services import squeeze as SQ  # noqa: E402

LIVE = ROOT / "data" / "live"
USER_AGENT = "trial_pos market-reaction research"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PAUSE = 0.3
PAGES = 4
R5 = next(r for r in FR.RULES if r.name == "R5")
SIZING_FIELDS = ("first_seen_utc", "accession", "cik", "ticker", "company", "yahoo_name", "name_check", "filing_date",
                 "entry_date", "exit_date", "prior20", "adv20", "last_close", "cap", "qualifies", "position", "shares",
                 "xbi_hedge", "why", "equity")


class Http:
    def __init__(self, contact: str):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"{USER_AGENT} {contact}", "Accept-Encoding": "gzip"})

    def get(self, url: str, missing=(404,)):
        """The body; None when the server answers one of `missing` (a daily index not yet published answers 403)."""
        why = "no answer"
        for wait in (0, 2, 8, 30):
            time.sleep(PAUSE + wait)
            try:
                r = self.s.get(url, timeout=30)
            except Exception as e:  # noqa: BLE001
                why = type(e).__name__
                continue
            if r.status_code == 200:
                return r.text
            if r.status_code in missing:
                return None
            why = f"HTTP {r.status_code}"
        raise IOError(f"{url}: {why} after every wait")


class LivePrices:
    """Yahoo's daily chart for a symbol, cached for the day (a new day fetches again): bars and the name Yahoo gives."""

    def __init__(self, cache_dir: Path):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": BROWSER, "Accept": "application/json"})
        self.dir = Path(cache_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def get(self, symbol: str, today: date) -> tuple:
        from trial_pos.services import market_prices as MP
        sym = MP.yahoo_symbol(symbol)
        path = self.dir / f"{''.join(c if c.isalnum() or c in '-_' else '_' for c in sym)}_{today}.json"
        if not path.exists():
            time.sleep(1.0)
            r = self.s.get(MP.YAHOO_URL.format(symbol=quote(sym, safe="")), params=MP.chart_params(today - timedelta(days=500), today),
                           timeout=60)
            if r.status_code != 200:
                return {}, ""
            path.write_bytes(r.content)
        body = path.read_bytes()
        try:
            name = (json.loads(body)["chart"]["result"][0].get("meta") or {})
            name = name.get("longName") or name.get("shortName") or ""
        except (ValueError, KeyError, TypeError, IndexError):
            name = ""
        return FPS.ohlcv_yahoo(body), name


BORROW_FIELDS = ("first_seen_utc", "accession", "ticker", "file_date", "fee", "available", "shares", "executable", "why")
FEE_WARN = 200.0


def ibkr_file(today: date) -> list:
    """Today's IBKR short-stock file as lines (kept in data\\live\\borrow; one download a day); [] when unreachable."""
    import ftplib
    d = LIVE / "borrow"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"usa_{today}.txt"
    if not path.exists():
        try:
            ftp = ftplib.FTP(BW.FTP_HOST, timeout=60)
            ftp.login(user=BW.FTP_USER, passwd="")
            buf = []
            ftp.retrbinary(f"RETR {BW.FTP_FILE}", buf.append)
            ftp.quit()
            path.write_bytes(b"".join(buf))
        except Exception as e:  # noqa: BLE001
            print(f"  note: IBKR's short-stock file is unreachable ({type(e).__name__}): borrow unknown, check by hand")
            return []
    return path.read_text(encoding="latin-1").splitlines()


def read_universe(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as h:
        return {int(r["cik"]): r for r in csv.DictReader(h) if (r.get("cik") or "").isdigit()}


def append_rows(path: Path, fields, rows) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=fields)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def squeeze_risk(ticker: str, filing: date, upcoming: list):
    """D-215: a trial of the company (data\\live\\predictions_upcoming.csv) completing in the squeeze window, or None."""
    trials = []
    for u in upcoming:
        if u.get("ticker") == ticker and u.get("primary_completion_date"):
            trials.append((u["nct_id"], date.fromisoformat(u["primary_completion_date"][:10]), u.get("overall_status", "")))
    return SQ.near_readout(trials, filing)


def check(row: dict, prices, today: date, equity: float) -> dict:
    """R5's day-0 checks for one SHORT or MISSED row (prices to the filing date only)."""
    from trial_pos.services import market_prices as MP
    out = dict(first_seen_utc=row["first_seen_utc"], accession=row["accession"], cik=row["cik"], ticker=row["ticker"],
               company=row["company"], filing_date=row["filing_date"], entry_date=row["entry_date"],
               exit_date=row["exit_date"], equity=equity)
    if not row["ticker"]:
        return dict(out, qualifies=False, why="no symbol known: check by hand")
    try:
        bars, yname = prices.get(row["ticker"], today)
        xbars, _x = prices.get("XBI", today)
    except Exception as e:  # noqa: BLE001
        return dict(out, qualifies=False, why=f"prices unavailable ({type(e).__name__}): check by hand")
    fd = date.fromisoformat(row["filing_date"])
    px = FPS.build(bars, {d: b[1] for d, b in xbars.items()}, today) if bars and xbars else None
    if px is None:
        return dict(out, qualifies=False, why="no prices for the symbol: check by hand")
    s = EL.sizing(px, fd, equity, FR.PRIOR_FLOOR, FR.SLOTS, FR.ADV_SHARE, FR.MIN_POSITION)
    ok_name = MP.same_company(yname, row["company"])
    out.update(yahoo_name=yname, name_check="ok" if ok_name else "MISMATCH", **{k: s[k] for k in ("prior20", "adv20", "last_close", "cap",
                                                                                                  "qualifies", "position", "shares", "why")})
    out["xbi_hedge"] = s["position"]
    if not ok_name:
        out["qualifies"], out["why"] = False, f"Yahoo calls {row['ticker']} '{yname}': not the filer, check the symbol"
    return out


def main(http_factory=Http, prices_factory=LivePrices, clock=None, borrow_lines=ibkr_file) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--contact", required=True)
    ap.add_argument("--universe", type=Path, default=LIVE / "live_universe.csv")
    ap.add_argument("--ledger", type=Path, default=LIVE / "signals_log.csv")
    ap.add_argument("--sizing", type=Path, default=LIVE / "sizing_log.csv")
    ap.add_argument("--equity", type=float, default=100_000.0)
    ap.add_argument("--backfill-days", type=int, default=0)
    ap.add_argument("--borrow-log", type=Path, default=LIVE / "borrow_log.csv")
    ap.add_argument("--hedge", type=Path, default=LIVE / "hedge_D-212.json")
    ap.add_argument("--upcoming", type=Path, default=LIVE / "predictions_upcoming.csv")
    ap.add_argument("--squeeze", type=Path, default=LIVE / "squeeze_D-215.json")
    args = ap.parse_args()
    if "@" not in args.contact:
        sys.exit("!! --contact: SEC asks for a contact email in the User-Agent.")
    if not args.universe.exists():
        sys.exit(f"!! {args.universe} not found: run audit\\financing_paths.py first (it writes the live universe).")
    uni = read_universe(args.universe)
    http = http_factory(args.contact)
    now = clock() if clock else datetime.now(timezone.utc)
    today = EL.ny_today(now)
    ledger = EL.read_ledger(args.ledger)
    seen = {r["accession"] for r in ledger}
    kept = EL.last_kept(ledger)
    print(f"monitor {now.isoformat(timespec='seconds')} (New York {today}): universe {len(uni)} companies; ledger {len(ledger)} rows")
    new, got = [], []
    try:
        if args.backfill_days:
            for k in range(args.backfill_days, 0, -1):
                d = today - timedelta(days=k)
                if not EL.is_trading(d):
                    continue
                body = http.get(EL.DAILY_INDEX.format(y=d.year, q=(d.month - 1) // 3 + 1, d=d), missing=(403, 404))
                if body is None:
                    print(f"  daily index {d}: not published (yet); the current feed covers recent days")
                    continue
                rows, _a = SE.parse_index(body.splitlines(), frozenset(EL.WATCH))
                new += EL.signals(EL.daily_filings(rows), uni, R5.hold, "D-210 R5", False, {}, seen, now,
                                  "daily index (backfilled)", today, kept)
                kept = EL.last_kept(ledger + new)
        for form in EL.WATCH:
            for page in range(PAGES):
                body = http.get(EL.FEED.format(form=form, start=100 * page))
                if not body:
                    break
                fs = [f for f in EL.parse_atom(body) if f.form == form]
                got += fs
                if len(fs) < 100:
                    break
        new += EL.signals(got, uni, R5.hold, "D-210 R5", False, {}, seen, now, "current feed", today, kept)
    except IOError as e:
        print(f"!! {e}. Signals found so far are written; rerun to continue.")
        EL.append_ledger(args.ledger, new)
        return 1
    EL.append_ledger(args.ledger, new)
    counts = {s: sum(r["signal"] == s for r in new) for s in ("SHORT", "MISSED", "DUPLICATE", "SHELF_SEEN")}
    print("new rows: " + "; ".join(f"{k} {v}" for k, v in counts.items()))
    prices = prices_factory(LIVE / "prices")
    lines = borrow_lines(today)
    try:
        book = BW.parse(lines) if lines else {}
    except ValueError:
        book = {}
        print("  note: IBKR's file was not readable: borrow unknown, check by hand")
    hedge = "H0"
    if args.hedge.exists():
        hedge = json.loads(args.hedge.read_text(encoding="utf-8")).get("hedge", "H0")
    upcoming = EL.read_ledger(args.upcoming)
    squeeze_on = args.squeeze.exists() and json.loads(args.squeeze.read_text(encoding="utf-8")).get("adopted", False)
    checks, borrows = [], []
    for r in new:
        if r["signal"] not in ("SHORT", "MISSED"):
            continue
        c = check(r, prices, today, args.equity)
        hit = squeeze_risk(r["ticker"], date.fromisoformat(r["filing_date"]), upcoming)
        if hit:
            note = f"squeeze risk: {hit[0]} completes {hit[1]} (a topline likely inside the hold)"
            if squeeze_on and c.get("qualifies"):
                c.update(qualifies=False, position=0.0, shares=0, why=note + "; the D-215 filter skips it")
            else:
                c["why"] = (c.get("why") + "; " if c.get("why") else "") + note + (" (the D-215 filter is not adopted: yours to weigh)" if not squeeze_on else "")
        checks.append(c)
        head = f"{r['ticker'] or '?'} (CIK {r['cik']}, {r['company']}), {r['form']} filed {r['filing_date']}"
        if r["signal"] == "MISSED":
            print(f"  MISSED {head}: its entry day {r['entry_date']} has passed (first seen now); logged, not traded")
        elif c.get("qualifies") and c.get("position"):
            from trial_pos.services import market_prices as MP
            b = book.get(MP.yahoo_symbol(r["ticker"]).replace("-", " ")) or book.get(MP.yahoo_symbol(r["ticker"]))
            ok, why = BW.executable(b, int(c["shares"])) if book else (False, "borrow unknown (no IBKR file): check by hand")
            borrows.append(dict(first_seen_utc=r["first_seen_utc"], accession=r["accession"], ticker=r["ticker"], file_date=today.isoformat(),
                                fee="" if not b or b.fee is None else b.fee, available="" if not b or b.available is None else b.available,
                                shares=c["shares"], executable=ok, why=why))
            legs = f"long ${c['position']:,.0f} of XBI"
            if hedge != "H0":
                bars, _n = prices.get(r["ticker"], today)
                xb, _x = prices.get("XBI", today)
                ib, _i = prices.get("IWC", today)
                px = FPS.build(bars, {d: v[1] for d, v in xb.items()}, today) if bars and xb else None
                if px is not None and ib:
                    w = HG.weights(px.days, px.close, {d: v[1] for d, v in xb.items()}, {d: v[1] for d, v in ib.items()},
                                   date.fromisoformat(r["filing_date"]))[hedge]
                    legs = f"long ${w[0] * c['position']:,.0f} of XBI" + (f" and ${w[1] * c['position']:,.0f} of IWC" if w[1] else "")
            fee = f"borrow {b.fee:.1f}% a year, {b.available:,} shares to lend" if b and b.fee is not None and b.available is not None else "borrow unknown"
            print(f"  R5 {'ENTER' if ok else 'SIGNAL, NOT EXECUTABLE'} {head}: short {c['shares']:,} shares (about ${c['position']:,.0f}) at the "
                  f"close on {r['entry_date']}, {legs} ({hedge}); cover both at the close on {r['exit_date']}. Prior 20 days less XBI "
                  f"{c['prior20'] * 100:+.1f}%; median dollar volume ${c['adv20']:,.0f}; {fee}" + (f". NOT EXECUTABLE: {why}" if not ok else "")
                  + (f". NOTE: {c['why']}" if c.get("why") else ""))
        else:
            print(f"  R5 SKIP {head}: {c.get('why')}")
    append_rows(args.sizing, SIZING_FIELDS, checks)
    append_rows(args.borrow_log, BORROW_FIELDS, borrows)
    led = EL.read_ledger(args.ledger)
    if book:
        from trial_pos.services import market_prices as MP
        for r in led:
            if r["signal"] == "SHORT" and r["entry_date"] and r["entry_date"] <= today.isoformat() < r["exit_date"]:
                b = book.get(MP.yahoo_symbol(r["ticker"]))
                if b is None or (b.fee or 0) > FEE_WARN:
                    print(f"  OPEN {r['ticker']}: borrow fee today {'unknown (not lendable)' if b is None else f'{b.fee:.0f}%'}: a fee spike "
                          f"(over {FEE_WARN:.0f}%) eats the edge; the rule holds to {r['exit_date']}, the cost is yours to weigh")
    due = [r for r in led if r["signal"] == "SHORT" and r["entry_date"] == today.isoformat()]
    out = [r for r in led if r["signal"] == "SHORT" and r["exit_date"] == today.isoformat()]
    print(f"today ({today}): R5 signals entering {len(due)}, exiting {len(out)} (sizes in {args.sizing.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
