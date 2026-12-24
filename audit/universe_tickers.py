"""D-206 (2026-12-23): the ticker AT THE TIME for every breadth-universe company the caches do not cover,
by D-197's chain unchanged, and its price series cached.

For each company in to_fetch.csv and each year it has a readout: SEC's name for the company on that date;
the symbols its own documents state (the corpora, including --docs, the breadth sweep of the companies gone
since); its current ticker; Yahoo's then Tiingo's record of each candidate; the first whose source name
agrees with SEC's name on the date (D-197). The chosen symbol's daily series lands in the 2008-on caches.
Writes universe_tickers.csv (company, year, symbol, basis, source, why). No return is computed.
TIINGO_TOKEN from the environment (never an argument, D-197); without it, Yahoo only.

  .venv\\Scripts\\python.exe audit\\universe_tickers.py --to-fetch <to_fetch.csv> --mapped <mapped files>
      [--docs <extra corpus csv>] --out-dir <run folder>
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

import price_history_queue as PQ  # noqa: E402
import tiingo_coverage as TC  # noqa: E402
from trial_pos.services import breadth_names as BN  # noqa: E402
from trial_pos.services import market_dated_ticker as DT  # noqa: E402
from trial_pos.services import market_prices as MP  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

OUT = "universe_tickers.csv"
REVIEW = "d206_name_matches.csv"
SEC_LIST = ROOT / "data" / "sec" / "cik-lookup-data.txt"
PLACEBO_N = 200
CONFLICT_DAYS = 730


def sec_word_counts():
    """SEC's every filer name (cik-lookup-data.txt: NAME:CIK:) -> stem counts; None when the file is absent."""
    if not SEC_LIST.exists():
        return None
    with SEC_LIST.open(encoding="latin-1") as h:
        return BN.word_counts(line.rsplit(":", 2)[0] for line in h if ":" in line)


def readout_days(mapped_files, ciks: set) -> dict:
    """{cik: sorted first readout date of each year}."""
    by = defaultdict(dict)
    for f in mapped_files:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                c = (r.get("cik") or "").strip()
                if not c.isdigit() or int(c) not in ciks or not r.get("primary_completion"):
                    continue
                d = date.fromisoformat(r["primary_completion"][:10])
                y = by[int(c)]
                y[d.year] = min(y.get(d.year, d), d)
    return {c: sorted(v.values()) for c, v in by.items()}


def main(prices=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--to-fetch", type=Path, required=True)
    ap.add_argument("--mapped", type=Path, nargs="+", required=True)
    ap.add_argument("--docs", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    rule("D-206, THE TICKER AT THE TIME FOR EACH UNCOVERED COMPANY (D-197's chain; prices cached; no return computed)")
    token = os.environ.get("TIINGO_TOKEN", "").strip()
    print(f"  Tiingo: {'token given' if token else 'no TIINGO_TOKEN: Yahoo only (companies gone since mostly stay unpriced)'}")
    want = {}
    with args.to_fetch.open(encoding="utf-8-sig", newline="") as h:
        for r in csv.DictReader(h):
            if (r.get("cik") or "").strip().isdigit():
                want.setdefault(int(r["cik"]), set()).update((r.get("candidate_symbols") or "").split())
    days = readout_days(args.mapped, set(want))
    items = [(c, d) for c in sorted(days) for d in days[c]]
    print(f"  companies {len(want):,}; company-years to date {len(items):,}")
    if not items:
        return 0
    ciks = set(days)
    names = DT.dated_names(PQ.index_rows(min(d for _c, d in items).year - 2, max(d for _c, d in items).year, ciks), ciks)
    print(f"  companies with dated SEC names {len(names):,} of {len(ciks):,}")
    nearby, _here = PQ.stated_by_company(ciks, PQ.DOC_FILES, list(args.docs))
    print(f"  companies with symbols stated in their documents {sum(1 for c in ciks if nearby.get(c)):,}")
    px = prices or PQ.Prices(token)
    lists = TC.parse(TC.CACHE.read_bytes()) if TC.CACHE.exists() else None      # Tiingo's free list: the pre-check
    print(f"  Tiingo's free list for the pre-check: {'loaded, ' + format(len(lists), ',') + ' symbols' if lists else 'absent (every candidate is asked)'}")
    skipped_requests = 0
    counts = sec_word_counts()
    print(f"  SEC's name list for the rarity rule: {'loaded, ' + format(len(counts), ',') + ' stems' if counts else 'absent: the shared-word path is off'}")
    import random as _random
    all_ciks = sorted(names)
    owner = defaultdict(list)                 # symbol -> [(cik, day)] verified by D-197's chain this run
    review, guard = [], Counter()
    d197_pairs = []                           # (source name, cik) of D-197's own acceptances: recall and placebo

    def tiingo_possible(sym, day):
        """False when Tiingo's own list shows no listing of the symbol trading around day 0: no request is spent."""
        if lists is None:
            return True
        return any(a <= day + timedelta(days=7) and b >= day - timedelta(days=30)
                   for a, b, _x, _k in lists.get(sym.upper(), []))
    rows, tally, n = [], Counter(), 0
    verified = defaultdict(list)        # symbols already agreed for a company: tried again, still checked
    first = []                                # pass 1: D-197's chain for every company-year
    for cik, day in items:
        sec = DT.name_on(names.get(cik, []), day)
        current = sorted(want.get(cik, ()))
        cands = DT.candidates((), nearby.get(cik, ()), current[0] if current else "", day)
        have = {x for x, _b in cands}
        extra = [(s, "an earlier run's symbol for this company") for s in current[1:] if s not in have]
        extra += [(s, "this company's symbol verified for an earlier year") for s in verified[cik] if s not in have | {x for x, _b in extra}]
        cands = list(cands) + extra
        recs = {}
        for sym, _b in cands:
            recs[(sym, "yahoo")] = px.record(sym, "yahoo")
            if not DT.agrees(recs[(sym, "yahoo")], sec or "", day)[0]:
                if tiingo_possible(sym, day):
                    recs[(sym, "tiingo")] = px.record(sym, "tiingo")
                else:
                    skipped_requests += 1
            if DT.agrees(recs[(sym, "yahoo")], sec or "", day)[0] or DT.agrees(recs.get((sym, "tiingo")), sec or "", day)[0]:
                break
        ch = DT.choose(cands, recs, sec, day)
        if not ch.why and ch.symbol:
            owner[ch.symbol].append((cik, day))
            if ch.symbol not in verified[cik]:
                verified[cik].append(ch.symbol)
            r0 = recs.get((ch.symbol, ch.source))
            if r0 is not None and r0.name:
                d197_pairs.append((r0.name, cik))
        first.append((cik, day, sec, cands, recs, ch))
    for cik, day, sec, cands, recs, ch in first:           # pass 2: the D-206 rule over the refusals, all owners known
        if ch.why and sec and cands:                               # D-206: the name rule, after D-197's own chain refuses
            all_names = [n for _d, n in names.get(cik, [])]
            others = _random.Random(cik).sample([c for c in all_ciks if c != cik], min(PLACEBO_N, max(len(all_ciks) - 1, 0)))
            for sym, basis in cands:
                hit = None
                for source in ("yahoo", "tiingo"):
                    rec = recs.get((sym, source))
                    ok, how = BN.accept(rec, all_names, day, nearby.get(cik, []), sym, (lists or {}).get(sym.upper()) if lists else None, counts)
                    if not ok:
                        continue
                    why_not = ""
                    if rec.name:
                        clash = [c for c in others if BN.same_entity(rec.name, [n for _d, n in names.get(c, [])], counts)]
                        if clash:
                            why_not = f"placebo: the source name also matches company {clash[0]}"
                    taken = [c for c, d in owner.get(sym, []) if c != cik and abs((d - day).days) <= CONFLICT_DAYS]
                    if not why_not and taken:
                        why_not = f"conflict: {sym} verified for company {taken[0]} near this date"
                    review.append((cik, day, " | ".join(sorted(set(all_names)))[:300], sym, source, rec.name, how, why_not or "ACCEPTED"))
                    if why_not:
                        guard[why_not.split(":")[0]] += 1
                        continue
                    hit = DT.Choice(sym, f"{basis}; {how}", source, "")
                    break
                if hit:
                    ch = hit
                    break
        if ch.symbol and not ch.why:
            px.closes_and_volume(ch.symbol, ch.source)           # caches the series; nothing is computed from it here
            if ch.symbol not in verified[cik]:
                verified[cik].append(ch.symbol)
        tally["priced" if ch.symbol and not ch.why else (ch.why or "no candidate")[:60]] += 1
        rows.append((cik, day.year, day, sec or "", ch.symbol, ch.basis, ch.source, ch.why))
        n += 1
        if n % 200 == 0:
            print(f"    {n:,} of {len(items):,}", flush=True)
    by_rule = sum(1 for r in rows if "D-206" in (r[5] or ""))
    rule("THE D-206 NAME RULE'S FALSE-POSITIVE CHECKS")
    if d197_pairs:
        rec_ok = sum(1 for nm, c in d197_pairs if BN.same_entity(nm, [n for _d, n in names.get(c, [])], counts))
        rng = _random.Random(206)
        shuffled = [(nm, rng.choice([x for x in all_ciks if x != c])) for nm, c in d197_pairs for _ in range(5)]
        fa = sum(1 for nm, c in shuffled if BN.same_entity(nm, [n for _d, n in names.get(c, [])], counts))
        print(f"  recall on D-197's own {len(d197_pairs):,} accepted pairs: {rec_ok:,} ({rec_ok / len(d197_pairs):.1%})")
        print(f"  FALSE ACCEPTANCE on {len(shuffled):,} shuffled pairs (a source name against another company's SEC names): "
              f"{fa:,} ({fa / len(shuffled):.2%})")
    print(f"  D-206 candidates refused by its guards: " + ("; ".join(f"{k} {v:,}" for k, v in guard.most_common()) or "none"))
    print(f"  priced by D-197's chain {tally['priced'] - by_rule:,}; by the D-206 name rule {by_rule:,}; Tiingo requests skipped by the "
          f"pre-check {skipped_requests:,}")
    print("  company-years: " + "; ".join(f"{k} {v:,}" for k, v in tally.most_common(12)) + ("; ..." if len(tally) > 12 else ""))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("cik", "year", "first_readout", "sec_name", "symbol", "basis", "source", "why"))
        w.writerows(rows)
    with (args.out_dir / REVIEW).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("cik", "first_readout", "sec_names", "symbol", "source", "source_name", "rule", "decision"))
        w.writerows(review)
    print(f"  written {OUT} ({len(rows):,} company-years) and {REVIEW} ({len(review):,} D-206 candidates, each to review)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
