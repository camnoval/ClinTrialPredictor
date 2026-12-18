"""D-161 (2026-12-17): the matcher (services/market_match.py)."""
from __future__ import annotations

from datetime import date

from trial_pos.services import market_match as MM

OTHER = "other release"
T = MM.Trial("NCT03397134", 1, date(2020, 1, 1), date(2021, 1, 1), "PHASE3", ("roluperidone", "MIN-101"),
             ("Schizophrenia",))


def _doc(filed, lead, kind=OTHER, cik=1, url=None):
    return MM.Doc(cik, filed, kind, lead, url or f"u-{filed}-{hash(lead) % 1000}")


READOUT = "Minerva Announces Results from Phase 3 Trial of Roluperidone (MIN-101) in Schizophrenia ..."


def test_a_readout_headline_naming_the_drug_and_condition_matches():
    got = MM.match([T], {1: [_doc(date(2020, 5, 29), READOUT)]}, OTHER)
    assert got["NCT03397134"][1] == MM.HOW_DRUG


def test_the_nct_number_alone_names_the_trial():
    d = _doc(date(2020, 5, 29), "Company reports topline data from its study NCT03397134 in adults")
    assert MM.match([T], {1: [d]}, OTHER)["NCT03397134"][1] == MM.HOW_NCT


def test_what_must_not_match():
    cases = [
        _doc(date(2020, 5, 29), READOUT, kind="results release"),             # a results release
        _doc(date(2020, 5, 29), READOUT, cik=2),                                # another company
        _doc(date(2021, 1, 2), READOUT),                                        # after the window
        _doc(date(2020, 5, 29), "FDA Approves Roluperidone for Schizophrenia based on Phase 3 results"),
        _doc(date(2020, 5, 29), "Minerva Investor Presentation: roluperidone Phase 3 results"),
        _doc(date(2020, 5, 29), "Minerva Announces First Patient Dosed in Phase 3 of roluperidone"),
        _doc(date(2020, 5, 29), "Minerva Reports Results; " + "x" * 450 + " roluperidone Phase 3"),  # drug past the headline
        _doc(date(2020, 5, 29), "Minerva Announces Results for roluperidone in Depression"),  # no condition, no phase
    ]
    for d in cases:
        assert MM.match([T], {d.cik: [d]}, OTHER) == {}, d.lead[:60]


def test_the_earliest_matching_document_wins():
    late, early = _doc(date(2020, 9, 1), READOUT, url="late"), _doc(date(2020, 5, 29), READOUT, url="early")
    assert MM.match([T], {1: [late, early]}, OTHER)["NCT03397134"][0].url == "early"


def test_a_portfolio_release_is_dropped_for_drug_matches_but_not_for_nct_matches():
    pr = "Pharma reports results: drugx Phase 3 data in many diseases NCT00000004"
    ts = [MM.Trial(f"NCT0000000{i}", 1, date(2020, 1, 1), date(2021, 1, 1), "PHASE3", ("drugx",), ()) for i in range(1, 6)]
    got = MM.match(ts, {1: [_doc(date(2020, 6, 1), pr, url="pr")]}, OTHER)
    assert set(got) == {"NCT00000004"} and got["NCT00000004"][1] == MM.HOW_NCT


def test_d162_the_acronym_names_the_trial_when_it_has_one():
    t = MM.Trial("NCT03430843", 1, date(2020, 1, 1), date(2021, 1, 1), "PHASE3", ("Tislelizumab",),
                 ("Esophageal Squamous Cell Carcinoma",), "RATIONALE 302")
    other = _doc(date(2020, 11, 17), "BeiGene Announces that RATIONALE 303 Trial of Tislelizumab Met the Primary Endpoint in Phase 3")
    right = _doc(date(2020, 11, 20), "BeiGene Announces that RATIONALE-302 Trial of Tislelizumab Met the Primary Endpoint in Phase 3")
    assert MM.match([t], {1: [other]}, OTHER) == {}
    assert MM.match([t], {1: [other, right]}, OTHER)["NCT03430843"][0].url == right.url


def test_d162_a_condition_is_needed_without_an_acronym_and_matched_by_its_words():
    t = MM.Trial("NCT05579691", 1, date(2024, 1, 1), date(2025, 1, 1), "PHASE2", ("CTI-1601",), ("Friedreich Ataxia",))
    ok = _doc(date(2024, 2, 12), "Larimar announces top-line data of its Phase 2 study of CTI-1601 in Friedreich’s ataxia")
    phase_only = _doc(date(2024, 2, 12), "Larimar announces top-line data of its Phase 2 study of CTI-1601 in psoriasis")
    assert MM.match([t], {1: [ok]}, OTHER)
    assert MM.match([t], {1: [phase_only]}, OTHER) == {}
    assert MM.condition_named("Covid19", "results in hospitalized COVID-19 patients")
    assert MM.condition_named("Post COVID-19 Condition", "Topline Results for Post-COVID Conditions")


def test_d162_a_phase_conflict_amendments_and_more_non_results_are_refused():
    t = MM.Trial("NCT03012061", 1, date(2019, 1, 1), date(2020, 1, 1), "PHASE2", ("umeclidinium",), ("Asthma",))
    assert MM.match([t], {1: [_doc(date(2019, 5, 2), "Phase III study of umeclidinium in asthma meets primary endpoint")]}, OTHER) == {}
    assert MM.match([t], {1: [_doc(date(2019, 5, 2), "Phase 2b study of umeclidinium in asthma meets primary endpoint")]}, OTHER)
    amend = MM.Doc(1, date(2019, 5, 2), OTHER, "Phase 2b results of umeclidinium in asthma", "u", "8-K/A")
    assert MM.match([t], {1: [amend]}, OTHER) == {}
    assert not MM.readout_headline(True, "The Amendment is amending and restating the 8-K: Phase 2 results")
    # the Exchange Act boilerplate and a later section heading are not the headline's news
    assert MM.readout_headline(True, "topline results of zilganersen ... Securities Exchange Act of 1934, as amended")
    assert MM.readout_headline(True, "top-line data of CTI-1601 in Friedreich's ataxia" + " " * 200 + "Investor Presentations")
    for h in ("EU Patent for umeclidinium; Phase 2 data in asthma", "Completion of dosing; topline results expected",
              "Company to present umeclidinium Phase 2 asthma data", "Clinical Data Presentations at ASCO: umeclidinium asthma"):
        assert not MM.readout_headline(True, h), h


def test_d163_without_an_acronym_the_condition_is_in_the_headline_and_updates_are_not_results():
    t = MM.Trial("NCT03343639", 1, date(2018, 1, 1), date(2019, 1, 1), "PHASE2", ("Serlopitant",), ("Pruritus",))
    later = _doc(date(2018, 10, 9), "Menlo announces results of a Phase 2 trial of serlopitant in chronic cough"
                 + " " * 450 + "earlier pruritus trials")
    assert MM.match([t], {1: [later]}, OTHER) == {}
    assert MM.match([t], {1: [_doc(date(2018, 10, 9), "Menlo announces results of the Phase 2 trial of serlopitant in pruritus")]}, OTHER)
    assert not MM.readout_headline(True, "Incannex Provides Clinical Program Update: Phase 2 data of IHL-42X")
    assert MM.readout_headline(True, "G1 Provides Update on Phase 3 PRESERVE 2 Trial: Results Did Not Achieve Significance")
    assert MM.condition_named("Osteoarthritis, Knee", "Cingal achieves primary endpoint for osteoarthritis pain relief")


def test_phase_words_and_the_negative_control():
    assert MM.phase_named("PHASE3", "a Phase III trial") and MM.phase_named("PHASE2", "phase 2b study")
    assert not MM.phase_named("PHASE3", "a phase 2 trial") and not MM.phase_named("", "phase 3")
    assert MM.negative_control([T], {1: [_doc(date(2020, 5, 29), READOUT)]}, OTHER) == 0
