"""Tests for services/ot_coverage.py (D-137). Synthetic rows; plain asserts."""
from __future__ import annotations

from trial_pos.services import ot_coverage as C

MOLS = [{"id": "CHEMBL1", "parentId": None, "inchiKey": "AAAA-BBBB-C", "name": "Alphamab",
         "synonyms": [{"label": "ALX-1"}], "tradeNames": ["Alfa"]},
        {"id": "CHEMBL1S", "parentId": "CHEMBL1", "inchiKey": "AAAA-SALT-C", "name": "alphamab HCl"},
        {"id": "CHEMBL2", "parentId": None, "inchiKey": "DDDD-EEEE-F", "name": "Betanib",
         "synonyms": [{"label": "common"}]},
        {"id": "CHEMBL3", "parentId": None, "inchiKey": "GGGG-HHHH-I", "name": "Gammex",
         "synonyms": [{"label": "common"}]}]
MECH = [{"chemblIds": ["CHEMBL1S"], "targets": ["ENSG1"], "curation": "manual"},
        {"chemblIds": ["CHEMBL2"], "targets": ["ENSG2", "ENSG3"], "curation": "electronic"},
        {"chemblIds": ["CHEMBL3"], "targets": [], "curation": "manual"}]


def _setup(curations=("manual", "electronic")):
    mol = C.molecule_index(MOLS)
    mech = C.mechanism_index(MECH, mol["parent"], curations)
    by_struct = C.chembl_by_struct([
        {"struct_id": "10", "id_type": "ChEMBL_ID", "identifier": "CHEMBL1S"},
        {"struct_id": "20", "id_type": "DRUGBANK_ID", "identifier": "DB1"},
        {"struct_id": "30", "id_type": "ChEMBL_ID", "identifier": "CHEMBL3"}], ["ChEMBL_ID"])
    created = {-1: "U1", -2: "U2", -3: "U3"}
    unii_key = {"U1": "dddd-eeee-f", "U2": "", "U3": ""}
    unii_name = {"U1": "x", "U2": "Gammex", "U3": "common"}
    resolve = lambda d: C.resolve_drug(d, by_struct, created, unii_key, unii_name, mol)  # noqa: E731
    return mol, mech, resolve


def test_molecules_join_through_their_parent():
    mol, mech, resolve = _setup()
    assert mol["parent"]["CHEMBL1S"] == "CHEMBL1"
    assert mech["CHEMBL1"] == frozenset({"ENSG1"})          # the salt's mechanism, at the parent
    assert resolve(10) == (frozenset({"CHEMBL1"}), C.JOIN_CHEMBL)
    assert "CHEMBL3" not in mech                             # a mechanism without targets


def test_unii_identities_join_by_inchikey_then_by_name_and_purple_book_does_not():
    _, _, resolve = _setup()
    assert resolve(-1) == (frozenset({"CHEMBL2"}), C.JOIN_INCHIKEY)     # case-folded key
    assert resolve(-2) == (frozenset({"CHEMBL3"}), C.JOIN_NAME)
    assert resolve(-9) == (frozenset(), C.NOT_FOUND)                     # Purple Book
    assert resolve(20) == (frozenset(), C.NOT_FOUND)                     # no ChEMBL id


def test_an_ambiguous_name_is_refused_not_guessed():
    _, _, resolve = _setup()
    assert resolve(-3) == (frozenset(), C.REFUSED_AMBIGUOUS)


def test_trial_tiers_and_the_curation_variants():
    _, mech_all, resolve = _setup()
    assert C.trial_tier((), resolve, mech_all)[0] == C.OT_NONE
    assert C.trial_tier((20, -9), resolve, mech_all)[0] == C.OT_UNJOINED
    assert C.trial_tier((30,), resolve, mech_all)[0] == C.OT_NO_MECH
    tier, targets, how = C.trial_tier((10, -1, 20), resolve, mech_all)
    assert tier == C.OT_MECH and targets == frozenset({"ENSG1", "ENSG2", "ENSG3"})
    assert how == {C.JOIN_CHEMBL: 1, C.JOIN_INCHIKEY: 1, C.NOT_FOUND: 1}
    _, mech_manual, _ = _setup(("manual",))
    assert C.trial_tier((-1,), resolve, mech_manual)[0] == C.OT_NO_MECH   # electronic only


def test_an_unknown_curation_value_raises():
    try:
        C.mechanism_index([{"chemblIds": ["X"], "targets": ["T"], "curation": "guessed"}], {},
                          ("manual",))
    except ValueError as e:
        assert "guessed" in str(e)
    else:
        raise AssertionError("an unknown curation value was accepted")
