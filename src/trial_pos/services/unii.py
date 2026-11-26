"""FDA UNII data (the GSRS substance registry's public lists) as a drug-name source (D-96 to
D-100). Readers are pure; `load_unii_dir` is the one function that opens files.

What the files hold (READ ME UNII Lists.txt, and the owner's 4 Aug 2026 records file):
  - UNII_Records_<date>.txt: ONE row per UNII with ONE preferred name (DISPLAY_NAME) and
    cross-references. INN_ID and USAN_ID are registry numbers, not names. No synonyms, no
    research codes, no brand names (D-96).
  - UNII_Names_<date>.txt: every name a UNII goes by, typed of / sys / cn / cd / bn (and
    'mn', undocumented). The research codes trials use ('SHR-1210', 'MK-3475') can only
    come from here. Read on the owner's 4 Aug 2026 file (2026-11-16): the header is
    NAME / TYPE / UNII / DISPLAY_NAME (the README writes 'Display Name'); five UNIIs carry
    names but no record and no legacy row, so their names are dropped and counted; the
    records file holds no double-quote character where the names file keeps them
    (`1',4"-SOPHOROLACTONE`), so display names are compared without them.
  - Legacy UNIIs.txt: retired UNII -> current UNII. Two retired codes in the 4 Aug 2026 file
    are still current records of a DIFFERENT substance, so a retired code is mapped only
    when no current record carries it.

Every reader fails closed: a changed header, a short row, a malformed code, a repeated
UNII, an unknown name type, or a display name that disagrees with the records file (the
two files are then not one release) stops the run. A name whose UNII no record or legacy
row carries cannot be given an identity: it is dropped, counted and listed.

Two status columns are TODAY's facts and are never features: DAILYMED (a product listing
exists now) may only make a label undeterminable (D-100).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

# ---- the records file -------------------------------------------------------------------
RECORD_COLUMNS = ("UNII", "DISPLAY_NAME", "RN", "EC", "NCIT", "RXCUI", "PUBCHEM", "SMSID",
                  "EPA_CompTox", "CATALOGUE_OF_LIFE", "ITIS", "NCBI", "PLANTS", "POWO", "GRIN",
                  "MPNS", "INN_ID", "USAN_ID", "DAILYMED", "MF", "INCHIKEY", "SMILES",
                  "INGREDIENT_TYPE", "UTF8_DISPLAY_NAME", "SUBSTANCE_TYPE")
UNII_PATTERN = re.compile(r"^[0-9A-Z]{10}$")
INGREDIENT_SUBSTANCE = "INGREDIENT SUBSTANCE"
SPECIFIED_SUBSTANCE = "SPECIFIED SUBSTANCE"
INGREDIENT_TYPES = (INGREDIENT_SUBSTANCE, "IONIC MOIETY", SPECIFIED_SUBSTANCE,
                    "UNSPECIFIED INGREDIENT", "MOLECULAR FRAGMENT")
# The README: ionic moieties are not charge-balanced, fragments have open attachments, and
# unspecified ingredients are imprecise. Only these two roles name something a trial gives.
IDENTITY_INGREDIENT_TYPES = (INGREDIENT_SUBSTANCE, SPECIFIED_SUBSTANCE)

# ---- the legacy file --------------------------------------------------------------------
LEGACY_COLUMNS = ("Legacy UNII", "UNII", "PT")

# ---- the names file ----------------------------------------------------------------------
# The header as the 4 Aug 2026 file writes it, exactly (the README's 'Display Name' is not).
NAMES_COLUMNS = ("NAME", "TYPE", "UNII", "DISPLAY_NAME")
NAME_OFFICIAL = "of"
NAME_SYSTEMATIC = "sys"
NAME_COMMON = "cn"
NAME_CODE = "cd"
NAME_BRAND = "bn"
# Not in the README; three rows in the 4 Aug 2026 file, each an ordinary name of its
# substance ('Sodium Hydroxide Flakes'). Read as a name. Any other new type still stops.
NAME_UNDOCUMENTED = "mn"
NAME_TYPES = (NAME_OFFICIAL, NAME_SYSTEMATIC, NAME_COMMON, NAME_CODE, NAME_BRAND,
              NAME_UNDOCUMENTED)
# The records file writes no double quote; the names file keeps them (see the docstring).
DISPLAY_IGNORED = '"'
NAMES_DROPPED = "names: UNII in no record and no legacy row, names dropped"

# ---- identity ids (D-98) ----------------------------------------------------------------
UNII_ID_NAMESPACE = "unii:"        # hashed with the UNII: apart from Purple Book ids (D-46)
UNII_ID_DIGITS = 12                # hex digits of SHA-256, 48 bits; collisions are checked

# ---- the folder (owner's layout, 2026-11-16) --------------------------------------------
DEFAULT_UNII_DIR = Path("data") / "UNII_Data_20260804"
RECORDS_GLOB = "UNII_Records_*.txt"
NAMES_GLOB = "UNII_Names_*.txt"
LEGACY_GLOB = "Legacy*UNII*.txt"
FILE_ENCODING = "utf-8-sig"        # strict; a byte-order mark is dropped, nothing else
DELIMITER = "\t"

# ---- D-99: the UNII run never writes into the frozen folders ----------------------------
FROZEN_LABELS_DIR = Path("data") / "labels"
FROZEN_FEATURES_DIR = Path("data") / "features"
FROZEN_MODELS_DIR = Path("data") / "models"
UNII_LABELS_DIR = Path("data") / "labels_unii"
UNII_FEATURES_DIR = Path("data") / "features_unii"
UNII_MODELS_DIR = Path("data") / "models_unii"
MANIFEST_UNII_KEY = "unii"         # present in a resolver manifest only for a UNII run
# The resolver's manifest; resolve_trial_drugs.py takes its OUT_MANIFEST from here.
RESOLUTION_MANIFEST = "trial_drug_resolution.manifest.json"


class UniiRecord(NamedTuple):
    unii: str
    name: str                      # DISPLAY_NAME
    utf8_name: str
    ingredient_type: str
    substance_type: str
    inn_id: str
    usan_id: str
    listed: bool                   # DAILYMED non-blank: TODAY's status, never a feature


class UniiData(NamedTuple):
    records: dict                  # UNII -> UniiRecord
    names: dict                    # UNII -> tuple of (name, type), sorted, display name not repeated
    legacy: dict                   # retired UNII -> current UNII
    dropped: tuple                 # UNIIs with names but no record and no legacy row, sorted
    dc_links: dict                 # UNII -> frozenset of DrugCentral structure ids
    audit: Counter


def _clean_header(cells) -> tuple:
    return tuple(" ".join(str(c or "").replace("\ufeff", "").split()) for c in cells)


def _check_code(code: str, where: str) -> str:
    if not UNII_PATTERN.match(code):
        raise ValueError(f"{where}: {code!r} is not a UNII (10 capital letters or digits)")
    return code


def read_unii_records(rows: Iterable) -> tuple:
    """Rows as lists, header first -> ({UNII: UniiRecord}, audit)."""
    it = iter(rows)
    header = _clean_header(next(it, ()))
    if header != RECORD_COLUMNS:
        raise ValueError(f"UNII records header changed: expected {RECORD_COLUMNS}, found "
                         f"{header}")
    col = {c: i for i, c in enumerate(RECORD_COLUMNS)}
    out, audit = {}, Counter()
    for n, r in enumerate(it, start=2):
        if len(r) != len(RECORD_COLUMNS):
            raise ValueError(f"UNII records line {n}: {len(r)} fields, expected "
                             f"{len(RECORD_COLUMNS)}")
        code = _check_code(r[col["UNII"]].strip(), f"UNII records line {n}")
        if code in out:
            raise ValueError(f"UNII records: {code} repeats (line {n})")
        name = r[col["DISPLAY_NAME"]].strip()
        if not name:
            raise ValueError(f"UNII records line {n}: {code} has a blank display name")
        itype = r[col["INGREDIENT_TYPE"]].strip()
        if itype not in INGREDIENT_TYPES:
            raise ValueError(f"UNII records line {n}: ingredient type {itype!r} not in "
                             f"{INGREDIENT_TYPES}")
        stype = r[col["SUBSTANCE_TYPE"]].strip()
        if not stype:
            raise ValueError(f"UNII records line {n}: {code} has a blank substance type")
        listed = bool(r[col["DAILYMED"]].strip())
        out[code] = UniiRecord(code, name, r[col["UTF8_DISPLAY_NAME"]].strip() or name, itype,
                               stype, r[col["INN_ID"]].strip(), r[col["USAN_ID"]].strip(),
                               listed)
        audit["records"] += 1
        audit[f"records: ingredient type {itype}"] += 1
        if listed:
            audit["records: DAILYMED-listed"] += 1
    if not out:
        raise ValueError("UNII records file is empty")
    return out, audit


def read_legacy(rows: Iterable, records: dict) -> tuple:
    """Rows as lists, header first -> ({retired UNII: current UNII}, audit). A retired code
    that is still a current record is NOT mapped: the record wins (counted)."""
    it = iter(rows)
    header = _clean_header(next(it, ()))
    if header != LEGACY_COLUMNS:
        raise ValueError(f"legacy UNII header changed: expected {LEGACY_COLUMNS}, found "
                         f"{header}")
    out, audit = {}, Counter()
    for n, r in enumerate(it, start=2):
        if len(r) != len(LEGACY_COLUMNS):
            raise ValueError(f"legacy UNIIs line {n}: {len(r)} fields, expected 3")
        old = _check_code(r[0].strip(), f"legacy UNIIs line {n}")
        new = _check_code(r[1].strip(), f"legacy UNIIs line {n}")
        rec = records.get(new)
        if rec is None:
            raise ValueError(f"legacy UNIIs line {n}: current UNII {new} is not in the "
                             "records file: not the same release?")
        if r[2].strip() != rec.name:
            raise ValueError(f"legacy UNIIs line {n}: PT {r[2].strip()!r} differs from the "
                             f"records file's {rec.name!r}: not the same release?")
        if out.get(old, new) != new:
            raise ValueError(f"legacy UNIIs: {old} maps to both {out[old]} and {new}")
        audit["legacy rows"] += 1
        if old in records:
            audit["legacy code still a current record: not mapped"] += 1
            continue
        out[old] = new
    return out, audit


def current_unii(code: str, records: dict, legacy: dict) -> Optional[str]:
    """A UNII as a current record's code: itself, its legacy target, or None."""
    if code in records:
        return code
    return legacy.get(code)


def _same_display(shown: str, rec: UniiRecord) -> bool:
    def bare(x):
        return x.replace(DISPLAY_IGNORED, "")
    b = bare(shown)
    return b in (bare(rec.name), bare(rec.utf8_name)) or b.casefold() == bare(rec.name).casefold()


def read_unii_names(rows: Iterable, records: dict, legacy: dict) -> tuple:
    """Rows as lists, header first -> ({UNII: ((name, type), ...)}, audit, dropped UNIIs).
    The display name is not repeated in the tuple. Stops on a changed header, an unknown
    type, a blank name, or a display name that disagrees with the records file. A UNII in no
    record and no legacy row is dropped (it could never get an identity) and listed."""
    it = iter(rows)
    header = _clean_header(next(it, ()))
    if header != NAMES_COLUMNS:
        raise ValueError(f"UNII names header changed: expected {NAMES_COLUMNS}, found {header}")
    col = {c: i for i, c in enumerate(NAMES_COLUMNS)}
    names, audit, mismatched, dropped = defaultdict(set), Counter(), [], set()
    for n, r in enumerate(it, start=2):
        if len(r) != len(NAMES_COLUMNS):
            raise ValueError(f"UNII names line {n}: {len(r)} fields, expected "
                             f"{len(NAMES_COLUMNS)}")
        name = r[col["NAME"]].strip()
        kind = r[col["TYPE"]].strip()
        if not name:
            raise ValueError(f"UNII names line {n}: blank name")
        if kind not in NAME_TYPES:
            raise ValueError(f"UNII names line {n}: type {kind!r} not in {NAME_TYPES}")
        raw = _check_code(r[col["UNII"]].strip(), f"UNII names line {n}")
        code = current_unii(raw, records, legacy)
        if code is None:
            audit[NAMES_DROPPED] += 1
            dropped.add(raw)
            continue
        if code != raw:
            audit["names: retired UNII mapped to its current code"] += 1
        rec = records[code]
        if not _same_display(r[col["DISPLAY_NAME"]].strip(), rec):
            mismatched.append((n, code, r[col["DISPLAY_NAME"]].strip(), rec.name))
            continue
        audit["names rows"] += 1
        audit[f"names: type {kind}"] += 1
        if name == rec.name:
            audit["names: the display name itself"] += 1
            continue
        names[code].add((name, kind))
    if mismatched:
        ex = "; ".join(f"line {n} {c}: {a!r} vs {b!r}" for n, c, a, b in mismatched[:5])
        raise ValueError(f"UNII names: {len(mismatched)} display names disagree with the "
                         f"records file (not the same release?): {ex}")
    if not audit["names rows"]:
        raise ValueError("UNII names file is empty")
    return ({u: tuple(sorted(v)) for u, v in sorted(names.items())}, audit,
            tuple(sorted(dropped)))


def dc_unii_links(identifier_rows: Iterable, records: dict, legacy: dict,
                  id_type: str = "UNII") -> tuple:
    """DrugCentral `identifier` rows -> ({current UNII: frozenset(struct ids)}, audit).
    Only rows of `id_type`; a retired code is mapped forward; a code in neither file is
    counted and dropped."""
    out, audit = defaultdict(set), Counter()
    for r in identifier_rows:
        if (r.get("id_type") or "").strip() != id_type:
            continue
        raw = (r.get("identifier") or "").strip().upper()
        sid = str(r.get("struct_id") or "").strip()
        if not sid.lstrip("-").isdigit():
            raise ValueError(f"DrugCentral identifier row without a struct id: {r}")
        audit["drugcentral UNII rows"] += 1
        code = current_unii(raw, records, legacy) if UNII_PATTERN.match(raw) else None
        if code is None:
            audit["drugcentral UNII: in no record or legacy row, dropped"] += 1
            continue
        if code != raw:
            audit["drugcentral UNII: retired code mapped forward"] += 1
        out[code].add(int(sid))
    return {u: frozenset(v) for u, v in sorted(out.items())}, audit


def unii_identity_id(unii: str) -> int:
    """A stable NEGATIVE id for a UNII substance with no other identity (D-98). Purple Book
    ids (D-46) hash a CASE-FOLDED proper-name key; this hashes 'unii:' plus the UPPER-CASE
    code, which no case-folded key can equal, so the two never share an input. A 48-bit
    collision is still possible in principle: `DrugDictionary.add_unii` checks and raises."""
    if not UNII_PATTERN.match(unii or ""):
        raise ValueError(f"{unii!r} is not a UNII")
    digest = hashlib.sha256((UNII_ID_NAMESPACE + unii).encode("utf-8")).hexdigest()
    return -int(digest[:UNII_ID_DIGITS], 16)


def name_class(rec: UniiRecord, names: tuple) -> str:
    """For the label probe's scope split (D-98): 'official' when an INN or USAN number or an
    official name exists, 'code' when only research codes do, else 'other'."""
    if rec.inn_id or rec.usan_id or any(t == NAME_OFFICIAL for _n, t in names):
        return "official"
    if any(t == NAME_CODE for _n, t in names):
        return "code"
    return "other"


NAME_CLASSES = ("official", "code", "other")


# ---- files ---------------------------------------------------------------------------
def _one(folder: Path, pattern: str) -> Path:
    found = sorted(folder.glob(pattern))
    if len(found) != 1:
        raise ValueError(f"{folder}: expected exactly one file matching {pattern!r}, found "
                         f"{[p.name for p in found]}")
    return found[0]


def _tab_rows(path: Path):
    with path.open(encoding=FILE_ENCODING, errors="strict", newline="") as f:
        yield from csv.reader(f, delimiter=DELIMITER)


def unii_files(folder: Path) -> dict:
    """{'records' | 'names' | 'legacy': path}; each pattern must match exactly one file."""
    return {"records": _one(folder, RECORDS_GLOB), "names": _one(folder, NAMES_GLOB),
            "legacy": _one(folder, LEGACY_GLOB)}


def load_unii_dir(folder: Path, identifier_rows: Iterable) -> UniiData:
    """Read the three files of one release and link them to DrugCentral's UNII identifiers."""
    files = unii_files(folder)
    records, audit = read_unii_records(_tab_rows(files["records"]))
    legacy, a2 = read_legacy(_tab_rows(files["legacy"]), records)
    names, a3, dropped = read_unii_names(_tab_rows(files["names"]), records, legacy)
    links, a4 = dc_unii_links(identifier_rows, records, legacy)
    for a in (a2, a3, a4):
        audit.update(a)
    return UniiData(records, names, legacy, dropped, links, audit)


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def unii_manifest(folder: Path) -> dict:
    """The block a UNII run writes into its manifests: each file's name and sha256."""
    return {k: {"file": p.name, "sha256": sha256_of(p)}
            for k, p in sorted(unii_files(folder).items())}


def refuse_frozen(out_dir: Path, frozen: Path, what: str) -> None:
    """D-99: a run using UNII inputs never writes into a frozen folder."""
    if Path(out_dir).resolve() == Path(frozen).resolve():
        raise ValueError(f"{what}: a UNII run may not write into {frozen} (D-99); use "
                         "its own folder, e.g. " + str({FROZEN_LABELS_DIR: UNII_LABELS_DIR,
                                                        FROZEN_FEATURES_DIR: UNII_FEATURES_DIR,
                                                        FROZEN_MODELS_DIR: UNII_MODELS_DIR
                                                        }.get(Path(frozen), "another")))


def manifest_unii(manifest: dict) -> Optional[dict]:
    """The UNII block of a resolver manifest, or None for a run without UNII."""
    return manifest.get(MANIFEST_UNII_KEY)


def resolution_unii(labels_dir: Path) -> Optional[dict]:
    """The UNII block of the labels folder's resolution, or None. Raises if the folder has
    no resolution manifest."""
    path = Path(labels_dir) / RESOLUTION_MANIFEST
    if not path.exists():
        raise ValueError(f"{path} not found: run resolve_trial_drugs.py into this folder first")
    return manifest_unii(json.loads(path.read_text(encoding="utf-8")))


def check_same_unii(labels_dir: Path, unii_dir: Optional[Path]) -> Optional[dict]:
    """A script reading a labels folder must use exactly the UNII files its agents were
    resolved with, or none if they were resolved without. Returns the block, or None.
    Without --unii-dir and without a resolution manifest nothing is checked: the frozen
    pipeline runs as it always did."""
    path = Path(labels_dir) / RESOLUTION_MANIFEST
    if unii_dir is None:
        if path.exists() and resolution_unii(labels_dir) is not None:
            raise ValueError(f"{labels_dir} was resolved WITH UNII data: pass the same "
                             "--unii-dir")
        return None
    used = resolution_unii(labels_dir)
    if used is None:
        raise ValueError(f"{labels_dir} was resolved WITHOUT UNII data: rerun "
                         "resolve_trial_drugs.py with --unii-dir into it first")
    now = unii_manifest(unii_dir)
    if now != used:
        raise ValueError(f"the UNII files in {unii_dir} differ from those {labels_dir} was "
                         f"resolved with: {used} against {now}")
    return now
