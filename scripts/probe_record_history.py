#!/usr/bin/env python3
"""D-131: probe the ClinicalTrials.gov record-history dataset before pulling it. Downloads ONE
file (the smallest parquet) into data/record_history/<revision>/ and prints the dataset's
pinned revision, files, licence field, and that file's columns and first rows.

Before the first run (once): log in on the dataset's page and accept its conditions
(https://huggingface.co/datasets/brbk/clinical_trials_history), make a READ token
(https://huggingface.co/settings/tokens), then:  .venv\\Scripts\\hf.exe auth login

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\probe_record_history.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services import record_history as H  # noqa: E402

OUT = Path("data") / "record_history"
SHOW_ROWS = 5
HOW_TO_ACCESS = ("accept the conditions on https://huggingface.co/datasets/" + H.REPO_ID
                 + " while logged in, then run: .venv\\Scripts\\hf.exe auth login")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        from huggingface_hub import HfApi, hf_hub_download
        import pyarrow.parquet as pq
    except ImportError as e:
        print(f"!! {e}: the project .venv has huggingface_hub and pyarrow (the lock); "
              "run with .venv\\Scripts\\python.exe")
        return 1
    api = HfApi()
    try:
        info = api.dataset_info(H.REPO_ID, files_metadata=True)
    except Exception as e:                        # gated, not found, network: say which
        print(f"!! {type(e).__name__}: {str(e)[:300]}\n   {HOW_TO_ACCESS}")
        return 1
    files = [H.RepoFile(s.rfilename, s.size or 0) for s in (info.siblings or [])]
    card = getattr(info, "card_data", None) or {}
    licence = card.get("license") if hasattr(card, "get") else None
    print(f"dataset {H.REPO_ID}\n  revision (pin) {info.sha}\n  gated {getattr(info, 'gated', '?')}"
          f" | licence field {licence!r} | last modified {getattr(info, 'last_modified', '?')}")
    print(f"  files {len(files)}; parquet by config (files, bytes):")
    for cfg, (n, b) in H.by_config(files).items():
        print(f"    {cfg or '(root)':30s} {n:5d}  {b:>15,}")
    pick = H.smallest(files)
    if pick is None:
        print("!! no parquet file with a known size; nothing downloaded")
        return 1
    try:
        path = hf_hub_download(H.REPO_ID, pick.path, repo_type=H.REPO_TYPE, revision=info.sha,
                               local_dir=str(OUT / info.sha[:12]))
    except Exception as e:
        print(f"!! {type(e).__name__}: {str(e)[:300]}\n   {HOW_TO_ACCESS}")
        return 1
    table = pq.read_table(path)
    print(f"\n  read {pick.path} ({pick.size:,} bytes): {table.num_rows:,} rows, "
          f"{table.num_columns} columns")
    for field in table.schema:
        print(f"    {field.name:40s} {field.type}")
    print(f"\n  first {SHOW_ROWS} rows (long values cut):")
    for row in table.slice(0, SHOW_ROWS).to_pylist():
        print("   ", {k: (str(v)[:60] if v is not None else None) for k, v in row.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
