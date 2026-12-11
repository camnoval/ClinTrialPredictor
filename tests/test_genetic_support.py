"""Tests for services/genetic_support.py (D-140). Synthetic rows; plain asserts."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from trial_pos.services import genetic_support as G
from trial_pos.services import open_targets as O
from trial_pos.services import target_coverage as T

# A small ontology: root -> TA -> mid -> leaf; TA2 a second area; other a non-area branch.
DISEASES = [
    {"id": "EFO_root", "descendants": ["EFO_TA", "MONDO_mid", "MONDO_leaf", "EFO_TA2"],
     "therapeuticAreas": []},
    {"id": "EFO_TA", "descendants": ["MONDO_mid", "MONDO_leaf"], "therapeuticAreas": ["EFO_TA"]},
    {"id": "MONDO_mid", "descendants": ["MONDO_leaf"], "therapeuticAreas": ["EFO_TA"]},
    {"id": "MONDO_leaf", "descendants": [], "therapeuticAreas": ["EFO_TA"]},
    {"id": "EFO_TA2", "descendants": None, "therapeuticAreas": ["EFO_TA2"]},
    {"id": "EFO_viaxref", "descendants": [], "therapeuticAreas": ["EFO_TA2"]},
]
REG = date(2010, 6, 15)


def _ev():
    ev = G.EvidenceIndex({"ENSG1", "ENSG2"}, {"MONDO_mid", "MONDO_leaf", "EFO_TA"})
    ev.add("orphanet", "ENSG1", "MONDO_leaf", date(2009, 1, 1))     # before registration
    ev.add("eva", "ENSG2", "MONDO_mid", date(2010, 6, 15))          # same day: not before
    ev.add(G.GWAS_SOURCE, "ENSG2", "MONDO_mid", date(2008, 1, 1))   # GWAS: diagnostic only
    ev.add("clingen", "ENSG2", "MONDO_leaf", None)                  # undated
    return ev


def test_the_headline_is_the_eight_germline_sources_without_gwas():
    assert G.GWAS_SOURCE in O.GENETIC_SOURCES
    assert G.GWAS_SOURCE not in G.HEADLINE_SOURCES
    assert set(G.HEADLINE_SOURCES) | {G.GWAS_SOURCE} == set(O.GENETIC_SOURCES)
    assert len(G.HEADLINE_SOURCES) == len(O.GENETIC_SOURCES) - 1
    assert G.headline_after_2a([G.GWAS_SOURCE]) == G.HEADLINE_SOURCES   # GWAS failing changes nothing
    assert G.CLINVAR_SOURCE not in G.headline_after_2a([G.CLINVAR_SOURCE])


def test_allow_lists_never_read_a_score_or_any_other_column():
    for f in ("score", "variantId", "studyId", "clinicalSignificances", "literature"):
        assert f not in G.EVIDENCE_FIELDS
    assert set(G.EVIDENCE_NEEDS) <= set(G.EVIDENCE_FIELDS)
    assert set(G.DISEASE_NEEDS) <= set(G.DISEASE_FIELDS)
    assert O.refused_fields(["targetId", "score", "diseaseId"], G.EVIDENCE_FIELDS) == ["score"]


def test_partial_dates_resolve_to_the_end_of_their_period_never_early():
    assert G.parse_evidence_date("2014-05-12") == (date(2014, 5, 12), G.PRECISION_DAY, False)
    assert G.parse_evidence_date("2014-02") == (date(2014, 2, 28), G.PRECISION_MONTH, False)
    assert G.parse_evidence_date("2016-02") == (date(2016, 2, 29), G.PRECISION_MONTH, False)
    assert G.parse_evidence_date("2014") == (date(2014, 12, 31), G.PRECISION_YEAR, False)
    assert G.parse_evidence_date("2014-05-12T10:00:00Z")[0] == date(2014, 5, 12)
    assert G.parse_evidence_date(datetime(2014, 5, 12, 9))[0] == date(2014, 5, 12)
    assert G.parse_evidence_date(date(2014, 5, 12))[0] == date(2014, 5, 12)


def test_empty_dates_are_undated_and_bad_ones_are_counted_not_guessed():
    assert G.parse_evidence_date(None) == (None, None, False)
    assert G.parse_evidence_date("  ") == (None, None, False)
    assert G.parse_evidence_date("May 2014") == (None, None, True)
    assert G.parse_evidence_date("2014-13-01") == (None, None, True)
    d = G.SourceDating("orphanet")
    assert d.add("n/a", None) is None
    assert (d.rows, d.dated, d.unparseable, d.examples_unparseable) == (1, 0, 1, ["n/a"])


def test_rule_a_fails_a_submission_dated_source_with_a_date_before_it_existed():
    d = G.SourceDating(G.CLINVAR_SOURCE)
    d.add("2015-03-01", None)
    d.add("2011-12-31", None)
    why = G.verdict_2a(d)
    assert len(why) == 1 and "before the source existed" in why[0] and "1 rows" in why[0], why


def test_rule_a_leaves_a_source_dated_from_its_floor_on_alone():
    d = G.SourceDating(G.CLINVAR_SOURCE)
    d.add("2012-01-01", None)
    d.add("2020-07-01", None)
    assert G.verdict_2a(d) == []
    g = G.SourceDating("clingen")
    g.add("2013-01-01", None)
    assert G.verdict_2a(g) == []


def test_paper_dated_sources_have_no_floor_a_1949_paper_is_an_as_of_date():
    assert "orphanet" not in G.SOURCE_FLOORS and "gene2phenotype" not in G.SOURCE_FLOORS
    d = G.SourceDating("gene2phenotype")
    d.add("1949-06-01", "1949-06-01")
    assert G.verdict_2a(d) == []


def test_rule_a_fails_when_evidence_dates_come_before_their_papers():
    n = 200
    bad = G.SourceDating("orphanet")
    for i in range(n):
        early = i < 3                                     # 3 of 200 = 1.5%, over the 1%
        bad.add("2010-01-01" if early else "2012-01-01", "2011-01-01")
    why = G.verdict_2a(bad)
    assert len(why) == 1 and "before publicationDate on 3 of 200" in why[0], why
    ok = G.SourceDating("orphanet")
    for i in range(n):
        ok.add("2010-01-01" if i < 2 else "2012-01-01", "2011-01-01")   # 1.0%: not over
    assert G.verdict_2a(ok) == []


def test_rule_a_fails_a_source_with_no_rows_or_no_dates():
    assert G.verdict_2a(G.SourceDating("eva")) == ["no evidence rows"]
    d = G.SourceDating("orphanet")
    d.add(None, None)
    assert G.verdict_2a(d) == ["no row carries an evidence date"]


def test_ids_take_open_targets_underscore_form_and_efo_xrefs_split():
    assert G.ot_form("MONDO:0005148") == "MONDO_0005148"
    assert G.ot_form("EFO_0000270") == "EFO_0000270"
    x = G.efo_xrefs([{"mondo_id": "MONDO:1", "efo": "EFO:9|EFO:8"}, {"mondo_id": "MONDO:2", "efo": ""}])
    assert x == {"MONDO_1": frozenset({"EFO_9", "EFO_8"})}


def test_mondo_ids_exist_exactly_when_d134_calls_the_trial_mapped():
    rows = [{"mondo_id": "MONDO:1", "name": "acute myeloid leukemia", "exact_synonyms": "aml"},
            {"mondo_id": "MONDO:2", "name": "asthma", "exact_synonyms": ""}]
    exact, reordered = T.mondo_index(rows)
    cases = [["Leukemia, Myeloid, Acute"], ["asthma"], ["AML", "gout"], ["gout"], [], [" "]]
    for terms in cases:
        ids = G.trial_mondo_ids(terms, exact, reordered)
        mapped = T.disease_tier(terms, exact, reordered) in T.DISEASE_MAPPED
        assert bool(ids) == mapped, (terms, ids)
    assert G.trial_mondo_ids(["Leukemia, Myeloid, Acute", "asthma"], exact, reordered) == \
        frozenset({"MONDO:1", "MONDO:2"})


def test_therapeutic_areas_and_nodes_above_them_are_broad_and_nodes_below_are_not():
    idx = G.disease_index(DISEASES)
    assert idx.broad == frozenset({"EFO_root", "EFO_TA", "EFO_TA2"})
    assert "MONDO_mid" not in idx.broad and idx.descendants["EFO_TA2"] == frozenset()


def test_a_disease_index_with_a_repeated_id_is_refused():
    try:
        G.disease_index(DISEASES + [{"id": "MONDO_leaf", "descendants": [], "therapeuticAreas": []}])
    except ValueError as e:
        assert "MONDO_leaf" in str(e)
    else:
        raise AssertionError("a repeated disease id was accepted")


def test_the_bridge_uses_the_id_itself_then_its_efo_xref_and_reports_the_rest():
    idx = G.disease_index(DISEASES)
    efo = {"MONDO_9": frozenset({"EFO_viaxref"}), "MONDO_8": frozenset({"EFO_absent"})}
    out, missing = G.bridge({"MONDO:mid", "MONDO:9", "MONDO:8"}, efo, idx)
    assert out == frozenset({"MONDO_mid", "EFO_viaxref"})
    assert missing == frozenset({"MONDO:8"})


def test_broad_nodes_do_not_pass_support_to_their_descendants():
    idx = G.disease_index(DISEASES)
    assert G.disease_set({"MONDO_mid"}, idx) == frozenset({"MONDO_mid", "MONDO_leaf"})
    assert G.disease_set({"EFO_TA"}, idx) == frozenset({"EFO_TA"})
    assert G.disease_set({"EFO_root"}, idx) == frozenset({"EFO_root"})


def test_the_evidence_index_keeps_only_what_the_trials_need_and_the_earliest_date():
    ev = G.EvidenceIndex({"ENSG1"}, {"D1"})
    ev.add("orphanet", "ENSG9", "D1", date(2000, 1, 1))     # unwanted target
    ev.add("orphanet", "ENSG1", "D9", date(2000, 1, 1))     # unwanted disease
    ev.add("orphanet", "ENSG1", "D1", None)
    ev.add("orphanet", "ENSG1", "D1", date(2005, 1, 1))     # dated beats undated
    ev.add("orphanet", "ENSG1", "D1", date(2003, 1, 1))     # earlier beats later
    ev.add("orphanet", "ENSG1", "D1", None)                 # undated never erases a date
    assert ev.kept == 4
    assert ev.by_target == {"ENSG1": {"D1": {"orphanet": date(2003, 1, 1)}}}


def test_support_needs_evidence_strictly_before_registration_from_a_headline_source():
    idx = G.disease_index(DISEASES)
    ev = _ev()
    ds = G.disease_set({"MONDO_mid"}, idx)
    s = G.support({"ENSG1", "ENSG2"}, ds, frozenset({"MONDO_mid"}), REG, ev, G.HEADLINE_SOURCES)
    assert s == G.Support(G.SUPPORTED, "", frozenset({"orphanet"}), False)   # via the leaf
    only2 = G.support({"ENSG2"}, ds, frozenset({"MONDO_mid"}), REG, ev, G.HEADLINE_SOURCES)
    assert only2.status == G.NOT_SUPPORTED          # eva same day; clingen undated; GWAS excluded
    gwas = G.support({"ENSG2"}, ds, frozenset({"MONDO_mid"}), REG, ev, G.DIAGNOSTIC_SOURCES)
    assert gwas == G.Support(G.SUPPORTED, "", frozenset({G.GWAS_SOURCE}), True)


def test_todays_knowledge_counts_undated_and_later_evidence_as_a_diagnostic():
    idx = G.disease_index(DISEASES)
    ev = _ev()
    ds = G.disease_set({"MONDO_mid"}, idx)
    today = G.support({"ENSG2"}, ds, frozenset(), None, ev, G.HEADLINE_SOURCES, as_of=False)
    assert today.status == G.SUPPORTED and today.sources == frozenset({"eva", "clingen"})


def test_unknown_names_its_reason_in_order_and_is_never_a_no():
    idx = G.disease_index(DISEASES)
    ev = _ev()
    ds = G.disease_set({"MONDO_mid"}, idx)
    assert G.support(set(), ds, frozenset(), REG, ev, G.HEADLINE_SOURCES).reason == \
        G.UNKNOWN_NO_TARGET
    assert G.support({"ENSG1"}, frozenset(), frozenset(), REG, ev, G.HEADLINE_SOURCES).reason == \
        G.UNKNOWN_NO_DISEASE
    s = G.support({"ENSG1"}, ds, frozenset(), None, ev, G.HEADLINE_SOURCES)
    assert (s.status, s.reason) == (G.UNKNOWN, G.UNKNOWN_NO_REGISTRATION)


def test_a_trial_matched_only_to_a_broad_node_is_supported_only_by_evidence_on_it():
    idx = G.disease_index(DISEASES)
    ev = _ev()
    ds = G.disease_set({"EFO_TA"}, idx)
    assert G.support({"ENSG1"}, ds, frozenset({"EFO_TA"}), REG, ev,
                     G.HEADLINE_SOURCES).status == G.NOT_SUPPORTED
    ev.add("orphanet", "ENSG1", "EFO_TA", date(2001, 1, 1))
    s = G.support({"ENSG1"}, ds, frozenset({"EFO_TA"}), REG, ev, G.HEADLINE_SOURCES)
    assert s.status == G.SUPPORTED and s.direct


def test_rules_2b_and_2c_at_their_bounds():
    assert G.verdict_2b(0, 0) == ["no training-side candidates to bridge"]
    assert G.verdict_2b(100, 90) == []
    assert "89.0%" in G.verdict_2b(100, 89)[0]
    assert G.verdict_2c(G.MIN_SUPPORTED_TRAINING, 0.29, 0.30) == []
    why = G.verdict_2c(G.MIN_SUPPORTED_TRAINING - 1, 0.30, 0.30)
    assert len(why) == 2 and why[0].startswith("(b)") and why[1].startswith("(c)"), why
    assert G.verdict_2c(500, None, 0.30) == []


_SEED_SCRIPT = r"""
from datetime import date
from trial_pos.services import genetic_support as G
rows = [{"id": f"D{i}", "descendants": [f"D{j}" for j in range(i + 1, 12)],
         "therapeuticAreas": ["D3"] if i >= 3 else []} for i in range(12)]
idx = G.disease_index(rows)
ev = G.EvidenceIndex({f"T{i}" for i in range(6)}, {f"D{i}" for i in range(12)})
for i in range(6):
    for j in range(12):
        ev.add(G.HEADLINE_SOURCES[(i + j) % 8], f"T{i}", f"D{j}", date(2000 + j, 1, 1))
out = []
for k in range(12):
    ds = G.disease_set({f"D{k}"}, idx)
    s = G.support({f"T{k % 6}", f"T{(k + 1) % 6}"}, ds, frozenset({f"D{k}"}), date(2006, 1, 1),
                  ev, G.HEADLINE_SOURCES)
    out.append((s.status, sorted(s.sources), s.direct))
print(sorted(idx.broad), out)
"""


def test_results_do_not_depend_on_the_hash_seed():
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent.parent / "src")}
    outs = set()
    for seed in ("0", "1", "12345"):
        r = subprocess.run([sys.executable, "-c", _SEED_SCRIPT], env={**env, "PYTHONHASHSEED": seed},
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        outs.add(r.stdout)
    assert len(outs) == 1, outs
