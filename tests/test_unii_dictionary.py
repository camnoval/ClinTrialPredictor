"""D-98 and D-100: UNII identities in the dictionary, product linking through UNII names, and
the listed-today source gap. Synthetic fixtures; plain asserts for tests/_run_stdlib.py."""
from __future__ import annotations

from collections import Counter

from trial_pos.services import unii as U
from trial_pos.services.drug_dictionary import (
    DRUGCENTRAL_NAME_SOURCES, HIT_NONE, HIT_RESOLVED, LINK_DRUGCENTRAL_IDENTIFIER, LINK_EXACT,
    PRODUCT_SOURCES_WITH_UNII, SRC_FDA_BRAND, SRC_SYNONYM, SRC_UNII, UNII_DISPLAY,
    UNII_KIND_CREATED, UNII_KIND_DRUGCENTRAL, UNII_KIND_NAME, UNII_KNOWN_ERROR, UNII_REFUSALS,
    UNII_SHORT_NAME_MAX, UNII_SHORT_SKIPPED, build_dictionary,
)
from trial_pos.services.drug_names import INDEX_EXACT, compact, key
from trial_pos.services.form_approval import ProductIndex, resolve_part

SALT, PARENT, OTHER, BIO, DIROX = 11, 10, 20, 30, 55
PEMBRO, IMAT, NEW, NEW_SALT, CLASH, ION, LONE, MONO = (
    "P000000001", "I000000001", "N000000001", "N000000002", "Q000000001", "S000000001",
    "L000000001", "M000000001")


def _rec(code, name, itype=U.INGREDIENT_SUBSTANCE, listed=False):
    return U.UniiRecord(code, name, name.title(), itype, "chemical", "", "", listed)


def _unii(order=None):
    recs = [_rec(PEMBRO, "PEMBROLIZUMAB"), _rec(IMAT, "IMATINIB MESYLATE"),
            _rec(NEW, "NEWDRUG", listed=True), _rec(NEW_SALT, "NEWDRUG MESYLATE"),
            _rec(CLASH, "WEIRDO"), _rec(ION, "SODIUM CATION", "IONIC MOIETY"),
            _rec(LONE, "LONEDRUG"), _rec(MONO, "MONOMETHYL FUMARATE")]
    if order:
        recs = [recs[i] for i in order]
    names = {PEMBRO: (("MK-3475", U.NAME_CODE), ("PEM", U.NAME_COMMON)),
             IMAT: (("STI-571", U.NAME_CODE),),
             MONO: (("MMF", U.NAME_COMMON), ("BAFIERTAM", U.NAME_BRAND)),
             NEW: (("ND-100", U.NAME_CODE),), NEW_SALT: (("ND-100M", U.NAME_CODE),),
             CLASH: (("IMATINIB", U.NAME_COMMON), ("METFORMIN", U.NAME_COMMON)),
             LONE: (("LD-7", U.NAME_CODE),)}
    return U.UniiData({r.unii: r for r in recs}, names, {}, (),
                      {PEMBRO: frozenset({BIO}), MONO: frozenset({DIROX})}, Counter())


def _dc(unii=None, extra_products=()):
    return build_dictionary(
        synonyms=[{"id": str(PARENT), "lname": "imatinib"},
                  {"id": str(SALT), "lname": "imatinib mesylate"},
                  {"id": str(BIO), "lname": "pembrolizumab"}],
        structures=[{"id": str(OTHER), "name": "metformin"},
                    {"id": str(DIROX), "name": "diroximel fumarate"}],
        struct2parent=[{"struct_id": str(SALT), "parent_id": str(PARENT)}],
        ob_product=[], struct2obprod=[],
        fda_products=[{"ApplNo": "125514", "ProductNo": "001", "DrugName": "KEYTRUDA",
                       "ActiveIngredient": "PEMBROLIZUMAB"},
                      {"ApplNo": "777777", "ProductNo": "001", "DrugName": "NEWBRAND",
                       "ActiveIngredient": "NEWDRUG MESYLATE"}] + list(extra_products),
        fda_applications=[{"ApplNo": "125514"}, {"ApplNo": "777777"}], unii=unii)


def _hit(d, name):
    return d.resolve(name)[0]


def test_without_unii_nothing_changes():
    d = _dc()
    assert d.product_sources == DRUGCENTRAL_NAME_SOURCES
    assert not d.index[SRC_UNII][INDEX_EXACT] and not d.unii_identity
    assert _hit(d, "mk-3475").status == HIT_NONE
    assert _hit(d, "newbrand").status == HIT_NONE        # its product stays unlinked
    assert resolve_part(d, "NEWDRUG MESYLATE").direct == frozenset()


def test_drugcentral_identifier_link_gives_codes_the_drugcentral_id():
    d = _dc(_unii())
    assert d.product_sources == PRODUCT_SOURCES_WITH_UNII
    assert d.unii_identity[PEMBRO] == (frozenset({BIO}), UNII_KIND_DRUGCENTRAL)
    for name in ("MK-3475", "mk3475", "MK 3475"):
        h = _hit(d, name)
        assert (h.status, h.drugs, h.source) == (HIT_RESOLVED, frozenset({BIO}), SRC_UNII)
    assert _hit(d, "pembrolizumab").source == SRC_SYNONYM   # a curated name still decides


def test_a_resolving_display_name_gives_the_existing_identity():
    d = _dc(_unii())
    assert d.unii_identity[IMAT] == (frozenset({SALT}), UNII_KIND_NAME)
    assert _hit(d, "sti-571").drugs == frozenset({SALT})


def test_new_substance_gets_a_stable_negative_id_shared_by_its_salt():
    d = _dc(_unii())
    uid = U.unii_identity_id(NEW)
    assert d.unii_identity[NEW] == (frozenset({uid}), UNII_KIND_CREATED)
    assert d.unii_identity[NEW_SALT] == (frozenset({uid}), UNII_KIND_CREATED)
    assert _hit(d, "nd-100").drugs == _hit(d, "nd-100m").drugs == frozenset({uid})
    assert d.unii_names[uid] == "NEWDRUG"
    assert d.audit["unii: new salt given its moiety's new identity"] == 1


def test_names_that_disagree_and_non_ingredient_roles_get_no_identity():
    d = _dc(_unii())
    assert CLASH not in d.unii_identity and ION not in d.unii_identity
    assert _hit(d, "weirdo").status == HIT_NONE
    assert d.audit[UNII_REFUSALS[3]] == 1 and d.audit[UNII_REFUSALS[0]] == 1


def test_unlinked_product_is_linked_through_unii_names_with_its_brand():
    d = _dc(_unii())
    uid = U.unii_identity_id(NEW)
    h = _hit(d, "newbrand")
    assert (h.drugs, h.source) == (frozenset({uid}), SRC_FDA_BRAND)
    assert d.audit["fda_product: unlinked before UNII, linked through UNII names"] == 1
    part = resolve_part(d, "NEWDRUG MESYLATE")
    assert part.direct == frozenset({uid}) and part.stripped == frozenset({uid})


def test_listed_new_identity_without_a_product_is_a_source_gap():
    d = _dc(_unii())
    listed_id, lone_id = U.unii_identity_id(NEW), U.unii_identity_id(LONE)
    assert d.unii_listed == frozenset({listed_id})
    idx = ProductIndex([], listed=d.unii_listed)
    assert idx.source_gap(frozenset({listed_id})) and idx.listed_gap(frozenset({listed_id}))
    assert not idx.source_gap(frozenset({lone_id}))      # not listed: 'not approved' stands
    assert not ProductIndex([]).source_gap(frozenset({listed_id}))


def test_identities_do_not_depend_on_record_order():
    a, b = _dc(_unii()), _dc(_unii(order=[7, 6, 5, 4, 3, 2, 1, 0]))
    assert a.unii_identity == b.unii_identity and a.unii_names == b.unii_names
    ia, ib = a.index[SRC_UNII][INDEX_EXACT], b.index[SRC_UNII][INDEX_EXACT]
    assert sorted(ia) == sorted(ib) and all(ia[k] == ib[k] for k in ia)


def test_short_names_index_for_existing_drugs_but_not_for_new_identities():
    d = _dc(_unii())
    assert len(compact(key("LD-7"))) <= UNII_SHORT_NAME_MAX < len(compact(key("ND-100")))
    # D-20 still governs use: an abbreviation is read only as a whole intervention name.
    assert d.resolve("PEM", allow_short=True)[0].drugs == frozenset({BIO})   # alias keeps it
    assert d.resolve("LD-7", allow_short=True)[0].status == HIT_NONE         # new: not indexed
    assert _hit(d, "LONEDRUG").drugs == frozenset({U.unii_identity_id(LONE)})
    assert d.audit[UNII_SHORT_SKIPPED] >= 1


def test_a_link_that_repeats_a_known_source_error_is_refused():
    d = _dc(_unii())
    assert d.unii_identity[MONO][1] == UNII_KIND_CREATED   # DrugCentral's link was refused
    assert d.audit[UNII_KNOWN_ERROR] == 1
    assert DIROX not in _hit(d, "monomethyl fumarate").drugs
    assert _hit(d, "MMF").status == HIT_NONE                # short, and a new identity now


def test_link_provenance_records_every_linking_name_type_and_how():
    d = _dc(_unii())
    assert d.unii_link[IMAT] == ((UNII_DISPLAY,), (LINK_EXACT,))
    assert d.unii_link[PEMBRO] == ((), (LINK_DRUGCENTRAL_IDENTIFIER,))
    assert NEW not in d.unii_link                          # created: nothing linked it


# ---- D-108: L1' and Purple Book brands ------------------------------------------------------
SIMO, DEXM, PDXM, ATG = 77, 1646, "D000000001", "T000000001"


def _rec_named(code, name, inn="", listed=False):
    return U.UniiRecord(code, name, name.title(), U.INGREDIENT_SUBSTANCE, "chemical", inn, "",
                        listed)


def _d108(pb=()):
    recs = [_rec_named(PDXM, "DEXMECAMYLAMINE", inn="9999"),
            _rec_named(ATG, "LAPINE T-LYMPHOCYTE IMMUNE GLOBULIN"),
            _rec_named("S000000077", "SIMOCTOCOG ALFA", inn="8888")]
    names = {PDXM: (("(+)-Mecamylamine", U.NAME_COMMON),),
             ATG: (("Antithymocyte globulin rabbit", U.NAME_COMMON),),
             "S000000077": (("NUWIQ", U.NAME_BRAND),)}
    data = U.UniiData({r.unii: r for r in recs}, names, {}, (),
                      {"S000000077": frozenset({SIMO})}, Counter())
    return build_dictionary(
        synonyms=[{"id": str(DEXM), "lname": "mecamylamine"},
                  {"id": "88", "lname": "antithymocyte globulin rabbit"},
                  {"id": str(SIMO), "lname": "simoctocog alfa"}],
        structures=[], struct2parent=[], ob_product=[], struct2obprod=[], fda_products=[],
        fda_applications=[], purplebook=pb, unii=data)


def test_l1_prime_refuses_a_named_substance_joined_only_through_weak_names():
    from trial_pos.services.drug_dictionary import UNII_WEAK_LINK
    d = _d108()
    assert d.unii_identity[PDXM][1] == UNII_KIND_CREATED        # its own INN: its own drug
    assert DEXM not in _hit(d, "dexmecamylamine").drugs
    assert d.unii_identity[ATG] == (frozenset({88}), UNII_KIND_NAME)   # no INN: link kept
    assert d.audit[UNII_WEAK_LINK] == 1


def test_a_purple_book_product_is_also_linked_through_its_unii_brand():
    from trial_pos.services.form_approval import (
        PB_BRAND_LINK_SUFFIX, PB_BRAND_LINKED, build_products,
    )
    from trial_pos.services.purplebook import read_purplebook
    row = {"BLA Number": "125555", "Product Number": "001", "Proprietary Name": "NUWIQ",
           "Proper Name": "antihemophilic factor (recombinant)", "Dosage Form": "Injection",
           "Route of Administration": "Intravenous", "Licensure": "Licensed",
           "Approval Date": "September 4, 2015", "Submission Type": "Original",
           "Center": "CBER"}
    pb, _a = read_purplebook([row])
    d = _d108(pb)
    prods, audit = build_products(d, [], [], [], [], [], purplebook=pb)
    linked = [p for p in prods if p.prod.endswith(PB_BRAND_LINK_SUFFIX)]
    assert len(linked) == 1 and linked[0].link == frozenset({SIMO})
    assert linked[0].approved == pb[0].approved and audit[PB_BRAND_LINKED] == 1
    assert any(p.link != frozenset({SIMO}) for p in prods)      # the class product stays
    without = build_dictionary([], [], [], [], [], [], [], purplebook=pb)
    plain, _a2 = build_products(without, [], [], [], [], [], purplebook=pb)
    assert not any(p.prod.endswith(PB_BRAND_LINK_SUFFIX) for p in plain)   # no UNII: as before
