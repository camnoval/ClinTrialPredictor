#!/usr/bin/env python3
"""D-150 (2026-12-15): delete SEC's Financial Statement Data Sets (data\\sec\\fsds\\, about
5.3 GB): sponsor financials failed D-147 and D-149. The form indexes stay pinned.
The manifest is rewritten WITHOUT the data sets (so every later run still verifies), and the
dropped entries (URL, size, SHA-256 each) go to data\\sec\\late_sources.dropped.json, enough
to download and verify them again. Each file is verified before it is deleted; nothing is
deleted if any differs. Safe to rerun: with nothing left to drop it says so and stops.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\drop_sec_financials.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402


def main() -> int:
    folder = ROOT / SEC.LOCAL_DIR
    mpath = folder / SEC.LATE_MANIFEST
    m = json.loads(mpath.read_text(encoding="utf-8"))
    try:
        keep, dropped = SEC.split_manifest(m, SEC.FSDS_GROUP)
    except ValueError as e:
        print(f"  {e}")
        return 0
    bad = [(f["path"], s) for f in dropped["files"]
           if (s := R.verify_file(ROOT / f["path"], f["bytes"], f["sha256"])) != R.STATUS_VERIFIED]
    if bad:
        sys.exit(f"!! {len(bad)} data-set files differ from the manifest (first {bad[0]}). "
                 f"Nothing deleted.")
    dpath = folder / SEC.DROPPED_MANIFEST
    for path, obj in ((dpath, dropped), (mpath, keep)):        # the record first, then the manifest
        tmp = path.with_name(path.name + ".partial")
        tmp.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    freed = 0
    for f in dropped["files"]:
        p = ROOT / f["path"]
        if p.exists():
            freed += p.stat().st_size
            p.unlink()
    d = ROOT / SEC.FSDS_DIR
    if d.exists() and not any(d.iterdir()):
        d.rmdir()
    print(f"  deleted {len(dropped['files'])} data-set files ({freed / (1 << 30):.2f} GB); "
          f"{mpath.relative_to(ROOT)} keeps {len(keep['files'])} form indexes; the dropped "
          f"entries are in {dpath.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
