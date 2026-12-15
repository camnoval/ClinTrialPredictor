#!/usr/bin/env python3
"""D-142: pin SEC's list of every CIK with its names (cik-lookup-data.txt, about 13 MB) for
sponsor resources, step 0. Once pinned it only verifies: SEC rewrites the list daily, and the
probe must read the same bytes every run.

SEC's fair-access policy asks every automated request to declare a contact email in its
User-Agent; without one SEC answers 403. The email is sent to SEC only and is not written to
the manifest.

  .venv\\Scripts\\python.exe scripts\\download_sec_cik_list.py --contact you@yourdomain
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402

TIMEOUT_SECONDS = 120
USER_AGENT_PRODUCT = "trial_pos sponsor-coverage research"


def verify(folder: Path) -> int:
    m = json.loads((folder / S.MANIFEST).read_text(encoding="utf-8"))
    status = R.verify_file(ROOT / m["path"], m["bytes"], m["sha256"])
    print(f"  {m['path']}: {m['bytes']:,} bytes, downloaded {m['downloaded_utc']}: {status}")
    return 0 if status == R.STATUS_VERIFIED else 1


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--contact", default="", help="your email, declared to SEC (required)")
    args = ap.parse_args()
    folder = ROOT / S.LOCAL_DIR
    if (folder / S.MANIFEST).exists():
        print("  already pinned; verifying only")
        return verify(folder)
    why = S.contact_problem(args.contact)
    if why:
        sys.exit(f"!! --contact: {why}. SEC needs a contact email in the User-Agent. "
                 "Nothing downloaded.")
    try:
        import requests
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing downloaded.")
    headers = {"User-Agent": f"{USER_AGENT_PRODUCT} {args.contact.strip()}",
               "Accept-Encoding": "identity"}
    r = requests.get(S.CIK_LIST_URL, headers=headers, timeout=TIMEOUT_SECONDS)
    if r.status_code != 200:
        sys.exit(f"!! {S.CIK_LIST_URL}: HTTP {r.status_code}. Nothing downloaded.")
    body = r.content
    declared = r.headers.get("Content-Length")
    if declared is not None and int(declared) != len(body):
        sys.exit(f"!! got {len(body):,} bytes, the server declared {declared}. Nothing pinned.")
    text, encoding = S.decode_list(body)
    _, audit, bad = S.parse_cik_lines(text.splitlines())
    problems = S.check_parsed(audit)
    if problems:
        sys.exit(f"!! not SEC's list: {problems}; first malformed lines {bad}. Nothing pinned.")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / S.CIK_LIST_FILE
    partial = dest.with_name(dest.name + ".partial")
    partial.write_bytes(body)
    partial.replace(dest)
    m = {"url": S.CIK_LIST_URL, "path": f"{S.LOCAL_DIR}/{S.CIK_LIST_FILE}", "bytes": len(body),
         "sha256": hashlib.sha256(body).hexdigest(), "encoding": encoding,
         "entries": audit["entries"], "malformed_lines": audit.get("malformed lines", 0),
         "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "user_agent": f"{USER_AGENT_PRODUCT} <contact email, not recorded>"}
    (folder / S.MANIFEST).write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    print(f"  pinned {m['path']}: {len(body):,} bytes ({encoding}), {audit['entries']:,} entries, "
          f"sha256 {m['sha256'][:16]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
