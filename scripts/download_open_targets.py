#!/usr/bin/env python3
"""D-137: genetic support, step 1b: download and pin Open Targets' release (open_targets.py).

Downloads open_targets.download_datasets(): the mechanism, molecule, disease, target and
study datasets and the nine germline genetic evidence datasets (about 540 MB of 26.12) into
data\\open_targets\\<release>\\<dataset>\\. Each part is written as .partial, checked against
the server's size, hashed and renamed; then download.manifest.json records every file's URL,
size and SHA-256. A dropped connection restarts that file; a rerun skips parts already
complete. Once the manifest exists, a rerun only VERIFIES the files against it (no network).
Writes nothing outside that folder.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\download_open_targets.py            (the newest >= 26.12)
  .venv\\Scripts\\python.exe scripts\\download_open_targets.py --release 26.12
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402

TIMEOUT_SECONDS = 120
CHUNK_BYTES = 256 << 10
USER_AGENT = "trial_pos genetic-support download (academic research)"


class WebError(RuntimeError):
    pass


def _size(n) -> str:
    for unit, div in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= div:
            return f"{n / div:,.1f} {unit}"
    return f"{n:,} B"


def verify(release_dir: Path) -> int:
    m = json.loads((release_dir / O.DOWNLOAD_MANIFEST).read_text(encoding="utf-8"))
    bad = []
    for f in m["files"]:
        status = R.verify_file(ROOT / f["path"], f["bytes"], f["sha256"])
        if status != R.STATUS_VERIFIED:
            bad.append((f["path"], status))
    total = sum(f["bytes"] for f in m["files"])
    print(f"  {release_dir}: release {m['release']}, {len(m['files'])} files, {_size(total)}, "
          f"downloaded {m['finished_utc']}")
    for p, s in bad:
        print(f"  !! {p}: {s}")
    print("  verified against the manifest" if not bad else f"  !! {len(bad)} files differ")
    return 0 if not bad else 1


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None)
    args = ap.parse_args()
    try:
        import requests
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing written.")
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT

    def once(url, **kw):
        try:
            r = s.get(url, timeout=TIMEOUT_SECONDS, **kw)
        except (requests.ConnectionError, requests.Timeout) as e:
            raise O.TransientError(f"{url}: {e}") from e
        if r.status_code in O.TRANSIENT_STATUS:
            raise O.TransientError(f"{url}: HTTP {r.status_code}")
        if r.status_code >= 400:
            raise WebError(f"{url}: HTTP {r.status_code}")
        return r

    def log(msg):
        print(msg, flush=True)                   # the runner redirects stdout to a file

    def text(url):
        return O.with_retries(lambda: once(url), sleep=time.sleep, log=log).text

    names = [e.name for e in O.index_entries(text(O.FTP_ROOT)) if e.is_dir]
    release = args.release or O.choose_release(n for n in names if O.release_key(n))
    if release is None or release not in names:
        sys.exit(f"!! release {args.release or '>= %d.%02d' % O.MIN_RELEASE} not on the "
                 "server. Nothing written.")
    release_dir = ROOT / O.LOCAL_ROOT / release
    if (release_dir / O.DOWNLOAD_MANIFEST).exists():
        print(f"{release} is already pinned: verifying, no download")
        return verify(release_dir)
    base = f"{O.FTP_ROOT}{release}/{O.OUTPUT}"
    datasets = O.download_datasets(e.name for e in O.index_entries(text(base)) if e.is_dir)
    plan = []
    for d in datasets:
        for part in O.parquet_parts(O.index_entries(text(f"{base}{d}/"))):
            plan.append((d, part, f"{base}{d}/{part}", ROOT / O.local_dir(release, d) / part))
    print(f"release {release}: {len(datasets)} datasets, {len(plan)} parts -> {release_dir}")

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    files = []
    for i, (d, part, url, dest) in enumerate(plan, 1):
        dest.parent.mkdir(parents=True, exist_ok=True)

        def fetch():
            partial = dest.with_name(dest.name + O.PARTIAL_SUFFIX)
            digest, n, shown = hashlib.sha256(), 0, 0
            r = once(url, stream=True)
            expected = int(r.headers.get("Content-Length", -1))
            deadline = O.download_deadline(expected)
            cut = threading.Event()

            def watchdog():                      # a trickle never trips the read timeout
                cut.set()
                r.close()

            timer = threading.Timer(deadline, watchdog)
            timer.daemon = True
            t0 = time.monotonic()
            timer.start()
            try:
                with partial.open("wb") as f:
                    for chunk in r.iter_content(CHUNK_BYTES):
                        f.write(chunk)
                        digest.update(chunk)
                        n += len(chunk)
                        if n - shown >= O.PROGRESS_EVERY_BYTES:
                            shown = n
                            rate = n / max(time.monotonic() - t0, 1e-6)
                            log(f"      ... {_size(n)} of {_size(expected)}, {_size(rate)}/s")
            except Exception as e:               # closing a stream mid-read raises varied types
                if cut.is_set():
                    raise O.TransientError(f"{url}: {_size(n)} in {time.monotonic() - t0:.0f}s; "
                                           f"cut at the {deadline:.0f}s deadline") from e
                if isinstance(e, (requests.ConnectionError,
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

        if dest.exists():
            n, sha = dest.stat().st_size, R.sha256_file(dest)
            how = "kept (already complete)"
        else:
            n, sha = O.with_retries(fetch, sleep=time.sleep, log=log)
            how = "downloaded"
        files.append({"dataset": d, "path": dest.relative_to(ROOT).as_posix(), "url": url,
                      "bytes": n, "sha256": sha})
        print(f"  [{i}/{len(plan)}] {d}/{part}: {_size(n)} {how}", flush=True)

    manifest = {"script": "download_open_targets.py", "release": release, "base_url": base,
                "datasets": datasets, "started_utc": started,
                "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "files": files}
    tmp = release_dir / (O.DOWNLOAD_MANIFEST + O.PARTIAL_SUFFIX)
    tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(tmp, release_dir / O.DOWNLOAD_MANIFEST)
    print(f"pinned {release}: {len(files)} files, {_size(sum(f['bytes'] for f in files))}; "
          f"manifest {release_dir / O.DOWNLOAD_MANIFEST}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (WebError, O.TransientError, ValueError) as e:
        sys.exit(f"!! {e}. The manifest was not written; a rerun resumes.")
