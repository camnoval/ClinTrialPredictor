#!/usr/bin/env python3
"""D-122 (2026-12-07): show or write the project .venv's lock (requirements-lock.txt).

  (no flag)  compare the running interpreter with the lock and list every difference
  --write    write the lock from the running interpreter; refused outside the repo's .venv.
             Changing the environment is a decision: log it in the handoff the same day.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\lock_env.py --write --note "first lock, D-122"
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import env_lock as E  # noqa: E402

VENV = ROOT / ".venv"


def in_project_venv() -> bool:
    return VENV.exists() and os.path.samefile(sys.prefix, VENV)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--note", default="", help="why the lock is (re)written; kept in its header")
    args = ap.parse_args()
    lock = ROOT / E.LOCK_FILE
    current, python = E.installed(), E.python_version()
    print(f"python {python} at {sys.executable}; {len(current)} distributions")
    if lock.exists():
        lock_python, pins = E.parse_lock(lock.read_text(encoding="utf-8"))
        found = E.drift(lock_python, pins, python, current)
        print(f"against {lock.name}: {len(found)} differences")
        for f in found:
            print(f"  {f}")
    else:
        print(f"{lock.name}: none yet")
    if not args.write:
        return 0
    if not in_project_venv():
        raise SystemExit(f"!! --write only from the project .venv ({VENV}); this is "
                         f"{sys.prefix}. Nothing written.")
    if not args.note.strip():
        raise SystemExit("!! --write needs --note: why the environment is (re)locked")
    try:
        text = E.render(python, current, args.note.strip())
    except E.LockError as e:
        raise SystemExit(f"!! {e}. Nothing written.")
    lock.write_text(text, encoding="utf-8")
    print(f"wrote {lock} ({len(current)} distributions, python {python})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
