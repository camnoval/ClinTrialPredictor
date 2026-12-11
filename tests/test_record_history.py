"""D-131: the record-history probe's pure helpers."""
from __future__ import annotations

from trial_pos.services import record_history as H

FILES = [H.RepoFile("README.md", 10), H.RepoFile("core/train-00001.parquet", 900),
         H.RepoFile("core/train-00000.parquet", 500), H.RepoFile("meta/a.parquet", 0),
         H.RepoFile("root.parquet", 700)]


def test_data_files_are_the_parquet_ones_sorted():
    assert [f.path for f in H.data_files(FILES)] == [
        "core/train-00000.parquet", "core/train-00001.parquet", "meta/a.parquet",
        "root.parquet"]


def test_files_group_by_config_folder():
    assert H.by_config(FILES) == {"": (1, 700), "core": (2, 1400), "meta": (1, 0)}


def test_the_probe_reads_the_smallest_sized_file():
    assert H.smallest(FILES).path == "core/train-00000.parquet"
    assert H.smallest([H.RepoFile("x.parquet", 0)]) is None
