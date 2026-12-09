"""D-121: services/run_inputs.py, the shared fail-closed readers (item 7: they had no tests)."""
from __future__ import annotations

import pickle
import tempfile
from datetime import date
from pathlib import Path

from trial_pos.services import repo_files as RF
from trial_pos.services import run_inputs as I
from trial_pos.services.trial_features import TARGET_ADVANCEMENT, TARGET_MARKET
from trial_pos.services.unii import FROZEN_LABELS_DIR, UNII_LABELS_DIR


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def _raises_missing(call) -> bool:
    try:
        call()
    except I.MissingInput:
        return True
    return False


def test_readers_keep_na_and_empty_cells_as_written():
    with tempfile.TemporaryDirectory() as d:
        p = _write(Path(d) / "a.csv", "nct_id,x\r\nNCT1,NA\r\nNCT2,\r\n")
        assert I.read_all(p) == [{"nct_id": "NCT1", "x": "NA"}, {"nct_id": "NCT2", "x": ""}]
        assert list(I.read_rows(p, need=("x",))) == I.read_all(p)


def test_readers_fail_closed_on_a_missing_file_or_column_before_any_row():
    with tempfile.TemporaryDirectory() as d:
        p = _write(Path(d) / "a.csv", "nct_id\r\nNCT1\r\n")
        assert _raises_missing(lambda: I.read_all(Path(d) / "none.csv"))
        assert _raises_missing(lambda: next(I.read_rows(p, need=("nct_id", "label"))))
        assert issubclass(I.MissingInput, FileNotFoundError)


def test_target_dirs_send_market_to_the_unii_run_and_the_rest_to_the_frozen_folders():
    assert I.target_dirs(TARGET_MARKET)[0] == UNII_LABELS_DIR
    assert I.target_dirs(TARGET_ADVANCEMENT)[0] == FROZEN_LABELS_DIR


def test_load_labelled_keeps_labelled_trials_and_their_start_and_features_rows():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        targets = _write(d / "t.csv", "nct_id,readout_date,lab,extra\r\n"
                                      "NCT1,2015-03-01,1,a\r\nNCT2,2016-01-01,,b\r\n"
                                      "NCT3,,0,c\r\n")
        fields = _write(d / "f.csv", f"nct_id,{I.START_COLUMN},{I.START_TYPE_COLUMN}\r\n"
                                     "NCT1,2012-05-01,ACTUAL\r\nNCT2,2013-01-01,ACTUAL\r\n")
        feats = _write(d / "x.csv", "nct_id,f1\r\nNCT1,0.5\r\nNCT2,1\r\nNCT9,2\r\n")
        data, extras = I.load_labelled(targets, fields, feats, "lab", ("extra",))
        assert data.label == {"NCT1": 1, "NCT3": 0}               # an empty label is unlabelled
        assert data.readout == {"NCT1": date(2015, 3, 1), "NCT3": None}
        assert data.start == {"NCT1": (date(2012, 5, 1), "ACTUAL")}   # NCT3: no fields row
        assert set(data.rows) == {"NCT1"}
        assert extras == {"extra": {"NCT1": "a", "NCT3": "c"}}
        assert _raises_missing(lambda: I.load_labelled(targets, fields, feats, "no_such"))


def test_load_served_reads_the_bundle_and_refuses_a_missing_one():
    with tempfile.TemporaryDirectory() as d:
        path = I.served_model_path(Path(d), TARGET_MARKET)
        assert path.name == RF.SERVED_MODEL and path.parent.name == TARGET_MARKET
        assert _raises_missing(lambda: I.load_served(Path(d), TARGET_MARKET))
        path.parent.mkdir(parents=True)
        path.write_bytes(pickle.dumps({"trained_on": 3}))
        assert I.load_served(Path(d), TARGET_MARKET) == {"trained_on": 3}


def test_first_missing_reports_in_order():
    with tempfile.TemporaryDirectory() as d:
        here = _write(Path(d) / "a", "x")
        assert I.first_missing({"a": here, "b": Path(d) / "b", "c": Path(d) / "c"}) == Path(d) / "b"
        assert I.first_missing({"a": here}) is None


def test_repo_file_names_are_distinct():
    names = {k: v for k, v in vars(RF).items() if k.isupper()}
    assert len(set(names.values())) == len(names), names
