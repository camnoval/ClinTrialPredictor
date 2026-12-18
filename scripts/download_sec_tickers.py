#!/usr/bin/env python3
"""D-154: pin SEC's current ticker file (company_tickers_exchange.json: CIK, name, ticker,
exchange; about 1 MB) into data\\market\\ for the market reaction test, step 1. Once pinned it
only verifies: SEC rewrites the file daily, and every step must read the same bytes.

It lists CURRENT tickers only: a company delisted, acquired or gone private is absent. Step 1
counts where trials leave at this stage, by label (services/market_reaction.py). The ticker is
used only to find prices; it is never an input to a prediction.

SEC's fair-access policy asks every automated request to declare a contact email in its
User-Agent (D-142). The email is sent to SEC only and is not written to the manifest.

  .venv\\Scripts\\python.exe scripts\\download_sec_tickers.py --contact you@yourdomain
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
from trial_pos.services import market_reaction as MR  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402

TIMEOUT_SECONDS = 120
USER_AGENT_PRODUCT = "trial_pos market-reaction research"


def verify(folder: Path) -> int:
    m = json.loads((folder / MR.TICKER_MANIFEST).read_text(encoding="utf-8"))
    status = R.verify_file(ROOT / m["path"], m["bytes"], m["sha256"])
    print(f"  {m['path']}: {m['bytes']:,} bytes, downloaded {m['downloaded_utc']}: {status}")
    return 0 if status == R.STATUS_VERIFIED else 1


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--contact", default="", help="your email, declared to SEC (required)")
    args = ap.parse_args()
    folder = ROOT / MR.LOCAL_DIR
    if (folder / MR.TICKER_MANIFEST).exists():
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
    r = requests.get(MR.TICKER_URL, headers=headers, timeout=TIMEOUT_SECONDS)
    if r.status_code != 200:
        sys.exit(f"!! {MR.TICKER_URL}: HTTP {r.status_code}. Nothing downloaded.")
    body = r.content
    declared = r.headers.get("Content-Length")
    if declared is not None and int(declared) != len(body):
        sys.exit(f"!! got {len(body):,} bytes, the server declared {declared}. Nothing pinned.")
    try:
        _, audit = MR.parse_tickers(body)
    except ValueError as e:
        sys.exit(f"!! not SEC's ticker file: {e}. Nothing pinned.")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / MR.TICKER_FILE
    partial = dest.with_name(dest.name + ".partial")
    partial.write_bytes(body)
    partial.replace(dest)
    m = {"url": MR.TICKER_URL, "path": f"{MR.LOCAL_DIR}/{MR.TICKER_FILE}", "bytes": len(body),
         "sha256": hashlib.sha256(body).hexdigest(), **audit,
         "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "user_agent": f"{USER_AGENT_PRODUCT} <contact email, not recorded>"}
    (folder / MR.TICKER_MANIFEST).write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    print(f"  pinned {m['path']}: {len(body):,} bytes, {audit['rows']:,} rows, "
          f"{audit['ciks']:,} CIKs, {audit['malformed']} malformed; sha256 {m['sha256'][:16]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
