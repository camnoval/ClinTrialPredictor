"""D-208 (2026-12-24): registry-change and filing events, the census for every period and the event study for
DISCOVERY ONLY (day 0 on or before 2021-12-31; no price after that day is read). Rules in services/registry_events.py,
services/sec_events.py and services/event_study.py, fixed before any return is read. No outcome label is read: D-199's
readout DATES serve as the timing census and the positive control.

  0. the slices: archives, layouts, which update column each has; the old column against the new on one update
  1. the universe and its as-of histories (consecutive equal records merged)
  2. events, every period: counts by kind, why changes went undated, dating precision
  3. the timing census: completion marked actual against D-199's verified topline dates
  4. filings from the SEC form indexes: late filings, shelves, offerings, specialist-fund 5% stakes
  5. prices (discovery only), sizes, the POSITIVE CONTROL (readout days must move; else the run stops, exit 3)
  6. every event against its own-stock placebos: windows +1..+5, +20, +60, +120, the delayed entry, the pre-window
  7. the cells, the family-wide luck line, the NEGATIVE CONTROL (placebos as events) and a PLANTED edge
  8. the sizing of confirmation (2022-25) and the forward look (2026): counts only, no return

  .venv\\Scripts\\python.exe audit\\registry_events.py --mapped <2017-25 mapped> --census <price_cache_census.csv>
      --tickers <universe_tickers.csv> --scores <breadth_universe.csv> --readouts <backtest_events.csv>
      [--slices data\\aact_slices_monthly] --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import event_study as ES  # noqa: E402
from trial_pos.services import registry_events as RE  # noqa: E402
from trial_pos.services import sec_events as SE  # noqa: E402
from trial_pos.services.advancement_label import PHASE_RANK  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

DISCOVERY_END = date(2021, 12, 31)          # D-208: no price after this day is read by this script
CONFIRM_END = date(2025, 12, 31)
PERIODS = ("discovery 2017-21", "confirmation 2022-25", "forward 2026")
SLICES = ROOT / "data" / "aact_slices_monthly"
BIG = 1e10
BANDS = (("under $300 million", 3e8), ("$300 million to $2 billion", 2e9), ("$2 billion to $10 billion", 1e10))
OLD_OK = 0.90                               # the old update column is used if it matches the new within 3 days this often
CONTROL_RATIO = 1.5                         # readout days must move at least this much more than placebo days
CONTROL_MIN = 30
SUBSETS = ("all", "isolated", "under $2 billion", "quiet", "announced", "single asset", "model low", "model high", "Friday",
           "busy day")
ISOLATED_DAYS = 28                          # no other event of the company (any kind) within four weeks of day 0
NULL_DRAWS = 20                             # the negative control's placebo-as-event draws
KINDS = RE.KINDS + SE.KINDS
DIRECTION = {**RE.DIRECTION, **SE.DIRECTION}
HOLM_RULES = 5
Z_HOLM = 2.5758                             # one-sided 0.025 / 5: Holm's first step, the worst case
Z_FORWARD = 1.6449                          # one rule, one-sided 95%
LIST_TOP = 25


def period(d: date) -> str:
    return PERIODS[0] if d <= DISCOVERY_END else PERIODS[1] if d <= CONFIRM_END else PERIODS[2]


def pday(s):
    try:
        return date.fromisoformat((s or "").strip()[:10])
    except ValueError:
        return None


# ---- loaders (the smoke replaces these) ---------------------------------------------------------------------------
def read_manifest(folder: Path) -> list:
    f = folder / "manifest.jsonl"
    if not f.exists():
        return []
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]


def read_slices(folder: Path, ids: set) -> tuple:
    """-> (histories {nct: ([Rec], [seen_until])}, slice dates, bridge pairs, {slice: column flags})."""
    hist, until = defaultdict(list), defaultdict(list)
    snaps, flags = [], {}
    old_last, new_first = {}, {}
    for f in sorted(folder.glob("*.csv.gz")):
        d = date(int(f.name[:4]), int(f.name[4:6]), int(f.name[6:8]))
        snaps.append(d)
        with gzip.open(f, "rt", encoding="utf-8", newline="") as h:
            rd = csv.DictReader(h)
            cols = set(rd.fieldnames or [])
            extra = "enrollment" in cols                      # False: a reused quarterly slice (no D-208 columns)
            flags[d] = {"posted": "last_update_posted_date" in cols, "changed": "last_changed_date" in cols,
                        "enrollment": extra, "completion type": "primary_completion_date_type" in cols,
                        "results": "results_first_posted_date" in cols or "first_received_results_date" in cols}
            for r in rd:
                n = r.get("nct_id")
                if n not in ids:
                    continue
                rec = RE.record(r, d, extra)
                if not extra:
                    rec = RE.carry(rec, hist[n][-1] if hist[n] else None)
                if hist[n] and RE.same_content(hist[n][-1], rec):
                    until[n][-1] = d
                else:
                    hist[n].append(rec)
                    until[n].append(d)
                if flags[d]["posted"]:
                    if n not in new_first:
                        new_first[n] = (pday(r.get("last_update_posted_date")), pday(r.get("last_update_submitted_date")))
                elif flags[d]["changed"]:
                    old_last[n] = (d, pday(r.get("last_changed_date")))
    pairs = [(old_last[n][0], old_last[n][1], new_first[n][0], new_first[n][1]) for n in old_last if n in new_first]
    return {n: (hist[n], until[n]) for n in hist}, snaps, pairs, flags


def price_loader(census: Path, tickers):
    """-> (prices(cik, year) -> (adjusted closes, actual closes) or None, XBI closes, {cik: (first, last) series dates})."""
    import breadth_trade as BTA
    import price_history_queue as PQ
    from trial_pos.services import market_prices as MP
    sym_of, span = {}, {}
    with census.open(encoding="utf-8-sig", newline="") as h:
        for r in csv.DictReader(h):
            if r.get("symbol") and r.get("cache") and r["cik"].isdigit():
                sym_of.setdefault(int(r["cik"]), (r["symbol"], r["cache"]))
                a, b = pday(r.get("series_first")), pday(r.get("series_last"))
                if a and b:
                    lo, hi = span.get(int(r["cik"]), (a, b))
                    span[int(r["cik"])] = (min(lo, a), max(hi, b))
    year_sym = {}
    for f in tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("symbol") and not r.get("why"):
                    year_sym[(int(r["cik"]), int(r["year"]))] = (r["symbol"], "tiingo 2008-" if r.get("source") == "tiingo" else "yahoo 2008-")
    cache = {}

    def prices(cik: int, year: int):
        key = year_sym.get((cik, year)) or year_sym.get((cik, year - 1)) or sym_of.get(cik)
        if not key:
            return None
        if key not in cache:
            cache[key] = BTA.load_series(*key)
        return cache[key] if cache[key][0] else None

    xbi = MP.parse_chart((PQ.PRICES_2008 / "XBI.json").read_bytes()).closes
    return prices, xbi, span


def sec_rows(first: tuple, last: tuple) -> tuple:
    from trial_pos.services import sec_filings as SEC
    rows, missing, audit = [], [], Counter()
    for y, q in SEC.quarters(first, last):
        path = next((ROOT / SEC.index_local(y, q, n) for n in SEC.INDEX_NAMES if (ROOT / SEC.index_local(y, q, n)).exists()), None)
        if path is None:
            missing.append(f"{y}Q{q}")
            continue
        got, a = SE.parse_index(SEC.decode_index(path.read_bytes()).splitlines())
        rows += got
        audit.update(a)
    return rows, missing, audit


def sec_names(ciks: set) -> dict:
    import price_history_queue as PQ
    from trial_pos.services import market_dated_ticker as DT
    return DT.dated_names(PQ.index_rows(2015, 2026, ciks), ciks)


def share_facts(cik: int) -> list:
    import fetch_company_facts as FC
    from trial_pos.services import market_size as MS
    try:
        return MS.shares(FC.cache_path(cik).read_bytes())
    except OSError:
        return []


def value_as_of(facts, day):
    from trial_pos.services import market_size as MS
    return MS.value_as_of(facts, day)[0]


def same_entity(name: str, names) -> bool:
    from trial_pos.services import breadth_names as BN
    return BN.same_entity(name, names)


def normal(name: str) -> str:
    from trial_pos.services import breadth_names as BN
    return BN.normal(name)


# ---- helpers ------------------------------------------------------------------------------------------------------
def band(cap):
    if cap is None:
        return "size unknown"
    for name, ceiling in BANDS:
        if cap < ceiling:
            return name
    return "over $10 billion"


def at_or_before(closes: dict, t: date, near: int = 5):
    for k in range(near + 1):
        v = closes.get(t - timedelta(days=k))
        if v:
            return v
    return None


def fmt(x, pct=True):
    if x is None or not np.isfinite(x):
        return "   n/a"
    return f"{100 * x:+6.2f}%" if pct else f"{x:+.2f}"


def quantiles(xs, ps=(0.1, 0.25, 0.5, 0.75, 0.9)):
    xs = sorted(xs)
    return [xs[int(p * (len(xs) - 1))] for p in ps] if xs else []


# ---- the run ------------------------------------------------------------------------------------------------------
def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mapped", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--readouts", type=Path, required=True)
    ap.add_argument("--slices", type=Path, default=SLICES)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rng = np.random.default_rng(ES.SEED)
    rule("D-208: REGISTRY AND FILING EVENTS (rules fixed before; discovery returns only, to 2021-12-31; no outcome label)")

    # ---- 0. the slices ---------------------------------------------------------------------------------------------
    man = read_manifest(args.slices)
    if man:
        heads = [(m.get("archive"), set(m.get("header") or ((m.get("info") or {}).get("studies") or {}).get("header") or [])) for m in man]
        print(f"  manifest: {len(man)} archives, {min(a for a, _h in heads)} to {max(a for a, _h in heads)}; "
              f"reused from the quarterly slices (not downloaded) {sum(1 for m in man if m.get('reused_from'))}")
        for col in ("last_update_posted_date", "last_changed_date", "enrollment", "primary_completion_date_type",
                    "results_first_posted_date", "first_received_results_date", "why_stopped"):
            have = sorted(a for a, h in heads if col in h)
            print(f"    {col}: {len(have)} archives" + (f" ({have[0]} to {have[-1]})" if have else ""))
    with args.mapped.open(encoding="utf-8-sig", newline="") as h:
        uni = {r["nct_id"]: r for r in csv.DictReader(h) if (r.get("cik") or "").strip().isdigit()}
    hist, snaps, pairs, flags = read_slices(args.slices, set(uni))
    if not snaps:
        print(f"!! no slices in {args.slices}. Nothing read.")
        return 2
    print(f"  slices read: {len(snaps)} ({snaps[0]} to {snaps[-1]})")
    lay = Counter(("posted" if f["posted"] else "changed" if f["changed"] else "neither") for f in flags.values())
    print("  update column by slice: " + "; ".join(f"{k} {v}" for k, v in sorted(lay.items()))
          + f"; slices without the D-208 columns (reused; those fields compared against the last slice holding them) "
          f"{sum(1 for f in flags.values() if not f['enrollment'])}")
    br = RE.bridge(pairs)
    old_ok = br["n"] >= 100 and br["posted_within3"] >= OLD_OK
    print(f"  the old column on the same update as the new (n {br['n']:,}): equals the posted date {fmt(br['posted_exact'])}, "
          f"within 3 days {fmt(br['posted_within3'])}, equals the submitted date {fmt(br['submitted_exact'])}  ->  "
          + ("old-layout dates USED" if old_ok else "old-layout dates NOT used for returns (counted only)"))

    # ---- 1. the universe ---------------------------------------------------------------------------------------------
    rank = lambda n: PHASE_RANK.get(hist[n][0][-1].phase, -1) if n in hist else -1          # noqa: E731
    ids = sorted(n for n in uni if rank(n) >= 2)
    cik_of = {n: int(uni[n]["cik"]) for n in ids}
    by_cik = defaultdict(list)
    for n in ids:
        by_cik[cik_of[n]].append(n)
    rule("1. THE UNIVERSE")
    print(f"  mapped trials with an SEC company {len(uni):,}; seen in a slice {sum(1 for n in uni if n in hist):,}; "
          f"phase 1/2 or later {len(ids):,}; companies {len(by_cik):,}")
    names = sec_names(set(by_cik))
    ok_memo = {}

    def sponsor_ok(n: str, sp: str) -> bool:
        key = (n, sp)
        if key not in ok_memo:
            latest = hist[n][0][-1].sponsor
            ok_memo[key] = bool(sp) and (normal(sp) == normal(latest) or same_entity(sp, [x for _d, x in names.get(cik_of[n], [])]))
        return ok_memo[key]

    # ---- 2. events -------------------------------------------------------------------------------------------------
    rule("2. REGISTRY EVENTS, EVERY PERIOD (counts only)")
    snap_ix = {d: i for i, d in enumerate(snaps)}
    trial_ev, reasons, dropped = [], Counter(), Counter()
    consecutive = Counter()
    for n in ids:
        recs, until = hist[n]
        same = lambda a, b, n=n: normal(a) == normal(b) or (sponsor_ok(n, a) and sponsor_ok(n, b))       # noqa: E731
        ev, why = RE.trial_events(n, recs, same, until)
        reasons.update(why)
        for e in ev:
            dated = e.kind not in ("STALE", "RESULTS_POSTED")
            i = next((j for j, r in enumerate(recs) if j > 0 and r.updated == e.day0), None) if dated else None
            src = recs[i] if i is not None else (RE.as_of(recs, e.day0) or recs[0])
            if dated and src.updated_by == RE.CHANGED and not old_ok:
                dropped["dated by the old column (not used)"] += 1
                continue
            sp = src.sponsor
            if e.kind == "SPONSOR_CHANGE":
                old, new = e.detail.split(" > ", 1)
                if not (sponsor_ok(n, new) and not sponsor_ok(n, old)):
                    dropped["sponsor change not an arrival at the mapped company"] += 1
                    continue
            elif not sponsor_ok(n, sp):
                dropped["sponsor then is not the mapped company"] += 1
                continue
            if i is not None:
                consecutive["consecutive slices" if snap_ix[src.slice] - snap_ix[until[i - 1]] == 1 else "across a gap"] += 1
            trial_ev.append((e, cik_of[n]))
    print("  changes between records: " + "; ".join(f"{k} {v:,}" for k, v in reasons.most_common()))
    print("  events left out: " + ("; ".join(f"{k} {v:,}" for k, v in dropped.most_common()) or "none"))
    print("  dating: the change's two records in " + "; ".join(f"{k} {v:,}" for k, v in consecutive.most_common())
          + " (a gap: the trial missing from slices in between, so day 0 may be later than the change)")
    tc = Counter((e.kind, period(e.day0)) for e, _c in trial_ev)
    print(f"  {'trial-level events':<22}" + "".join(f"{p:>22}" for p in PERIODS))
    for k in RE.KINDS:
        print(f"  {k:<22}" + "".join(f"{tc[(k, p)]:>22,}" for p in PERIODS))

    # ---- 3. the timing census ----------------------------------------------------------------------------------------
    rule("3. TIMING: COMPLETION MARKED ACTUAL AGAINST D-199'S VERIFIED TOPLINE DATES (dates only)")
    with args.readouts.open(encoding="utf-8-sig", newline="") as h:
        readouts = [r for r in csv.DictReader(h) if pday(r.get("day0_trading"))]
    first_actual = {}
    for e, _c in trial_ev:
        if e.kind == "COMPLETION_ACTUAL" and (e.nct not in first_actual or e.day0 < first_actual[e.nct]):
            first_actual[e.nct] = e.day0
    leads = [(pday(r["day0_trading"]) - first_actual[r["nct_id"]]).days for r in readouts if r["nct_id"] in first_actual]
    print(f"  readouts {len(readouts)}; with a dated 'completion actual' update {len(leads)}")
    if leads:
        q = quantiles(leads)
        print(f"  topline minus the update, days: p10 {q[0]}, p25 {q[1]}, median {q[2]}, p75 {q[3]}, p90 {q[4]}")
        print(f"  the update 5 or more days BEFORE the topline: {sum(x >= 5 for x in leads) / len(leads):.0%}; "
              f"30 or more: {sum(x >= 30 for x in leads) / len(leads):.0%}; on or after it: {sum(x <= 0 for x in leads) / len(leads):.0%}")

    # ---- 4. filings ------------------------------------------------------------------------------------------------
    rule("4. FILING EVENTS FROM THE SEC FORM INDEXES")
    from trial_pos.services import sec_filings as SEC
    rows, missing, audit = sec_rows((2016, 4), SEC.LAST_QUARTER)
    print(f"  index lines {audit['lines']:,}; kept {audit['kept']:,}; malformed {audit['malformed']:,}"
          + (f"; quarters not on disk {len(missing)} ({', '.join(missing[:6])})" if missing else ""))
    subjects = set(by_cik)

    def pre_readout(cik: int, day: date) -> bool:
        for n in by_cik.get(cik, []):
            r = RE.as_of(hist[n][0], day)
            if r and r.status in RE.ACTIVE and r.pc and r.pc_type == RE.ANTICIPATED and 0 <= (r.pc - day).days <= SE.PRE_READOUT_DAYS:
                return True
        return False

    fil = SE.filings([r for r in rows if r.filed >= date(2017, 1, 1)], subjects, pre_readout)
    st, sa = SE.stakes([r for r in rows if r.filed >= date(2017, 1, 1)], subjects)
    two = sa["two_parties"] / sa["accessions"] if sa["accessions"] else 0.0
    print(f"  13D/13G accessions {sa['accessions']:,}; naming two parties {two:.0%}"
          + ("" if two >= 0.5 else "  ->  the index does not list both parties: specialist stakes NOT used"))
    print("  specialist stakes by fund (the list's positive control): "
          + (", ".join(f"{k} {v}" for k, v in sorted(sa["by_fund"].items(), key=lambda x: -x[1])[:12]) or "none"))
    if two < 0.5:
        st = []
    cur = SE.current_days(rows, subjects)

    # ---- company-level events ---------------------------------------------------------------------------------------
    raw = [dict(kind=e.kind, cik=c, day0=e.day0, ncts=[e.nct], detail=e.detail) for e, c in trial_ev]
    raw += [dict(kind=f.kind, cik=f.cik, day0=f.day0, ncts=[], detail=f.detail) for f in fil + st]
    grouped = defaultdict(list)
    for x in raw:
        grouped[(x["cik"], x["kind"], x["day0"])].append(x)
    merged = []
    for (c, k, d), xs in grouped.items():
        merged.append(dict(kind=k, cik=c, day0=d, ncts=sorted({n for x in xs for n in x["ncts"]}), detail=xs[0]["detail"]))
    events = SE.dedupe(merged, key=lambda x: (x["cik"], x["kind"]), day=lambda x: x["day0"])
    with args.scores.open(encoding="utf-8-sig", newline="") as h:
        score = {}
        for r in csv.DictReader(h):
            try:
                score[r["nct_id"]] = float(r["raw"]) - float(r["phase_rate"])
            except (ValueError, KeyError):
                pass
    cuts = np.quantile(list(score.values()), [1 / 3, 2 / 3]) if score else (0.0, 0.0)
    daily = Counter(x["day0"] for x in events if x["kind"] in RE.KINDS and period(x["day0"]) == PERIODS[0])
    busy_cut = float(np.quantile(list(daily.values()), 0.9)) if daily else math.inf
    for x in events:
        x["period"] = period(x["day0"])
        x["quiet"] = not SE.announced(cur.get(x["cik"], []), x["day0"])
        active = [n for n in by_cik.get(x["cik"], []) if (lambda r: r is not None and r.status in RE.ACTIVE)(RE.as_of(hist[n][0], x["day0"]))]
        x["single"] = len(active) == 1
        sc = [score[n] for n in x["ncts"] if n in score]
        x["tercile"] = "" if not sc else "low" if np.mean(sc) <= cuts[0] else "high" if np.mean(sc) > cuts[1] else "middle"
        x["friday"] = x["day0"].weekday() == 4
        x["isolated"] = True
        x["busy"] = daily.get(x["day0"], 0) >= busy_cut and x["kind"] in RE.KINDS
    by_company = defaultdict(list)
    for x in events:
        by_company[x["cik"]].append(x)
    for xs in by_company.values():
        xs.sort(key=lambda x: x["day0"])
        for a, b in zip(xs, xs[1:]):
            if (b["day0"] - a["day0"]).days <= ISOLATED_DAYS:
                a["isolated"] = b["isolated"] = False
    cc = Counter((x["kind"], x["period"]) for x in events)
    print(f"\n  {'company-level events':<22}" + "".join(f"{p:>22}" for p in PERIODS))
    for k in KINDS:
        print(f"  {k:<22}" + "".join(f"{cc[(k, p)]:>22,}" for p in PERIODS))

    # ---- 5. prices, sizes, the positive control ------------------------------------------------------------------------
    rule("5. PRICES (discovery only, nothing after 2021-12-31), SIZES AND THE POSITIVE CONTROL")
    prices, xbi, span = price_loader(args.census, args.tickers)
    xbi = {d: v for d, v in xbi.items() if d <= DISCOVERY_END}
    series_memo, facts = {}, {}

    def series(cik: int, year: int):
        key = (cik, year)
        if key not in series_memo:
            px = prices(cik, year)
            s = ES.make_series({d: v for d, v in px[0].items() if d <= DISCOVERY_END}, xbi, DISCOVERY_END) if px else None
            series_memo[key] = (s, {d: v for d, v in px[1].items() if d <= DISCOVERY_END} if px else {})
        return series_memo[key]

    def cap(cik: int, day: date):
        if cik not in facts:
            facts[cik] = share_facts(cik)
        v = value_as_of(facts[cik], day) if facts[cik] else None
        px = at_or_before(series(cik, day.year)[1], day) if day <= DISCOVERY_END else None
        return v * px if v and px else None

    mapped_cik = {n: int(r["cik"]) for n, r in uni.items()}
    ctrl_e, ctrl_p = [], []
    for r in readouts:
        d, c = pday(r["day0_trading"]), mapped_cik.get(r["nct_id"])
        if not d or not c or d > DISCOVERY_END:
            continue
        s = series(c, d.year)[0]
        i = ES.entry_index(s, d) if s else None
        if i is None or i < 3:
            continue
        v, stt = ES.window(s, i - 3, 4)
        if v is None:
            continue
        pl = ES.placebo_entries(s, d, [i], rng, 50)
        ps = [ES.window(s, int(p) - 3, 4)[0] for p in pl if p >= 3]
        ps = [abs(x) for x in ps if x is not None]
        if len(ps) >= 10:
            ctrl_e.append(abs(v))
            ctrl_p.append(float(np.mean(ps)))
    ratio = float(np.mean(ctrl_e) / np.mean(ctrl_p)) if ctrl_e else float("nan")
    print(f"  POSITIVE CONTROL: D-199 readouts to 2021 priced {len(ctrl_e)}; mean |abnormal return| days -2 to +1 "
          f"{fmt(np.mean(ctrl_e) if ctrl_e else None)} against {fmt(np.mean(ctrl_p) if ctrl_p else None)} on placebo days: "
          f"ratio {ratio:.2f} (needs {CONTROL_RATIO})")
    if not (len(ctrl_e) >= CONTROL_MIN and ratio >= CONTROL_RATIO):
        print("!! the positive control FAILED: the prices or the dates are broken. Nothing else is read.")
        return 3

    disc = [x for x in events if x["period"] == PERIODS[0]]
    blocked = defaultdict(list)
    for x in disc:
        s = series(x["cik"], x["day0"].year)[0]
        i = ES.entry_index(s, x["day0"]) if s else None
        if i is not None:
            blocked[(x["cik"], x["day0"].year, x["kind"])].append(i)       # placebos avoid this kind only (D-208 smoke)
    left = Counter()
    rows_out, kept = [], []
    for x in disc:
        s = series(x["cik"], x["day0"].year)[0]
        i = ES.entry_index(s, x["day0"]) if s else None
        if i is None:
            left["no price at day 0"] += 1
            continue
        x["cap"] = cap(x["cik"], x["day0"])
        x["band"] = band(x["cap"])
        if x["cap"] is not None and x["cap"] >= BIG:
            left["over $10 billion"] += 1
            continue
        pl = ES.placebo_entries(s, x["day0"], blocked[(x["cik"], x["day0"].year, x["kind"])], rng)
        if len(pl) < ES.MIN_PLACEBOS:
            left["too few placebo days"] += 1
            continue
        dr = DIRECTION[x["kind"]]
        for k in ES.WINDOWS:
            t, ps, stt = ES.event_values(s, i, pl, k, dr)
            ok = t is not None and len(ps) >= ES.MIN_PLACEBOS
            x[f"net{k}"] = t - float(ps.mean()) if ok else float("nan")
            x[f"raw{k}"] = t if t is not None else float("nan")
            x[f"pl{k}"] = ps if ok else None
            x[f"vanished{k}"] = stt == ES.VANISHED
            j = i + ES.LAG if i + ES.LAG < len(s.days) else None
            if j is not None:
                td, psd, _s = ES.event_values(s, j, pl + ES.LAG, k, dr)
                x[f"late{k}"] = td - float(psd.mean()) if td is not None and len(psd) >= ES.MIN_PLACEBOS else float("nan")
            else:
                x[f"late{k}"] = float("nan")
        pe = ES.pre(s, i)
        pp = [ES.pre(s, int(p)) for p in pl]
        pp = [v for v in pp if v is not None]
        x["pre"] = dr * (pe - float(np.mean(pp))) if pe is not None and len(pp) >= ES.MIN_PLACEBOS else float("nan")
        kept.append(x)
    print(f"  discovery company events {len(disc):,}; studied {len(kept):,}; left out: "
          + "; ".join(f"{k} {v:,}" for k, v in left.most_common()))
    print("  by size band: " + "; ".join(f"{k} {v:,}" for k, v in Counter(x['band'] for x in kept).most_common()))

    # ---- noise -----------------------------------------------------------------------------------------------------------
    rule("6. THE NOISE, MEASURED (placebo days, every studied event's stock; long side)")
    sd_of = {}
    for k in ES.WINDOWS:
        allp = [p for x in kept if x[f"pl{k}"] is not None for p in (x[f"pl{k}"] * DIRECTION[x["kind"]])]
        sd_of[k] = float(np.std(allp)) if allp else float("nan")
        by = defaultdict(list)
        for x in kept:
            if x[f"pl{k}"] is not None:
                by[x["band"]] += list(x[f"pl{k}"] * DIRECTION[x["kind"]])
        print(f"  +1..+{k:<3} SD {fmt(sd_of[k])}; " + "; ".join(f"{b} {fmt(float(np.std(v)))}" for b, v in sorted(by.items())))

    # ---- 7. the cells ---------------------------------------------------------------------------------------------------
    rule("7. DISCOVERY CELLS: NET OF OWN-STOCK PLACEBOS, IN THE TRADE'S DIRECTION (exploration, no verdict)")

    def in_subset(x, sub):
        return {"all": True, "isolated": x["isolated"], "under $2 billion": x["cap"] is not None and x["cap"] < 2e9, "quiet": x["quiet"],
                "announced": not x["quiet"], "single asset": x["single"], "model low": x["tercile"] == "low",
                "model high": x["tercile"] == "high", "Friday": x["friday"], "busy day": x["busy"]}[sub]

    cells, members, actual, placebo = [], {}, {}, {}
    cell_keys = {k: [] for k in ES.WINDOWS}
    for k in ES.WINDOWS:
        cols = []
        for kind in KINDS:
            for sub in SUBSETS:
                cols.append([in_subset(x, sub) and x["kind"] == kind for x in kept])
                cell_keys[k].append((kind, sub))
        members[k] = np.array(cols, bool).T if cols and kept else np.zeros((len(kept), 0), bool)
        actual[k] = np.array([x[f"net{k}"] for x in kept], float)
        placebo[k] = ES.pack([x[f"pl{k}"] for x in kept])
    luck95, fam_p, maxes = ES.luck(members, actual, placebo)
    head = {k: [i for i, (_kind, sub) in enumerate(cell_keys[k]) if sub == "all"] for k in ES.WINDOWS}
    luck95_head, fam_head, _m = ES.luck({k: members[k][:, head[k]] for k in ES.WINDOWS}, actual, placebo)
    head_p = {(cell_keys[k][i][0], k): float(fam_head[k][j]) for k in ES.WINDOWS for j, i in enumerate(head[k])}
    for k in ES.WINDOWS:
        for ci, (kind, sub) in enumerate(cell_keys[k]):
            m = members[k][:, ci] & np.isfinite(actual[k])
            v = actual[k][m]
            if len(v) < ES.MIN_CELL:
                continue
            grp = [x["cik"] for x, keep in zip(kept, m) if keep]
            lo, hi = ES.cluster_interval(v, grp)
            rawv = np.array([x[f"raw{k}"] for x, keep in zip(kept, m) if keep], float)
            late = np.array([x[f"late{k}"] for x, keep in zip(kept, m) if keep], float)
            prev = np.array([x["pre"] for x, keep in zip(kept, m) if keep], float)
            c = ES.Cell(kind, sub, k, len(v), len(set(grp)), float(v.mean()), lo, hi, ES.without_top(v, grp),
                        float(np.nanmean(rawv)) - ES.cost(k, DIRECTION[kind]), ES.tstat(v))
            cells.append(dict(c._asdict(), family_p=float(fam_p[k][ci]), late_net=float(np.nanmean(late)),
                              pre_net=float(np.nanmean(prev)), vanished=int(sum(x[f"vanished{k}"] for x, keep in zip(kept, m) if keep)),
                              isolated_net=float("nan"), headline_p=head_p.get((kind, k), float("nan")) if sub == "all" else float("nan"),
                              flag=""))
    iso = {(c["kind"], c["k"]): c["mean_net"] for c in cells if c["subset"] == "isolated"}
    for c in cells:
        c["isolated_net"] = iso.get((c["kind"], c["k"]), float("nan"))
        cand = (c["lo"] > 0 and c["without_top"] > 0 and c["raw_after_cost"] > 0 and c["late_net"] > 0
                and np.isfinite(c["isolated_net"]) and c["isolated_net"] > 0)
        c["flag"] = "CANDIDATE" if cand else "REVERSED" if c["hi"] < 0 and c["without_top"] < 0 else ""
    print(f"  cells {len(cells):,} (kinds x subsets x windows, at least {ES.MIN_CELL} events); family luck line: the largest |t| "
          f"under placebo swaps reaches {luck95:.2f} at its 95th percentile; over the headline cells alone (every kind and window, "
          f"subset 'all'; fixed before the run) {luck95_head:.2f}")
    print("  net: against own-stock placebos; no top3: the 3 largest companies out; after cost: the raw hedged trade less a"
          " round trip (and borrow on shorts); late in: entering a day later; isolated: no other event within 4 weeks;"
          " pre: days -20..0 (a registry that LAGS the news shows here); fam p: against every cell's luck line; head p (the"
          " headline rows): against the headline cells' line")
    print(f"  {'kind':<18}{'subset':<17}{'win':>4}{'n':>6}{'cos':>5}{'net':>9}{'95% interval':>20}{'no top3':>9}"
          f"{'after cost':>11}{'late in':>9}{'isolated':>9}{'pre':>9}{'t':>7}{'fam p':>7}  flag")

    def show(c):
        print(f"  {c['kind']:<18}{c['subset']:<17}{c['k']:>4}{c['n']:>6}{c['companies']:>5}{fmt(c['mean_net']):>9}"
              f"  [{fmt(c['lo'])}, {fmt(c['hi'])}]{fmt(c['without_top']):>9}{fmt(c['raw_after_cost']):>11}"
              f"{fmt(c['late_net']):>9}{fmt(c['isolated_net']):>9}{fmt(c['pre_net']):>9}{c['t']:>7.2f}{c['family_p']:>7.3f}  {c['flag']}")
    for kind in KINDS:
        for c in cells:
            if c["kind"] == kind and c["subset"] == "all":
                show(c)
                print(f"{'':>40}head p {c['headline_p']:.3f}")
    print(f"\n  the {LIST_TOP} cells of largest |t| (any subset):")
    for c in sorted(cells, key=lambda c: -abs(c["t"]) if np.isfinite(c["t"]) else 0)[:LIST_TOP]:
        show(c)
    flagged = [c for c in cells if c["flag"] == "CANDIDATE"]
    print(f"\n  CANDIDATE cells (interval above 0, holds without the top 3, after costs, entering a day late and on isolated events): "
          f"{len(flagged)}; of them beyond the family luck line (family p < 0.05): {sum(c['family_p'] < 0.05 for c in flagged)}")

    # ---- controls ----------------------------------------------------------------------------------------------------
    nrng = np.random.default_rng(ES.SEED + 1)
    any_hit, per_cell, cells_n = 0, 0, 0
    for _draw in range(NULL_DRAWS):
        hit = False
        for k in ES.WINDOWS:
            v = ES.null_draw(placebo[k], actual[k], nrng)
            t = ES.cell_t(members[k], v)
            p = ES.family_p(t, maxes)
            hit = hit or bool(np.nanmin(p, initial=1.0) < 0.05)
            if _draw == 0:
                for ci in range(members[k].shape[1]):
                    m = members[k][:, ci] & np.isfinite(v)
                    if m.sum() < ES.MIN_CELL:
                        continue
                    lo, hi = ES.cluster_interval(v[m], [x["cik"] for x, keep in zip(kept, m) if keep], reps=500)
                    cells_n += 1
                    per_cell += lo > 0 or hi < 0
        any_hit += hit
    share = any_hit / NULL_DRAWS
    print(f"  NEGATIVE CONTROL: in {any_hit} of {NULL_DRAWS} placebo-as-event draws some cell beats the family luck line "
          f"({share:.0%}; about 5% expected)" + ("" if any_hit <= 3 else "  !! TOO MANY: the machinery finds noise"))
    print(f"    beside: in one draw {per_cell} of {cells_n} cells' own 95% intervals exclude 0 (cells overlap heavily, so this"
          " share swings far from 5% by chance; the luck line is the guard)")
    big = max((c for c in cells if c["subset"] == "all" and c["k"] == 20), key=lambda c: c["n"], default=None)
    if big:
        ci = cell_keys[20].index((big["kind"], "all"))
        m = members[20][:, ci] & np.isfinite(actual[20])
        v = actual[20][m]
        delta = 3 * float(np.std(v, ddof=1)) / math.sqrt(len(v))
        lo, _hi = ES.cluster_interval(v - v.mean() + delta, [x["cik"] for x, keep in zip(kept, m) if keep])
        print(f"  PLANTED EDGE: {big['kind']} +20 days recentred to +{100 * delta:.2f}% (3 standard errors): interval lower "
              f"{fmt(lo)}  ->  {'FOUND' if lo > 0 else '!! NOT FOUND'}")

    # ---- 8. sizing -----------------------------------------------------------------------------------------------------
    rule("8. SIZING: CONFIRMATION (2022-25, Holm over 5 rules) AND THE FORWARD LOOK (2026), +20 days; counts only")
    last_band = {}
    for x in sorted(kept, key=lambda x: x["day0"]):
        last_band[x["cik"]] = x["band"]
    print(f"  {'kind':<18}{'disc n':>8}{'net SD':>9}{'conf n':>8}{'conf finds':>11}{'2026 n':>8}{'2026 finds':>11}")
    for kind in KINDS:
        v = np.array([x["net20"] for x in kept if x["kind"] == kind and np.isfinite(x["net20"])])
        sd = float(np.std(v, ddof=1)) if len(v) > 2 else sd_of[20]
        later = [x for x in events if x["kind"] == kind and x["period"] != PERIODS[0] and last_band.get(x["cik"], "size unknown") != "over $10 billion"
                 and x["cik"] in span and span[x["cik"]][0] <= x["day0"] <= span[x["cik"]][1]]
        nc = sum(x["period"] == PERIODS[1] for x in later)
        nf = sum(x["period"] == PERIODS[2] for x in later)
        print(f"  {kind:<18}{len(v):>8}{fmt(sd):>9}{nc:>8}{fmt(ES.mde(sd, nc, Z_HOLM)):>11}{nf:>8}{fmt(ES.mde(sd, nf, Z_FORWARD)):>11}")
    print("  ('finds': the smallest net return per event the test detects with 80% power; event counts are company-level,"
          " priced by the census's series dates, sizes from each company's last discovery-period size)")

    # ---- files ---------------------------------------------------------------------------------------------------------
    args.out_dir.mkdir(parents=True, exist_ok=True)
    base = ["period", "kind", "cik", "day0", "ncts", "detail", "quiet", "single", "tercile", "friday", "busy"]
    ret = ["band"] + [f"{p}{k}" for k in ES.WINDOWS for p in ("net", "raw", "late")] + ["pre"]
    with (args.out_dir / "registry_events.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(base + ret)
        studied = {id(x) for x in kept}
        for x in sorted(events, key=lambda x: (x["day0"], x["cik"], x["kind"])):
            row = [x["period"], x["kind"], x["cik"], x["day0"].isoformat(), ";".join(x["ncts"]), x["detail"][:80],
                   int(x["quiet"]), int(x["single"]), x["tercile"], int(x["friday"]), int(x["busy"])]
            if id(x) in studied:
                row += [x["band"]] + [("" if not np.isfinite(x[f"{p}{k}"]) else f"{x[f'{p}{k}']:.6f}") for k in ES.WINDOWS
                                      for p in ("net", "raw", "late")] + ["" if not np.isfinite(x["pre"]) else f"{x['pre']:.6f}"]
            else:
                row += [""] * len(ret)
            w.writerow(row)
    with (args.out_dir / "discovery_cells.csv").open("w", newline="", encoding="utf-8") as h:
        if cells:
            w = csv.DictWriter(h, fieldnames=list(cells[0]))
            w.writeheader()
            w.writerows(cells)
    (args.out_dir / "registry_events.json").write_text(json.dumps(dict(
        slices=len(snaps), bridge=br, old_dates_used=old_ok, control_ratio=ratio, controls=len(ctrl_e),
        studied=len(kept), cells=len(cells), luck95=luck95, luck95_headline=luck95_head, candidates=len(flagged), null_share=share),
        indent=1), encoding="utf-8")
    print("\n  written registry_events.csv (returns for discovery rows only), discovery_cells.csv, registry_events.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
