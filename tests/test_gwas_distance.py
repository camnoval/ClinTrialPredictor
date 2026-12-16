"""Tests for services/gwas_distance.py (D-144 GD, D-147). A stand-in Parquet reader."""
from __future__ import annotations

from datetime import date

from trial_pos.services import genetic_support as G
from trial_pos.services import gwas_distance as GD
from trial_pos.services import run_inputs as I


class _Schema:
    def __init__(self, names):
        self.names = list(names)


class _Col:
    def __init__(self, values):
        self._v = values

    def to_pylist(self):
        return list(self._v)


class _Batch:
    def __init__(self, rows, cols):
        self.num_rows = len(rows)
        self._cols = [[r[c] for r in rows] for c in cols]

    def column(self, i):
        return _Col(self._cols[i])


class _File:
    def __init__(self, rows, asked):
        self.rows, self.asked = rows, asked

    def iter_batches(self, columns, batch_size):
        self.asked.append(tuple(columns))
        for i in range(0, len(self.rows), 2):          # small batches: crosses boundaries
            yield _Batch(self.rows[i:i + 2], columns)


class _Table:
    def __init__(self, rows):
        self._rows = rows

    def to_pylist(self):
        return self._rows


class FakePq:
    def __init__(self, data):
        self.data, self.asked = data, []

    def read_schema(self, path):
        return _Schema(self.data[path][0].keys())

    def read_table(self, path, columns):
        self.asked.append(tuple(columns))
        return _Table([{c: r[c] for c in columns} for r in self.data[path]])

    def ParquetFile(self, path):  # noqa: N802 (pyarrow's name)
        return _File(self.data[path], self.asked)


def _gene(gid, chrom, start, end, biotype="protein_coding"):
    return {"id": gid, "approvedSymbol": gid, "biotype": biotype,
            "genomicLocation": {"chromosome": chrom, "start": start, "end": end, "strand": 1}}


GENES = [_gene("G_A", "1", 1000, 2000), _gene("G_B", "1", 5000, 6000),
         _gene("G_C", "1", 9000, 9500), _gene("G_RNA", "1", 2500, 2600, "lncRNA"),
         _gene("G_X", "2", 100, 200)]


def test_variant_ids_parse_only_on_their_own_chromosome():
    assert GD.parse_variant("1_12345_A_G", "1") == 12345
    assert GD.parse_variant("1_12345_A_G", "2") is None
    assert GD.parse_variant("rs123", "1") is None and GD.parse_variant(None, "1") is None
    assert GD.parse_variant("X_0_A_G", "X") is None


def test_the_nearest_protein_coding_gene_inside_tied_and_beyond_the_limit():
    idx = GD.GeneIndex(GENES)
    assert idx.count == 4, "the lncRNA must not be placed"
    assert idx.nearest("1", 1500) == (frozenset({"G_A"}), 0)
    assert idx.nearest("1", 2550) == (frozenset({"G_A"}), 550), "the lncRNA is not a candidate"
    assert idx.nearest("1", 3500) == (frozenset({"G_A", "G_B"}), 1500), "a tie keeps both"
    assert idx.nearest("1", 9400 + GD.MAX_DISTANCE_BP + 200) == (frozenset(), None)
    assert idx.nearest("3", 10) == (frozenset(), None)


def _release(cs_extra=None):
    target = [dict(g) for g in GENES]
    study = [{"studyId": "S1", "studyType": "gwas", "diseaseIds": ["EFO_1"],
              "publicationDate": "2010-05", "projectId": "GCST", "pubmedId": "1"},
             {"studyId": "S2", "studyType": "gwas", "diseaseIds": ["EFO_1"],
              "publicationDate": None, "projectId": "FINNGEN", "pubmedId": None},
             {"studyId": "Q1", "studyType": "eqtl", "diseaseIds": ["EFO_1"],
              "publicationDate": "2001", "projectId": "X", "pubmedId": None}]
    cs = [{"id": "c1", "chromosome": "1", "locusStart": 1, "locusEnd": 2, "studyId": "S1",
           "studyType": "gwas", "leadVariantId": "1_1500_A_G", "fineMappingMethod": "SuSiE",
           "confidence": "x", "l2gPredictions": "NEVER"},
          {"id": "c2", "chromosome": "1", "locusStart": 1, "locusEnd": 2, "studyId": "S2",
           "studyType": "gwas", "leadVariantId": "1_5500_A_G", "fineMappingMethod": "SuSiE",
           "confidence": "x", "l2gPredictions": "NEVER"},
          {"id": "c3", "chromosome": "1", "locusStart": 1, "locusEnd": 2, "studyId": "Q1",
           "studyType": "eqtl", "leadVariantId": "1_9200_A_G", "fineMappingMethod": "SuSiE",
           "confidence": "x", "l2gPredictions": "NEVER"}] + (cs_extra or [])
    data = {"t": target, "s": study, "c": cs}
    return FakePq(data), {"target": ["t"], "study": ["s"], "credible_set": ["c"]}


def test_build_adds_dated_gwas_rows_by_distance_and_never_reads_l2g():
    pq, files = _release()
    ev = G.EvidenceIndex({"G_A", "G_B", "G_C"}, {"EFO_1"})
    diag = GD.build(pq, files, ev, log=lambda *_: None)
    assert not any("l2gPredictions" in cols for cols in pq.asked), "an L2G column was read"
    assert ev.by_target["G_A"]["EFO_1"][GD.GD_SOURCE] == date(2010, 5, 31), "month to its end"
    assert ev.by_target["G_B"]["EFO_1"][GD.GD_SOURCE] is G.UNDATED
    assert "G_C" not in ev.by_target, "an eQTL credible set must not count"
    assert diag.sets == 2 and diag.dating.studies == 2 and diag.dating.dated == 1
    assert diag.dating.undated_by_project["FINNGEN"] == 1
    s = G.support({"G_A"}, frozenset({"EFO_1"}), frozenset({"EFO_1"}), date(2011, 1, 1), ev,
                  (GD.GD_SOURCE,))
    assert s.status == G.SUPPORTED
    early = G.support({"G_A"}, frozenset({"EFO_1"}), frozenset({"EFO_1"}), date(2010, 5, 1), ev,
                      (GD.GD_SOURCE,))
    assert early.status == G.NOT_SUPPORTED, "published after registration: not as of"
    undated = G.support({"G_B"}, frozenset({"EFO_1"}), frozenset(), date(2025, 1, 1), ev,
                        (GD.GD_SOURCE,))
    assert undated.status == G.NOT_SUPPORTED, "an undated study never supports"


def test_malformed_lead_variants_fail_closed():
    bad = [{"id": f"b{i}", "chromosome": "1", "locusStart": 1, "locusEnd": 2, "studyId": "S1",
            "studyType": "gwas", "leadVariantId": "rs1", "fineMappingMethod": "x",
            "confidence": "x", "l2gPredictions": "NEVER"} for i in range(3)]
    pq, files = _release(bad)
    try:
        GD.build(pq, files, G.EvidenceIndex({"G_A"}, {"EFO_1"}), log=lambda *_: None)
    except I.MissingInput as e:
        assert "CHROM_POS_REF_ALT" in str(e)
    else:
        raise AssertionError("3 of 5 lead variants malformed must stop the reader")


def test_the_dating_check_tolerates_a_handful_before_2005_and_not_more():
    d = GD.StudyDating()
    for i in range(200):
        d.add(f"S{i}", date(2012, 1, 1), "GCST")
    d.add("OLD", date(2002, 6, 1), "GCST")
    assert GD.dating_verdict(d) == [], "1 of 201 is under the 1% limit"
    for i in range(5):
        d.add(f"OLD{i}", date(2003, 1, 1), "GCST")
    assert GD.dating_verdict(d), "6 of 206 is over it"
    assert GD.dating_verdict(GD.StudyDating()), "no dated study fails"
