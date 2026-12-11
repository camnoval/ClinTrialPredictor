"""Tests for services/target_coverage.py (D-134). Synthetic rows; plain asserts."""
from __future__ import annotations

from trial_pos.services import target_coverage as T
from trial_pos.services.era_probe import ERA_SWING_MAX


def _act(sid, acc, organism=T.HUMAN_ORGANISM, moa="1"):
    return {"struct_id": str(sid), "accession": acc, "organism": organism, "moa": moa}


ROWS = [_act(10, "P1"), _act(10, "P2", moa=None),          # 10: MoA P1, also binds P2
        _act(20, "P3", moa=""),                             # 20: human target, no MoA
        _act(30, "Q9", organism="Rattus norvegicus"),       # 30: rat only
        _act(40, "", moa="1"),                              # 40: human, no accession
        _act(50, "P4|P5")]                                  # 50: a complex


def test_index_keeps_human_rows_and_marks_mechanism_targets():
    idx, audit = T.target_index(ROWS)
    assert idx[10] == (frozenset({"P1", "P2"}), frozenset({"P1"}))
    assert idx[20] == (frozenset({"P3"}), frozenset())
    assert 30 not in idx and 40 not in idx
    assert idx[50][1] == frozenset({"P4", "P5"})
    assert audit["non-human rows"] == 1
    assert audit["human rows without an accession"] == 1
    assert audit["structures with a human mechanism target"] == 2


def test_moa_flag_refuses_an_unexpected_value():
    assert T.moa_flag("1") is True and T.moa_flag(None) is False and T.moa_flag("0") is False
    try:
        T.moa_flag("yes")
    except ValueError as e:
        assert "moa" in str(e)
    else:
        raise AssertionError("an unexpected moa value was accepted")


def test_index_refuses_a_non_integer_struct_id():
    try:
        T.target_index([_act("abc", "P1")])
    except ValueError:
        return
    raise AssertionError("a non-integer struct_id was accepted")


def test_drug_tiers_take_the_best_drug_and_separate_unii_identities():
    idx, _ = T.target_index(ROWS)
    assert T.drug_tier((), idx) == (T.DRUG_NONE, frozenset())
    assert T.drug_tier((-7, -8), idx)[0] == T.DRUG_UNII_ONLY
    assert T.drug_tier((-7, 99), idx)[0] == T.DRUG_NO_TARGET     # in DrugCentral, no row
    assert T.drug_tier((30,), idx)[0] == T.DRUG_NO_TARGET        # rat target only
    assert T.drug_tier((20,), idx)[0] == T.DRUG_HUMAN_TARGET
    assert T.drug_tier((20, 10, -7), idx) == (T.DRUG_MOA_TARGET, frozenset({"P1"}))
    assert T.drug_tier((10, 50), idx)[1] == frozenset({"P1", "P4", "P5"})


def test_drug_ids_parse_the_resolution_cell():
    assert T.drug_ids("") == () and T.drug_ids(None) == ()
    assert T.drug_ids("4502|1048|-3") == (-3, 1048, 4502)


MONDO = [{"mondo_id": "MONDO:1", "name": "acute myeloid leukemia", "exact_synonyms": "AML"},
         {"mondo_id": "MONDO:2", "name": "non-small cell lung carcinoma",
          "exact_synonyms": ""},
         {"mondo_id": "MONDO:3", "name": "rheumatoid arthritis",
          "exact_synonyms": "arthritis, rheumatoid|RA"},
         {"mondo_id": "MONDO:4", "name": "alopecia, isolated", "exact_synonyms": ""}]


def test_disease_tiers_match_exactly_then_after_uninverting():
    exact, reordered = T.mondo_index(MONDO)
    tier = lambda *t: T.disease_tier(t, exact, reordered)  # noqa: E731
    assert tier() == T.DISEASE_NO_TERMS
    assert tier("", "  ") == T.DISEASE_NO_TERMS
    assert tier("Arthritis, Rheumatoid") == T.DISEASE_EXACT         # a MONDO synonym
    assert tier("Leukemia, Myeloid, Acute") == T.DISEASE_REORDERED
    assert tier("Carcinoma, Non-Small-Cell Lung") == T.DISEASE_REORDERED
    assert tier("Isolated Alopecia") == T.DISEASE_REORDERED         # MONDO side inverted
    assert tier("Lung Neoplasms") == T.DISEASE_UNMAPPED
    assert tier("Lung Neoplasms", "aml") == T.DISEASE_EXACT          # best term wins


def test_uninverting_leaves_an_uninverted_name_alone():
    assert T.uninverted_key("Psoriasis") == T.term_key("Psoriasis") == "psoriasis"
    assert T.uninverted_key("Diabetes Mellitus, Type 2") == "type 2 diabetes mellitus"


def test_candidate_needs_both_halves():
    assert T.is_candidate(T.DRUG_MOA_TARGET, T.DISEASE_EXACT)
    assert T.is_candidate(T.DRUG_MOA_TARGET, T.DISEASE_REORDERED)
    assert not T.is_candidate(T.DRUG_HUMAN_TARGET, T.DISEASE_EXACT)
    assert not T.is_candidate(T.DRUG_MOA_TARGET, T.DISEASE_UNMAPPED)


def test_target_count_buckets_cover_every_count_and_refuse_zero():
    assert [T.target_count_bucket(n) for n in (1, 2, 3, 4, 40)] == ["1", "2-3", "2-3",
                                                                     "4+", "4+"]
    try:
        T.target_count_bucket(0)
    except ValueError:
        return
    raise AssertionError("a candidate without a target was bucketed")


def test_share_by_label_reads_only_labelled_trials():
    label = {"a": 1, "b": 1, "c": 0}
    got = T.share_by_label(["a", "b", "c", "test_side"], label, lambda n: n in ("a", "c"))
    assert got == {1: (2, 1), 0: (1, 1)}


def test_swing_ignores_empty_eras_and_needs_two():
    assert abs(T.swing({"e1": (10, 2), "e2": (10, 8), "e3": (0, 0)}) - 0.6) < 1e-12
    assert T.swing({"e1": (10, 2)}) is None


def _fails(train, by_label, era_swing):
    return T.verdict(train, by_label, era_swing, ERA_SWING_MAX)


def test_verdict_passes_a_clean_target():
    assert _fails((100, 50), {1: (50, 30), 0: (50, 27)}, 0.10) == []


def test_verdict_catches_each_rule_and_only_that_rule():
    low = _fails((100, 20), {1: (50, 30), 0: (50, 27)}, 0.10)
    assert len(low) == 1 and low[0].startswith("ceiling")
    gap = _fails((100, 50), {1: (50, 40), 0: (50, 20)}, 0.10)
    assert len(gap) == 1 and gap[0].startswith("outcome-following")
    rev = _fails((100, 50), {1: (50, 10), 0: (50, 30)}, 0.10)      # either direction
    assert len(rev) == 1 and rev[0].startswith("outcome-following")
    drift = _fails((100, 50), {1: (50, 30), 0: (50, 27)}, ERA_SWING_MAX)
    assert len(drift) == 1 and drift[0].startswith("era drift")


def test_verdict_at_the_ceiling_passes_and_just_under_fails():
    assert _fails((3, 1), {1: (0, 0), 0: (0, 0)}, None) == []       # exactly a third
    assert _fails((100, 33), {1: (0, 0), 0: (0, 0)}, None)[0].startswith("ceiling")


def test_verdict_without_training_trials_says_so():
    assert _fails((0, 0), {}, None) == ["no training-side trials"]


def test_side_of_places_each_trial_and_folds_the_rest_into_other():
    from datetime import date
    from trial_pos.services.run_inputs import Labelled
    from trial_pos.services.trial_features import TARGET_ADVANCEMENT, TARGET_ENDPOINT_MET
    data = Labelled(label={"tr": 1, "te": 0, "old": 1, "nostart": 0},
                    readout={"tr": date(2012, 5, 1), "te": date(2019, 3, 1),
                             "old": date(2005, 1, 1), "nostart": date(2012, 1, 1)},
                    start={"tr": (date(2010, 1, 1), "ACTUAL"), "te": (date(2017, 6, 1), "ACTUAL"),
                           "old": (date(2003, 1, 1), "ACTUAL")},
                    rows={})
    assert T.side_of(TARGET_ENDPOINT_MET, data, "tr") == T.SIDE_TRAIN
    assert T.side_of(TARGET_ENDPOINT_MET, data, "te") == T.SIDES_SHOWN[1]
    assert T.side_of(TARGET_ENDPOINT_MET, data, "nostart") == T.SIDE_OTHER
    assert T.side_of(TARGET_ADVANCEMENT, data, "old") == T.SIDE_OTHER     # D-57's left cut
