"""D-133: the session snapshot holds the code, the lock and the manifest; never the data."""
from __future__ import annotations

import tempfile
from pathlib import Path

from trial_pos.services.snapshot import members


def test_the_snapshot_keeps_code_lock_manifest_and_evidence_but_not_data_or_caches():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        keep = ("src/trial_pos/a.py", "docs/Handoff.md", "requirements-lock.txt",
                "data_sources.json", "probe_results/run/x.txt", ".gitignore")
        drop = ("data/labels/t.csv", ".venv/Lib/x.py", "src/__pycache__/a.pyc",
                "src/trial_pos.egg-info/PKG-INFO", ".git/HEAD", "probe_results/.gate_green.json",
                "trial_pos_full_20261118.zip")
        for rel in keep + drop:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text("x")
        assert members(root) == sorted(keep)
