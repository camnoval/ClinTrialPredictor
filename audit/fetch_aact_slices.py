"""D-206 (2026-12-23): AACT's archives, one slice a quarter (services/aact_slices.py).

With AACT_API_KEY set (Settings > API keys), the monthly flat-file archive and each snapshot's signed link come from
AACT's API (v1: /snapshots/flat/monthly, /snapshots/flat/{id}/download); no website sign-in is needed.

For each quarter from --first to --last: the first monthly flat-file archive on or after its first day,
its studies and sponsors tables read through HTTP range requests (no full download), kept for the trials
in --ids, written to data\\aact_slices\\<archive date>.csv.gz with a line in manifest.jsonl. Resumes: a
quarter whose file exists is skipped. Without range support, --allow-full downloads the archive to a temp
file, slices it and deletes it (about 2 GB each; the run says so first).

Archive links are found on AACT's pages; if none are found, open https://aact.ctti-clinicaltrials.org/downloads
in a browser, copy the monthly archive links (or one, to show the pattern) into a text file, pass --urls.

  .venv\\Scripts\\python.exe audit\\fetch_aact_slices.py --ids <csv files with nct_id> [--first 2016 --last 2025]
      [--urls links.txt] [--discover-only] [--allow-full]

D-208 (2026-12-24): --monthly takes one archive a month instead of a quarter (registry changes dated to the
update that made them, not the quarter's last); write those to their own folder (--out data\\aact_slices_monthly).
Each archive's studies header goes into manifest.jsonl, so the columns of the older layouts can be checked.
--reuse DIR (with --monthly; the owner, 2026-12-24): a month whose chosen archive is already sliced in DIR (the quarterly
slices) is copied from there, not downloaded, when that slice dates updates (aact_slices.reusable); its manifest line says so.
"""
from __future__ import annotations

import argparse
import re
import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services import aact_slices as A  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

OUT = Path("data") / "aact_slices"
BASE = "https://aact.ctti-clinicaltrials.org"
PAGES = ("/downloads", "/downloads/snapshots", "/downloads/flatfiles", "/pipe_files", "/archive/pipe_files", "/snapshots")
UA = "trial_pos research (D-206); contact in the repository owner's runner"


def session():
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = UA
    return s


def retry(fn, tries=4, wait=5.0):
    for k in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - network: retried, then reported
            if k == tries - 1:
                raise
            print(f"    retry {k + 1} after {type(e).__name__}: {str(e)[:120]}")
            time.sleep(wait * (k + 1))


API = BASE + "/api/v1"


class Api:
    """D-206: AACT's API (an API key from Settings > API keys, in AACT_API_KEY; never printed). The key goes to the
    API only; the signed download links it hands out are fetched without it."""

    def __init__(self, key: str, make_session):
        self.a = make_session()
        self.a.headers["Authorization"] = f"Bearer {key}"
        self.plain = make_session()
        self.downloads = 0

    def get(self, path, **kw):
        for _ in range(6):
            r = self.a.get(API + path, **kw)
            if r.status_code != 429:
                return r
            wait = int((r.headers or {}).get("Retry-After", "60") or 60)
            print(f"    AACT API rate limit: waiting {wait} s", flush=True)
            time.sleep(min(wait, 3600))
        return r

    def monthly(self, first: int, last: int) -> list:
        r = self.get("/snapshots/flat/monthly", params={"from": f"{first}-01-01", "to": f"{last}-12-31"})
        if r.status_code == 401:
            raise SystemExit("!! AACT API: the key was refused (401 invalid_api_key). Check AACT_API_KEY.")
        if r.status_code != 200:
            raise SystemExit(f"!! AACT API answered {r.status_code} for the monthly list.")
        return A.api_archive(r.json().get("data", []))

    def signed(self, snap_id: int) -> str:
        r = self.get(f"/snapshots/flat/{snap_id}/download", allow_redirects=False)
        loc = (r.headers or {}).get("Location", "")
        if r.status_code not in (301, 302, 303, 307) or not loc:
            raise IOError(f"download link for snapshot {snap_id}: HTTP {r.status_code}")
        self.downloads += 1
        return loc


SIGN_IN = ("/session/new", "/users/sign_in", "/sign_in", "/login")     # D-206: the rebuilt site signs in at /session/new


def sign_in(s) -> bool:
    """D-206: sign in to AACT's website with AACT_EMAIL (the website asks for an email address, not the database
    username) and AACT_WEB_PASSWORD, else AACT_PASSWORD; never printed."""
    user = os.environ.get("AACT_EMAIL", "").strip() or (os.environ.get("AACT_USER", "").strip() if "@" in os.environ.get("AACT_USER", "") else "")
    pw = os.environ.get("AACT_WEB_PASSWORD", "") or os.environ.get("AACT_PASSWORD", "")
    if not user or not pw:
        print("  AACT_EMAIL (the website's sign-in is an email address) or a password not set: no sign-in")
        return False
    for path in SIGN_IN:
        try:
            r = s.get(BASE + path)
        except Exception:  # noqa: BLE001
            continue
        html = r.text if hasattr(r, "text") else r.content.decode("utf-8", "replace")
        form = A.login_form(html) if r.status_code == 200 else None
        if r.status_code != 404:                                   # D-206: say what the page was, never the credentials
            title = (re.search(r"<title[^>]*>(.*?)</title>", html or "", re.I | re.S) or [None, ""])[1].strip()[:80]
            n_forms, n_pw = len(A.FORM.findall(html or "")), len(re.findall(r'type=["\']password', html or "", re.I))
            print(f"  sign-in page {path}: HTTP {r.status_code}, title {title!r}, {len(html or ''):,} bytes, forms {n_forms}, "
                  f"password inputs {n_pw}, {'a sign-in form' if form else 'no usable form'}")
        if not form:
            continue
        action, fields, ufield, pfield = form
        url = action if action.startswith("http") else BASE + "/" + action.lstrip("/") if action else BASE + path
        r2 = s.post(url, data={**fields, ufield: user, pfield: pw})
        body = r2.text if hasattr(r2, "text") else r2.content.decode("utf-8", "replace")
        ok = r2.status_code in (200, 302, 303) and A.login_form(body) is None
        print(f"  AACT sign-in at {path}: {'signed in' if ok else 'refused (continuing without)'}")
        return ok
    print("  AACT sign-in: no sign-in form found (continuing without)")
    return False


def slice_zip(z: zipfile.ZipFile, ids: set) -> tuple:
    names = z.namelist()
    st, sp = A.member(names, "studies.txt"), A.member(names, "sponsors.txt")
    if not st:
        raise ValueError(f"no studies table among {len(names)} members")
    whole = sum(i.compress_size for i in z.infolist())
    need = sum(z.getinfo(m).compress_size for m in (st, sp) if m)
    print(f"    reading {need / 1e6:,.0f} MB of the archive's {whole / 1e9:,.2f} GB (studies and sponsors only)")
    with z.open(st) as m:
        studies, si = A.slice_table(io.TextIOWrapper(m, encoding="utf-8", errors="replace"), ids, A.STUDY_COLUMNS)
    sponsors, pi = [], {"found": [], "skipped": 0}
    if sp:
        with z.open(sp) as m:
            sponsors, pi = A.slice_table(io.TextIOWrapper(m, encoding="utf-8", errors="replace"), ids, A.SPONSOR_COLUMNS, lead_only=True)
    return A.join(studies, sponsors), {"studies": si, "sponsors": pi}


def slice_header(path: Path) -> list:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as h:
        return next(csv.reader(h), [])


def reuse_slices(chosen: dict, out: Path, folder: Path) -> list:
    """D-208: copy each chosen archive already sliced in `folder` (and reusable) into `out`; -> the months copied."""
    done = []
    out.mkdir(parents=True, exist_ok=True)
    for k, (d, _u) in sorted(chosen.items()):
        src, dst = folder / f"{d:%Y%m%d}.csv.gz", out / f"{d:%Y%m%d}.csv.gz"
        if dst.exists() or not src.exists() or not A.reusable(slice_header(src)):
            continue
        shutil.copyfile(src, dst)
        with (out / "manifest.jsonl").open("a", encoding="utf-8") as h:
            h.write(json.dumps(dict(quarter=str(k), archive=d.isoformat(), reused_from=str(src), header=slice_header(dst),
                                    sha256=hashlib.sha256(dst.read_bytes()).hexdigest())) + "\n")
        done.append(str(k))
    return done


def main(make_session=session) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ids", type=Path, nargs="+", required=True)
    ap.add_argument("--first", type=int, default=2016)
    ap.add_argument("--last", type=int, default=2025)
    ap.add_argument("--urls", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--discover-only", action="store_true")
    ap.add_argument("--allow-full", action="store_true")
    ap.add_argument("--monthly", action="store_true", help="D-208: one archive a month (default: one a quarter)")
    ap.add_argument("--reuse", type=Path, default=None, help="D-208: copy months already sliced in this folder instead of downloading")
    ap.add_argument("--pages-dir", type=Path, default=None, help="D-206: archive pages saved from a signed-in browser (*.htm, *.html)")
    ap.add_argument("--cookie-file", type=Path, default=None, help="D-206: the browser's Cookie header for AACT, one line (never printed)")
    args = ap.parse_args()
    rule("D-206, AACT ARCHIVES SLICED ONE QUARTER AT A TIME (studies and sponsors, the universe's trials only)")
    ids = set()
    for f in args.ids:
        with f.open(encoding="utf-8-sig", newline="") as h:
            ids |= {r["nct_id"] for r in csv.DictReader(h) if r.get("nct_id")}
    print(f"  trials: {len(ids):,} from {len(args.ids)} file(s)")
    s = make_session()
    key = os.environ.get("AACT_API_KEY", "").strip()
    api = Api(key, make_session) if key else None
    sizes = {}
    if api:
        print("  AACT API: key given (the snapshot list and signed links come from the API; no website sign-in)")
    else:
        sign_in(s)
    if args.cookie_file and args.cookie_file.exists():
        s.headers["Cookie"] = args.cookie_file.read_text(encoding="utf-8").strip()      # never printed, never stored
        print("  a browser cookie is sent with each AACT request")
    if api:
        entries = api.monthly(args.first, args.last)
        links = [(d, u) for d, u, _z in entries]
        sizes = {u: z for _d, u, z in entries}
        print(f"  the API's monthly flat-file archive: {len(links)} snapshots")
    elif args.urls:
        links = A.archive_links("".join(f'<a href="{u.strip()}">' for u in args.urls.read_text().splitlines() if u.strip()))
        print(f"  links from {args.urls}: {len(links)}")
    else:
        links = set()
        if args.pages_dir and args.pages_dir.exists():
            for f in sorted(list(args.pages_dir.glob("*.htm")) + list(args.pages_dir.glob("*.html"))):
                got = A.archive_links(f.read_text(encoding="utf-8", errors="replace"), BASE)
                links |= set(got)
                print(f"  saved page {f.name}: {len(got)} archive links")
        kinds = ("flatfiles", "flat_files", "flat-files", "flatfile", "pipe", "pipe_delimited", "pipe-delimited", "pipe_files")
        pages = list(PAGES) + [f"/snapshots/{k}/{y}" for y in range(args.first, args.last + 1) for k in kinds] \
            + [f"/downloads/snapshots?type={k}&year={y}" for y in range(args.first, args.last + 1) for k in ("flatfiles", "pipe")]
        dumps = 0
        for y in (args.first, args.last):                              # D-206: the dumps' pages, counted, never downloaded
            try:
                r = s.get(f"{BASE}/snapshots/postgres/{y}")
                html = r.text if hasattr(r, "text") else r.content.decode("utf-8", "replace")
                dumps += len(set(A.HREF.findall(html or "")))
            except Exception:  # noqa: BLE001
                pass
        if dumps:
            print(f"  database dumps listed (/snapshots/postgres): {dumps} links, skipped: a dump cannot be read one table at a time")
        for p in pages:
            try:
                r = retry(lambda: s.get(BASE + p), tries=2)
                got = A.archive_links(r.text if hasattr(r, "text") else r.content.decode("utf-8", "replace"), BASE)
                links |= set(got)
                if got or r.status_code != 404:
                    print(f"  {p}: {r.status_code}, {len(got)} archive links")
            except Exception as e:  # noqa: BLE001
                print(f"  {p}: {type(e).__name__}")
        links = sorted(links)
    if not links:
        print("!! no archive links found. Sign in at https://aact.ctti-clinicaltrials.org (a free account), open the snapshots page's\n"
              "   flat-file (pipe-delimited) monthly archives for each year 2017 to 2025, save each page (Ctrl+S, 'Webpage, HTML only')\n"
              "   into data\\aact_pages, and rerun; or put the links in a text file and pass --urls.")
        return 2
    print(f"  archives found: {len(links)}, {links[0][0]} to {links[-1][0]}")
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "archive_links.csv").open("w", newline="", encoding="utf-8") as h:
        csv.writer(h).writerows([("date", "url")] + [(d.isoformat(), u) for d, u in links])
    months = range(1, 13) if args.monthly else A.QUARTER_MONTHS
    lag = A.MAX_LAG_DAYS_MONTHLY if args.monthly else A.MAX_LAG_DAYS
    q = A.monthly(links, args.first, args.last) if args.monthly else A.quarterly(links, args.first, args.last)
    missing = [f"{y}-{m:02d}" for y in range(args.first, args.last + 1) for m in months
               if (y, m) not in {(k.year, k.month) for k in q}]
    print(f"  {'months' if args.monthly else 'quarters'} {len(q)} of {len(months) * (args.last - args.first + 1)}"
          + (f"; without an archive within {lag} days: " + ", ".join(missing) if missing else ""))
    if args.discover_only:
        for k, (d, u) in sorted(q.items()):
            print(f"    {k}: {d} {u}")
        return 0
    skipped, done = [], 0
    reused = reuse_slices(q, args.out, args.reuse) if args.monthly and args.reuse else []
    if args.reuse:
        print(f"  reused from {args.reuse}: {len(reused)} month(s), not downloaded" + (f" ({reused[0]} to {reused[-1]})" if reused else ""))
    for k, (d, u) in sorted(q.items()):
        out = args.out / f"{d:%Y%m%d}.csv.gz"
        if out.exists():
            print(f"  {k}: {out.name} exists, skipped")
            continue
        t0 = time.time()
        resign, src = None, s
        if u.startswith("api:"):
            sid = int(u[4:])
            resign = lambda sid=sid: api.signed(sid)                    # noqa: E731
            u = resign()
            src = api.plain
            probe = src.get(u, headers={"Range": "bytes=0-0"})
            size, ranges = sizes.get(f"api:{sid}") or None, probe.status_code == 206
        else:
            size, ranges = retry(lambda: A.supports_ranges(s, u))
        try:
            if ranges and size:
                f = A.RangeFile(src, u, size, resign=resign)
                with zipfile.ZipFile(f) as z:
                    rows, info = retry(lambda: slice_zip(z, ids))
                fetched = f.bytes
            elif args.allow_full:
                print(f"  {k}: no range support; downloading the whole archive ({(size or 0) / 1e9:.1f} GB) to a temp file")
                fd, tmp = tempfile.mkstemp(suffix=".zip")
                os.close(fd)
                try:
                    r = src.get(u, stream=True)
                    fetched = 0
                    with open(tmp, "wb") as h:
                        for c in r.iter_content(A.CHUNK):
                            h.write(c)
                            fetched += len(c)
                    with zipfile.ZipFile(tmp) as z:
                        rows, info = slice_zip(z, ids)
                finally:
                    os.remove(tmp)
            else:
                print(f"  {k}: the server refuses range requests; rerun with -AllowFull to download whole archives")
                skipped.append(str(k))
                continue
        except Exception as e:  # noqa: BLE001
            print(f"  {k}: FAILED {type(e).__name__}: {str(e)[:160]} (rerun to retry; done quarters are kept)")
            skipped.append(str(k))
            continue
        cols = ["nct_id"] + [c for c in A.STUDY_COLUMNS[1:] if any(c in r for r in rows[:50])] + ["lead_sponsor_name", "lead_sponsor_class"]
        tmp_out = out.with_suffix(".tmp")
        with gzip.open(tmp_out, "wt", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        tmp_out.replace(out)
        sha = hashlib.sha256(out.read_bytes()).hexdigest()
        with (args.out / "manifest.jsonl").open("a", encoding="utf-8") as h:
            h.write(json.dumps(dict(quarter=str(k), archive=d.isoformat(), url=u, rows=len(rows), info=info, fetched=fetched,
                                    sha256=sha)) + "\n")
        done += 1
        print(f"  {k}: archive {d}, {len(rows):,} trials, columns {len(cols)}, fetched {fetched / 1e6:,.0f} MB in {time.time() - t0:,.0f} s")
    print(f"\n  quarters written this run {done}; not done {len(skipped)}" + (f" ({', '.join(skipped)})" if skipped else ""))
    return 0 if not skipped else 1


if __name__ == "__main__":
    sys.exit(main())
