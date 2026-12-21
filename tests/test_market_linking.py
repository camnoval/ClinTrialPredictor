"""D-167 (2026-12-18): the document-first linking evidence (services/market_linking.py) and the
widened population (services/market_reaction.population_reason_widened)."""
from __future__ import annotations

import random
from datetime import date

from trial_pos.services import market_linking as L
from trial_pos.services import market_match as MM
from trial_pos.services import market_reaction as MR


def _info(acronym="", codes=(), mesh=(), title="", names=("sotatercept",), conds=("Pulmonary Arterial Hypertension",),
          phase="PHASE2", nct="NCT03496207"):
    t = MM.Trial(nct, 1, date(2020, 1, 1), date(2021, 1, 1), phase, names, conds, acronym)
    return L.TrialInfo(t, codes, mesh, title)


def test_usable_codes_and_how_they_match():
    assert L.usable_code("ITI-007-502") and L.usable_code("KP415.E01") and L.usable_code("2017-001234-56")
    assert not L.usable_code("201810") and not L.usable_code("ABC") and not L.usable_code("")
    p = L.code_pattern("KP415.E01")
    assert p.search("results of KP415 E01 in children") and p.search("kp415-e01") and p.search("KP415E01")
    assert not p.search("KP415.E012") and not p.search("XKP415.E01")
    codes = L.study_codes([{"id_value": "NCT03496207"}, {"id_value": "A011-09"}, {"id_value": "a011 09"},
                           {"id_value": "2018"}, {"id_value": "2017-001234-56"}], "NCT03496207")
    assert codes == ("A011-09", "2017-001234-56")          # its own NCT, a bare number and a repeat dropped


def test_defined_abbreviations_need_matching_initials():
    got = L.defined_abbreviations("in Pulmonary Arterial Hypertension (PAH), the Company (the 'Company') and "
                                  "patients with Major Depressive Disorder (MDD) and the US Food and Drug (FDA)")
    assert got == {"PAH": "Pulmonary Arterial Hypertension", "MDD": "Major Depressive Disorder"}


def test_tiers_strongest_first():
    head = "Acceleron Announces Topline Results of the PULSAR Phase 2 Trial of Sotatercept in PAH"
    full = head + " ... in pulmonary arterial hypertension (PAH) ... ClinicalTrials.gov NCT03496207 ... study A011-09"
    ab = L.defined_abbreviations(full)
    assert L.evidence(_info(), head, full, ab).tier == L.T_NCT
    assert L.evidence(_info(codes=("A011-09",)), head, full, ab).tier == L.T_NCT          # the NCT outranks a code
    assert L.evidence(_info(nct="NCT00000001", codes=("A011-09",)), head, full, ab).tier == L.T_CODE
    assert L.evidence(_info(nct="NCT00000001", acronym="PULSAR"), head, head, {}).tier == L.T_ACRONYM
    e = L.evidence(_info(nct="NCT00000001"), head, head, ab)
    assert e.tier == L.T_DRUG_COND and e.condition_head == "abbreviation"   # PAH defined in the text only
    assert L.evidence(_info(nct="NCT00000001"), head, head, {}).tier == L.T_DRUG
    assert L.evidence(_info(nct="NCT00000001", phase="PHASE3"), head, head, ab).tier == L.T_DRUG_TEXT  # phase conflict
    assert L.evidence(_info(nct="NCT00000001", names=("zyqvoxitab",)), head, full, ab).tier == L.T_NONE
    e = L.evidence(_info(nct="NCT00000002"), head, full, ab)
    assert e.other_nct and not e.nct_full


def test_mesh_term_names_a_condition():
    head = "Company Announces Positive Topline Results for Sotatercept in Pulmonary Hypertension Phase 2"
    e = L.evidence(_info(nct="NCT00000001", conds=("PAH Group 1",), mesh=("Hypertension, Pulmonary",)), head, head, {})
    assert e.condition_head == "mesh" and e.tier == L.T_DRUG_COND


def test_mismatch_flags():
    head = "Company Announces Topline Results from Phase 2 Study of Sotatercept in Adults with PAH"
    assert L.evidence(_info(title="Sotatercept in Pediatric PAH"), head, head, {}).age_mismatch
    assert L.evidence(_info(title="Open-Label Extension Study of Sotatercept"), head, head, {}).extension_mismatch
    assert not L.evidence(_info(title="A Phase 2 Study of Sotatercept"), head, head, {}).extension_mismatch


def test_v19_reasons_name_the_failing_rule():
    t = _info().trial
    assert L.v19_reason(t, "Announces Results of Phase 2 Trial of Sotatercept in Pulmonary Arterial Hypertension") == ""
    assert L.v19_reason(t, "Announces Results of Phase 2 Trial in PAH") == "no drug name in the headline"
    assert L.v19_reason(t, "Announces Results of Phase 3 Trial of Sotatercept in PAH") == "phase conflict"
    assert L.v19_reason(t, "Announces Results of Phase 2 Trial of Sotatercept in PAH") == "condition not in the headline"
    t2 = _info(acronym="PULSAR").trial
    assert L.v19_reason(t2, "Announces Results of Phase 2 Trial of Sotatercept in PAH").startswith("the trial has an acronym")


def test_strongest_stratified_and_placebo():
    assert L.strongest({}) == (L.T_NONE, ())
    E = lambda t: L.Evidence(t, False, "", False, False, False, "", False, False, False, False)   # noqa: E731
    assert L.strongest({"NCT2": E(3), "NCT1": E(3), "NCT3": E(1)}) == (3, ("NCT1", "NCT2"))
    a = L.stratified({3: ["u3", "u1", "u2"], 6: ["x"]}, 2, random.Random(1))
    b = L.stratified({3: ["u2", "u3", "u1"], 6: ["x"]}, 2, random.Random(1))
    assert a == b and a[0] == (6, "x") and len(a) == 3                       # order-free, strongest first
    assert L.placebo_company([5, 1, 9], 9) == 1 and L.placebo_company([5], 5) is None


def _row(start, start_type, pc, pc_type="ACTUAL"):
    return {"is_drug_trial": "true", "start_date": start, "start_date_type": start_type,
            "primary_completion_date": pc, "primary_completion_date_type": pc_type}


def test_the_widened_population():
    reg = date(2014, 1, 1)
    straddler = _row("2015-03-01", "ACTUAL", "2018-06-01")
    assert MR.population_reason(straddler, reg, True) == MR.START_BEFORE
    assert MR.population_reason_widened(straddler, reg, True, False) == MR.IN_POPULATION
    assert not MR.in_base_population(straddler)
    assert MR.population_reason_widened(straddler, reg, True, True) == MR.TRAINED_ON
    assert MR.population_reason_widened(_row("2015-03-01", "ACTUAL", "2016-06-01"), reg, True, False) == MR.COMPLETED_BEFORE
    assert MR.population_reason_widened(_row("2015-03-01", "ANTICIPATED", "2018-06-01"), reg, True, False) == MR.IN_POPULATION
    test_side = _row("2018-03-01", "ACTUAL", "2020-06-01")
    assert MR.population_reason_widened(test_side, date(2018, 1, 1), True, False) == MR.IN_POPULATION
    assert MR.in_base_population(test_side)
    assert MR.population_reason_widened(_row("2018-03-01", "ANTICIPATED", "2020-06-01"), date(2018, 1, 1), True,
                                        False) == MR.START_NOT_ACTUAL
    assert MR.population_reason_widened(_row("", "", "2020-06-01"), reg, True, False) == MR.START_ABSENT
