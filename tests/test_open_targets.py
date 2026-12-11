"""Tests for services/open_targets.py (D-135). Synthetic index pages and bytes; no network."""
from __future__ import annotations

import io

from trial_pos.services import open_targets as O

PRE = """<html><body><h1>Index of /platform/26.12/output</h1><pre>
<a href="?C=N;O=D">Name</a> <a href="?C=M;O=A">Last modified</a>
<a href="/pub/databases/opentargets/platform/">Parent Directory</a>                             -
<a href="drug_molecule/">drug_molecule/</a>          2026-11-28 13:05    -
<a href="part-00000-x.snappy.parquet">part-00000-x.snappy.parquet</a> 2026-11-28 13:05   12M
<a href="sourceId%3Dgwas_credible_sets/">sourceId=gwas_credible_sets/</a> 2026-11-28 13:05 -
<a href="_SUCCESS">_SUCCESS</a>                2026-11-28 13:05    0
</pre></body></html>"""

TABLE = """<table><tr><th><a href="?C=N;O=D">Name</a></th></tr>
<tr><td><img src="/icons/back.gif"></td><td><a href="../">Parent Directory</a></td></tr>
<tr><td><img src="/icons/unknown.gif"></td><td><a href="part-1.parquet">part-1.parquet</a></td>
<td align="right">2026-11-28 13:05  </td><td align="right">1.5K</td><td>&nbsp;</td></tr>
<tr><td><img src="/icons/folder.gif"></td><td><a href="26.12/">26.12/</a></td>
<td align="right">2026-12-03 09:00  </td><td align="right">  - </td></tr></table>"""


def test_index_entries_read_both_index_styles_and_skip_navigation():
    got = O.index_entries(PRE)
    assert got == [O.Entry("drug_molecule", True, "-"),
                   O.Entry("part-00000-x.snappy.parquet", False, "12M"),
                   O.Entry("sourceId=gwas_credible_sets", True, "-"),
                   O.Entry("_SUCCESS", False, "0")]
    assert O.index_entries(TABLE) == [O.Entry("part-1.parquet", False, "1.5K"),
                                      O.Entry("26.12", True, "-")]


def test_sizes_and_parts():
    assert O.parse_size("12M") == 12 << 20 and O.parse_size("1.5K") == 1536
    assert O.parse_size("-") is None and O.parse_size("") is None
    entries = O.index_entries(PRE) + [O.Entry("part-2.parquet", False, "-")]
    assert O.parquet_parts(entries) == ["part-00000-x.snappy.parquet", "part-2.parquet"]
    assert O.approx_bytes(entries) == (12 << 20, 1)


def test_choose_release_takes_the_newest_at_or_after_the_minimum():
    names = ["25.03", "26.09", "26.12", "26.12.1", "27.03", "latest", "README"]
    assert O.choose_release(names) == "27.03"
    assert O.choose_release(names[:4]) == "26.12.1"
    assert O.choose_release(["25.03", "26.09"]) is None
    assert O.release_key("latest") is None


def test_source_classes_keep_trial_derived_evidence_out():
    assert O.source_class("gwas_credible_sets") == O.SOURCE_GENETIC
    assert O.source_class("clinical_precedence") == O.SOURCE_TRIALS
    assert O.source_class("chembl") == O.SOURCE_TRIALS
    assert O.source_class("europepmc") == O.SOURCE_OTHER
    assert not set(O.GENETIC_SOURCES) & set(O.TRIAL_DERIVED_SOURCES)


def test_fields_with_finds_date_and_curation_fields():
    fields = ["targetId", "publicationDate", "literature", "studyId", "mechanismCuration",
              "isInferred", "credibleSet.publicationYear"]
    assert O.fields_with(O.DATE_WORDS, fields) == ["credibleSet.publicationYear",
                                                   "publicationDate"]
    assert O.fields_with(O.CITATION_WORDS, ["literature", "pubmedId", "studyId"]) == [
        "literature", "pubmedId"]
    assert O.fields_with(O.CURATION_WORDS, fields) == ["isInferred", "mechanismCuration"]


def _range_file(data: bytes) -> O.RangeFile:
    return O.RangeFile(len(data), lambda start, n: data[start:start + n])


def test_range_file_seeks_and_reads_like_a_file():
    data = bytes(range(200))
    f = _range_file(data)
    assert f.seek(0, io.SEEK_END) == 200
    f.seek(-8, io.SEEK_END)
    assert f.read(8) == data[-8:]
    f.seek(10)
    assert f.read(5) == data[10:15] and f.tell() == 15
    assert f.read() == data[15:]
    assert f.read(4) == b""
    assert f.fetched_bytes == 8 + 5 + 185


def test_range_file_refuses_a_short_fetch_and_a_negative_seek():
    f = O.RangeFile(100, lambda start, n: b"x" * (n - 1))
    try:
        f.read(10)
    except IOError as e:
        assert "returned 9 bytes" in str(e)
    else:
        raise AssertionError("a short range fetch was accepted")
    try:
        f.seek(-1)
    except ValueError:
        return
    raise AssertionError("a negative seek was accepted")


def test_verdict_1a_catches_each_rule_alone_and_passes_a_clean_result():
    assert O.verdict_1a(["gwas_credible_sets"], ["curationType"]) == []
    dating = O.verdict_1a([], ["c"])
    assert len(dating) == 1 and dating[0].startswith("dating")
    curation = O.verdict_1a(["s"], [])
    assert len(curation) == 1 and curation[0].startswith("curation")
    assert len(O.verdict_1a([], [])) == 2


def test_with_retries_retries_transient_failures_then_returns():
    calls, slept, logged = [], [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise O.TransientError("dropped")
        return "page"

    assert O.with_retries(flaky, (1, 2, 3), slept.append, logged.append) == "page"
    assert len(calls) == 3 and slept == [1, 2] and len(logged) == 2


def test_with_retries_gives_up_after_the_last_wait_and_never_retries_other_errors():
    calls = []

    def down():
        calls.append(1)
        raise O.TransientError("still down")

    try:
        O.with_retries(down, (1, 1), lambda s: None)
    except O.TransientError:
        assert len(calls) == 3
    else:
        raise AssertionError("a persistent failure was swallowed")
    calls.clear()

    def refused():
        calls.append(1)
        raise ValueError("HTTP 404")

    try:
        O.with_retries(refused, (1, 1), lambda s: None)
    except ValueError:
        assert len(calls) == 1
    else:
        raise AssertionError("a non-transient error was swallowed")


def test_evidence_layout_reads_both_layouts_and_refuses_a_mix():
    new = ["drug_molecule", "evidence_eva", "evidence_gwas_credible_sets", "study"]
    assert O.evidence_layout(new) == (O.LAYOUT_DATASETS, {
        "eva": "evidence_eva", "gwas_credible_sets": "evidence_gwas_credible_sets"})
    assert O.evidence_layout(["drug_molecule", "evidence"]) == (O.LAYOUT_FOLDERS, {})
    assert O.evidence_layout(["drug_molecule", "target"]) == (None, {})
    try:
        O.evidence_layout(["evidence", "evidence_eva"])
    except ValueError as e:
        assert "ambiguous" in str(e)
    else:
        raise AssertionError("a release with both layouts was accepted")


def test_never_used_marks_trial_derived_and_post_approval_datasets_only():
    names = ["clinical_indication", "clinical_report", "clinical_target", "drug_warning",
             "pharmacovigilance", "evidence_clinical_precedence", "evidence_chembl",
             "evidence_eva", "drug_molecule", "drug_mechanism_of_action", "study"]
    assert O.never_used(names) == ["clinical_indication", "clinical_report",
                                   "clinical_target", "drug_warning",
                                   "evidence_chembl", "evidence_clinical_precedence",
                                   "pharmacovigilance"]


def test_outcome_fields_are_found_in_a_molecule_schema():
    fields = ["id", "name", "inchiKey", "maximumClinicalTrialPhase", "isApproved",
              "hasBeenWithdrawn", "linkedDiseases", "indications.rows", "blackBoxWarning",
              "crossReferences"]
    assert O.fields_with(O.OUTCOME_FIELD_WORDS, fields) == [
        "blackBoxWarning", "hasBeenWithdrawn", "indications.rows", "isApproved",
        "linkedDiseases", "maximumClinicalTrialPhase"]

def test_download_datasets_takes_the_core_and_every_genetic_source_only():
    names = list(O.CORE_DATASETS) + ["evidence_" + s for s in O.GENETIC_SOURCES] + [
        "evidence_europepmc", "evidence_clinical_precedence", "credible_set", "clinical_report"]
    got = O.download_datasets(names)
    assert got == list(O.CORE_DATASETS) + ["evidence_" + s for s in O.GENETIC_SOURCES]
    assert "evidence_europepmc" not in got and "credible_set" not in got


def test_download_datasets_refuses_a_missing_source_or_the_old_layout():
    names = list(O.CORE_DATASETS) + ["evidence_" + s for s in O.GENETIC_SOURCES[1:]]
    try:
        O.download_datasets(names)
    except ValueError as e:
        assert "evidence_" + O.GENETIC_SOURCES[0] in str(e)
    else:
        raise AssertionError("a missing genetic source was accepted")
    try:
        O.download_datasets(list(O.CORE_DATASETS) + ["evidence"])
    except ValueError as e:
        assert "layout" in str(e)
    else:
        raise AssertionError("the old layout was accepted")


def test_refused_fields_catch_what_a_blocklist_missed():
    fields = ["id", "name", "inchiKey", "synonyms", "synonyms[].label", "maximumClinicalStage",
              "description", "crossReferences[].ids", "parentId"]
    assert O.refused_fields(fields, O.MOLECULE_FIELDS) == ["description",
                                                           "maximumClinicalStage"]
    assert O.fields_with(O.OUTCOME_FIELD_WORDS, ["maximumClinicalStage"]) == []   # the miss
    assert "maximumClinicalStage" not in O.MOLECULE_FIELDS

def test_download_deadline_scales_with_size_and_caps_an_unknown_size():
    assert O.download_deadline(0) == O.DEADLINE_FLOOR_SECONDS
    mb104 = 104 << 20
    assert O.download_deadline(mb104) == O.DEADLINE_FLOOR_SECONDS + 416   # 7.9 minutes
    assert O.download_deadline(-1) == O.DEADLINE_FLOOR_SECONDS + 4096
    assert O.download_deadline(2 * mb104) > O.download_deadline(mb104)

def test_features_may_use_manual_mechanisms_only():
    assert O.ALLOWED_CURATIONS == (O.CURATION_MANUAL,)
    assert O.CURATION_ELECTRONIC not in O.ALLOWED_CURATIONS

