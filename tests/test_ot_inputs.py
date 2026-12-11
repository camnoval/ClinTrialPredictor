"""Tests for services/ot_inputs.py (D-140). Temporary files; a stand-in Parquet reader."""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from trial_pos.services import open_targets as O
from trial_pos.services import ot_inputs as OI
from trial_pos.services import run_inputs as I


class _Schema:
    def __init__(self, names):
        self.names = list(names)


class _Table:
    def __init__(self, rows):
        self._rows = rows

    def to_pylist(self):
        return self._rows


class _FakePq:
    """read_schema / read_table over {path: rows}; records which columns were asked for."""

    def __init__(self, data):
        self.data = data
        self.asked = []

    def read_schema(self, path):
        return _Schema(self.data[path][0].keys())

    def read_table(self, path, columns):
        self.asked.append(tuple(columns))
        return _Table([{c: r[c] for c in columns} for r in self.data[path]])


def _pin(root: Path, release: str, content: bytes) -> Path:
    rel = f"{O.LOCAL_ROOT}/{release}/disease/part-0.parquet"
    p = root / rel
    p.parent.mkdir(parents=True)
    p.write_bytes(content)
    m = {"release": release, "finished_utc": "x",
         "files": [{"dataset": "disease", "path": rel, "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest()}]}
    (root / O.LOCAL_ROOT / release / O.DOWNLOAD_MANIFEST).write_text(json.dumps(m), encoding="utf-8")
    return p


def test_a_pinned_release_is_found_and_its_files_verified():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        assert OI.pinned_releases(root) == []
        p = _pin(root, "26.12", b"abc")
        assert OI.pinned_releases(root) == ["26.12"]
        files, m = OI.verified_files(root, "26.12")
        assert files == {"disease": [p]} and m["release"] == "26.12"


def test_a_tampered_or_missing_file_is_refused():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        p = _pin(root, "26.12", b"abc")
        p.write_bytes(b"abd")                                   # same size, new hash
        try:
            OI.verified_files(root, "26.12")
        except I.MissingInput as e:
            assert "hash_mismatch" in str(e), e
        else:
            raise AssertionError("a tampered file was accepted")
        try:
            OI.verified_files(root, "26.09")
        except I.MissingInput as e:
            assert "not found" in str(e)
        else:
            raise AssertionError("a release without a manifest was accepted")


def test_only_allow_listed_columns_are_read_and_the_rest_printed_as_refused():
    pq = _FakePq({"a": [{"id": "X", "descendants": [], "secret": 1}],
                  "b": [{"id": "Y", "descendants": ["X"], "secret": 2}]})
    rows, cols, refused = OI.read_allowed(pq, ["a", "b"], "disease", ("descendants", "id", "name"),
                                          ("id",))
    assert cols == ["descendants", "id"] and refused == ["secret"]
    assert pq.asked == [("descendants", "id"), ("descendants", "id")]
    assert rows == [{"descendants": [], "id": "X"}, {"descendants": ["X"], "id": "Y"}]


def test_a_dataset_lacking_a_needed_column_is_refused_not_read():
    pq = _FakePq({"a": [{"id": "X"}]})
    try:
        OI.read_allowed(pq, ["a"], "disease", ("descendants", "id"), ("descendants", "id"))
    except I.MissingInput as e:
        assert "lacks ['descendants']" in str(e), e
    else:
        raise AssertionError("a missing needed column was accepted")
    assert pq.asked == []
    try:
        OI.read_allowed(pq, [], "disease", ("id",), ("id",))
    except I.MissingInput as e:
        assert "no files" in str(e)
    else:
        raise AssertionError("an empty dataset was accepted")
