"""Reading a run's inputs, in one place (D-121, 2026-12-06).

Replaces the read_csv copies in the scripts (five definitions in two variants, one streaming
without a missing-file check and four returning lists with one) and the per-script loading
of targets, start dates, features and served models. Fail closed: a missing file or a
missing column raises MissingInput, which scripts turn into their "!! ... Nothing written."
stop. The csv module, never pandas (lessons 5 and 6: pandas reads "NA" as missing and an
empty cell as a truthy NaN)."""
from __future__ import annotations

import csv
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, Mapping, Optional

from trial_pos.services import repo_files as RF
from trial_pos.services.aact_fields import output_name
from trial_pos.services.population import parse_date
from trial_pos.services.trial_features import TARGET_MARKET
from trial_pos.services.unii import (
    FROZEN_FEATURES_DIR, FROZEN_LABELS_DIR, FROZEN_MODELS_DIR, UNII_FEATURES_DIR,
    UNII_LABELS_DIR, UNII_MODELS_DIR,
)

# Registration text cells run to hundreds of kilobytes; the csv module's default limit
# (131,072 characters) would stop on them.
CSV_FIELD_LIMIT = 10 ** 9
PIPELINE_ENCODING = "utf-8"            # every pipeline file is written by our own scripts
START_COLUMN = output_name("studies", "start_date")
START_TYPE_COLUMN = output_name("studies", "start_date_type")
NCT = "nct_id"
READOUT = "readout_date"


class MissingInput(FileNotFoundError):
    """A required input file or column is absent."""


def read_rows(path: Path, need: Iterable = (), encoding: str = PIPELINE_ENCODING
              ) -> Iterator[dict]:
    """Stream the rows of a CSV as dicts. Raises MissingInput when the file is absent or its
    header lacks a column in ``need`` (checked before the first row is yielded)."""
    path = Path(path)
    if not path.exists():
        raise MissingInput(f"{path} not found")
    csv.field_size_limit(CSV_FIELD_LIMIT)
    with path.open(newline="", encoding=encoding) as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in need if c not in (reader.fieldnames or [])]
        if missing:
            raise MissingInput(f"{path} lacks {missing}")
        yield from reader


def read_all(path: Path, need: Iterable = (), encoding: str = PIPELINE_ENCODING) -> list:
    return list(read_rows(path, need, encoding))


def target_dirs(target: str) -> tuple:
    """-> (labels, features, models) folders an audit reads for a target: market's are the
    UNII run's (D-99), endpoint met's and advancement's the frozen ones (D-53)."""
    if target == TARGET_MARKET:
        return UNII_LABELS_DIR, UNII_FEATURES_DIR, UNII_MODELS_DIR
    return FROZEN_LABELS_DIR, FROZEN_FEATURES_DIR, FROZEN_MODELS_DIR


def served_model_path(models_dir: Path, target: str) -> Path:
    return Path(models_dir) / target / RF.SERVED_MODEL


def load_served(models_dir: Path, target: str) -> dict:
    """The served model bundle train_target.py wrote. Our own file only: pickle runs code."""
    path = served_model_path(models_dir, target)
    if not path.exists():
        raise MissingInput(f"{path} not found")
    with path.open("rb") as f:
        return pickle.load(f)


@dataclass(frozen=True)
class Labelled:
    """The labelled trials of one label column, with what the split needs."""
    label: Mapping                    # nct_id -> 0/1
    readout: Mapping                  # nct_id -> date or None
    start: Mapping                    # nct_id -> (start date or None, start date type)
    rows: Mapping                     # nct_id -> features row


def load_labelled(targets_path: Path, fields_path: Path, features_path: Path,
                  label_column: str, extra_columns: Iterable = ()) -> tuple:
    """-> (Labelled, {column: {nct_id: raw value}} for each extra targets column).

    A trial is labelled when its label cell is not empty. Start dates are kept for labelled
    trials found in the fields file, features rows for labelled trials found in the
    features file; split_sides assigns sides only to trials with both."""
    extra_columns = tuple(extra_columns)
    label, readout = {}, {}
    extras = {c: {} for c in extra_columns}
    for r in read_rows(targets_path, (NCT, READOUT, label_column) + extra_columns):
        if r[label_column] != "":
            n = r[NCT]
            label[n] = int(r[label_column])
            readout[n] = parse_date(r[READOUT])
            for c in extra_columns:
                extras[c][n] = r[c]
    start = {}
    for r in read_rows(fields_path, (NCT, START_COLUMN, START_TYPE_COLUMN)):
        if r[NCT] in label:
            start[r[NCT]] = (parse_date(r[START_COLUMN]), r[START_TYPE_COLUMN])
    rows = {r[NCT]: r for r in read_rows(features_path, (NCT,)) if r[NCT] in label}
    return Labelled(label, readout, start, rows), extras


def first_missing(paths: Mapping) -> Optional[Path]:
    """The first path (in the mapping's order) that does not exist, or None."""
    for p in paths.values():
        if not Path(p).exists():
            return Path(p)
    return None
