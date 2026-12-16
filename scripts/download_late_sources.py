#!/usr/bin/env python3
"""D-147 (2026-12-15): D-144's step 2b: size, then pin, the three sources the late split needs.

  1. Open Targets' credible_set (the release already pinned; about 338 MB in 26.12's listing)
     into data\\open_targets\\<release>\\credible_set\\, with its OWN manifest
     (credible_set.manifest.json): step 1b's download.manifest.json is never touched, so the
     standing genetic re-test (D-145) verifies the same 16 files.
  2. SEC's quarterly form indexes, 1994Q3 to 2026Q3 (form.gz where the server has it), into
     data\\sec\\full_index\\;
  3. SEC's Financial Statement Data Sets, 2009Q2 to 2026Q3, into data\\sec\\fsds\\;
     both under data\\sec\\late_sources.manifest.json.
First every file is LISTED and SIZED (HEAD); the plan is printed with the total and the free
disk; nothing is downloaded when the total is over --max-gb or would leave under
FREE_MARGIN_GB free. Then each file goes to .partial, is checked against the announced size,
hashed and renamed; a rerun keeps complete files. Once a manifest exists its group is only
VERIFIED (no network). SEC asks for a contact email in the User-Agent (sent, not stored).

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\download_late_sources.py --contact you@yourdomain
  ... --list-only       (size and print the plan; download nothing)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import gwas_distance as GD  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402

TIMEOUT_SECONDS = 120
CHUNK_BYTES = 256 << 10
DEFAULT_MAX_GB = 15.0
FREE_MARGIN_GB = 5.0               # never leave the disk with less than this free
# SEC's fair-access policy: at most 10 requests a second.
SEC_MIN_INTERVAL_SECONDS = 0.12
CS_MANIFEST = "credible_set.manifest.json"
USER_AGENT = "trial_pos late-split research"
GB = 1 << 30


class WebError(RuntimeError):
    pass


def _size(n) -> str:
    for unit, div in (("GB", GB), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= div:
            return f"{n / div:,.1f} {unit}"
    return f"{n:,} B"


def verify(manifest_path: Path) -> list:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad = [(f["path"], s) for f in m["files"]
           if (s := R.verify_file(ROOT / f["path"], f["bytes"], f["sha256"])) != R.STATUS_VERIFIED]
    print(f"  {manifest_path.relative_to(ROOT)}: {len(m['files'])} files, "
          f"{_size(sum(f['bytes'] for f in m['files']))}, made {m['finished_utc']}: "
          f"{'verified' if not bad else f'{len(bad)} DIFFER'}")
    for p, s in bad[:10]:
        print(f"    !! {p}: {s}")
    return bad


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--contact", default="", help="your email, declared to SEC")
    ap.add_argument("--release", default=None, help="default: the one pinned (if only one)")
    ap.add_argument("--max-gb", type=float, default=DEFAULT_MAX_GB)
    ap.add_argument("--list-only", action="store_true")
    args = ap.parse_args()
    pinned = OI.pinned_releases(ROOT)
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None or release not in pinned:
        sys.exit(f"!! pinned releases {pinned}: pass --release. Nothing downloaded.")
    cs_dir = ROOT / O.LOCAL_ROOT / release
    cs_manifest = cs_dir / CS_MANIFEST
    sec_manifest = ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST
    todo = [g for g, p in (("credible_set", cs_manifest), ("sec", sec_manifest)) if not p.exists()]
    bad = []
    for p in (cs_manifest, sec_manifest):
        if p.exists():
            bad += verify(p)
    if bad:
        sys.exit("!! a pinned file differs from its manifest. Nothing downloaded.")
    if not todo:
        print("  every group already pinned; verified only")
        return 0
    if "sec" in todo:
        why = S.contact_problem(args.contact)
        if why:
            sys.exit(f"!! --contact: {why}. SEC needs a contact email. Nothing downloaded.")
    try:
        import requests
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing downloaded.")
    s = requests.Session()
    s.headers["Accept-Encoding"] = "identity"     # sizes are the bytes on disk
    last_sec = [0.0]

    def headers(url):
        if "sec.gov" not in url:
            return {"User-Agent": USER_AGENT}
        wait = SEC_MIN_INTERVAL_SECONDS - (time.monotonic() - last_sec[0])
        if wait > 0:
            time.sleep(wait)
        last_sec[0] = time.monotonic()
        return {"User-Agent": f"{USER_AGENT} {args.contact.strip()}"}

    def once(method, url, **kw):
        try:
            r = s.request(method, url, headers=headers(url), timeout=TIMEOUT_SECONDS, **kw)
        except (requests.ConnectionError, requests.Timeout) as e:
            raise O.TransientError(f"{url}: {e}") from e
        if r.status_code in O.TRANSIENT_STATUS:
            raise O.TransientError(f"{url}: HTTP {r.status_code}")
        return r

    def log(msg):
        print(msg, flush=True)

    def head_size(url):
        r = O.with_retries(lambda: once("HEAD", url, allow_redirects=True), sleep=time.sleep,
                           log=log)
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise WebError(f"{url}: HTTP {r.status_code}")
        n = r.headers.get("Content-Length")
        return int(n) if n is not None else -1

    # ---- 1. the listing -------------------------------------------------------------------
    plan = []                                        # (group, label, url, dest, bytes)
    if "credible_set" in todo:
        base = f"{O.FTP_ROOT}{release}/{O.OUTPUT}{GD.CREDIBLE_SET_DATASET}/"
        page = O.with_retries(lambda: once("GET", base), sleep=time.sleep, log=log)
        if page.status_code >= 400:
            raise WebError(f"{base}: HTTP {page.status_code}")
        parts = O.parquet_parts(O.index_entries(page.text))
        if not parts:
            raise WebError(f"{base}: no parquet parts listed")
        for part in parts:
            url = base + part
            plan.append(("credible_set", part, url,
                         ROOT / O.local_dir(release, GD.CREDIBLE_SET_DATASET) / part,
                         head_size(url)))
    if "sec" in todo:
        for y, q in SEC.quarters(SEC.FIRST_INDEX_QUARTER):
            for name in SEC.INDEX_NAMES:
                url = SEC.INDEX_URL.format(year=y, q=q, name=name)
                n = head_size(url)
                if n is not None:
                    plan.append(("sec_index", f"{y}Q{q}", url,
                                 ROOT / SEC.index_local(y, q, name), n))
                    break
            else:
                raise WebError(f"{y}Q{q}: no form index on the server ({SEC.INDEX_NAMES})")
        for y, q in SEC.quarters(SEC.FIRST_FSDS_QUARTER):
            url = SEC.FSDS_URL.format(year=y, q=q)
            n = head_size(url)
            if n is None:
                raise WebError(f"{url}: not on the server")
            plan.append(("sec_fsds", f"{y}Q{q}", url, ROOT / SEC.fsds_local(y, q), n))
    total = sum(max(p[4], 0) for p in plan)
    unknown = sum(1 for p in plan if p[4] < 0)
    free = shutil.disk_usage(ROOT).free
    print("  the plan (sizes announced by the servers):")
    for g in ("credible_set", "sec_index", "sec_fsds"):
        mine = [p for p in plan if p[0] == g]
        if mine:
            sz = [p[4] for p in mine if p[4] >= 0]
            print(f"    {g:13s} {len(mine):4d} files {_size(sum(sz)):>10s}  "
                  f"({mine[0][1]} .. {mine[-1][1]}; largest {_size(max(sz) if sz else 0)})")
    print(f"  total {_size(total)} ({unknown} files without a size); free on this disk "
          f"{_size(free)}; limit {args.max_gb:.1f} GB, margin {FREE_MARGIN_GB:.0f} GB")
    if total > args.max_gb * GB or free - total < FREE_MARGIN_GB * GB:
        print("!! over the limit or the free-disk margin: nothing downloaded. Rerun with "
              "--max-gb after freeing space or deciding the size is fine.")
        return 3
    if args.list_only:
        print("  --list-only: nothing downloaded")
        return 0

    # ---- 2. the download --------------------------------------------------------------------
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    files = {"credible_set": [], "sec": []}
    for i, (g, label, url, dest, expected_head) in enumerate(plan, 1):
        dest.parent.mkdir(parents=True, exist_ok=True)

        def fetch():
            partial = dest.with_name(dest.name + O.PARTIAL_SUFFIX)
            digest, n = hashlib.sha256(), 0
            r = once("GET", url, stream=True)
            if r.status_code >= 400:
                raise WebError(f"{url}: HTTP {r.status_code}")
            expected = int(r.headers.get("Content-Length", -1))
            deadline = O.download_deadline(expected)
            cut = threading.Event()

            def watchdog():
                cut.set()
                r.close()

            timer = threading.Timer(deadline, watchdog)
            timer.daemon = True
            timer.start()
            try:
                with partial.open("wb") as f:
                    for chunk in r.iter_content(CHUNK_BYTES):
                        f.write(chunk)
                        digest.update(chunk)
                        n += len(chunk)
            except Exception as e:                   # closing a stream mid-read raises varied types
                if cut.is_set() or isinstance(e, (requests.ConnectionError,
                                                  requests.exceptions.ChunkedEncodingError)):
                    raise O.TransientError(f"{url}: {e}") from e
                raise
            finally:
                timer.cancel()
            if cut.is_set():
                raise O.TransientError(f"{url}: cut after the {deadline:.0f}s deadline")
            if expected >= 0 and n != expected:
                raise O.TransientError(f"{url}: {n} bytes received, {expected} announced")
            os.replace(partial, dest)
            return n, digest.hexdigest()

        if dest.exists() and (expected_head < 0 or dest.stat().st_size == expected_head):
            n, sha, how = dest.stat().st_size, R.sha256_file(dest), "kept (already complete)"
        else:
            (n, sha), how = O.with_retries(fetch, sleep=time.sleep, log=log), "downloaded"
        group = "credible_set" if g == "credible_set" else "sec"
        files[group].append({"group": g, "label": label, "dataset": GD.CREDIBLE_SET_DATASET
                             if g == "credible_set" else g, "path": dest.relative_to(ROOT).as_posix(),
                             "url": url, "bytes": n, "sha256": sha})
        if i % 20 == 0 or g == "credible_set" or i == len(plan):
            print(f"  [{i}/{len(plan)}] {g} {label}: {_size(n)} {how}", flush=True)

    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for group, path in (("credible_set", cs_manifest), ("sec", sec_manifest)):
        if not files[group]:
            continue
        m = {"script": "download_late_sources.py", "decision": "D-147", "release": release,
             "started_utc": started, "finished_utc": finished, "files": files[group]}
        if group == "sec":
            m["user_agent"] = f"{USER_AGENT} <contact email, not recorded>"
            m["quarters"] = {"index": [SEC.FIRST_INDEX_QUARTER, SEC.LAST_QUARTER],
                             "fsds": [SEC.FIRST_FSDS_QUARTER, SEC.LAST_QUARTER]}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + O.PARTIAL_SUFFIX)
        tmp.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        print(f"  pinned {group}: {len(files[group])} files, "
              f"{_size(sum(f['bytes'] for f in files[group]))}; {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (WebError, O.TransientError, ValueError) as e:
        sys.exit(f"!! {e}. No manifest was written for the unfinished group; a rerun resumes.")
