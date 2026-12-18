#!/usr/bin/env python3
"""D-165 (2026-12-18): step 3 of the market reaction test (D-154), prices. For every matched event
(step 2, v19's matches) and every hand-verified pair (D-164's second look): day 0 by D-164's rule,
the stock's and the benchmarks' daily adjusted closes from Yahoo, and D-165's three legs as
abnormal returns against XBI. No label is written to its output; labels are read only to print
coverage by label, as step 1 did.

The rule (D-154, fixed before any price was read): NOT GOOD if over 10% of the phase 2 or later
events (v19's matches, small and big combined) lack days -1 to +1; then step 4 does not run
(exit code 3).

  .venv\\Scripts\\python.exe audit\\fetch_prices.py --from <step 2 run folder> --out-dir <this run's folder>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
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
LOOK_ALL, LOOK_VERIFIED = "matched (v19)", "hand-verified"
LATER, EARLY = "phase 2 or later", "phase 1 or none"
EARLY_PHASES = {"EARLY_PHASE1", "PHASE1", "NA", ""}
OK = "ok"
NO_TICKER, NO_DATA, OTHER_COMPANY, NOT_STOCK = "no ticker", "no data at Yahoo", "symbol now another company's", "not a USD equity"
LACKS_DAYS, SPLIT = "lacks days -1 to +1", "split error (excluded)"
STATUSES = (OK, NO_TICKER, NO_DATA, OTHER_COMPANY, NOT_STOCK, LACKS_DAYS, SPLIT)
COLUMNS = ("look", "nct_id", "group", "phase", "cik", "ticker", "symbol", "route", "filed", "day0", "day0_basis",
           "day0_trading", "status") + tuple(n for n, _a, _b in MP.LEGS) + (MP.HOLD, "announcement_vs_sp500")


def phase_group(phase: str) -> str:
    return EARLY if (phase or "") in EARLY_PHASES else LATER


def cache_path(symbol: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in symbol)
    return PRICES / f"{safe}.json"


class Yahoo:
    def __init__(self):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        self.last, self.fetched, self.cached = 0.0, 0, 0
        PRICES.mkdir(parents=True, exist_ok=True)

    def body(self, symbol: str) -> bytes:
        """The cached response, else one GET (a chart or Yahoo's no-data answer is cached; an
        error page never is)."""
        import requests
        path = cache_path(symbol)
        if path.exists():
            self.cached += 1
            return path.read_bytes()
        url = MP.YAHOO_URL.format(symbol=quote(symbol, safe=""))
        params = MP.chart_params(MP.HISTORY_FROM, HISTORY_TO)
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
                                         "range": [MP.HISTORY_FROM.isoformat(), HISTORY_TO.isoformat()]}) + "\n")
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


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from", dest="src", type=Path, required=True, help="step 2's run folder (v19's matches)")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    for p in (args.src / MATCHED_FILE, args.src / FA.MAPPED_FILE, CORPUS, VERIFIED, FA.AACT_LABELS):
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    rule("STEP 3, PRICES (D-154; day 0 by D-164; legs by D-165; rules fixed before any price was read)")
    csv.field_size_limit(10 ** 8)
    lead = {r["url"]: (r["lead"], date.fromisoformat(r["filed"])) for r in csv.DictReader(CORPUS.open(encoding="utf-8"))}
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
    print(f"  events: {sum(1 for e in events if e[0] == LOOK_ALL):,} matched (v19) and "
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

    symbols = sorted({MP.yahoo_symbol(mapped[n]["ticker"]) for _l, n, _u in events} - {""})
    got, why_none = {}, {}
    for sym in symbols:
        s = y.series(sym)
        if isinstance(s, str):
            why_none[sym] = s
        else:
            got[sym] = s
    print(f"  symbols: {len(symbols):,}; with data {len(got):,}; none {len(why_none):,}; fetched {y.fetched:,}, "
          f"from the cache {y.cached:,}")

    rule("SYMBOLS FROM THE DATED PARENT TABLE (route 'us'): Yahoo's company against ours (reuse guard)")
    seen = set()
    for _l, n, _u in events:
        m = mapped[n]
        sym = MP.yahoo_symbol(m["ticker"])
        if m["route"] != "us" or sym in seen:
            continue
        seen.add(sym)
        s = got.get(sym)
        if s is None:
            print(f"    {sym:8s} no data ({why_none.get(sym, 'no symbol')}) | ours: {m['basis'][:70]}")
        else:
            ok = MP.same_company(s.name, m["basis"])
            print(f"    {sym:8s} {'same' if ok else 'DIFFERS'} | Yahoo: {s.name[:40]:40s} | ours: {m['basis'][:60]}")

    rows, status = [], Counter()
    basis_lag = Counter()
    split_list = []
    for look, n, url in events:
        m = mapped[n]
        text, filed = lead[url]
        d0, basis = MP.day0(text, filed)
        basis_lag[(look, basis, (filed - d0).days)] += 1
        sym = MP.yahoo_symbol(m["ticker"])
        s = got.get(sym)
        i0 = cal.on_or_after(d0)
        legs = {}
        if not sym:
            st = NO_TICKER
        elif s is None:
            st = NO_DATA
        elif m["route"] == "us" and not MP.same_company(s.name, m["basis"]):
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
                     d0.isoformat(), basis, (cal.day(i0).isoformat() if i0 is not None else ""), st)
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
    if split_list:
        print("  split errors (excluded): " + "; ".join(f"{n} {s_} {d}" for _l, n, s_, d in split_list))
    lost = Counter()
    for look, n, _u in events:
        if look == LOOK_ALL and MP.yahoo_symbol(mapped[n]["ticker"]) in why_none:
            lost[MP.yahoo_symbol(mapped[n]["ticker"])] += 1
    if lost:
        print("  symbols with no data, by events lost: " + ", ".join(f"{s_} {k}" for s_, k in lost.most_common()))

    rule("STEP 3'S RULE (D-154: NOT GOOD if over 10% of phase 2 or later events lack days -1 to +1)")
    sel = {k: v for k, v in status.items() if k[0] == LOOK_ALL and k[1] == LATER}
    tot = sum(sel.values())
    lacking = sum(v for k, v in sel.items() if k[4] != OK)
    share = lacking / tot if tot else 1.0
    good = share <= MAX_LACKING_SHARE
    print(f"  matched (v19), phase 2 or later, small and big combined: {lacking:,} of {tot:,} lack days -1 to +1 "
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
