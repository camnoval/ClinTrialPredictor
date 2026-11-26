"""Tests for services/unii_audit.py (D-104). Synthetic rows; plain asserts."""
from __future__ import annotations

from trial_pos.services import unii_audit as A
from trial_pos.services.drug_dictionary import SRC_SYNONYM, SRC_UNII, UNII_KIND_CREATED
from trial_pos.services.drug_dictionary import UNII_KIND_DRUGCENTRAL
from trial_pos.services.drug_resolution import KEY_SEP
from trial_pos.services.unii import NAME_BRAND, NAME_CLASSES, NAME_CODE, NAME_COMMON

SEP = "|"
OFFICIAL, CODE, OTHER = NAME_CLASSES
IDS = [{"unii": "Y000000001", "display_name": "ACHILLEA FLOWER", "drugs": "-7",
        "kind": UNII_KIND_CREATED, "name_class": OTHER},
       {"unii": "T000000001", "display_name": "TANEZUMAB", "drugs": "-8",
        "kind": UNII_KIND_CREATED, "name_class": OFFICIAL},
       {"unii": "E000000001", "display_name": "EXENATIDE", "drugs": "40",
        "kind": UNII_KIND_DRUGCENTRAL, "name_class": OFFICIAL}]
NAMES = {"Y000000001": (("IVA", NAME_COMMON),), "T000000001": (("PF-04383119", NAME_CODE),),
         "E000000001": (("AC2993", NAME_CODE), ("BYETTA", NAME_BRAND))}


def _decide(table):
    return lambda comp: table.get(comp, (None, None))


def test_index_holds_display_and_names_under_exact_and_compact_keys():
    idx = A.name_index(IDS, NAMES, SEP)
    assert [n.kind for n in idx[A.EXACT]["iva"]] == [NAME_COMMON]
    assert idx[A.EXACT]["tanezumab"][0].kind == A.DISPLAY
    assert idx[A.COMPACT]["pf04383119"][0].drugs == frozenset({-8})


def test_matches_keep_only_unii_decided_components_for_the_agents_drugs():
    idx = A.name_index(IDS, NAMES, SEP)
    decide = _decide({"iva": (SRC_UNII, A.EXACT), "ac2993": (SRC_UNII, A.COMPACT),
                      "exenatide": (SRC_SYNONYM, A.EXACT)})
    got = A.unii_matches("iva" + KEY_SEP + "exenatide", frozenset({-7, 40}), decide, idx,
                         SRC_UNII)
    assert [m.component for m in got] == ["iva"]
    assert A.unii_matches("ac2993", frozenset({40}), decide, idx, SRC_UNII)[0].names[0].name \
        == "AC2993"
    assert A.unii_matches("ac2993", frozenset({99}), decide, idx, SRC_UNII) == ()


def test_rules_short_weak_and_scope():
    idx = A.name_index(IDS, NAMES, SEP)
    decide = _decide({"iva": (SRC_UNII, A.EXACT), "tanezumab": (SRC_UNII, A.EXACT),
                      "pf-04383119": (SRC_UNII, A.EXACT), "byetta": (SRC_UNII, A.EXACT)})
    iva = A.rules_hit(A.unii_matches("iva", frozenset({-7}), decide, idx, SRC_UNII))
    assert iva == frozenset(A.RULES)
    tan = A.unii_matches("tanezumab", frozenset({-8}), decide, idx, SRC_UNII)
    assert A.rules_hit(tan) == frozenset()                   # a display name, official class
    assert A.rules_hit(A.unii_matches("pf-04383119", frozenset({-8}), decide, idx,
                                      SRC_UNII)) == frozenset()
    byetta = A.unii_matches("byetta", frozenset({40}), decide, idx, SRC_UNII)
    assert A.rules_hit(byetta) == frozenset({A.RULE_WEAK})   # a brand only, not a new identity
    assert A.rules_hit(byetta, short_max=len("byetta")) == frozenset({A.RULE_SHORT,
                                                                      A.RULE_WEAK})


def test_rule_sets_cover_each_rule_and_every_union():
    sets = A.rule_sets()
    assert sets[:len(A.RULES)] == tuple((r,) for r in A.RULES)
    assert sets[-1] == A.RULES and len(set(sets)) == len(sets)


def test_trial_unresolved_counts_both_kinds():
    rows = [{"nct_id": "A", "agent_status": "resolved"}, {"nct_id": "A", "agent_status": "x"},
            {"nct_id": "B", "agent_status": "resolved"}]
    assert A.trial_unresolved(rows, "resolved") == {"A": (1, 1), "B": (1, 0)}


def test_link_guard_refuses_only_rule_two_links_without_a_strong_name():
    from trial_pos.services.drug_dictionary import UNII_DISPLAY, UNII_KIND_NAME
    weak = {"kind": UNII_KIND_NAME, "link_name_types": NAME_COMMON + SEP + "sys"}
    strong = {"kind": UNII_KIND_NAME, "link_name_types": NAME_COMMON + SEP + NAME_BRAND}
    display = {"kind": UNII_KIND_NAME, "link_name_types": UNII_DISPLAY}
    ident = {"kind": UNII_KIND_DRUGCENTRAL, "link_name_types": ""}
    assert A.link_guard_refuses(weak, SEP)
    assert not A.link_guard_refuses(strong, SEP) and not A.link_guard_refuses(display, SEP)
    assert not A.link_guard_refuses(ident, SEP)
    assert not A.link_guard_refuses({"kind": UNII_KIND_CREATED, "link_name_types": ""}, SEP)
