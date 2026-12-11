"""D-133 (2026-12-09): the codebase snapshot a new session starts from (no data).

The owner's machine is the only copy holding requirements-lock.txt and data_sources.json
(D-122), so the snapshot is made there. Members are repo-relative POSIX paths, sorted."""
from __future__ import annotations

from pathlib import Path

# Never in a snapshot: the data (pinned by data_sources.json instead), environments, caches,
# version control, and this machine's gate record.
EXCLUDED_DIRS = frozenset({"data", ".venv", "venv", ".git", "__pycache__", ".pytest_cache",
                           ".mypy_cache", ".ruff_cache", "zenodo_upload"})
EXCLUDED_FILES = frozenset({"probe_results/.gate_green.json"})
EXCLUDED_SUFFIXES = (".egg-info",)


def members(root: Path) -> list:
    out = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        parts = rel.parts
        if any(x in EXCLUDED_DIRS or x.endswith(EXCLUDED_SUFFIXES) for x in parts[:-1]):
            continue
        if rel.as_posix() in EXCLUDED_FILES or rel.suffix == ".zip" and len(parts) == 1:
            continue                    # a snapshot never contains snapshots at the root
        out.append(rel.as_posix())
    return sorted(out)
