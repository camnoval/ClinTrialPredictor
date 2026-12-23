#!/usr/bin/env python3
"""D-197 (2026-12-22): step 3(d) and 3(e) on every release queued by D-192 (the history and the extension sheet)
and on the 139 correct unknown-size 2017 to 2025 events (services/market_dated_ticker.py has the rules). It
decides, for each queued release, whether it CAN be priced, under which symbol, and the company's size on day -5.
NO RETURN IS COMPUTED OR WRITTEN: prices are fetched and cached for the backtest only.

  1. the CIK's SEC name on day 0 from SEC's quarterly form indexes (data\\sec\\full_index, on disk);
  2. symbol candidates (the release's own, the same company's nearby, the current ticker) against the price
     source's record (Yahoo from 2008, its own cache; Tiingo where Yahoo lacks or disagrees, with TIINGO_TOKEN);
  3. the size: D-180's share count times the actual close at day -5; else 3(e)'s dollar-volume cut, fitted per
     era on events that have both, used only if out of fold it errs on 10% or fewer;
  4. the priced share met against not met (D-159's 0.10), on each queue's first release.

  .venv\\\\Scripts\\\\python.exe audit\\\\price_history_queue.py --assign-dir <*_history_assign> --history-dir <0804>
      --fit-run-dir <1710> --size-dir <*_company_size> --out-dir <this run> --contact you@example.com
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fetch_company_facts as FC  # noqa: E402
import fetch_prices as FP  # noqa: E402
import find_announcements as FA  # noqa: E402
import link_assign as LA  # noqa: E402
import size_by_company as SB  # noqa: E402
from trial_pos.services import market_dated_ticker as DT  # noqa: E402
from trial_pos.services import market_history as H  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import market_size as MS  # noqa: E402
from trial_pos.services import market_verify as V  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

START = date(2008, 1, 1)                                  # D-193: prices from 2008
PRICES_2008 = ROOT / "data" / "market" / "prices_from2008"
TIINGO_2008 = ROOT / "data" / "market" / "prices_tiingo_from2008"
# D-198: Tiingo's free plan allows 50 requests an hour, 1,000 a day and 500 unique symbols a month, and limits per hour,
# never per minute (its documentation, 1.1.3); so requests go back to back, one a second, until 48 have gone out in
# the rolling hour (2 spare), then wait; at most 950 a run. A refusal stops the run and the cache resumes it
TIINGO_PER_HOUR, TIINGO_PER_RUN, TIINGO_MIN_INTERVAL = 48, 950, 1.0
DOC_FILES = (ROOT / "data" / "market" / "readout_corpus_history.csv", ROOT / "data" / "market" / "biospace_docs_history.csv",
             LA.CORPUS, ROOT / "data" / "market" / "biospace_docs.csv")
SHEETS = (("history", "verify_sheet_history.csv"), ("extension", "verify_sheet_extension.csv"))
D184_SHEET = ROOT / "docs" / "market_reaction" / "verify_sheet_assistant_d184.csv"
OUT = "priced_queue.csv"
OUT_UNKNOWN = "sized_2017_unknowns.csv"
INDEX_FORMS = SEC.PERIODIC_FORMS | frozenset({"8-K", "6-K"})
HISTORY_ERA_END = date(2017, 1, 1)
OVER_BAND = MS.BANDS[-1][1]                               # "over $10 billion"
UNDER = "under $10 billion"


def index_rows(first_year: int, last_year: int, ciks: set) -> list:
    """Form-index rows of `ciks` for the quarters of those years held on disk; the quarters missing are said."""
    rows, missing = [], []
    for y, q in SEC.quarters((first_year, 1), (min(last_year, SEC.LAST_QUARTER[0]), 4)):
        if (y, q) > SEC.LAST_QUARTER:
            break
        path = next((ROOT / SEC.index_local(y, q, n) for n in SEC.INDEX_NAMES if (ROOT / SEC.index_local(y, q, n)).exists()), None)
        if path is None:
            missing.append(f"{y}Q{q}")
            continue
        got, _audit = SEC.parse_form_index(SEC.decode_index(path.read_bytes()).splitlines(), INDEX_FORMS)
        rows += [r for r in got if r.cik in ciks]
    if missing:
        print(f"  note: form indexes not on disk for {len(missing)} quarters ({', '.join(missing[:6])}"
              f"{' ...' if len(missing) > 6 else ''}): names there are unknown")
    return rows


def stated_by_company(ciks: set, docs_paths, extra_docs) -> tuple:
    """({cik: [(filed, symbol)]}, {url: (symbols)}) for every document of these companies in our files."""
    by_cik, by_url = defaultdict(set), {}
    seen = set()
    for path in list(docs_paths) + list(extra_docs):
        if not Path(path).exists():
            print(f"  note: {path} not found; its documents are not read for symbols")
            continue
        for r in csv.DictReader(Path(path).open(encoding="utf-8")):
            u = r.get("url")
            if not u or u in seen or not r.get("filed") or int(r.get("cik") or 0) not in ciks:
                continue
            seen.add(u)
            syms = tuple(s for ex, s in H.stated_tickers(LA.full_text(u, r.get("lead") or "")) if ex in DT.US_EXCHANGES)
            by_url[u] = syms
            for s in syms:
                by_cik[int(r["cik"])].add((date.fromisoformat(r["filed"]), s))
    return {c: sorted(v) for c, v in by_cik.items()}, by_url


def refused(why: str):
    """A source refusing a request (a rate limit, a key) is not an answer about the symbol: stop, so no event
    is marked unpriced for it; every answer so far is cached and a rerun resumes."""
    raise SystemExit(f"!! Tiingo refused a request ({why[:160]}). Stopped; the cache keeps every answer, so a rerun resumes.")


class Prices:
    """Records, actual closes and dollar volume per (symbol, source), from the 2008 caches (fetched once)."""

    def __init__(self, token: str):
        self.y = FP.Yahoo(PRICES_2008, START)
        self.t = (FP.Second("tiingo", token, TIINGO_2008, START, TIINGO_MIN_INTERVAL,
                            MP.RequestWindow(TIINGO_PER_HOUR, TIINGO_PER_RUN)) if token else None)
        self.rec, self.body = {}, {}

    def record(self, sym: str, source: str):
        k = (sym, source)
        if k not in self.rec:
            r = None
            if source == "yahoo":
                s = self.y.series(MP.yahoo_symbol(sym))
                if not isinstance(s, str) and s.closes:
                    r = DT.Record("yahoo", s.name, min(s.closes), max(s.closes))
            elif self.t is not None:
                m = self.t.tiingo_record(sym)
                if isinstance(m, str) and m.startswith("refused"):
                    refused(m)
                if not isinstance(m, str):
                    r = DT.Record("tiingo", m[0] or "", m[1], m[2])
            self.rec[k] = r
        return self.rec[k]

    def closes_and_volume(self, sym: str, source: str) -> tuple:
        """({date: actual close}, {date: dollar volume}); empty when the source holds none."""
        if (sym, source) not in self.body:
            try:
                if source == "yahoo":
                    b = self.y.body(MP.yahoo_symbol(sym))
                    self.body[(sym, source)] = (MS.yahoo_actual_closes(b), MP.parse_chart_dollar_volume(b))
                else:
                    b = self.t.tiingo_prices(sym) if self.t is not None else "no token"
                    if isinstance(b, str) and b.startswith("refused"):
                        refused(b)
                    self.body[(sym, source)] = ({}, {}) if isinstance(b, str) else (MS.tiingo_actual_closes(b),
                                                                                   MP.parse_tiingo_dollar_volume(b))
            except (ValueError, KeyError, MP.NoData):
                self.body[(sym, source)] = ({}, {})
        return self.body[(sym, source)]


def share_value(facts: dict, cik: int, closes: dict, d5: date):
    """D-180's market value at day -5: the share count public then times the actual close near it; None if unknown."""
    if cik not in facts:
        return None
    pdays = sorted(d for d in closes if d <= d5)
    if not pdays or (d5 - pdays[-1]).days > 10:
        return None
    n, _pick = MS.value_as_of(facts[cik], d5)
    return None if n is None else n * closes[pdays[-1]]


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--assign-dir", type=Path, required=True)
    ap.add_argument("--history-dir", type=Path, required=True)
    ap.add_argument("--fit-run-dir", type=Path, required=True)
    ap.add_argument("--fit-anyfiler-dir", type=Path, required=True)
    ap.add_argument("--size-dir", type=Path, required=True, help="D-180's run (market_reaction_returns.csv)")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--contact", default="")
    args = ap.parse_args()
    why = S.contact_problem(args.contact)
    if why:
        sys.exit(f"!! --contact: {why}. SEC asks for a contact email in the User-Agent.")
    token = os.environ.get("TIINGO_TOKEN", "").strip()          # never an argument: steps.txt would hold it
    need = [args.assign_dir / f for _s, f in SHEETS] + [args.history_dir / FA.MAPPED_FILE, args.fit_run_dir / FA.MAPPED_FILE,
                                                        args.size_dir / FP.RETURNS_FILE, D184_SHEET]
    for p in need:
        if not Path(p).exists():
            raise I.MissingInput(f"{p} not found")
    csv.field_size_limit(10 ** 8)
    rule("D-197, STEP 3(d) AND 3(e): DATED TICKERS, PRICES FROM 2008, SIZES (no return computed or written)")
    print("  Tiingo: " + (f"token given; back to back up to {TIINGO_PER_HOUR} in any hour, {TIINGO_PER_RUN} a run" if token else
                          "no TIINGO_TOKEN: Yahoo only (companies gone since stay unpriced)"))

    # ---- 1. the queued releases ------------------------------------------------------------------------
    mapped = {}
    for p in (args.history_dir / FA.MAPPED_FILE, args.fit_run_dir / FA.MAPPED_FILE):
        for r in csv.DictReader(p.open(encoding="utf-8")):
            mapped.setdefault(r["nct_id"], r)
    items = []
    for sheet, f in SHEETS:
        for r in csv.DictReader((args.assign_dir / f).open(encoding="utf-8")):
            m = mapped[r["nct_id"]]
            items.append(dict(sheet=sheet, key=r["key"], nct_id=r["nct_id"], url=r["document_url"],
                              pos=int(r["queue_position"]), day0=date.fromisoformat(r["release_date"]),
                              cik=int(m["cik"]), current=MP.yahoo_symbol(m.get("ticker", "")).replace("-", "."),
                              group=m["group"]))
    print(f"  queued releases {len(items):,} (" + "; ".join(f"{s} {k:,}" for s, k in sorted(Counter(i['sheet'] for i in items).items()))
          + f"); companies {len({i['cik'] for i in items}):,}")
    # the 139 correct unknown-size 2017 to 2025 events (D-182 RESULT): D-184 yes, D-180 size unknown
    yes = {r["nct_id"] for r in csv.DictReader(D184_SHEET.open(encoding="utf-8"))
           if (r[V.Q_LINK] or "").strip().lower() == V.YES}          # each trial is on that sheet once
    ret = args.size_dir / FP.RETURNS_FILE
    sized = SB.priced_events(ret)
    xbi15 = MP.parse_chart(FP.cache_path(MP.BENCHMARK).read_bytes()).closes
    SB.size_events(sized, MP.Calendar(xbi15))                    # D-180's own sizes; no return is read here
    unknown17 = [r for r in sized if r["size"] == MS.UNKNOWN and r["nct_id"] in yes]
    print(f"  2017 to 2025 events of unknown size that D-184 verified: {len(unknown17):,} (D-182 RESULT: 139)")

    # ---- 2. SEC names, symbols, records -----------------------------------------------------------------------
    rule("1. THE TICKER DATED TO THE READOUT (D-197: SEC's name on day 0; the price source's record agrees)")
    ciks = {i["cik"] for i in items}
    names = DT.dated_names(index_rows(min(i["day0"] for i in items).year - 2, max(i["day0"] for i in items).year, ciks), ciks)
    print(f"  companies with dated SEC names {len(names):,} of {len(ciks):,}")
    nearby, here = stated_by_company(ciks, DOC_FILES, [args.history_dir / LA.ANYFILER_DOCS, args.fit_anyfiler_dir / LA.ANYFILER_DOCS])
    px = Prices(token)
    out, n_done = [], 0
    for it in items:
        sec = DT.name_on(names.get(it["cik"], []), it["day0"])
        cands = DT.candidates(here.get(it["url"], ()), nearby.get(it["cik"], ()), it["current"], it["day0"])
        recs = {}
        for sym, _b in cands:
            recs[(sym, "yahoo")] = px.record(sym, "yahoo")
            if not DT.agrees(recs[(sym, "yahoo")], sec or "", it["day0"])[0]:
                recs[(sym, "tiingo")] = px.record(sym, "tiingo")
            if DT.agrees(recs[(sym, "yahoo")], sec or "", it["day0"])[0] or DT.agrees(recs.get((sym, "tiingo")), sec or "", it["day0"])[0]:
                break                                            # the first agreeing candidate is enough
        ch = DT.choose(cands, recs, sec, it["day0"])
        it.update(sec_name=sec or "", symbol=ch.symbol, basis=ch.basis, source=ch.source, why=ch.why)
        n_done += 1
        if n_done % 200 == 0:
            print(f"    {n_done:,} of {len(items):,} releases", flush=True)
    priced = [i for i in items if i["symbol"]]
    print(f"  priced {len(priced):,} of {len(items):,} ({pct(len(priced), len(items))})")
    print("  by basis: " + "; ".join(f"{k or 'unpriced'} {v:,}" for k, v in sorted(Counter(i['basis'] for i in items).items())))
    print("  by source: " + "; ".join(f"{k or 'unpriced'} {v:,}" for k, v in sorted(Counter(i['source'] for i in items).items())))
    print("  unpriced, why: " + "; ".join(f"{k} {v:,}" for k, v in Counter(i['why'].split(' (')[0] for i in items if not i['symbol']).most_common()))
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    lab = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
           for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in mapped}
    for sheet, _f in SHEETS:
        first = [i for i in items if i["sheet"] == sheet and i["pos"] == 1]
        sh = {}
        for g in (MR.MET, MR.NOT_MET):
            pool = [i for i in first if lab.get(i["nct_id"]) == g]
            sh[g] = (sum(1 for i in pool if i["symbol"]), len(pool))
        gap = (sh[MR.MET][0] / sh[MR.MET][1] if sh[MR.MET][1] else float("nan")) - (
            sh[MR.NOT_MET][0] / sh[MR.NOT_MET][1] if sh[MR.NOT_MET][1] else float("nan"))
        print(f"  lean ({sheet}, each queue's first release): met priced {sh[MR.MET][0]} of {sh[MR.MET][1]}, not met "
              f"{sh[MR.NOT_MET][0]} of {sh[MR.NOT_MET][1]}; gap {gap:+.3f} ({'within' if abs(gap) <= H.LEAN_LIMIT else 'OVER'} D-159's 0.10)")

    # ---- 3. sizes -----------------------------------------------------------------------------------------------
    rule("2. THE SIZE AT DAY -5 (D-180's share count times the actual close; 3(e)'s dollar volume where none)")
    xbi = px.y.series(MP.BENCHMARK)
    if isinstance(xbi, str):
        sys.exit(f"!! no XBI prices from {START} ({xbi}). Nothing written.")
    cal = MP.Calendar(xbi.closes)
    fc = FC.Facts(args.contact.strip())
    facts = {}
    for c in sorted({i["cik"] for i in priced} | {int(r["cik"]) for r in unknown17}):
        try:
            facts[c] = MS.shares(fc.body(c))
        except (MS.NoFacts, ValueError):
            pass
    for it in items:
        it.update(value="", dv="", size_shares=MS.UNKNOWN, size_dv="", size=MS.UNKNOWN)
        if not it["symbol"]:
            continue
        i0 = cal.on_or_after(it["day0"])
        d5 = cal.day(i0 - SB.LOOKBACK) if i0 is not None else None
        closes, dv = px.closes_and_volume(it["symbol"], it["source"])
        v = share_value(facts, it["cik"], closes, d5) if d5 else None
        m = DT.median_dollar_volume(dv, cal.days, i0) if i0 is not None else None
        it.update(value=f"{v:.0f}" if v else "", dv=f"{m:.0f}" if m else "", size_shares=MS.band(v) if v else MS.UNKNOWN)
    # 2017 to 2025 calibration: D-180's sized events, their dollar volume from the 2015 caches
    for r in sized:
        i0 = cal.on_or_after(date.fromisoformat(r["day0_trading"]))
        try:
            if r["source"] == FP.YAHOO:
                dvx = MP.parse_chart_dollar_volume(FP.cache_path(r["symbol"]).read_bytes())
            else:
                dvx = MP.parse_tiingo_dollar_volume((FP.SECOND["tiingo"] / f"{r['symbol']}.json").read_bytes())
        except (OSError, ValueError, KeyError, MP.NoData):
            dvx = {}
        r["dv"] = DT.median_dollar_volume(dvx, cal.days, i0) if i0 is not None else None
    eras = {"2009 to 2016": ([(float(i["dv"]), float(i["value"]) >= DT.OVER, str(i["cik"])) for i in items
                              if i["value"] and i["dv"] and i["day0"] < HISTORY_ERA_END], lambda i: i["day0"] < HISTORY_ERA_END),
            "2017 to 2025": ([(r["dv"], r["value"] >= DT.OVER, str(r["cik"])) for r in sized if r["value"] and r["dv"]]
                             + [(float(i["dv"]), float(i["value"]) >= DT.OVER, str(i["cik"])) for i in items
                                if i["value"] and i["dv"] and i["day0"] >= HISTORY_ERA_END], lambda i: i["day0"] >= HISTORY_ERA_END)}
    cuts = {}
    for era, (pts, _in) in eras.items():
        cut = DT.fit_cut([(v, o) for v, o, _c in pts])
        err, n = DT.out_of_fold_error(pts)
        use = cut is not None and DT.rule_usable(err, n)
        cuts[era] = cut if use else None
        print(f"  3(e) {era}: {len(pts):,} events with both (over $10 billion {sum(1 for _v, o, _c in pts if o):,}); cut "
              f"{'$%.1f million a day' % (cut / 1e6) if cut else 'none'}; out of fold {err} wrong of {n} "
              f"({pct(err, n)}): {'USED' if use else 'NOT USED (unknown-size events stay out)'}")
    for it in items:
        era = "2009 to 2016" if it["day0"] < HISTORY_ERA_END else "2017 to 2025"
        c = cuts[era]
        if it["dv"] and c is not None:
            it["size_dv"] = OVER_BAND if float(it["dv"]) >= c else UNDER
        it["size"] = it["size_shares"] if it["size_shares"] != MS.UNKNOWN else (it["size_dv"] or MS.UNKNOWN)
    print("  sizes of the priced releases: " + "; ".join(f"{k} {v:,}" for k, v in sorted(Counter(i['size'] for i in priced).items())))
    # D-197: a trial is labelled (its whole queue, in order) only if some release of it is priced and not over
    # $10 billion; any other trial cannot enter the backtest whatever its labels say
    label_it = {i["nct_id"] for i in items if i["symbol"] and i["size"] != OVER_BAND}
    for sheet, _f in SHEETS:
        tr = {i["nct_id"] for i in items if i["sheet"] == sheet}
        rows = [i for i in items if i["sheet"] == sheet and i["nct_id"] in label_it]
        print(f"  {sheet}: trials {len(tr):,}; to label {len(tr & label_it):,} ({len(rows):,} queue rows); left out "
              f"{len(tr - label_it):,} (no priced release under $10 billion or of unknown size)")

    # ---- 4. written -----------------------------------------------------------------------------------------
    cols = ("sheet", "key", "nct_id", "document_url", "queue_position", "day0", "cik", "group", "sec_name", "symbol", "basis",
            "source", "why_unpriced", "value_usd_day_minus_5", "median_dollar_volume", "size_by_shares", "size_by_dollar_volume",
            "size", "label_this_trial")
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for i in sorted(items, key=lambda x: (x["sheet"], x["nct_id"], x["pos"])):
            w.writerow((i["sheet"], i["key"], i["nct_id"], i["url"], i["pos"], i["day0"].isoformat(), i["cik"], i["group"],
                        i["sec_name"], i["symbol"], i["basis"], i["source"], i["why"], i["value"], i["dv"], i["size_shares"],
                        i["size_dv"], i["size"], "yes" if i["nct_id"] in label_it else "no"))
    c17 = cuts["2017 to 2025"]
    with (args.out_dir / OUT_UNKNOWN).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "symbol", "source", "median_dollar_volume", "size"))
        for r in sorted(unknown17, key=lambda x: x["nct_id"]):
            s = (OVER_BAND if r["dv"] >= c17 else UNDER) if (r.get("dv") and c17 is not None) else MS.UNKNOWN
            w.writerow((r["nct_id"], r["symbol"], r["source"], f"{r['dv']:.0f}" if r.get("dv") else "", s))
    s17 = Counter((OVER_BAND if r["dv"] >= c17 else UNDER) if (r.get("dv") and c17 is not None)
                  else MS.UNKNOWN for r in unknown17)
    print(f"  the {len(unknown17):,} unknown-size 2017 to 2025 events by 3(e): " + "; ".join(f"{k} {v:,}" for k, v in sorted(s17.items())))
    print(f"\n  written: {OUT} ({len(items):,} rows) and {OUT_UNKNOWN}; Yahoo fetched {px.y.fetched:,} (cache {px.y.cached:,})"
          + (f"; Tiingo fetched {px.t.fetched:,} (cache {px.t.cached:,})" if px.t else "") + f"; company facts fetched {fc.fetched:,}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
