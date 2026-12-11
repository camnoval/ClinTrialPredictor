"""D-131 (2026-12-09, owner): ClinicalTrials.gov record history from a published
reconstruction, for hypothesis testing (D-129's A and B).

Source: the Hugging Face dataset brbk/clinical_trials_history (gated; the owner accepted its
conditions for academic hypothesis testing; commercial use, the trading goal included,
needs its author's licence first). Every pull is pinned to the dataset's commit hash.
ClinicalTrials.gov's own history endpoint refused programmatic access (D-130).

This module holds the pure parts: choosing files and summarising what a pull holds."""
from __future__ import annotations

from typing import Iterable, NamedTuple

REPO_ID = "brbk/clinical_trials_history"
REPO_TYPE = "dataset"
DATA_SUFFIX = ".parquet"


class RepoFile(NamedTuple):
    path: str
    size: int                      # bytes; 0 when the hub does not report one


def data_files(files: Iterable[RepoFile]) -> list:
    """The parquet files, sorted by path (deterministic)."""
    return sorted((f for f in files if f.path.endswith(DATA_SUFFIX)), key=lambda f: f.path)


def by_config(files: Iterable[RepoFile]) -> dict:
    """{top folder (the dataset config, or '' at the root): (file count, bytes)}."""
    out = {}
    for f in data_files(files):
        top = f.path.split("/", 1)[0] if "/" in f.path else ""
        n, b = out.get(top, (0, 0))
        out[top] = (n + 1, b + f.size)
    return dict(sorted(out.items()))


def smallest(files: Iterable[RepoFile]):
    """The smallest parquet file with a known size (ties by path), or None: the probe reads
    one file only."""
    sized = [f for f in data_files(files) if f.size > 0]
    return min(sized, key=lambda f: (f.size, f.path)) if sized else None
