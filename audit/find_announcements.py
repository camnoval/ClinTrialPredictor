#!/usr/bin/env python3
"""D-159 (2026-12-16): step 2 of the market reaction test, each reachable US-route trial's
announcement day by SEC's full-text search (services/market_events.py states the rules).

Reads step 1's routed trials (`market_reaction_reachable_mapped.csv`, in the same run folder),
the AACT intervention tables (drug names), and the endpoint met labels (only to check that
finding a day does not follow the outcome). Every response is cached in data\\market\\efts\\ under
its request's hash, so a rerun asks only for what is missing. Writes the events and the owner's
50-row hand-check sheet into the run folder (no label in either).

  .venv\\Scripts\\python.exe audit\\find_announcements.py --run-dir <run folder> --contact you@x
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

MAPPED_FILE = "market_reaction_reachable_mapped.csv"
EVENTS_FILE = "market_reaction_events.csv"
HANDCHECK_FILE = "market_reaction_handcheck.csv"
FORM_FILE = "market_reaction_query_form.json"
CACHE = ROOT / "data" / "market" / "efts"
CACHE_MANIFEST = ROOT / "data" / "market" / "efts.manifest.jsonl"
AACT = Path("data") / "aact"
AACT_LABELS = AACT / RF.TRIAL_LABELS
MIN_INTERVAL = 1 / 3              # at most 3 requests a second (D-159 RESULT: a 403 at up to 5)
BACKOFF = (2, 4, 8, 16, 32, 64)    # 429, 5xx, or an error page with HTTP 200
BLOCKED_WAITS = (60, 300, 600, 600)  # 403: SEC's rate-limit block lasts about ten minutes
NETWORK_WAITS = (10, 30, 60, 120, 300, 600)  # the owner's connection dropped (v13's run: DNS failed)
TIMEOUT = 60
USER_AGENT = "trial_pos market-reaction research"
QUESTION = "is this the announcement of this trial's main result? (yes/no)"


class QueryRefused(Exception):
    """SEC's edge refused this query's text while a plain query for the same company passed."""


class QueryFailed(QueryRefused):
    """D-190: one query kept answering a server error (500 to 504) after every backoff while a plain query
    for the same window passed: this query, not SEC. Its callers skip it as a refused query; nothing
    is cached, so a rerun asks again."""

    def __init__(self, q: str, status: int):
        super().__init__(q)
        self.status = status


class Fetcher:
    def __init__(self, contact: str):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"{USER_AGENT} {contact}", "Accept-Encoding": "gzip"})
        self.last, self.fetched, self.cached, self.blocked = 0.0, 0, 0, 0
        self.failed = 0                                  # D-190: queries skipped after server errors
        self.started = time.monotonic()
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"  cache: {sum(1 for _ in CACHE.glob('*.json')):,} responses already held in "
              f"{CACHE.relative_to(ROOT)}; pace at most {1 / MIN_INTERVAL:.0f} requests a second", flush=True)

    def plain_passes(self, params: dict) -> bool:
        """After a 403: does a plain query for the same company and window still pass? (The
        D-159 RESULT diagnosis: yes when the edge refuses a query's text, no when it blocks the
        address.) Waits 30 seconds first; caches nothing."""
        time.sleep(30)
        plain = {**params, "q": '"topline"', "from": "0"}
        self.last = time.monotonic()
        r = self.get(plain)
        return r.status_code == 200

    def get(self, params: dict):
        """One GET; a dropped connection (DNS, reset, timeout) is waited out (NETWORK_WAITS),
        then the run stops cleanly: the cache keeps everything fetched."""
        import requests
        waits = list(NETWORK_WAITS)
        while True:
            try:
                return self.s.get(ME.EFTS_URL, params=params, timeout=TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if not waits:
                    raise SystemExit(f"!! the connection to efts.sec.gov stayed down through "
                                     f"{len(NETWORK_WAITS)} waits ({type(e).__name__}). Stopped; the "
                                     f"cache keeps what was fetched ({self.fetched:,} this run), so a "
                                     "rerun resumes.")
                wait = waits.pop(0)
                print(f"    {time.strftime('%H:%M:%S')} connection dropped after {self.fetched:,} fetched "
                      f"({type(e).__name__}); waiting {wait} s", flush=True)
                time.sleep(wait)

    def page(self, params: dict) -> tuple:
        path = CACHE / ME.cache_name(params)
        if path.exists():
            self.cached += 1
            return ME.parse_page(path.read_bytes()) + (path,)
        soft, hard = list(BACKOFF), list(BLOCKED_WAITS)
        while True:
            gap = time.monotonic() - self.last
            if gap < MIN_INTERVAL:
                time.sleep(MIN_INTERVAL - gap)
            self.last = time.monotonic()
            r = self.get(params)
            why = f"HTTP {r.status_code}"
            if r.status_code == 403:
                # say what SEC said: its rate-limit page and its undeclared-tool page differ
                head = " ".join(r.content[:400].decode("utf-8", "replace").split())[:240]
                self.blocked += 1
                if self.plain_passes(params):
                    raise QueryRefused(params["q"])     # this query's text, not the address
                if hard:
                    wait = hard.pop(0)
                    print(f"    {time.strftime('%H:%M:%S')} HTTP 403 after {self.fetched:,} fetched "
                          f"(waiting {wait} s): {head}", flush=True)
                    time.sleep(wait)
                    continue
                raise SystemExit(f"!! EDGAR full-text search kept answering 403 after "
                                 f"{len(BLOCKED_WAITS)} waits (last: {head}). Stopped; the cache keeps "
                                 f"what was fetched ({self.fetched:,} this run), so a rerun resumes.")
            if r.status_code == 200:
                try:
                    parsed = ME.parse_page(r.content)      # an error page is never cached
                except ValueError as e:
                    why = str(e)                           # SEC's rate-limit page: wait, retry
                else:
                    tmp = path.with_suffix(".partial")
                    tmp.write_bytes(r.content)
                    tmp.replace(path)
                    self.fetched += 1
                    if self.fetched % 200 == 0:
                        mins = (time.monotonic() - self.started) / 60
                        print(f"    ... {self.fetched:,} fetched, {self.cached:,} from the cache, "
                              f"{mins:.0f} min", flush=True)
                    return parsed + (path,)
            if r.status_code in (200, 429, 500, 502, 503, 504) and soft:
                time.sleep(soft.pop(0))
                continue
            if r.status_code in (500, 502, 503, 504) and self.plain_passes(params):
                # D-190 (run 20261221_1741_history_corpus stopped on one study code's HTTP 500): this query's text
                self.failed += 1
                print(f"    {time.strftime('%H:%M:%S')} {why} for {params['q'][:60]!r} after every wait, while a plain "
                      "query passes: skipped as refused (not cached; a rerun asks again)", flush=True)
                raise QueryFailed(params["q"], r.status_code)
            raise SystemExit(f"!! EDGAR full-text search: {why} for {params['q'][:60]!r}, after "
                             f"{len(BACKOFF)} waits. Stopped; the cache keeps what was fetched, so a "
                             "rerun resumes.")


def search(f: Fetcher, q: str, cik: int, first, last, used: set, forms: bool = False) -> tuple:
    """All hits of one query (up to MAX_PAGES pages) -> (hits, truncated, malformed)."""
    hits, bad, offset = [], 0, 0
    for _ in range(ME.MAX_PAGES):
        page, total, b, path = f.page(ME.request_params(q, cik, first, last, offset, forms))   # may raise QueryRefused
        used.add(path)
        hits += page
        bad += b
        offset += len(page) + b
        if not page or offset >= total:
            return hits, False, bad
    return hits, True, bad


def diagnose(us, ivs, oth, grp, lnk, contact: str) -> int:
    """Tell a time-based block from a refused query: two requests, 30 seconds apart."""
    import requests
    from urllib.parse import urlencode
    rule("STEP 2 DIAGNOSIS (D-159 RESULT: 'Access Denied' twice at the same point)")
    print(f"  cache: {sum(1 for _ in CACHE.glob('*.json')):,} responses held")
    for r in sorted(us, key=lambda x: x["nct_id"]):
        n, cik = r["nct_id"], int(r["cik"])
        first, last = MR.search_window(parse_date(r["primary_completion"]))
        names = ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ()))
        for how, q in ((ME.HOW_NCT, ME.nct_query(n)), (ME.HOW_DRUG, ME.drug_query(names))):
            if q is None:
                continue
            params = ME.request_params(q, cik, first, last)
            if (CACHE / ME.cache_name(params)).exists():
                hits, _, _ = ME.parse_page((CACHE / ME.cache_name(params)).read_bytes())
                if ME.counted(hits, first, last):
                    break                       # found by this query: the next is never sent
                continue
            url = f"{ME.EFTS_URL}?{urlencode(params)}"
            print(f"  the first request not cached: trial {n}, CIK {cik}, {how}")
            print(f"    names: {' | '.join(names) or '-'}")
            print(f"    query ({len(q)} characters; URL {len(url)}): {q}")
            s = requests.Session()
            s.headers.update({"User-Agent": f"{USER_AGENT} {contact}", "Accept-Encoding": "gzip"})
            tests = (("A. a minimal query, same company and window",
                      ME.request_params('"topline"', cik, first, last)),
                     ("B. the request not cached", params))
            for i, (label, ps) in enumerate(tests):
                if i:
                    time.sleep(30)
                resp = s.get(ME.EFTS_URL, params=ps, timeout=TIMEOUT)
                head = " ".join(resp.content[:300].decode("utf-8", "replace").split())[:200]
                print(f"  {label}: HTTP {resp.status_code}: {head}")
            print("  reading: A and B both 200, the block was time-based and has lifted; A 200 and B 403, "
                  "SEC refuses that query's text; both 403, the address is still blocked")
            return 0
    print("  every request is cached: nothing to diagnose")
    return 0


def rows_for(path: Path, cols: tuple, ids: set) -> dict:
    out = {}
    for r in I.read_rows(path, cols):
        if r["nct_id"] in ids:
            out.setdefault(r["nct_id"], []).append(r)
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--contact", default="")
    ap.add_argument("--groups", default="small,big",
                    help="the groups whose trials pass 3 searches by drug name, in this order "
                         "(D-159 RESULT 2, the owner: small first; the rest resumes later from the "
                         "cache); the rule prints only when every US-route group has run")
    ap.add_argument("--diagnose", action="store_true",
                    help="D-159 RESULT 2: find the first request not yet cached, then send two "
                         "requests 30 s apart (a minimal query for the same company and window, "
                         "then that request) and print what SEC answered; nothing is cached")
    args = ap.parse_args()
    why = S.contact_problem(args.contact)
    if why:
        sys.exit(f"!! --contact: {why}. SEC asks for a contact email in the User-Agent.")
    mapped_path = args.run_dir / MAPPED_FILE
    if not mapped_path.exists():
        raise I.MissingInput(f"{mapped_path} not found: run step 1 (probe_market_reaction.py) first")

    rule("STEP 2. THE ANNOUNCEMENT DAY (D-159: SEC full-text search, one company and window per query)")
    mapped = list(csv.DictReader(mapped_path.open(encoding="utf-8")))
    us = [r for r in mapped if r["group"] in (MR.SMALL, MR.BIG) and r["cik"]]
    otc = sum(1 for r in mapped if r["group"] == MR.OTC)
    ids = {r["nct_id"] for r in us}
    print(f"  routed trials {len(mapped):,}: US route with a CIK {len(us):,}; OTC ADR {otc:,} (no SEC "
          "filings: their days need company sources, not built); other "
          f"{len(mapped) - len(us) - otc:,}")
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    label = {r[I.NCT]: r["endpoint_met_label"]
             for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label"))}
    phase = {r[I.NCT]: r["phase"] for r in I.read_rows(AACT_LABELS, (I.NCT, "phase"))}
    ivs = rows_for(AACT / AR.file_name("interventions"), ("nct_id", "id", "intervention_type", "name"), ids)
    oth = rows_for(AACT / AR.file_name("intervention_other_names"), ("nct_id", "intervention_id", "name"), ids)
    grp = rows_for(AACT / AR.file_name("design_groups"), ("nct_id", "id", "group_type"), ids)
    lnk = rows_for(AACT / AR.file_name("design_group_interventions"),
                   ("nct_id", "design_group_id", "intervention_id"), ids)

    if args.diagnose:
        return diagnose(us, ivs, oth, grp, lnk, args.contact.strip())
    f, used, events = Fetcher(args.contact.strip()), set(), {}
    tally = Counter()
    refused = []
    trials = sorted(us, key=lambda x: x["nct_id"])
    info = {}
    for r in trials:
        n = r["nct_id"]
        first, last = MR.search_window(parse_date(r["primary_completion"]))
        info[n] = (int(r["cik"]), first, last,
                   ME.drug_names(n, ivs.get(n, ()), oth.get(n, ()), grp.get(n, ()), lnk.get(n, ())))

    def run(n, how, q, first, last, forms=False):
        """One query for trial n -> its counted hits (empty when refused)."""
        cik = info[n][0]
        try:
            hits, t, b = search(f, q, cik, first, last, used, forms)
        except QueryRefused:
            refused.append((n, how, q))
            print(f"    {time.strftime('%H:%M:%S')} refused by SEC's edge (a plain query passed): "
                  f"{n} {how}: {q[:120]}", flush=True)
            return [], False
        tally["truncated"] += t
        tally["malformed"] += b
        tally["hits"] += len(hits) + b
        return ME.counted(hits, first, last), t

    # pass 1: every trial's NCT number (D-159)
    print(f"  pass 1 of 3: the NCT number of each of {len(trials):,} trials", flush=True)
    for k, r in enumerate(trials, 1):
        n = r["nct_id"]
        _, first, last, names = info[n]
        got, t = run(n, ME.HOW_NCT, ME.nct_query(n), first, last)
        if got:
            events[n] = (r, names, ME.HOW_NCT, got[0], len(got), t)
        if k % 1000 == 0:
            print(f"    trial {k:,} of {len(trials):,}; found {len(events):,}", flush=True)
    print(f"    found by NCT number: {len(events):,}")

    # pass 2: the query form, chosen by recall on positive controls (D-159 RESULT 2)
    choice_path = args.run_dir / FORM_FILE
    if choice_path.exists():
        choice = json.loads(choice_path.read_text(encoding="utf-8"))
        form, forms = choice["form"], choice["forms_filter"]
        print(f"  pass 2 of 3: the query form chosen before ({choice_path.name}): {form}, "
              f"forms filter {forms}")
    else:
        controls = [n for n in ME.control_draw(events) if info[n][3]]
        print(f"  pass 2 of 3: the query form, by recall on {len(controls)} positive controls (trials "
              "whose announcement filing the NCT search found; each queried by its drug names on "
              "that filing's day; found = that same filing returned)")
        recall = Counter()
        for n in controls:
            hit = events[n][3]
            for v in ME.VARIANTS:
                q = ME.drug_query(info[n][3], v[0])
                got, _ = run(n, "control " + v[0], q, hit.filed, hit.filed, v[1])
                recall[v] += any(h.adsh == hit.adsh for h in got)
        for v in ME.VARIANTS:
            print(f"    {v[0]:8s} forms filter {str(v[1]):5s}: {recall[v]} of {len(controls)}")
        best = ME.choose_form(recall)
        if best is None:
            sys.exit("!! no query form returned any control filing: the drug-name search cannot be "
                     "trusted. Nothing concluded; the NCT half is cached.")
        form, forms = best
        choice_path.write_text(json.dumps({"form": form, "forms_filter": forms,
                                           "recall": {f"{a}|{b}": recall[(a, b)] for a, b in ME.VARIANTS},
                                           "controls": controls}, indent=2) + "\n", encoding="utf-8")
        print(f"    chosen (rule fixed before the run): {form}, forms filter {forms}")

    # pass 3: drug names and a readout phrase, for the trials the NCT search did not find
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    if not groups or any(g not in (MR.SMALL, MR.BIG) for g in groups):
        sys.exit(f"!! --groups {args.groups!r}: name small, big or both")
    rest = sorted((r for r in trials if r["nct_id"] not in events and r["group"] in groups),
                  key=lambda r: (groups.index(r["group"]), r["nct_id"]))
    skipped = sum(1 for r in trials if r["nct_id"] not in events and r["group"] not in groups)
    print(f"  pass 3 of 3: drug names and a readout phrase for {len(rest):,} trials ({', '.join(groups)})"
          + (f"; {skipped:,} trials of other groups left for a later run" if skipped else ""), flush=True)
    for k, r in enumerate(rest, 1):
        n = r["nct_id"]
        _, first, last, names = info[n]
        q = ME.drug_query(names, form)
        if q is None:
            tally["no names"] += 1
            continue
        got, t = run(n, ME.HOW_DRUG, q, first, last, forms)
        if got:
            events[n] = (r, names, ME.HOW_DRUG, got[0], len(got), t)
        if k % 500 == 0:
            print(f"    trial {k:,} of {len(rest):,}; found {len(events):,} in all", flush=True)
    trunc, bad, total_hits, no_names = (tally["truncated"], tally["malformed"], tally["hits"],
                                        tally["no names"])
    print(f"  requests: fetched {f.fetched:,}, from the cache {f.cached:,}, answered 403 {f.blocked:,}; "
          f"queries truncated at "
          f"{ME.MAX_PAGES} pages {trunc:,}; trials with no searchable drug name {no_names:,}")
    if total_hits and bad / total_hits > ME.MAX_MALFORMED_SHARE:
        sys.exit(f"!! {bad:,} of {total_hits:,} hits malformed: the response format changed. Nothing concluded.")
    print(f"  hits malformed {bad:,} of {total_hits:,}")
    print(f"  queries refused by SEC's edge (the text, not the address): {len(refused):,}"
          + (f" in {len({n for n, _, _ in refused}):,} trials, counted as not found; listed above"
             if refused else ""))

    rule("STEP 2'S RULE (D-154, fixed before the run): the found share, met against not met")
    group_of = {r["nct_id"]: MR.label_group(label.get(r["nct_id"])) for r in us}
    complete = set(groups) == {MR.SMALL, MR.BIG}
    if not complete:
        print(f"  PARTIAL: pass 3 ran for {', '.join(groups)} only, so the combined verdict cannot be read "
              "yet; each group run is printed below (a group not run shows its NCT half only)")
    for g in ((MR.COMBINED,) if complete else ()) + tuple(x for x in (MR.SMALL, MR.BIG)):
        base_ids = [r["nct_id"] for r in us if g == MR.COMBINED or r["group"] == g]
        base = Counter(group_of[n] for n in base_ids)
        got = Counter(group_of[n] for n in base_ids if n in events)
        line = "; ".join(f"{k} {got[k]:,} of {base[k]:,} ({pct(got[k], base[k])})" for k in MR.LABEL_GROUPS)
        note = "" if g == MR.COMBINED or g in groups else " [NCT half only: its drug pass not run yet]"
        print(f"  {g:9s} found {sum(got.values()):,} of {len(base_ids):,}: {line}; "
              f"{MR.gap_verdict(MR.label_gap(got, base)).replace('reaching a stock', 'finding the day')}{note}")
    print("  (combined decides; the hand-check is the rule's second half, read by the owner)")

    rule("STEP 2: HOW AND WHERE (information)")
    how = Counter(v[2] for v in events.values())
    print("  found by: " + "; ".join(f"{k} {how[k]:,}" for k in (ME.HOW_NCT, ME.HOW_DRUG)))
    for ph in sorted({phase.get(r["nct_id"]) or "(blank)" for r in us}):
        ids_p = [r["nct_id"] for r in us if (phase.get(r["nct_id"]) or "(blank)") == ph]
        k = sum(1 for n in ids_p if n in events)
        print(f"    {ph:14s} found {k:6,} of {len(ids_p):6,} ({pct(k, len(ids_p))})")
    many = Counter(min(v[4], 10) for v in events.values())
    print("  counted hits per found trial (10 = ten or more): " +
          "; ".join(f"{k} {many[k]:,}" for k in sorted(many)))

    with (args.run_dir / EVENTS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("nct_id", "group", "cik", "ticker", "filed", "forms", "how", "counted_hits",
                    "truncated", "document_url", "names_searched"))
        for n in sorted(events):
            r, names, h, hit, k, t = events[n]
            w.writerow((n, r["group"], r["cik"], r["ticker"], hit.filed.isoformat(), " ".join(hit.forms),
                        h, k, int(t), ME.document_url(hit), " | ".join(names)))
    draw = ME.handcheck_sample(events)
    with (args.run_dir / HANDCHECK_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("row", "nct_id", "trial_link", "ticker", "filed", "how", "names_searched",
                    "document_url", QUESTION))
        for i, n in enumerate(draw, 1):
            r, names, h, hit, k, t = events[n]
            w.writerow((i, n, f"https://clinicaltrials.gov/study/{n}", r["ticker"], hit.filed.isoformat(),
                        h, " | ".join(names), ME.document_url(hit), ""))
    with CACHE_MANIFEST.open("w", newline="", encoding="utf-8") as fh:
        for p in sorted(used):
            b = p.read_bytes()
            fh.write(json.dumps({"file": p.name, "bytes": len(b),
                                 "sha256": hashlib.sha256(b).hexdigest()}) + "\n")
    print(f"\n  events written to {EVENTS_FILE}; the hand-check sheet ({len(draw)} rows) to "
          f"{HANDCHECK_FILE}; {len(used):,} cached responses listed in {CACHE_MANIFEST.name}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
