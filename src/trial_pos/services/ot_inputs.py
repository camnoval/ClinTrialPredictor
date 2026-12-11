"""Readers of the pinned Open Targets release and of the drug-join inputs (D-137, D-140).

audit/probe_ot_coverage.py (1b) has its own copies of these; they move here when it is next
touched (Handoff §5: scripts importing names from other scripts). New probes import this
module, not the 1b script. Paths are relative to the repo root unless `root` is given; the
Parquet reader is passed in (pyarrow.parquet on the owner's machine), so this module imports
nothing outside the standard library and the project.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from trial_pos.services import data_registry as R
from trial_pos.services import open_targets as O
from trial_pos.services import repo_files as RF
from trial_pos.services import run_inputs as I
from trial_pos.services import target_coverage as T
from trial_pos.services import unii as UN
from trial_pos.services.drug_dictionary import UNII_KIND_CREATED


def pinned_releases(root: Path) -> list:
    base = Path(root) / O.LOCAL_ROOT
    if not base.exists():
        return []
    return sorted(p.name for p in base.glob("*") if (p / O.DOWNLOAD_MANIFEST).exists())


def verified_files(root: Path, release: str) -> tuple:
    """Every file of the pinned release checked against its manifest (size, then SHA-256).
    -> ({dataset: sorted paths}, the manifest). Any file not verified raises MissingInput."""
    rdir = Path(root) / O.LOCAL_ROOT / release
    path = rdir / O.DOWNLOAD_MANIFEST
    if not path.exists():
        raise I.MissingInput(f"{path} not found: run scripts\\download_open_targets.py")
    m = json.loads(path.read_text(encoding="utf-8"))
    by_ds = defaultdict(list)
    for f in m["files"]:
        status = R.verify_file(Path(root) / f["path"], f["bytes"], f["sha256"])
        if status != R.STATUS_VERIFIED:
            raise I.MissingInput(f"{f['path']}: {status} against the manifest")
        by_ds[f["dataset"]].append(Path(root) / f["path"])
    return {d: sorted(v) for d, v in sorted(by_ds.items())}, m


def allowed_columns(names: Iterable[str], allowed: Iterable[str], need: Iterable[str],
                    dataset: str) -> tuple:
    """A schema's top-level names -> (columns to read, refused names). Raises MissingInput
    when a needed column is absent (fail closed)."""
    names = list(names)
    missing = [c for c in need if c not in names]
    if missing:
        raise I.MissingInput(f"{dataset} lacks {missing}; has {names}")
    return [c for c in allowed if c in names], O.refused_fields(names, allowed)


def read_allowed(pq, paths: Iterable[Path], dataset: str, allowed: Iterable[str],
                 need: Iterable[str]) -> tuple:
    """All rows of a small dataset through its allow-list -> (rows, columns read, refused)."""
    paths = list(paths)
    if not paths:
        raise I.MissingInput(f"{dataset}: no files in the pinned release")
    cols, refused = allowed_columns(pq.read_schema(paths[0]).names, allowed, need, dataset)
    rows = []
    for p in paths:
        rows += pq.read_table(p, columns=cols).to_pylist()
    return rows, cols, refused


def unii_inputs(labels_dir: Path) -> tuple:
    """The UNII run's created identities -> ({negative drug id: UNII}, {UNII: display name})."""
    created, names = {}, {}
    ident = Path(labels_dir) / RF.UNII_IDENTITIES
    if ident.exists():
        for r in I.read_rows(ident, ("unii", "display_name", "drugs", "kind")):
            if r["kind"] == UNII_KIND_CREATED:
                for d in T.drug_ids(r["drugs"]):
                    created[d] = r["unii"]
                names[r["unii"]] = r["display_name"]
    return created, names


def unii_inchikeys(unii_dir: Path) -> dict:
    """{UNII: InChIKey} from the release's records file."""
    records = UN.unii_files(Path(unii_dir))["records"]
    with records.open(encoding=UN.FILE_ENCODING, errors="strict", newline="") as f:
        reader = csv.reader(f, delimiter=UN.DELIMITER)
        header = [h.strip() for h in next(reader)]
        u, k = header.index("UNII"), header.index("INCHIKEY")
        return {r[u].strip(): r[k].strip() for r in reader if len(r) > max(u, k) and r[k].strip()}
