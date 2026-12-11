#!/usr/bin/env python3
"""D-133: zip the codebase (no data, no environment) for the next session's base snapshot.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\make_snapshot.py
Writes trial_pos_full_<yyyymmdd>.zip in the repo's PARENT folder and prints its file count,
size and SHA-256. Refuses to overwrite an existing snapshot.
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services.snapshot import members  # noqa: E402


def main() -> int:
    out = ROOT.parent / f"trial_pos_full_{date.today():%Y%m%d}.zip"
    if out.exists():
        print(f"!! {out} exists; rename or delete it first. Nothing written.")
        return 1
    names = members(ROOT)
    for must in ("docs/Handoff.md", "docs/delivery.json", "scripts/run_checks.py"):
        if must not in names:
            print(f"!! {must} missing: not a repo root? Nothing written.")
            return 1
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for n in names:
            zf.write(ROOT / n, n)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    has = {n: n in names for n in ("requirements-lock.txt", "data_sources.json")}
    print(f"wrote {out}\n  {len(names):,} files, {out.stat().st_size:,} bytes\n  SHA-256 {digest}"
          f"\n  includes the lock and the manifest: {has}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
