#!/usr/bin/env python3
"""D-160 (2026-12-17): build the readout press-release corpus (services/market_corpus.py).

For every company on a US route (step 1's `market_reaction_reachable_mapped.csv` in the run folder)
and the stretches of time its trials' search windows cover: SEC's full-text search for any readout
phrase, a year at a time (halved when a query runs past its pages), keeping 8-K and 6-K documents;
then each document's text from SEC's archive, kept gzipped and pinned. Checks recall on the NCT-found
events of the earlier step 2 run (positive controls: each must be in its company's sweep). Writes
data\\market\\readout_corpus.csv (one line per document: company, filing, date, kind, opening), or the
file named by --corpus-out (D-188: the history corpus goes to its own file; the run refuses to write the
2017 to 2025 corpus from a population with earlier completions).

  .venv\\Scripts\\python.exe audit\\build_readout_corpus.py --run-dir <run folder> --contact you@x
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402  (its fetcher: pacing, waits, cache)
from trial_pos.services import market_corpus as MC  # noqa: E402
from trial_pos.services import market_events as ME  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

DOCS = ROOT / "data" / "market" / "docs"
CORPUS = ROOT / "data" / "market" / "readout_corpus.csv"
DOCS_MANIFEST = ROOT / "data" / "market" / "docs.manifest.jsonl"
CORPUS_COLUMNS = ("cik", "adsh", "file", "filed", "forms", "kind", "bytes", "url", "lead")
ARCHIVE_INTERVAL = 1 / 5            # at most 5 a second (SEC's fair-access limit is 10)
HISTORY_GUARD = "2017-01-01"         # D-188: completions before it belong in the history corpus
OUTAGE_RUN = 5                       # D-189: this many documents failing in a row means the archive is down
SERVER_ERRORS = (500, 502, 503, 504)


class DocumentFailed(Exception):
    """D-189: one document kept answering a server error after every backoff."""

    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


def manifest_for(corpus: Path) -> Path:
    """The documents manifest beside a corpus: the default corpus keeps its historical name."""
    if corpus.resolve() == CORPUS.resolve():
        return DOCS_MANIFEST
    return corpus.with_name(corpus.stem + ".manifest.jsonl")


class Archive:
    """SEC's documented archive: one document per GET, cached gzipped under its URL's hash."""

    def __init__(self, contact: str):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"{FA.USER_AGENT} {contact}", "Accept-Encoding": "gzip"})
        self.last, self.fetched, self.cached = 0.0, 0, 0
        self.failed, self.run_of_failures = Counter(), 0
        DOCS.mkdir(parents=True, exist_ok=True)

    def get(self, url: str) -> bytes:
        import requests
        path = DOCS / (hashlib.sha256(url.encode()).hexdigest() + ".gz")
        if path.exists():
            self.cached += 1
            return gzip.decompress(path.read_bytes())
        soft, hard, net = list(FA.BACKOFF), list(FA.BLOCKED_WAITS), list(FA.NETWORK_WAITS)
        while True:
            gap = time.monotonic() - self.last
            if gap < ARCHIVE_INTERVAL:
                time.sleep(ARCHIVE_INTERVAL - gap)
            self.last = time.monotonic()
            try:
                r = self.s.get(url, timeout=FA.TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if not net:
                    raise SystemExit(f"!! the archive stayed unreachable ({type(e).__name__}). Stopped; "
                                     "the cache keeps what was fetched, so a rerun resumes.")
                time.sleep(net.pop(0))
                continue
            if r.status_code == 200:
                tmp = path.with_suffix(".partial")
                tmp.write_bytes(gzip.compress(r.content))
                tmp.replace(path)
                self.fetched += 1
                self.run_of_failures = 0
                if self.fetched % 500 == 0:
                    print(f"    ... {self.fetched:,} documents fetched, {self.cached:,} from the cache", flush=True)
                return r.content
            if r.status_code == 404:
                self.run_of_failures = 0
                return b""
            waits = hard if r.status_code == 403 else soft
            if r.status_code in (403, 429) + SERVER_ERRORS and waits:
                time.sleep(waits.pop(0))
                continue
            if r.status_code in SERVER_ERRORS:
                raise DocumentFailed(r.status_code)
            raise SystemExit(f"!! the archive answered HTTP {r.status_code} for {url}. Stopped; a rerun resumes.")

    def get_or_skip(self, url: str) -> tuple:
        """D-189 (run 20261221_0100_history_corpus stopped on one document's HTTP 504): -> (bytes, '') or, when one
        document keeps answering a server error after every backoff, (b'', 'not fetched (HTTP n)'): it is left
        out of the cache, so a rerun tries it again. OUTAGE_RUN failures in a row stop the run (the archive is
        down, not one file); 403 and 429 still stop it (SEC is blocking)."""
        try:
            return self.get(url), ""
        except DocumentFailed as e:
            self.failed[e.status] += 1
            self.run_of_failures += 1
            if self.run_of_failures >= OUTAGE_RUN:
                raise SystemExit(f"!! {self.run_of_failures} documents in a row answered a server error (last HTTP "
                                 f"{e.status}, {url}): SEC's archive looks down. Stopped; a rerun resumes.")
            print(f"    not fetched (HTTP {e.status} after every backoff): {url}; left for a rerun", flush=True)
            return b"", f"not fetched (HTTP {e.status})"


def sweep(f, cik: int, first, last, used: set, stats: Counter) -> list:
    """Every counted hit for the readout phrases in [first, last]; a range that runs past its
    pages is halved (down to two weeks), so nothing is silently cut."""
    hits, bad, offset, truncated = [], 0, 0, True
    for _ in range(MC.SWEEP_PAGES):
        page, total, b, path = f.page(ME.request_params(MC.SWEEP_QUERY, cik, first, last, offset))
        used.add(path)
        hits += page
        bad += b
        offset += len(page) + b
        if not page or offset >= total:
            truncated = False
            break
    stats["malformed"] += bad
    stats["queries"] += 1
    if truncated:
        h = MC.halves(first, last)
        if h is None:
            stats["truncated at two weeks"] += 1
        else:
            return sweep(f, cik, *h[0], used, stats) + sweep(f, cik, *h[1], used, stats)
    return ME.counted(hits, first, last)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--contact", default="")
    ap.add_argument("--corpus-out", type=Path, default=CORPUS, help="D-188: where the corpus is written")
    args = ap.parse_args()
    out, man_out = Path(args.corpus_out), manifest_for(Path(args.corpus_out))
    why = S.contact_problem(args.contact)
    if why:
        sys.exit(f"!! --contact: {why}. SEC asks for a contact email in the User-Agent.")
    mapped_path = args.run_dir / FA.MAPPED_FILE
    if not mapped_path.exists():
        raise I.MissingInput(f"{mapped_path} not found: run step 1 first")
    rule("THE READOUT CORPUS (D-160: per company, the readout phrases only; texts from SEC's archive)")
    mapped = list(csv.DictReader(mapped_path.open(encoding="utf-8")))
    if out.resolve() == CORPUS.resolve() and any((r["primary_completion"] or "9999") < HISTORY_GUARD for r in mapped):
        sys.exit(f"!! these trials complete before {HISTORY_GUARD}: writing them to {CORPUS.relative_to(ROOT)} would "
                 "replace the 2017 to 2025 corpus. Give --corpus-out (D-188). Nothing written.")
    windows = defaultdict(list)
    for r in mapped:
        if r["group"] in (MR.SMALL, MR.BIG) and r["cik"]:
            windows[int(r["cik"])].append(MR.search_window(parse_date(r["primary_completion"])))
    spans = {c: [p for a, b in MC.merge_ranges(w) for p in MC.chunk(a, b)] for c, w in windows.items()}
    print(f"  companies on a US route: {len(spans):,}; year-or-shorter ranges to sweep: "
          f"{sum(len(v) for v in spans.values()):,}", flush=True)

    f, used, stats, docs = FA.Fetcher(args.contact.strip()), set(), Counter(), {}
    for k, (cik, parts) in enumerate(sorted(spans.items()), 1):
        for a, b in parts:
            for h in sweep(f, cik, a, b, used, stats):
                docs.setdefault((h.adsh, h.file), (cik, h))
        if k % 50 == 0:
            print(f"    company {k:,} of {len(spans):,}; documents {len(docs):,}", flush=True)
    print(f"  sweep: {stats['queries']:,} queries (fetched {f.fetched:,}, cached {f.cached:,}); documents "
          f"on an 8-K or 6-K {len(docs):,}; ranges still truncated at two weeks {stats['truncated at two weeks']:,}; "
          f"malformed hits {stats['malformed']:,}")

    ev = args.run_dir / FA.EVENTS_FILE
    if ev.exists():
        controls = [r for r in csv.DictReader(ev.open(encoding="utf-8")) if r["how"] == ME.HOW_NCT]
        have = {adsh for adsh, _ in docs}
        got = sum(1 for r in controls if r["document_url"].rsplit("/", 2)[1] in {a.replace("-", "") for a in have})
        print(f"  positive controls (the NCT-found events of the earlier run): {got:,} of {len(controls):,} "
              "in the corpus")

    print(f"  fetching {len(docs):,} documents from SEC's archive (at most {1 / ARCHIVE_INTERVAL:.0f} a second)", flush=True)
    ar, kinds, rows, man = Archive(args.contact.strip()), Counter(), [], []
    for (adsh, fname), (cik, h) in sorted(docs.items(), key=lambda kv: (kv[1][0], kv[1][1].filed, kv[0])):
        url = ME.document_url(h)
        raw, failed = ar.get_or_skip(url) if MC.is_text(fname) else (b"", "")
        text = MC.clean_text(raw) if raw else ""
        ld = MC.lead(text) if text else ""
        kd = failed or (MC.kind(fname, ld) if raw or not MC.is_text(fname) else "not found (404)")
        kinds[kd] += 1
        rows.append((cik, adsh, fname, h.filed.isoformat(), " ".join(h.forms), kd, len(raw), url, ld))
        if raw:
            man.append({"url": url, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(CORPUS_COLUMNS)
        w.writerows(rows)
    with man_out.open("w", newline="", encoding="utf-8") as fh:
        for m in man:
            fh.write(json.dumps(m) + "\n")
    print(f"  archive: fetched {ar.fetched:,}, cached {ar.cached:,}; left for a rerun after server errors "
          f"{sum(ar.failed.values()):,}" + "".join(f" (HTTP {k} {v:,})" for k, v in sorted(ar.failed.items())) + "; by kind: "
          + "; ".join(f"{k} {v:,}" for k, v in kinds.most_common()))
    print(f"\n  the corpus written to {out} ({len(rows):,} documents) and its manifest {man_out.name}; "
          "no trial is matched yet (the matcher is the next build)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
