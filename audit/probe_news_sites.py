#!/usr/bin/env python3
"""D-171 (2026-12-20): the news and release sites probe (services/market_newsites.py). For each
site: robots.txt, then its sitemaps (only those robots.txt lists or allows), at most one request a
second per site, every answer cached in data\\market\\news_sitemaps; then each site is measured on
what we know: the scorer's events (is there an address naming the company within 5 days?), D-167's
13 readouts SEC missed, and coverage by label (met against not met). A measurement, not a build:
nothing is assigned. Time-limited per site; a blocked or failing site is recorded and skipped.

  .venv\\Scripts\\python.exe audit\\probe_news_sites.py --assign-dir <a *_market_assign folder> --out-dir <this run> --contact you@example.com
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import find_announcements as FA  # noqa: E402
from trial_pos.services import market_anyfiler as AF  # noqa: E402
from trial_pos.services import market_newsites as NS  # noqa: E402
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402
from trial_pos.services.trial_features import TARGET_ENDPOINT_MET  # noqa: E402

CACHE = ROOT / "data" / "market" / "news_sitemaps"
RECALL = ROOT / "docs" / "market_reaction" / "linking_recall_assistant.csv"
TICKERS = ROOT / MR.LOCAL_DIR / MR.TICKER_FILE
MIN_INTERVAL = 1.0
TIMEOUT = 60
MAX_SITEMAPS = 600            # child sitemaps followed per site
SITE_MINUTES = 30             # time per site
SUMMARY_FILE, HITS_FILE = "news_sites_probe.csv", "news_sites_hits.csv"


class Site:
    def __init__(self, name: str, home: str, contact: str):
        import requests
        self.name, self.home = name, home.rstrip("/")
        self.dir = CACHE / "".join(c if c.isalnum() else "_" for c in name.lower())
        self.dir.mkdir(parents=True, exist_ok=True)
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": f"trial_pos research (clinical-trial readout dates; {contact})"})
        self.last, self.status = 0.0, Counter()
        self.robots = ""

    def get(self, url: str):
        """-> body bytes or None; cached by address; errors counted, never raised."""
        import requests
        path = self.dir / (hashlib.sha256(url.encode()).hexdigest() + ".bin")
        if path.exists():
            self.status["cached"] += 1
            return path.read_bytes()
        gap = time.monotonic() - self.last
        if gap < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - gap)
        self.last = time.monotonic()
        try:
            r = self.s.get(url, timeout=TIMEOUT)
        except requests.exceptions.RequestException as e:
            self.status[type(e).__name__] += 1
            return None
        self.status[f"HTTP {r.status_code}"] += 1
        if r.status_code != 200:
            return None
        path.write_bytes(r.content)
        return r.content


def company_names(path: Path) -> dict:
    if not path.exists():
        return {}
    doc = json.loads(path.read_bytes())
    f = doc.get("fields") or []
    if "cik" not in f or "name" not in f:
        return {}
    ci, ni = f.index("cik"), f.index("name")
    return {int(r[ci]): str(r[ni]) for r in doc.get("data") or [] if r and r[ci] is not None}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--assign-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--contact", required=True)
    args = ap.parse_args()
    matched_p, mapped_p = args.assign_dir / "market_reaction_matched.csv", args.assign_dir / FA.MAPPED_FILE
    for p in (matched_p, mapped_p):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
    rule("THE NEWS AND RELEASE SITES PROBE (D-171: sitemaps, measured against known events; nothing assigned)")
    mapped = {r["nct_id"]: r for r in csv.DictReader(mapped_p.open(encoding="utf-8"))}
    names = company_names(TICKERS)

    def word_of(n: str):
        m = mapped.get(n, {})
        return AF.slug_word(names.get(int(m.get("cik") or 0), "") or m.get("basis", ""))
    events = []
    for r in csv.DictReader(matched_p.open(encoding="utf-8")):
        w = word_of(r["nct_id"])
        if w:
            events.append((r["nct_id"], date.fromisoformat(r["filed"]), w.lower(), r["group"]))
    missing = []
    if RECALL.exists():
        for x in csv.DictReader(RECALL.open(encoding="utf-8")):
            m = mapped.get(x["nct_id"])
            if x["answer"] == "exists outside the list" and m and m.get("primary_completion"):
                w = word_of(x["nct_id"])
                if w:
                    missing.append((x["nct_id"], AF.wide_window(parse_date(m["primary_completion"])), w.lower()))
    labels_dir, _, _ = I.target_dirs(TARGET_ENDPOINT_MET)
    ids = {e[0] for e in events}
    label = {r[I.NCT]: MR.label_group(r["endpoint_met_label"])
             for r in I.read_rows(labels_dir / RF.TARGETS, (I.NCT, "endpoint_met_label")) if r[I.NCT] in ids}
    words = {e[2] for e in events} | {m[2] for m in missing}
    print(f"  controls: {len(events)} events with a company word; {len(missing)} readouts SEC missed; "
          f"{len(words)} company words")

    summary, hits_out = [], []
    for name, home in NS.SITES:
        rule(f"{name} ({home})")
        site = Site(name, home, args.contact.strip())
        t0 = time.monotonic()
        rb = site.get(home + "/robots.txt")
        site.robots = rb.decode("utf-8", "replace") if rb else ""
        maps = NS.robots_sitemaps(site.robots) or [home + "/sitemap.xml"]
        print(f"  robots.txt {'read' if rb else 'not read'}; sitemaps listed {len(NS.robots_sitemaps(site.robots))}")
        queue, seen, followed, refused = list(maps), set(), 0, 0
        held = defaultdict(list)            # company word -> [(slug, date, url)]
        n_urls = Counter()
        while queue and followed < MAX_SITEMAPS and (time.monotonic() - t0) / 60 < SITE_MINUTES:
            u = queue.pop(0)
            if u in seen:
                continue
            seen.add(u)
            if NS.disallowed(site.robots, urlparse(u).path or "/"):
                refused += 1
                continue
            raw = site.get(u)
            followed += 1
            if raw is None:
                continue
            index, locs = NS.parse_sitemap(NS.body_text(raw))
            if index:
                queue += [loc for loc, lm in locs if NS.in_years(loc, lm) and loc not in seen]
                continue
            for loc, lm in locs:
                s = NS.slug(loc)
                d = NS.article_date(loc, lm)
                if d is None or not (NS.FIRST_YEAR <= d.year <= NS.LAST_YEAR):
                    continue
                n_urls[d.year] += 1
                toks = set(s.split("-"))
                for w in toks & words:
                    held[w].append((s, d, loc))
        minutes = (time.monotonic() - t0) / 60
        ev_found, by_label, by_group = [], Counter(), Counter()
        for n, filed, w, g in events:
            hit = next(((s, d, loc) for s, d, loc in held.get(w, ()) if NS.near(d, filed) and NS.readout_slug(s)), None)
            ev_found.append(hit is not None)
            lab = label.get(n, MR.UNLABELLED)
            by_label[(lab, hit is not None)] += 1
            by_group[(g, hit is not None)] += 1
            if hit:
                hits_out.append((name, n, filed.isoformat(), hit[1].isoformat(), hit[2]))
        miss_found = 0
        for n, (a, b), w in missing:
            hit = next(((s, d, loc) for s, d, loc in held.get(w, ()) if a <= d <= b and NS.readout_slug(s)), None)
            if hit:
                miss_found += 1
                hits_out.append((name, n, "", hit[1].isoformat(), hit[2]))
        k, n_ev = NS.found_share(ev_found)
        met = (by_label[(MR.MET, True)], by_label[(MR.MET, True)] + by_label[(MR.MET, False)])
        nmet = (by_label[(MR.NOT_MET, True)], by_label[(MR.NOT_MET, True)] + by_label[(MR.NOT_MET, False)])
        years = ", ".join(f"{y}: {n_urls[y]:,}" for y in sorted(n_urls))
        print(f"  sitemaps followed {followed} (queue left {len(queue)}; refused by robots.txt {refused}); "
              f"{minutes:.0f} min; requests: " + "; ".join(f"{s_} {v}" for s_, v in site.status.most_common()))
        print(f"  addresses by year: {years or 'none'}")
        print(f"  events found (company word, readout words, within {NS.MATCH_DAYS} days): {k} of {n_ev} "
              f"({pct(k, n_ev)}); met {met[0]} of {met[1]} ({pct(*met)}), not met {nmet[0]} of {nmet[1]} ({pct(*nmet)}); "
              f"small {by_group[('small', True)]}, big {by_group[('big', True)]}")
        print(f"  readouts SEC missed, found in their window: {miss_found} of {len(missing)}")
        summary.append((name, home, bool(rb), followed, len(queue), refused, round(minutes, 1), sum(n_urls.values()),
                        k, n_ev, met[0], met[1], nmet[0], nmet[1], miss_found, len(missing),
                        "; ".join(f"{s_} {v}" for s_, v in site.status.most_common())))
    with (args.out_dir / SUMMARY_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("site", "home", "robots_read", "sitemaps_followed", "sitemaps_left", "refused_by_robots", "minutes",
                    "addresses_2016_2026", "events_found", "events", "met_found", "met", "not_met_found", "not_met",
                    "missed_found", "missed", "requests"))
        w.writerows(summary)
    with (args.out_dir / HITS_FILE).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(("site", "nct_id", "event_filed", "address_date", "address"))
        w.writerows(hits_out)
    rule("THE MAP (sites ranked by events found)")
    for row in sorted(summary, key=lambda r: -r[8]):
        print(f"  {row[0]:16s} events {row[8]:4d} of {row[9]} ({pct(row[8], row[9])}); missed {row[14]} of {row[15]}; "
              f"addresses {row[7]:,}; sitemaps {row[3]} ({row[4]} left)")
    print(f"\n  written: {SUMMARY_FILE}, {HITS_FILE}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
