"""Tests for services/unii.py (D-96 to D-99). Plain asserts so tests/_run_stdlib.py works.
Fixtures are synthetic; the column lists come from the module, never retyped here."""
from __future__ import annotations

import tempfile
from pathlib import Path

from trial_pos.services import unii as U
from trial_pos.services.purplebook import purple_book_id, purple_book_identity_key


def _raises(fn, *args, exc=ValueError):
    try:
        fn(*args)
    except exc:
        return True
    return False


def _rec_row(code, name, itype=U.INGREDIENT_SUBSTANCE, listed="", inn="", usan="",
             stype="chemical", utf8=""):
    row = [""] * len(U.RECORD_COLUMNS)
    col = {c: i for i, c in enumerate(U.RECORD_COLUMNS)}
    row[col["UNII"]], row[col["DISPLAY_NAME"]] = code, name
    row[col["INGREDIENT_TYPE"]], row[col["SUBSTANCE_TYPE"]] = itype, stype
    row[col["DAILYMED"]], row[col["INN_ID"]], row[col["USAN_ID"]] = listed, inn, usan
    row[col["UTF8_DISPLAY_NAME"]] = utf8 or name.title()
    return row


A, B, C, OLD = "AAAAAAAAA1", "BBBBBBBBB2", "CCCCCCCCC3", "ZZZZZZZZZ9"


def _records():
    rows = [list(U.RECORD_COLUMNS), _rec_row(A, "NEWDRUG", listed=A, inn="123"),
            _rec_row(B, "NEWDRUG MESYLATE"), _rec_row(C, "SODIUM CATION", "IONIC MOIETY")]
    return U.read_unii_records(rows)[0]


def test_records_reader_reads_and_counts_listing():
    rec = _records()
    assert sorted(rec) == [A, B, C]
    assert rec[A].listed is True and rec[B].listed is False
    assert rec[A].inn_id == "123" and rec[C].ingredient_type == "IONIC MOIETY"


def test_records_reader_fails_closed():
    good = [list(U.RECORD_COLUMNS), _rec_row(A, "X")]
    assert _raises(U.read_unii_records, [list(U.RECORD_COLUMNS)[:-1], _rec_row(A, "X")])
    assert _raises(U.read_unii_records, [good[0], _rec_row(A, "X")[:-1]])       # short row
    assert _raises(U.read_unii_records, good + [_rec_row(A, "Y")])               # repeat
    assert _raises(U.read_unii_records, [good[0], _rec_row("abc", "X")])          # bad code
    assert _raises(U.read_unii_records, [good[0], _rec_row(A, " ")])              # blank
    assert _raises(U.read_unii_records, [good[0], _rec_row(A, "X", "NEW ROLE")])  # type
    assert _raises(U.read_unii_records, [good[0]])                               # empty


def test_records_header_tolerates_a_byte_order_mark_only():
    hdr = list(U.RECORD_COLUMNS)
    hdr[0] = "\ufeff" + hdr[0]
    assert U.read_unii_records([hdr, _rec_row(A, "X")])[0][A].name == "X"


def test_legacy_maps_retired_codes_but_never_a_current_record():
    rec = _records()
    rows = [list(U.LEGACY_COLUMNS), [OLD, A, "NEWDRUG"], [B, A, "NEWDRUG"]]
    legacy, audit = U.read_legacy(rows, rec)
    assert legacy == {OLD: A}                          # B is a current record: not mapped
    assert audit["legacy code still a current record: not mapped"] == 1
    assert U.current_unii(OLD, rec, legacy) == A and U.current_unii(B, rec, legacy) == B
    assert U.current_unii("YYYYYYYYY8", rec, legacy) is None


def test_legacy_fails_closed_on_another_release():
    rec = _records()
    assert _raises(U.read_legacy, [list(U.LEGACY_COLUMNS), [OLD, "YYYYYYYYY8", "Q"]], rec)
    assert _raises(U.read_legacy, [list(U.LEGACY_COLUMNS), [OLD, A, "OTHER NAME"]], rec)
    assert _raises(U.read_legacy, [["Old", "New", "PT"], [OLD, A, "NEWDRUG"]], rec)


def test_names_reader_reads_types_maps_retired_codes_and_drops_unknown_ones():
    rec = _records()
    legacy = {OLD: A}
    unknown = "YYYYYYYYY8"
    rows = [list(U.NAMES_COLUMNS), ["NEWDRUG", U.NAME_OFFICIAL, A, "NEWDRUG"],
            ["XY-123", U.NAME_CODE, OLD, "NEWDRUG"], ["Brandix", U.NAME_BRAND, A, "Newdrug"],
            ["NEWDRUG FLAKES", U.NAME_UNDOCUMENTED, A, "NEWDRUG"],
            ["LATE ONE", U.NAME_COMMON, unknown, "LATE ONE"]]
    names, audit, dropped = U.read_unii_names(rows, rec, legacy)
    assert names == {A: (("Brandix", U.NAME_BRAND), ("NEWDRUG FLAKES", U.NAME_UNDOCUMENTED),
                         ("XY-123", U.NAME_CODE))}
    assert audit["names: the display name itself"] == 1
    assert audit["names: retired UNII mapped to its current code"] == 1
    assert dropped == (unknown,) and audit[U.NAMES_DROPPED] == 1


def test_names_display_check_ignores_only_double_quotes():
    hdr = list(U.RECORD_COLUMNS)
    rec = U.read_unii_records([hdr, _rec_row(A, "1',4-LACTONE 6',6-DIACETATE")])[0]
    rows = [list(U.NAMES_COLUMNS), ["CS-1", U.NAME_CODE, A, "1',4\"-LACTONE 6',6\"-DIACETATE"]]
    assert U.read_unii_names(rows, rec, {})[0] == {A: (("CS-1", U.NAME_CODE),)}
    rows[1][3] = "1,4-LACTONE 6,6-DIACETATE"                 # a single quote lost: refused
    assert _raises(U.read_unii_names, rows, rec, {})


def test_names_reader_fails_closed():
    rec = _records()
    hdr = list(U.NAMES_COLUMNS)
    assert _raises(U.read_unii_names, [["NAME", "TYPE", "UNII"], ["X", "cd", A]], rec, {})
    assert _raises(U.read_unii_names,                     # the README's spelling is refused
                   [["NAME", "TYPE", "UNII", "Display Name"], ["X", "cd", A, "NEWDRUG"]],
                   rec, {})
    assert _raises(U.read_unii_names, [hdr, ["X", "zz", A, "NEWDRUG"]], rec, {})     # type
    assert _raises(U.read_unii_names, [hdr, [" ", "cd", A, "NEWDRUG"]], rec, {})     # blank
    assert _raises(U.read_unii_names, [hdr, ["X", "cd", A, "SOMETHING ELSE"]], rec, {})
    assert _raises(U.read_unii_names, [hdr, ["X", "cd", A]], rec, {})               # short
    assert _raises(U.read_unii_names, [hdr], rec, {})                               # empty


def test_drugcentral_links_filter_type_and_map_forward():
    rec = _records()
    rows = [{"identifier": A, "id_type": "UNII", "struct_id": "5"},
            {"identifier": OLD.lower(), "id_type": "UNII", "struct_id": "6"},
            {"identifier": "YYYYYYYYY8", "id_type": "UNII", "struct_id": "7"},
            {"identifier": B, "id_type": "CHEBI", "struct_id": "8"}]
    links, audit = U.dc_unii_links(rows, rec, {OLD: A})
    assert links == {A: frozenset({5, 6})}
    assert audit["drugcentral UNII: in no record or legacy row, dropped"] == 1
    assert _raises(U.dc_unii_links, [{"identifier": A, "id_type": "UNII", "struct_id": ""}],
                   rec, {})


def test_identity_ids_are_stable_negative_and_apart_from_purple_book():
    assert U.unii_identity_id(A) == U.unii_identity_id(A) < 0
    assert U.unii_identity_id(A) != U.unii_identity_id(B)
    assert U.unii_identity_id(A) != purple_book_id(A.lower())
    # Purple Book keys are case-folded, so they can never be the upper-case hashed input.
    hashed = U.UNII_ID_NAMESPACE + A
    assert purple_book_identity_key(hashed) != hashed
    assert U.unii_identity_id(A) != purple_book_id(purple_book_identity_key(hashed))
    assert _raises(U.unii_identity_id, "short")


def test_name_class_orders_official_then_code():
    rec = _records()
    assert U.name_class(rec[A], ()) == "official"
    assert U.name_class(rec[B], (("XY-1", U.NAME_CODE),)) == "code"
    assert U.name_class(rec[B], (("Brand", U.NAME_BRAND),)) == "other"
    assert U.name_class(rec[B], (("INN", U.NAME_OFFICIAL),)) == "official"


def _write(path: Path, rows, bom=False):
    text = "\r\n".join("\t".join(r) for r in rows) + "\r\n"
    path.write_bytes(("\ufeff" if bom else "").encode("utf-8") + text.encode("utf-8"))


def test_load_unii_dir_reads_one_release_and_requires_one_file_each():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _write(folder / "UNII_Records_1Jan2026.txt",
               [list(U.RECORD_COLUMNS), _rec_row(A, "NEWDRUG")], bom=True)
        _write(folder / "Legacy UNIIs.txt", [list(U.LEGACY_COLUMNS), [OLD, A, "NEWDRUG"]])
        assert _raises(U.load_unii_dir, folder, [])                  # no names file yet
        _write(folder / "UNII_Names_1Jan2026.txt",
               [list(U.NAMES_COLUMNS), ["XY-123", U.NAME_CODE, A, "NEWDRUG"]])
        data = U.load_unii_dir(folder, [{"identifier": OLD, "id_type": "UNII",
                                         "struct_id": "9"}])
        assert data.names == {A: (("XY-123", U.NAME_CODE),)}
        assert data.dc_links == {A: frozenset({9})} and data.legacy == {OLD: A}
        block = U.unii_manifest(folder)
        assert sorted(block) == ["legacy", "names", "records"]
        assert all(len(v["sha256"]) == 64 for v in block.values())
        _write(folder / "UNII_Names_2Feb2026.txt", [list(U.NAMES_COLUMNS)])
        assert _raises(U.load_unii_dir, folder, [])                  # two names files


def test_refuse_frozen_blocks_only_the_frozen_folder():
    assert _raises(U.refuse_frozen, U.FROZEN_LABELS_DIR, U.FROZEN_LABELS_DIR, "x")
    assert _raises(U.refuse_frozen, Path(".") / U.FROZEN_LABELS_DIR, U.FROZEN_LABELS_DIR, "x")
    U.refuse_frozen(U.UNII_LABELS_DIR, U.FROZEN_LABELS_DIR, "x")
    for frozen, own in ((U.FROZEN_LABELS_DIR, U.UNII_LABELS_DIR),
                        (U.FROZEN_FEATURES_DIR, U.UNII_FEATURES_DIR),
                        (U.FROZEN_MODELS_DIR, U.UNII_MODELS_DIR)):
        assert frozen != own


def test_check_same_unii_pairs_a_labels_folder_with_its_resolution():
    import json
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder, labels = root / "unii", root / "labels"
        folder.mkdir()
        labels.mkdir()
        _write(folder / "UNII_Records_1Jan2026.txt",
               [list(U.RECORD_COLUMNS), _rec_row(A, "NEWDRUG")])
        _write(folder / "Legacy UNIIs.txt", [list(U.LEGACY_COLUMNS)])
        _write(folder / "UNII_Names_1Jan2026.txt",
               [list(U.NAMES_COLUMNS), ["XY-1", U.NAME_CODE, A, "NEWDRUG"]])
        assert U.check_same_unii(labels, None) is None          # no manifest, no UNII: as before
        assert _raises(U.check_same_unii, labels, folder)        # UNII asked, nothing resolved
        man = labels / U.RESOLUTION_MANIFEST
        man.write_text(json.dumps({"script": "x"}), encoding="utf-8")
        assert U.check_same_unii(labels, None) is None
        assert _raises(U.check_same_unii, labels, folder)        # resolved without UNII
        block = U.unii_manifest(folder)
        man.write_text(json.dumps({U.MANIFEST_UNII_KEY: block}), encoding="utf-8")
        assert U.check_same_unii(labels, folder) == block
        assert _raises(U.check_same_unii, labels, None)          # resolved WITH UNII
        _write(folder / "UNII_Names_1Jan2026.txt",
               [list(U.NAMES_COLUMNS), ["XY-2", U.NAME_CODE, A, "NEWDRUG"]])
        assert _raises(U.check_same_unii, labels, folder)        # files changed since
