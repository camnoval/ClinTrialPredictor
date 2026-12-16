"""D-144 GD / D-147 (2026-12-15): GWAS support with genes assigned by DISTANCE, never L2G.

A GWAS credible set's gene is the protein-coding gene whose body is nearest its lead variant
(distance 0 inside the body; every gene tied at the least distance; none beyond MAX_DISTANCE_BP).
Its date is its study's publicationDate (partial dates to the end of their period, D-140); its
diseases are its study's diseaseIds. The rows go into genetic_support's EvidenceIndex as one more
source, GD_SOURCE, so the support (targets, disease set, the broad rule, as of registration)
is computed by exactly the code the seven sources use.

Read through allow-lists only (open_targets' lesson): credible_set's L2G-free columns, study's
dates and diseases, target's coordinates. Pure apart from the Parquet reader passed in.

The dating check, fixed before the run (D-147): GD is not good if no GWAS study carrying a
credible set has a date, or if over MAX_BEFORE_FLOOR_SHARE of the dated ones are dated before
the first GWAS (genetic_support.SOURCE_FLOORS, 2005). A paper's date is an as-of date (D-140),
so a handful before 2005 is a curation edge, not proof the date is not the paper's; undated
studies never support anything (fail closed) and are counted by project.
"""
from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from datetime import date
from typing import Iterable, Mapping, Optional

from trial_pos.services import genetic_support as G
from trial_pos.services import ot_inputs as OI
from trial_pos.services import run_inputs as I

GD_SOURCE = "gwas_distance"
CREDIBLE_SET_DATASET = "credible_set"
STUDY_DATASET = "study"
TARGET_DATASET = "target"
GWAS_STUDY_TYPE = "gwas"
PROTEIN_CODING = "protein_coding"
# Beyond this a lead variant names no gene: half a megabase covers the usual cis window.
MAX_DISTANCE_BP = 500_000
DATING_FLOOR = G.SOURCE_FLOORS[G.GWAS_SOURCE]
MAX_BEFORE_FLOOR_SHARE = 0.01
# A lead variant id that is not CHROM_POS_REF_ALT on its set's chromosome: over this share fails
# the reader (the id format is the one assumption the gene assignment rests on).
MAX_UNPARSED_VARIANT_SHARE = 0.001
BATCH_ROWS = 1 << 16

CREDIBLE_SET_FIELDS = ("chromosome", "confidence", "fineMappingMethod", "id", "leadVariantId",
                       "locusEnd", "locusStart", "studyId", "studyType")
CREDIBLE_SET_NEEDS = ("chromosome", "leadVariantId", "studyId", "studyType")
STUDY_FIELDS = ("diseaseIds", "projectId", "publicationDate", "pubmedId", "studyId", "studyType")
STUDY_NEEDS = ("diseaseIds", "publicationDate", "studyId", "studyType")
TARGET_FIELDS = ("approvedSymbol", "biotype", "genomicLocation", "id")
TARGET_NEEDS = ("biotype", "genomicLocation", "id")
DISTANCE_BANDS = ((0, "inside a gene"), (50_000, "under 50 kb"), (MAX_DISTANCE_BP, "50-500 kb"))


def parse_variant(variant_id, chromosome) -> Optional[int]:
    """'1_12345_A_G' on chromosome '1' -> 12345; anything else -> None."""
    parts = str(variant_id or "").split("_")
    if len(parts) < 4 or parts[0] != str(chromosome or ""):
        return None
    try:
        pos = int(parts[1])
    except ValueError:
        return None
    return pos if pos > 0 else None


class GeneIndex:
    """Protein-coding gene bodies per chromosome, for the nearest-gene lookup."""

    def __init__(self, rows: Iterable[Mapping]):
        per = defaultdict(list)
        self.longest = 0
        for r in rows:
            loc = r.get("genomicLocation") or {}
            if r.get("biotype") != PROTEIN_CODING or not loc.get("chromosome"):
                continue
            start, end = int(loc["start"]), int(loc["end"])
            per[str(loc["chromosome"])].append((start, end, r["id"]))
            self.longest = max(self.longest, end - start)
        self.genes = {c: sorted(v) for c, v in per.items()}
        self.starts = {c: [g[0] for g in v] for c, v in self.genes.items()}
        self.count = sum(len(v) for v in self.genes.values())

    def nearest(self, chromosome: str, pos: int, max_distance: int = MAX_DISTANCE_BP) -> tuple:
        """-> (frozenset of the nearest genes, their distance) or (frozenset(), None)."""
        genes = self.genes.get(str(chromosome))
        if not genes:
            return frozenset(), None
        starts = self.starts[str(chromosome)]
        lo = bisect.bisect_left(starts, pos - max_distance - self.longest)
        hi = bisect.bisect_right(starts, pos + max_distance)
        best, ids = None, set()
        for start, end, gid in genes[lo:hi]:
            d = 0 if start <= pos <= end else min(abs(pos - start), abs(pos - end))
            if d > max_distance:
                continue
            if best is None or d < best:
                best, ids = d, {gid}
            elif d == best:
                ids.add(gid)
        return frozenset(ids), best


class StudyDating:
    """The dating check's counts over GWAS studies that carry a credible set."""

    def __init__(self):
        self.studies = 0
        self.dated = 0
        self.before_floor = 0
        self.earliest: Optional[date] = None
        self.examples_before: list = []
        self.undated_by_project = Counter()
        self.years = Counter()

    def add(self, study_id: str, when: Optional[date], project: str) -> None:
        self.studies += 1
        if when is None:
            self.undated_by_project[project or "(none)"] += 1
            return
        self.dated += 1
        self.years[when.year] += 1
        self.earliest = when if self.earliest is None or when < self.earliest else self.earliest
        if when < DATING_FLOOR:
            self.before_floor += 1
            if len(self.examples_before) < 5:
                self.examples_before.append(f"{study_id} {when.isoformat()}")


def dating_verdict(d: StudyDating) -> list:
    if d.dated == 0:
        return ["no GWAS study carrying a credible set has a publication date"]
    if d.before_floor / d.dated > MAX_BEFORE_FLOOR_SHARE:
        return [f"{d.before_floor:,} of {d.dated:,} dated studies before "
                f"{DATING_FLOOR.isoformat()} (over {MAX_BEFORE_FLOOR_SHARE:.0%})"]
    return []


def _ids(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    return [v for v in value if v]


def build(pq, files: Mapping, ev: G.EvidenceIndex, log=print):
    """Add GD_SOURCE rows to `ev` from the pinned target and study datasets (`files`, the
    verified release) and the separately pinned credible_set paths (files[CREDIBLE_SET_DATASET]).
    -> a namespace of diagnostics: dating, the distance bands, ties, unparsed ids."""
    from types import SimpleNamespace
    for ds in (TARGET_DATASET, STUDY_DATASET, CREDIBLE_SET_DATASET):
        if ds not in files:
            raise I.MissingInput(f"no verified {ds} dataset")
    trows, tcols, trefused = OI.read_allowed(pq, files[TARGET_DATASET], TARGET_DATASET,
                                             TARGET_FIELDS, TARGET_NEEDS)
    genes = GeneIndex(trows)
    log(f"  target: {len(trows):,} rows; protein-coding genes placed {genes.count:,}; read "
        f"{tcols}; REFUSED (never read) {trefused}")
    studies = {}
    srefused = []
    for p in files[STUDY_DATASET]:
        cols, srefused = OI.allowed_columns(pq.read_schema(p).names, STUDY_FIELDS, STUDY_NEEDS,
                                            STUDY_DATASET)
        at = {c: i for i, c in enumerate(cols)}
        for batch in pq.ParquetFile(p).iter_batches(columns=cols, batch_size=BATCH_ROWS):
            col = {c: batch.column(i).to_pylist() for c, i in at.items()}
            for k in range(batch.num_rows):
                if col["studyType"][k] != GWAS_STUDY_TYPE:
                    continue
                when, _, _ = G.parse_evidence_date(col["publicationDate"][k])
                proj = col["projectId"][k] if "projectId" in col else ""
                studies[col["studyId"][k]] = (when, tuple(G.ot_form(x) for x in
                                                          _ids(col["diseaseIds"][k])), proj)
    log(f"  study: GWAS studies {len(studies):,}; REFUSED (never read) {srefused}")
    dating, seen = StudyDating(), set()
    sets = unparsed = no_gene = ties = added = 0
    bands = Counter()
    cache = {}
    crefused = []
    for p in files[CREDIBLE_SET_DATASET]:
        cols, crefused = OI.allowed_columns(pq.read_schema(p).names, CREDIBLE_SET_FIELDS,
                                            CREDIBLE_SET_NEEDS, CREDIBLE_SET_DATASET)
        at = {c: i for i, c in enumerate(cols)}
        for batch in pq.ParquetFile(p).iter_batches(columns=cols, batch_size=BATCH_ROWS):
            col = {c: batch.column(i).to_pylist() for c, i in at.items()}
            for k in range(batch.num_rows):
                if col["studyType"][k] != GWAS_STUDY_TYPE:
                    continue
                sid = col["studyId"][k]
                study = studies.get(sid)
                if study is None:
                    continue
                sets += 1
                if sid not in seen:
                    seen.add(sid)
                    dating.add(sid, study[0], study[2])
                chrom = str(col["chromosome"][k] or "")
                pos = parse_variant(col["leadVariantId"][k], chrom)
                if pos is None:
                    unparsed += 1
                    continue
                key = (chrom, pos)
                if key not in cache:
                    cache[key] = genes.nearest(chrom, pos)
                hit, dist = cache[key]
                if not hit:
                    no_gene += 1
                    continue
                ties += len(hit) > 1
                bands[next(name for lim, name in DISTANCE_BANDS if dist <= lim)] += 1
                for g in hit:
                    for d in study[1]:
                        before = ev.kept
                        ev.add(GD_SOURCE, g, d, study[0])
                        added += ev.kept - before
    log(f"  credible_set: GWAS credible sets of known studies {sets:,}; REFUSED (never read) "
        f"{crefused}")
    if sets and unparsed / sets > MAX_UNPARSED_VARIANT_SHARE:
        raise I.MissingInput(f"credible_set: {unparsed:,} of {sets:,} lead variant ids are not "
                                f"CHROM_POS_REF_ALT on their chromosome")
    return SimpleNamespace(dating=dating, sets=sets, unparsed=unparsed, no_gene=no_gene,
                           ties=ties, bands=bands, kept=added, genes=genes.count)
