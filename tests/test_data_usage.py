"""Tests for services/data_usage.py (D-135). Synthetic paths and texts; plain asserts."""
from __future__ import annotations

from trial_pos.services import data_usage as U

EXCLUDED = (("data/pg/", "the AACT restore"), ("data/ontology/mondo_edges.csv", "Gen-1"))
DECLARED = {"data/drugcentral/dc_approval.csv": "run",
            "data/drugcentral/Drugcentral_2026-09-25.pgdump": "rebuild",
            "data/pg/kept.csv": "run"}


def test_classify_puts_each_file_in_one_class_and_declared_wins():
    assert U.classify("data/drugcentral/dc_approval.csv", DECLARED, EXCLUDED) == (
        U.CLASS_DECLARED, "run")
    assert U.classify("data/pg/aact/base/1", DECLARED, EXCLUDED) == (U.CLASS_EXCLUDED,
                                                                     "data/pg/")
    assert U.classify("data/pg/kept.csv", DECLARED, EXCLUDED)[0] == U.CLASS_DECLARED
    assert U.classify("data/ontology/mondo_edges.csv", DECLARED, EXCLUDED)[1] == \
        "data/ontology/mondo_edges.csv"
    assert U.classify("data/new_download.zip", DECLARED, EXCLUDED) == (U.CLASS_UNDECLARED, "")


def test_a_folder_rule_does_not_cover_a_sibling_with_the_same_prefix():
    assert U.matching_rule("data/pgdump_notes.txt", EXCLUDED) is None
    assert U.matching_rule("data/pg/x", EXCLUDED)[0] == "data/pg/"


def test_summarise_totals_rules_and_lists():
    files = [("data/drugcentral/dc_approval.csv", 10, 1.0),
             ("data/pg/aact/a", 100, 5.0), ("data/pg/aact/b", 50, 9.0),
             ("data/new.zip", 7, 3.0), ("data/new2.zip", 70, 4.0)]
    s = U.summarise(files, DECLARED, EXCLUDED)
    assert s["totals"] == {U.CLASS_DECLARED: [1, 10], U.CLASS_EXCLUDED: [2, 150],
                           U.CLASS_UNDECLARED: [2, 77]}
    assert s["rules"]["data/pg/"] == [2, 150, 9.0]
    assert s["tiers"] == {"run": [1, 10]}
    assert [p for p, _, _ in s["undeclared"]] == ["data/new2.zip", "data/new.zip"]
    assert s["absent"] == ["data/drugcentral/Drugcentral_2026-09-25.pgdump",
                           "data/pg/kept.csv"]


LIVE = ['CLUSTER_DIR = Path("data/pg/aact")', "X = 'Submissions.txt'",
        'p = Path("data") / "models_repro" / "x"']
ARCHIVE = ['EDGES = "data/ontology/mondo_edges.csv"']


def test_mention_finds_whole_components_in_literals_only():
    assert U.mention("pg", LIVE, ARCHIVE) == U.NAMED
    assert U.mention("Submissions.txt", LIVE, ARCHIVE) == U.NAMED
    assert U.mention("models_repro", LIVE, ARCHIVE) == U.NAMED
    assert U.mention("mondo_edges.csv", LIVE, ARCHIVE) == U.ARCHIVE_ONLY
    assert U.mention("TE.txt", LIVE, ARCHIVE) == U.NOT_NAMED


def test_mention_leaves_partial_words_and_bare_code_alone():
    assert U.mention("aact", ['x = "aact_live_20261005"'], []) == U.NOT_NAMED
    assert U.mention("pg", ["pg_restore = which(pg)"], []) == U.NOT_NAMED
    assert U.mention("pg", ['r"data\\pg\\aact"'], []) == U.NAMED


def test_rule_component_names_the_folder_or_file():
    assert U.rule_component("data/models_repro/") == "models_repro"
    assert U.rule_component("data/labels/after_result_advancement.csv") == \
        "after_result_advancement.csv"


def test_live_code_leaves_out_the_registry_that_names_every_file():
    assert U.is_live_code("scripts/build_targets.py")
    assert U.is_live_code("audit/probe_market_eras.py")
    assert U.is_live_code("scripts/run_source_probes.ps1")
    assert not U.is_live_code("src/trial_pos/services/data_registry.py")
    assert not U.is_live_code("scripts/build_data_registry.py")
    assert not U.is_live_code("scripts/inspect_data_dir.py")
    assert not U.is_live_code("tests/test_unii.py")
    assert not U.is_live_code("archive/scripts/fetch_mondo.py")
    assert not U.is_live_code("src/trial_pos/services/__pycache__/x.py")
    assert not U.is_live_code("docs/Handoff.md")
