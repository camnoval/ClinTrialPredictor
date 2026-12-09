"""D-125 (2026-12-09): a runner may skip the gate when nothing it checks has changed.

The owner: the runs take long, the earlier paths work. The gate's 2.5 to 4 minutes repeat in
every runner. Its result depends only on the repo's source (the files the hygiene checks
read), the delivery stamp, the environment lock and the interpreter; a fingerprint of all of
them, saved with each GREEN run, lets a runner skip a gate that would rerun the same checks.
A gate run by hand always runs in full."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Optional

from trial_pos.services import code_hygiene as H

CACHE_FILE = Path("probe_results") / ".gate_green.json"
EXTRA_FILES = ("requirements-lock.txt",)      # the lock (D-122); its absence is part of it
SOURCE_SUFFIXES = H.CRLF_SUFFIXES | {".py", ".ps1"}


def fingerprint(root: Path, interpreter: str, python: str,
                extra: Iterable[str] = EXTRA_FILES) -> str:
    """SHA-256 over every source file (path and bytes, sorted), the extra files, the
    interpreter's path and the Python version."""
    h = hashlib.sha256()
    files = H.iter_repo_files(root, SOURCE_SUFFIXES, H.ROOT_FILES)
    for p in files:
        h.update(p.relative_to(root).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
    for name in extra:
        p = root / name
        h.update(name.encode() + b"\0" + (hashlib.sha256(p.read_bytes()).digest()
                                          if p.exists() else b"absent"))
    h.update(interpreter.encode() + b"\0" + python.encode())
    return h.hexdigest()


def last_green(root: Path) -> Optional[dict]:
    p = root / CACHE_FILE
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None                              # unreadable: run the gate


def record_green(root: Path, fp: str, passed: int, when: str) -> None:
    p = root / CACHE_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"fingerprint": fp, "passed": passed, "when": when}),
                 encoding="utf-8")
