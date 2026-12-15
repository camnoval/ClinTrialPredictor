"""Genetic support, step 2 (D-138, D-140): the as-of feature for endpoint met. Pure.

A trial is SUPPORTED when a tested drug's MANUAL mechanism target (open_targets.
ALLOWED_CURATIONS) has germline genetic evidence from a HEADLINE source for a disease in the
trial's set, dated strictly before the trial's registration (studies.study_first_submitted_date,
the same half-open rule as the history features). NOT SUPPORTED: a candidate (a mechanism
target, a disease set, a registration date) without such evidence. UNKNOWN otherwise:
missing is never a value.

Three parts, each with its rules fixed before the run (D-140):
  2a  the dating audit: per source, whether evidenceDate is an as-of date at all;
  2b  the disease bridge: the trial's MONDO match (D-134, unchanged) -> Open Targets disease
      ids -> their descendants, except broad nodes (therapeutic areas and anything above
      them), which count only for evidence on themselves;
  2c  the support itself, with today's knowledge beside it as a diagnostic only.

GWAS credible sets are NEVER a headline source (D-140): Open Targets 26.12 retrained its
locus-to-gene model on a gold standard rebuilt from approved and clinical-stage drug targets
(the 26.12 release post), so which gene a locus points to follows the outcome and is dated
2026, whatever the study's date. Printed beside the headline as a diagnostic; a GWAS
feature with genes assigned by distance is step 2d, its own pin.
"""
from __future__ import annotations

import calendar
import re
from collections import Counter
from datetime import date, datetime
from functools import lru_cache
from typing import Iterable, Mapping, NamedTuple, Optional

from trial_pos.services import open_targets as O
from trial_pos.services.target_coverage import term_key, uninverted_key

GWAS_SOURCE = "gwas_credible_sets"
CLINVAR_SOURCE = "eva"
# The eight germline sources the headline may use, in open_targets' order (D-140).
HEADLINE_SOURCES = tuple(s for s in O.GENETIC_SOURCES if s != GWAS_SOURCE)
DIAGNOSTIC_SOURCES = (GWAS_SOURCE,)

# ---- 2a: the dating audit (rule (a), D-138 as scoped by D-140) -------------------------------
# A source whose evidenceDate is the database's OWN date (a submission or a curation) cannot
# date anything before the database existed: ClinVar took submissions from 2012, ClinGen
# began in 2013, the first GWAS was published in 2005. Paper-dated sources (gene2phenotype,
# orphanet, uniprot, genomics_england, gene_burden) carry the paper's date: the finding was
# public from then, so they have no floor. A source that fails is dropped; the step goes on.
SOURCE_FLOORS = {CLINVAR_SOURCE: date(2012, 1, 1), "clingen": date(2013, 1, 1),
                 GWAS_SOURCE: date(2005, 1, 1)}
# Where both dates exist, an evidenceDate BEFORE the publicationDate means evidenceDate is
# not the first public appearance. More than this share of such rows fails the source.
MAX_EVIDENCE_BEFORE_PUBLICATION = 0.01

# ---- 2b: the bridge's rule --------------------------------------------------------------------
# Step 1b's training-side candidates all had a MONDO match; the bridge must carry at least
# this share of them to an Open Targets disease id, or it loses what step 0 found.
MIN_BRIDGED_CANDIDATES = 0.90

# ---- 2c: the support's rules ------------------------------------------------------------------
# (b) of D-138: fewer supported training trials than this and the training-side looks cannot
# resolve the feature (D-81 RESULT). (c) is era_probe.ERA_SWING_MAX, applied by the caller.
MIN_SUPPORTED_TRAINING = 100

# Allow-lists, fail closed (D-137's pattern): only these columns are ever read.
EVIDENCE_FIELDS = ("datasourceId", "diseaseId", "evidenceDate", "publicationDate", "targetId")
EVIDENCE_NEEDS = ("diseaseId", "evidenceDate", "targetId")
DISEASE_FIELDS = ("descendants", "id", "name", "therapeuticAreas")
DISEASE_NEEDS = ("descendants", "id", "therapeuticAreas")

SUPPORTED, NOT_SUPPORTED, UNKNOWN = "supported", "not supported", "unknown"
STATUSES = (SUPPORTED, NOT_SUPPORTED, UNKNOWN)
# Why a trial is UNKNOWN, in the order checked.
UNKNOWN_NO_TARGET = "no manual mechanism target"
UNKNOWN_NO_DISEASE = "no Open Targets disease"
UNKNOWN_NO_REGISTRATION = "no registration date"
UNKNOWN_REASONS = (UNKNOWN_NO_TARGET, UNKNOWN_NO_DISEASE, UNKNOWN_NO_REGISTRATION)

PRECISION_DAY, PRECISION_MONTH, PRECISION_YEAR = "day", "month", "year"
_DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")
_ID_SEP = "|"


# ---- dates ------------------------------------------------------------------------------------
def parse_evidence_date(value) -> tuple:
    """An evidence date cell -> (date or None, precision or None, unparseable: bool).

    A partial date is resolved to the LAST day of its period: the as-of rule asks whether the
    evidence was public before registration, and the end of the stated period is the latest
    it could have appeared (never early). Empty -> (None, None, False); text that is not an
    ISO date -> (None, None, True), counted by the caller and treated as undated."""
    if value is None:
        return None, None, False
    if isinstance(value, datetime):
        return value.date(), PRECISION_DAY, False
    if isinstance(value, date):
        return value, PRECISION_DAY, False
    text = str(value).strip()
    if not text:
        return None, None, False
    m = _DATE.match(text)
    if not m:
        return None, None, True
    y, mo, d = int(m.group(1)), m.group(2), m.group(3)
    try:
        if d is not None:
            return date(y, int(mo), int(d)), PRECISION_DAY, False
        if mo is not None:
            return date(y, int(mo), calendar.monthrange(y, int(mo))[1]), PRECISION_MONTH, False
        return date(y, 12, 31), PRECISION_YEAR, False
    except ValueError:
        return None, None, True


# Evidence dates repeat heavily (millions of rows, a few thousand distinct values).
_PARSE_CACHE_SIZE = 1 << 16
_parse_cached = lru_cache(maxsize=_PARSE_CACHE_SIZE)(parse_evidence_date)


class SourceDating:
    """Step 2a's counts for one genetic source, accumulated row by row."""

    def __init__(self, source: str):
        self.source = source
        self.rows = 0
        self.dated = 0
        self.unparseable = 0
        self.precision = Counter()
        self.earliest: Optional[date] = None
        self.latest: Optional[date] = None
        self.years = Counter()
        self.both = 0
        self.evidence_first = 0
        self.before_floor = 0
        self.examples_unparseable: list = []

    def add(self, evidence_value, publication_value) -> Optional[date]:
        """Count one row; -> its as-of date (None when undated)."""
        self.rows += 1
        ev, prec, bad = _parse_cached(evidence_value)
        if bad:
            self.unparseable += 1
            if len(self.examples_unparseable) < 3:
                self.examples_unparseable.append(str(evidence_value))
        if ev is None:
            return None
        self.dated += 1
        self.precision[prec] += 1
        self.years[ev.year] += 1
        self.earliest = ev if self.earliest is None or ev < self.earliest else self.earliest
        self.latest = ev if self.latest is None or ev > self.latest else self.latest
        floor = SOURCE_FLOORS.get(self.source)
        if floor is not None and ev < floor:
            self.before_floor += 1
        pub, _, _ = _parse_cached(publication_value)
        if pub is not None:
            self.both += 1
            if ev < pub:
                self.evidence_first += 1
        return ev


def verdict_2a(d: SourceDating) -> list:
    """Rule (a) for one source -> reasons it fails (empty = its dates are as-of dates)."""
    why = []
    if d.rows == 0:
        return ["no evidence rows"]
    if d.dated == 0:
        why.append("no row carries an evidence date")
    floor = SOURCE_FLOORS.get(d.source)
    if floor is not None and d.earliest is not None and d.earliest < floor:
        why.append(f"earliest evidenceDate {d.earliest.isoformat()} is before the source existed "
                   f"({floor.isoformat()}): {d.before_floor:,} rows")
    if d.both and d.evidence_first / d.both > MAX_EVIDENCE_BEFORE_PUBLICATION:
        why.append(f"evidenceDate before publicationDate on {d.evidence_first:,} of {d.both:,} "
                   f"rows with both (over {MAX_EVIDENCE_BEFORE_PUBLICATION:.0%})")
    return why


def headline_after_2a(failed: Iterable[str]) -> tuple:
    """The headline sources left once the sources failing 2a are dropped."""
    failed = set(failed)
    return tuple(s for s in HEADLINE_SOURCES if s not in failed)


# ---- 2b: the disease bridge -------------------------------------------------------------------
def ot_form(curie: str) -> str:
    """'MONDO:0005148' -> 'MONDO_0005148' (Open Targets writes ids with an underscore)."""
    return (curie or "").strip().replace(":", "_", 1)


def trial_mondo_ids(terms: Iterable[str], exact: Mapping, reordered: Mapping) -> frozenset:
    """A trial's MeSH terms -> MONDO ids by D-134's match: per term, its exact key, else its
    key or un-inverted key among the reordered ones. Non-empty exactly when target_coverage.
    disease_tier calls the trial mapped."""
    out = set()
    for t in terms:
        if not (t or "").strip():
            continue
        k = term_key(t)
        found = exact.get(k) or reordered.get(k) or reordered.get(uninverted_key(t))
        if found:
            out |= found
    return frozenset(out)


def efo_xrefs(rows: Iterable[Mapping]) -> dict:
    """mondo_xref rows -> {MONDO id: EFO ids}, both in Open Targets' form."""
    out = {}
    for r in rows:
        efo = [ot_form(x) for x in (r.get("efo") or "").split(_ID_SEP) if x.strip()]
        if efo:
            out[ot_form(r["mondo_id"])] = frozenset(efo)
    return out


class DiseaseIndex(NamedTuple):
    ids: frozenset                  # every disease id in the pinned index
    descendants: Mapping            # id -> frozenset of descendant ids
    broad: frozenset                # therapeutic areas and every node above one


def disease_index(rows: Iterable[Mapping]) -> DiseaseIndex:
    """Open Targets disease rows (allow-listed) -> DiseaseIndex. A therapeutic area, or any
    node with one among its descendants, is BROAD: support for it comes only from evidence on
    the node itself, or a trial matched to 'disease' or 'neoplasm' would be supported by any
    genetic link of its target to anything (D-140)."""
    rows = list(rows)
    ids, desc, areas = set(), {}, set()
    for r in rows:
        i = r["id"]
        if i in ids:
            raise ValueError(f"disease id {i!r} appears twice in the index")
        ids.add(i)
        desc[i] = frozenset(d for d in (r.get("descendants") or ()) if d)
        areas |= {a for a in (r.get("therapeuticAreas") or ()) if a}
    broad = {i for i in ids if i in areas or desc[i] & areas}
    return DiseaseIndex(frozenset(ids), desc, frozenset(broad))


def bridge(mondo_ids: Iterable[str], efo: Mapping, index: DiseaseIndex) -> tuple:
    """A trial's MONDO ids -> (Open Targets ids, MONDO ids that reached none). Each MONDO id
    is used as itself when the index holds it, else through its EFO cross-references."""
    out, missing = set(), set()
    for m in sorted(mondo_ids):
        own = ot_form(m)
        if own in index.ids:
            out.add(own)
            continue
        via = {e for e in efo.get(own, ()) if e in index.ids}
        if via:
            out |= via
        else:
            missing.add(m)
    return frozenset(out), frozenset(missing)


def disease_set(ot_ids: Iterable[str], index: DiseaseIndex) -> frozenset:
    """The diseases whose evidence counts for the trial: each id, and the descendants of each
    id that is not broad."""
    out = set()
    for i in ot_ids:
        out.add(i)
        if i not in index.broad:
            out |= index.descendants.get(i, frozenset())
    return frozenset(out)


def verdict_2b(candidates: int, bridged: int) -> list:
    if not candidates:
        return ["no training-side candidates to bridge"]
    if bridged / candidates < MIN_BRIDGED_CANDIDATES:
        return [f"bridge: {bridged:,} of {candidates:,} training candidates reach an Open "
                f"Targets disease ({bridged / candidates:.1%}, under "
                f"{MIN_BRIDGED_CANDIDATES:.0%})"]
    return []


# ---- 2c: the evidence index and the support -----------------------------------------------------
UNDATED = None


class EvidenceIndex:
    """{target: {disease: {source: earliest as-of date, or UNDATED when only undated rows}}},
    kept only for the targets and diseases the trials need."""

    def __init__(self, targets: Iterable[str], diseases: Iterable[str]):
        self._targets = frozenset(targets)
        self._diseases = frozenset(diseases)
        self.by_target: dict = {}
        self.kept = 0

    def wants(self, target, disease) -> bool:
        return target in self._targets and disease in self._diseases

    def add(self, source: str, target: str, disease: str, when: Optional[date]) -> None:
        if not self.wants(target, disease):
            return
        self.kept += 1
        cell = self.by_target.setdefault(target, {}).setdefault(disease, {})
        if source not in cell:
            cell[source] = when
        elif when is not None and (cell[source] is None or when < cell[source]):
            cell[source] = when


class Support(NamedTuple):
    status: str                      # STATUSES member
    reason: str                      # an UNKNOWN_REASONS member when UNKNOWN, else ""
    sources: frozenset               # the sources that supported it
    direct: bool                     # some supporting evidence is on a matched id itself


def support(targets: Iterable[str], diseases: frozenset, direct_ids: frozenset,
            registration: Optional[date], ev: EvidenceIndex, sources: Iterable[str],
            as_of: bool = True) -> Support:
    """One trial -> Support. as_of: evidence dated strictly before registration; otherwise
    today's knowledge (any row, dated or not): a diagnostic, never served."""
    targets = sorted(set(targets))
    if not targets:
        return Support(UNKNOWN, UNKNOWN_NO_TARGET, frozenset(), False)
    if not diseases:
        return Support(UNKNOWN, UNKNOWN_NO_DISEASE, frozenset(), False)
    if as_of and registration is None:
        return Support(UNKNOWN, UNKNOWN_NO_REGISTRATION, frozenset(), False)
    keep = set(sources)
    hit, direct = set(), False
    for t in targets:
        by_disease = ev.by_target.get(t)
        if not by_disease:
            continue
        small, large = (by_disease, diseases) if len(by_disease) <= len(diseases) else (
            diseases, by_disease)
        for d in small:                  # order-free: the result is a set and an OR
            if d not in large:
                continue
            for s, when in by_disease[d].items():
                if s not in keep:
                    continue
                if as_of and (when is UNDATED or not when < registration):
                    continue
                hit.add(s)
                direct = direct or d in direct_ids
    if hit:
        return Support(SUPPORTED, "", frozenset(hit), direct)
    return Support(NOT_SUPPORTED, "", frozenset(), False)


def verdict_2c(supported_training: int, era_swing: Optional[float], max_swing: float) -> list:
    """Rules (b) and (c) of D-138 -> reasons it is not good (empty = go to step 3)."""
    why = []
    if supported_training < MIN_SUPPORTED_TRAINING:
        why.append(f"(b) {supported_training:,} supported training trials, under "
                   f"{MIN_SUPPORTED_TRAINING}")
    if era_swing is not None and era_swing >= max_swing:
        why.append(f"(c) the supported share swings {era_swing:.2f} across readout eras "
                   f"(limit {max_swing:.2f})")
    return why


# ---- step 3: the direct test on the training side (D-143; rules fixed before the run) ---------
# Three variants of endpoint met's served features, fitted on the same trials:
#   V0  the served features;
#   V1  V0 + genetic_support: "1" supported, "0" a candidate without support, "" unknown;
#   VC  V0 + genetic_candidate: "0" for every candidate, "" unknown: the SAME missingness as V1
#       with no genetic information, so V1 - VC is what genetics adds beyond coverage.
FEATURE_NAME = "genetic_support"
CONTROL_NAME = "genetic_candidate"
V0, V1, VC = "V0 served", "V1 + genetic support", "VC + candidate only"
VARIANTS = (V0, V1, VC)
# (d) of D-138: a feature on 3% of trials moves the mean prediction by well under 0.005 even
# with a 12-point effect; a larger shift means it is moving calibration (an era proxy).
MAX_MEAN_SHIFT = 0.01
LOOKS = ("valid", "early")


def feature_value(s: Support) -> str:
    return {SUPPORTED: "1", NOT_SUPPORTED: "0"}.get(s.status, "")


def control_value(s: Support) -> str:
    return "" if s.status == UNKNOWN else "0"


def step3_verdict(brier: Mapping, mean_pred: Mapping, families: Iterable[str]) -> tuple:
    """brier: {(family, variant): {look: Brier}}; mean_pred: {(family, variant, look): mean}.
    -> (adopted: bool, reasons it is not). ADOPTED only if V1 beats V0 AND beats VC on BOTH
    looks in BOTH families, and V1's mean prediction stays within MAX_MEAN_SHIFT of V0's on
    every look and family. Adoption makes it a candidate for a later, separately logged
    test-side attempt; nothing here is served."""
    why = []
    for f in families:
        for other, what in ((V0, "the served features"), (VC, "the candidate-only control")):
            for look in LOOKS:
                b1, b0 = brier[(f, V1)][look], brier[(f, other)][look]
                if not b1 < b0:
                    why.append(f"{f}, {look}: V1 {b1:.4f} does not beat {what} {b0:.4f}")
        for look in LOOKS:
            d = mean_pred[(f, V1, look)] - mean_pred[(f, V0, look)]
            if abs(d) > MAX_MEAN_SHIFT:
                why.append(f"{f}, {look}: V1 moves the mean prediction by {d:+.4f} "
                           f"(limit {MAX_MEAN_SHIFT})")
    return (not why), why


# ---- step 3b: the targeted adjustment (D-145; rules fixed before the run) ----------------------
# The served model is untouched; only SUPPORTED trials' predictions move, by one logit shift
# learned from out-of-fold predictions (D-80's sponsor-grouped folds) and shrunk toward 0 by
# its own uncertainty. Every other trial's prediction is identical by construction.
Z95 = 1.959964


def shrunk_shift(raw: float, lo: float, hi: float) -> float:
    """Positive-part shrinkage toward 0: raw * max(0, 1 - se^2 / raw^2), se from the 95%
    interval. Never larger in size than raw, never of the other sign (the cap)."""
    if raw == 0 or any(map(lambda x: x != x, (raw, lo, hi))):     # NaN-safe
        return 0.0
    se = (hi - lo) / (2 * Z95)
    return raw * max(0.0, 1.0 - (se * se) / (raw * raw))


def adjust(p, supported, shift: float):
    """p with `shift` (logit) applied where supported is True; every other value unchanged."""
    import numpy as np
    from trial_pos.services.recalibration import apply_shift
    p = np.asarray(p, float).copy()
    m = np.asarray(supported, bool)
    if m.any():
        p[m] = apply_shift(p[m], shift)
    return p


class LookAdjustment(NamedTuple):
    look: str
    shift: float              # shrunk, from that look's own fitting pool
    n: int                    # supported scored trials
    observed: float
    before: float             # mean prediction on them, unshifted
    after: float              # shifted
    brier_before: float
    brier_after: float


def adjustment_verdict(full_interval: tuple, looks: Iterable[LookAdjustment]) -> tuple:
    """-> (adopted, reasons it is not). ADOPTED only if (a) the out-of-fold under-prediction of
    supported training trials has a 95% interval wholly above 0; on EACH look (b) the shrunk
    shift lowers the supported scored trials' Brier and (d) leaves them not over-predicted
    (mean after <= observed); and (c) both looks' shifts are positive."""
    why = []
    lo, hi = full_interval
    if not lo > 0:
        why.append(f"(a) out-of-fold shift interval [{lo:+.3f}, {hi:+.3f}] is not wholly above 0")
    looks = list(looks)
    for a in looks:
        if not a.shift > 0:
            why.append(f"(c) {a.look}: shift {a.shift:+.3f} is not positive")
        if not a.brier_after < a.brier_before:
            why.append(f"(b) {a.look}: supported trials' Brier {a.brier_after:.4f} does not beat "
                       f"{a.brier_before:.4f}")
        if a.after > a.observed:
            why.append(f"(d) {a.look}: supported trials over-predicted after the shift "
                       f"({a.after:.3f} against {a.observed:.3f} observed)")
    if not looks:
        why.append("no look to judge")
    return (not why), why

