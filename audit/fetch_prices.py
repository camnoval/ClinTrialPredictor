#!/usr/bin/env python3
"""D-165 (2026-12-18): step 3 of the market reaction test (D-154), prices. For every matched event
(step 2's matches: v19's, or since D-169 the scorer's) and every hand-verified pair (D-164's second look): day 0 by D-164's rule,
the stock's and the benchmarks' daily adjusted closes from Yahoo, and D-165's three legs as
abnormal returns against XBI. No label is written to its output; labels are read only to print
coverage by label, as step 1 did.

The rule (D-154, fixed before any price was read): NOT GOOD if over 10% of the phase 2 or later
events (the matches, small and big combined) lack days -1 to +1; then step 4 does not run
(exit code 3).

D-166 (2026-12-18, after D-165 RESULT's coverage, no return read): a symbol renamed after the readout
is fetched under its new one (services/market_prices.RENAMED); a symbol Yahoo holds nothing for is
asked of two free second sources, each first checked against Yahoo on listed controls: Tiingo
(with the owner's free token; its company name must pass the reuse guard and its series must have
ended) and Stooq (no names, so its series must have ended: a reused symbol trades on).

  .venv\\Scripts\\python.exe audit\\fetch_prices.py --from <step 2 run folder> --out-dir <this run's folder>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
PRICES = ROOT / "data" / "market" / "prices"
PRICES_MANIFEST = ROOT / "data" / "market" / "prices.manifest.jsonl"
MATCHED_FILE = "market_reaction_matched.csv"
VERIFIED = ROOT / "docs" / "market_reaction" / "verified_pairs.csv"
RETURNS_FILE = "market_reaction_returns.csv"
HISTORY_TO = date(2026, 12, 15)     # fixed, so a rerun asks for the same range (the cache serves it)
MIN_INTERVAL = 1.0                  # at most one request a second
BACKOFF = (5, 15, 60, 120, 300)     # 429 or 5xx
TIMEOUT = 60
# Yahoo refuses the default python-requests agent (HTTP 429); a browser's is the common practice
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
MAX_LACKING_SHARE = 0.10            # D-154's step 3 rule
SECOND = {"tiingo": ROOT / "data" / "market" / "prices_tiingo", "stooq": ROOT / "data" / "market" / "prices_stooq"}
YAHOO = "yahoo"
LOOK_ALL, LOOK_VERIFIED = "matched", "hand-verified"
LATER, EARLY = "phase 2 or later", "phase 1 or none"
EARLY_PHASES = {"EARLY_PHASE1", "PHASE1", "NA", ""}
OK = "ok"
NO_TICKER, NO_DATA, OTHER_COMPANY, NOT_STOCK = "no ticker", "no price data (Yahoo nor a second source)", "symbol now another company's", "not a USD equity"
LACKS_DAYS, SPLIT = "lacks days -1 to +1", "split error (excluded)"
STATUSES = (OK, NO_TICKER, NO_DATA, OTHER_COMPANY, NOT_STOCK, LACKS_DAYS, SPLIT)
COLUMNS = ("look", "nct_id", "group", "phase", "cik", "ticker", "symbol", "route", "filed", "day0", "day0_basis",
           "day0_trading", "status", "source") + tuple(n for n, _a, _b in MP.LEGS) + (MP.HOLD, "announcement_vs_sp500")


def phase_group(phase: str) -> str:
    return EARLY if (phase or "") in EARLY_PHASES else LATER


def cache_path(symbol: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in symbol)
    return PRICES / f"{safe}.json"


class Yahoo:
    def __init__(self, cache_dir: Path = PRICES, start: date = MP.HISTORY_FROM):
        """D-197: `cache_dir` and `start` let the history prices (from 2008) keep their own cache; the
        defaults are D-165's, unchanged."""
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        self.last, self.fetched, self.cached = 0.0, 0, 0
        self.dir, self.start = Path(cache_dir), start
        self.dir.mkdir(parents=True, exist_ok=True)

    def body(self, symbol: str) -> bytes:
        """The cached response, else one GET (a chart or Yahoo's no-data answer is cached; an
        error page never is)."""
        import requests
        path = self.dir / cache_path(symbol).name
        if path.exists():
            self.cached += 1
            return path.read_bytes()
        url = MP.YAHOO_URL.format(symbol=quote(symbol, safe=""))
        params = MP.chart_params(self.start, HISTORY_TO)
        soft, net = list(BACKOFF), list(FA.NETWORK_WAITS)
        while True:
            gap = time.monotonic() - self.last
            if gap < MIN_INTERVAL:
                time.sleep(MIN_INTERVAL - gap)
            self.last = time.monotonic()
            try:
                r = self.s.get(url, params=params, timeout=TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if not net:
                    raise SystemExit(f"!! Yahoo stayed unreachable ({type(e).__name__}). Stopped; the cache keeps "
                                     "what was fetched, so a rerun resumes.")
                wait = net.pop(0)
                print(f"    {time.strftime('%H:%M:%S')} connection dropped ({type(e).__name__}); waiting {wait} s",
                      flush=True)
                time.sleep(wait)
                continue
            kept = False
            if r.status_code in (200, 404):
                try:
                    MP.parse_chart(r.content)
                    kept = True
                except MP.NoData:
                    kept = True                     # Yahoo's own answer: no data for the symbol
                except ValueError:
                    kept = False
            if kept:
                tmp = path.with_suffix(".partial")
                tmp.write_bytes(r.content)
                tmp.replace(path)
                with PRICES_MANIFEST.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"symbol": symbol, "file": path.name, "bytes": len(r.content),
                                         "sha256": hashlib.sha256(r.content).hexdigest(),
                                         "http": r.status_code, "fetched": datetime.now().isoformat(timespec="seconds"),
                                         "range": [self.start.isoformat(), HISTORY_TO.isoformat()]}) + "\n")
                self.fetched += 1
                if self.fetched % 50 == 0:
                    print(f"    ... {self.fetched:,} fetched, {self.cached:,} from the cache", flush=True)
                return r.content
            head = " ".join(r.content[:300].decode("utf-8", "replace").split())[:200]
            if r.status_code in (200, 429, 500, 502, 503, 504) and soft:
                wait = soft.pop(0)
                print(f"    {time.strftime('%H:%M:%S')} {symbol}: HTTP {r.status_code} ({head}); waiting {wait} s",
                      flush=True)
                time.sleep(wait)
                continue
            raise SystemExit(f"!! Yahoo answered HTTP {r.status_code} for {symbol} after {len(BACKOFF)} waits: "
                             f"{head}. Stopped; the cache keeps what was fetched, so a rerun resumes.")

    def series(self, symbol: str):
        """-> Series, or the reason there is none (NoData's text)."""
        try:
            return MP.parse_chart(self.body(symbol))
        except MP.NoData as e:
            return str(e)


class Second:
    """A second price source for symbols Yahoo holds nothing for (D-166). Cached and pinned like
    Yahoo's; an answer that is neither data nor the source's own 'no data' is never cached."""

    def __init__(self, source: str, token: str = "", cache_dir: Path = None, start: date = None,
                 min_interval: float = MIN_INTERVAL, window: "MP.RequestWindow" = None):
        """D-197: `cache_dir`, `start` and `min_interval` (a slower pace for Tiingo's free tier) default to
        D-166's behaviour, unchanged."""
        import requests
        self.source, self.token = source, token
        self.dir = Path(cache_dir) if cache_dir is not None else SECOND[source]
        self.start = start or MP.HISTORY_FROM
        self.min_interval = min_interval
        self.window = window                        # D-198: a rolling-hour allowance (Tiingo), else none
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT})
        if token:
            self.s.headers.update({"Authorization": f"Token {token}"})     # never printed, never stored
        self.last, self.fetched, self.cached = 0.0, 0, 0
        self.dir.mkdir(parents=True, exist_ok=True)

    def _get(self, name: str, url: str, params: dict, check) -> bytes:
        import requests
        path = self.dir / name
        if path.exists():
            self.cached += 1
            return path.read_bytes()
        soft, net = list(BACKOFF), list(FA.NETWORK_WAITS)
        while True:
            gap = time.monotonic() - self.last
            if gap < self.min_interval:
                time.sleep(self.min_interval - gap)
            if self.window is not None:
                if self.window.day_used():
                    raise SystemExit(f"!! {self.source}: {self.window.total} requests this run, the day's allowance; "
                                     "stopped. A rerun tomorrow resumes from the cache.")
                w = self.window.wait(time.monotonic())
                if w > 0:
                    print(f"    {time.strftime('%H:%M:%S')} {self.source}: this hour's {self.window.per_hour} requests used; "
                          f"waiting {w / 60:.0f} min", flush=True)
                    time.sleep(w)
                self.window.record(time.monotonic())
            self.last = time.monotonic()
            try:
                r = self.s.get(url, params=params, timeout=TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if not net:
                    raise SystemExit(f"!! {self.source} stayed unreachable ({type(e).__name__}). Stopped; a rerun resumes.")
                time.sleep(net.pop(0))
                continue
            try:
                check(r.content)
                keep = True
            except MP.NoData:
                keep = True
            except ValueError:
                keep = False
            if keep and r.status_code in (200, 404):
                tmp = path.with_suffix(".partial")
                tmp.write_bytes(r.content)
                tmp.replace(path)
                with PRICES_MANIFEST.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"source": self.source, "file": name, "bytes": len(r.content),
                                         "sha256": hashlib.sha256(r.content).hexdigest(), "http": r.status_code,
                                         "fetched": datetime.now().isoformat(timespec="seconds")}) + "\n")
                self.fetched += 1
                return r.content
            head = " ".join(r.content[:300].decode("utf-8", "replace").split())[:160]
            if r.status_code in (429, 500, 502, 503, 504) and soft:
                time.sleep(soft.pop(0))
                continue
            raise MP.SourceRefused(f"{self.source} answered HTTP {r.status_code}: {head}")

    def series(self, symbol: str):
        """-> MP.Series, or the reason there is none."""
        try:
            if self.source == "stooq":
                body = self._get(f"{symbol}.csv", MP.STOOQ_URL, {"s": f"{symbol.lower()}.us", "i": "d"},
                                 MP.parse_stooq)
                return MP.Series(symbol, "", "EQUITY", "USD", MP.parse_stooq(body))
            meta = self._get(f"{symbol}.meta.json", MP.TIINGO_META_URL.format(symbol=quote(symbol.lower(), safe="")),
                             {}, MP.parse_tiingo_meta)
            name, _a, _b = MP.parse_tiingo_meta(meta)
            body = self._get(f"{symbol}.json", MP.TIINGO_PRICES_URL.format(symbol=quote(symbol.lower(), safe="")),
                             {"startDate": self.start.isoformat(), "endDate": HISTORY_TO.isoformat()},
                             MP.parse_tiingo_prices)
            return MP.Series(symbol, name, "EQUITY", "USD", MP.parse_tiingo_prices(body))
        except MP.NoData as e:
            return str(e)
        except (MP.SourceRefused, ValueError) as e:
            return f"refused: {e}"


    def tiingo_record(self, symbol: str):
        """D-197: Tiingo's own record of the symbol -> (name, first day, last day), or the reason there is none."""
        try:
            meta = self._get(f"{symbol}.meta.json", MP.TIINGO_META_URL.format(symbol=quote(symbol.lower(), safe="")),
                             {}, MP.parse_tiingo_meta)
            return MP.parse_tiingo_meta(meta)
        except MP.NoData as e:
            return str(e)
        except (MP.SourceRefused, ValueError) as e:
            return f"refused: {e}"

    def tiingo_prices(self, symbol: str):
        """D-197: the raw daily prices body (closes and volume), or the reason there is none."""
        try:
            return self._get(f"{symbol}.json", MP.TIINGO_PRICES_URL.format(symbol=quote(symbol.lower(), safe="")),
                             {"startDate": self.start.isoformat(), "endDate": HISTORY_TO.isoformat()},
                             MP.parse_tiingo_prices)
        except MP.NoData as e:
            return str(e)
        except (MP.SourceRefused, ValueError) as e:
            return f"refused: {e}"


def second_sources(y: "Yahoo", wanted: dict, ours: dict, tiingo_token: str) -> tuple:
    """D-166: ({symbol: Series}, {symbol: source}) for the symbols Yahoo holds nothing for, and the
    lines to print. A source is used only after it agrees with Yahoo on every control."""
    out, src_of, lines = {}, {}, []
    sources = (["tiingo"] if tiingo_token else []) + ["stooq"]
    if not tiingo_token:
        lines.append("  Tiingo: no token given (-TiingoToken), not asked")
    for source in sources:
        f = Second(source, tiingo_token if source == "tiingo" else "")
        agree = []
        for c in MP.CONTROL_SYMBOLS:
            ys, ss = y.series(c), f.series(c)
            if isinstance(ys, str) or isinstance(ss, str):
                agree.append((c, float("nan"), 0, ss if isinstance(ss, str) else ys))
            else:
                r, n = MP.return_agreement(ys.closes, ss.closes)
                agree.append((c, r, n, ""))
        passes = all(r == r and r >= MP.MIN_AGREEMENT for _c, r, _n, _w in agree)
        lines.append(f"  {source}: controls " + "; ".join(
            f"{c} {('agreement %.4f over %d days' % (r, n)) if r == r else 'none (' + w[:90] + ')'}"
            for c, r, n, w in agree) + f": {'USED' if passes else 'NOT USED'} (needs {MP.MIN_AGREEMENT} on each)")
        if not passes:
            continue
        for sym in sorted(wanted):
            if sym in out:
                continue
            s = f.series(sym)
            if isinstance(s, str):
                lines.append(f"    {source:6s} {sym:8s} none ({s[:80]})")
                continue
            ended = MP.has_ended(s.closes)
            named = source != "tiingo" or MP.same_company(s.name, ours.get(sym, ""))
            ok = ended and named
            lines.append(f"    {source:6s} {sym:8s} {len(s.closes):,} days {min(s.closes)} to {max(s.closes)}"
                         + (f" | name: {s.name[:36]}" if s.name else "")
                         + f" | {'ended' if ended else 'STILL TRADING (a reused symbol?)'}"
                         + ("" if named else " | NAME DIFFERS") + f": {'used' if ok else 'not used'}")
            if ok:
                out[sym], src_of[sym] = s, source
        lines.append(f"  {source}: fetched {f.fetched}, from the cache {f.cached}")
    return out, src_of, lines


def read_leads(paths) -> dict:
    """{url: (opening, filing date)} from the corpus and any further document files in its columns;
    the first file holding a url wins; a file that does not exist is skipped (said so)."""
    out = {}
    for p in paths:
        p = Path(p)
        if not p.exists():
            print(f"  note: {p} not found; its documents are not read")
            continue
        for r in csv.DictReader(p.open(encoding="utf-8")):
            if r.get("url") and r.get("filed") and r["url"] not in out:
                out[r["url"]] = (r.get("lead") or "", date.fromisoformat(r["filed"]))
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from", dest="src", type=Path, required=True, help="the folder holding market_reaction_matched.csv (v19's, or the scorer's since D-169)")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--extra-docs", type=Path, nargs="*", default=[],
                    help="D-169: more documents in the corpus's columns (the any-filer documents), read for day 0 too")
    # D-166: the owner's free Tiingo token, from the environment only: an argument would be written
    # into steps.txt by the runner
    tiingo_token = os.environ.get("TIINGO_TOKEN", "").strip()
    args = ap.parse_args()
    for p in (args.src / MATCHED_FILE, args.src / FA.MAPPED_FILE, CORPUS, VERIFIED, FA.AACT_LABELS):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("STEP 3, PRICES (D-154; day 0 by D-164; legs by D-165; rules fixed before any price was read)")
    csv.field_size_limit(10 ** 8)
    lead = read_leads([CORPUS] + list(args.extra_docs))
    mapped = {r["nct_id"]: r for r in csv.DictReader((args.src / FA.MAPPED_FILE).open(encoding="utf-8"))}
    matched = list(csv.DictReader((args.src / MATCHED_FILE).open(encoding="utf-8")))
    verified = list(csv.DictReader(VERIFIED.open(encoding="utf-8")))
    ids = {r["nct_id"] for r in matched} | {r["nct_id"] for r in verified}
    phase = {r[I.NCT]: (r["phase"] or "") for r in I.read_rows(FA.AACT_LABELS, (I.NCT, "phase")) if r[I.NCT] in ids}
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    label = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
             for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in ids}
    events = [(LOOK_ALL, r["nct_id"], r["document_url"]) for r in matched]
    events += [(LOOK_VERIFIED, r["nct_id"], r["document_url"]) for r in verified]
    missing = sorted({n for _l, n, u in events if u not in lead or n not in mapped})
    if missing:
        raise SystemExit(f"!! {len(missing)} events lack their corpus document or mapped row (first: {missing[:5]}). "
                         "Nothing concluded.")
    print(f"  events: {sum(1 for e in events if e[0] == LOOK_ALL):,} matched and "
          f"{sum(1 for e in events if e[0] == LOOK_VERIFIED):,} hand-verified pairs (sheets 2 to 4)")

    y = Yahoo()
    print(f"  prices: Yahoo's daily chart, adjusted closes {MP.HISTORY_FROM} to {HISTORY_TO}; cache "
          f"{PRICES.relative_to(ROOT)} ({sum(1 for _ in PRICES.glob('*.json')):,} held); at most "
          f"{1 / MIN_INTERVAL:.0f} request a second")
    print("  caveats (D-154): unofficial; for personal use; Yahoo's terms bar earning income from it without "
          "written permission (a trading use needs a licensed source); delisted symbols often absent; adjusted "
          "prices are revised over time (each response is pinned by SHA-256)")
    bench, broad = y.series(MP.BENCHMARK), y.series(MP.BROAD)
    for name, s in ((MP.BENCHMARK, bench), (MP.BROAD, broad)):
        if isinstance(s, str) or not s.closes:
            raise SystemExit(f"!! the positive control {name} returned no data ({s}). Nothing concluded.")
        print(f"  positive control {name}: {len(s.closes):,} days, {min(s.closes)} to {max(s.closes)} ({s.name})")
    cal = MP.Calendar(bench.closes)

    sym_of = lambda m: MP.price_symbol(MP.yahoo_symbol(m["ticker"]))     # noqa: E731  (D-166 renames)
    symbols = sorted({sym_of(mapped[n]) for _l, n, _u in events} - {""})
    got, why_none = {}, {}
    for sym in symbols:
        s = y.series(sym)
        if isinstance(s, str):
            why_none[sym] = s
        else:
            got[sym] = s
    print(f"  symbols: {len(symbols):,}; with data {len(got):,}; none {len(why_none):,}; fetched {y.fetched:,}, "
          f"from the cache {y.cached:,}")
    for old, (new, why) in sorted(MP.RENAMED.items()):
        print(f"  renamed (D-166): {old} is fetched as {new} ({why})")
    src_of = {s_: YAHOO for s_ in got}
    if why_none:
        rule("SECOND SOURCES FOR WHAT YAHOO LACKS (D-166: each checked against Yahoo on listed controls first)")
        ours = {sym_of(mapped[n]): mapped[n]["basis"] for _l, n, _u in events}
        extra, extra_src, lines = second_sources(y, why_none, ours, tiingo_token)
        print("\n".join(lines))
        for s_, ser in extra.items():
            got[s_], src_of[s_] = ser, extra_src[s_]
            why_none.pop(s_, None)
        print(f"  after the second sources: with data {len(got):,}; none {len(why_none):,}")

    rule("SYMBOLS FROM THE DATED PARENT TABLE (route 'us'): Yahoo's company against ours (reuse guard)")
    seen = set()
    for _l, n, _u in events:
        m = mapped[n]
        sym = sym_of(m)
        if m["route"] != "us" or sym in seen:
            continue
        seen.add(sym)
        s = got.get(sym)
        if s is None:
            print(f"    {sym:8s} no data ({why_none.get(sym, 'no symbol')}) | ours: {m['basis'][:70]}")
        else:
            ok = MP.same_company(s.name, m["basis"]) if s.name else None
            print(f"    {sym:8s} {'same' if ok else 'DIFFERS' if ok is False else 'no name'} | {src_of[sym]}: "
                  f"{s.name[:40]:40s} | ours: {m['basis'][:60]}")

    rows, status = [], Counter()
    basis_lag = Counter()
    split_list = []
    for look, n, url in events:
        m = mapped[n]
        text, filed = lead[url]
        d0, basis = MP.day0(text, filed)
        basis_lag[(look, basis, (filed - d0).days)] += 1
        sym = sym_of(m)
        s = got.get(sym)
        i0 = cal.on_or_after(d0)
        legs = {}
        if not sym:
            st = NO_TICKER
        elif s is None:
            st = NO_DATA
        elif m["route"] == "us" and src_of.get(sym) != "stooq" and not MP.same_company(s.name, m["basis"]):
            st = OTHER_COMPANY
        elif s.instrument.upper() not in ("EQUITY", "") or (s.currency and s.currency.upper() != "USD"):
            st = NOT_STOCK
        elif i0 is None or not MP.has_days(s.closes, cal, i0):
            st = LACKS_DAYS
        elif MP.split_error(s.closes, cal, i0):
            st = SPLIT
            split_list.append((look, n, sym, MP.split_error(s.closes, cal, i0)))
        else:
            st = OK
            for name, a, b in MP.LEGS + (MP.HOLD_LEG,):
                legs[name] = MP.leg_return(s.closes, bench.closes, cal, i0, a, b)
            _n, a, b = next(x for x in MP.LEGS if x[0] == MP.ANNOUNCEMENT)
            legs["announcement_vs_sp500"] = MP.leg_return(s.closes, broad.closes, cal, i0, a, b)
        status[(look, phase_group(phase.get(n, "")), m["group"], label.get(n, MR.UNLABELLED), st)] += 1
        f = lambda v: "" if v is None else f"{v:.6f}"           # noqa: E731
        rows.append((look, n, m["group"], phase.get(n, ""), m["cik"], m["ticker"], sym, m["route"], filed.isoformat(),
                     d0.isoformat(), basis, (cal.day(i0).isoformat() if i0 is not None else ""), st,
                     src_of.get(sym, "") if st == OK else "")
                    + tuple(f(legs.get(name)) for name, _a, _b in MP.LEGS) + (f(legs.get(MP.HOLD)),
                                                                              f(legs.get("announcement_vs_sp500"))))

    rule("DAY 0 (D-164: the release's own date when the document states one 1 to 14 days before the filing)")
    for look in (LOOK_ALL, LOOK_VERIFIED):
        rel = Counter({k[2]: v for k, v in basis_lag.items() if k[0] == look and k[1] == MP.DAY0_RELEASE})
        fil = sum(v for k, v in basis_lag.items() if k[0] == look and k[1] == MP.DAY0_FILING)
        print(f"  {look:14s} filing date {fil:,}; release date {sum(rel.values()):,} (days before the filing: "
              + ", ".join(f"{d}: {rel[d]}" for d in sorted(rel)) + ")")

    rule("COVERAGE BY STATUS (labels read only to show who is lost, as in step 1)")
    for look in (LOOK_ALL, LOOK_VERIFIED):
        for pg in (LATER, EARLY):
            for g in (MR.COMBINED, MR.SMALL, MR.BIG):
                sel = {k: v for k, v in status.items() if k[0] == look and k[1] == pg and (g == MR.COMBINED or k[2] == g)}
                tot = sum(sel.values())
                if not tot:
                    continue
                by = Counter()
                for k, v in sel.items():
                    by[k[4]] += v
                print(f"  {look:14s} {pg:16s} {g:9s} {tot:4d}: " + "; ".join(f"{s_} {by[s_]}" for s_ in STATUSES if by[s_]))
                if g == MR.COMBINED:
                    for lab in MR.LABEL_GROUPS:
                        t = sum(v for k, v in sel.items() if k[3] == lab)
                        o = sum(v for k, v in sel.items() if k[3] == lab and k[4] == OK)
                        print(f"      {lab:22s} priced {o:4d} of {t:4d} ({pct(o, t)})")
    used = Counter((r[0], r[13]) for r in rows if r[12] == OK)
    print("  priced by source: " + "; ".join(f"{lk} {src} {k}" for (lk, src), k in sorted(used.items())))
    if split_list:
        print("  split errors (excluded): " + "; ".join(f"{n} {s_} {d} ({_l})" for _l, n, s_, d in split_list))
    lost = Counter()
    for look, n, _u in events:
        if look == LOOK_ALL and sym_of(mapped[n]) in why_none:
            lost[sym_of(mapped[n])] += 1
    if lost:
        print("  symbols with no data, by events lost: " + ", ".join(f"{s_} {k}" for s_, k in lost.most_common()))

    rule("STEP 3'S RULE (D-154: NOT GOOD if over 10% of phase 2 or later events lack days -1 to +1)")
    sel = {k: v for k, v in status.items() if k[0] == LOOK_ALL and k[1] == LATER}
    tot = sum(sel.values())
    lacking = sum(v for k, v in sel.items() if k[4] != OK)
    share = lacking / tot if tot else 1.0
    good = share <= MAX_LACKING_SHARE
    print(f"  matched, phase 2 or later, small and big combined: {lacking:,} of {tot:,} lack days -1 to +1 "
          f"({pct(lacking, tot)}): {'PASSES' if good else 'NOT GOOD'} (limit {MAX_LACKING_SHARE:.0%})")
    with (args.out_dir / RETURNS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        w.writerows(sorted(rows))
    print(f"\n  events written to {RETURNS_FILE} (no labels)")
    if not good:
        print("  Step 4 does not run (D-154). The list above names what was lost.")
        return 3
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
