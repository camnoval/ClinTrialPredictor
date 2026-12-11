"""Part 3 item 4, genetic support, step 0 (D-132, D-134): how many labelled trials COULD
carry a genetic-support value, from files already on disk. Pure.

Genetic support is a property of a (drug target, disease) pair (Minikel et al., Nature 2024).
A trial can carry a value only when BOTH halves exist:
  drug     a tested drug has a known HUMAN target. DrugCentral's act_table_full (the release
           pinned in data_sources.json) marks the mechanism-of-action target with moa = 1;
           its other rows are measured bioactivity, often off-target.
  disease  a MeSH condition term of the trial maps to a disease id the genetic sources use.
           On disk: MONDO names and exact synonyms (data/ontology/mondo_xref.csv). MeSH
           descriptor ids are NOT on disk (AACT keeps term names), so a name match is a
           LOWER bound on this bridge.
Nothing here reads genetic evidence: that is the download this probe decides on.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable, Mapping, Optional

from trial_pos.services import training_design as D
from trial_pos.services.drug_resolution import DRUG_SEP
from trial_pos.services.temporal_split import SIDE_STRADDLER, SIDE_TEST, SIDE_TRAIN

ACT_TABLE = "act_table_full"
ACT_COLUMNS_NEEDED = ("struct_id", "accession", "organism", "moa")
HUMAN_ORGANISM = "Homo sapiens"
ACCESSION_SEP = "|"                 # a complex lists every component's UniProt accession
MOA_TRUE, MOA_FALSE = ("1",), ("0", "", None)
MONDO_SYNONYM_SEP = "|"

# Drug half, worst to best; a trial takes the best tier over its tested drugs.
DRUG_NONE = "no tested drug resolved"
DRUG_UNII_ONLY = "only created identities (UNII or Purple Book; not in DrugCentral)"
DRUG_NO_TARGET = "in DrugCentral, no human target"
DRUG_HUMAN_TARGET = "human target, none marked mechanism"
DRUG_MOA_TARGET = "human mechanism-of-action target"
DRUG_TIERS = (DRUG_NONE, DRUG_UNII_ONLY, DRUG_NO_TARGET, DRUG_HUMAN_TARGET, DRUG_MOA_TARGET)

# Disease half, worst to best.
DISEASE_NO_TERMS = "no MeSH condition term"
DISEASE_UNMAPPED = "terms, none matched to MONDO"
DISEASE_REORDERED = "matched only after un-inverting MeSH's name"
DISEASE_EXACT = "a term matched a MONDO name or synonym"
DISEASE_TIERS = (DISEASE_NO_TERMS, DISEASE_UNMAPPED, DISEASE_REORDERED, DISEASE_EXACT)
DISEASE_MAPPED = (DISEASE_REORDERED, DISEASE_EXACT)

# Mechanism targets per candidate trial: one target gives a clean pair; many dilute it.
TARGET_COUNT_BUCKETS = ((1, 1, "1"), (2, 3, "2-3"), (4, None, "4+"))

# ---- the rules fixed before the run (D-134) --------------------------------------------------
# Ceiling: Minikel et al. find genetic support for a minority of target-indication pairs even
# among launched drugs, so the supported trials are a fraction of the candidates. Below a
# third of a target's training trials, supported trials would be a few percent of it: too few
# for the training-side looks to resolve (D-81 RESULT: they see effects of about a
# thousandth of Brier and up).
CEILING_MIN_SHARE = 1 / 3
# Outcome-following coverage: DrugCentral curates approved drugs most fully. A gap this
# large, either way, in mechanism-target coverage between label 1 and label 0 means the
# annotation follows the outcome, so it may not be used as a feature, nor its absence.
LABEL_GAP_MAX = 0.10
VERDICT_PASS = "passes"


def moa_flag(value) -> bool:
    """act_table_full.moa -> bool. Anything but 1, 0 or NULL raises (fail closed)."""
    if value in MOA_TRUE:
        return True
    if value in MOA_FALSE:
        return False
    raise ValueError(f"act_table_full.moa holds {value!r}; expected 1, 0 or NULL")


def target_index(rows: Iterable[Mapping]) -> tuple:
    """act_table_full rows -> ({struct_id: (human accessions, human MoA accessions)}, audit).

    Only human rows count. A human row without an accession is counted in the audit and
    skipped: nothing downstream (Open Targets keys genes) could use it."""
    human, moa = {}, {}
    audit = Counter()
    for r in rows:
        audit["rows"] += 1
        sid = int(r["struct_id"])           # a non-integer id raises: fail closed
        is_moa = moa_flag(r["moa"])
        if (r["organism"] or "") != HUMAN_ORGANISM:
            audit["non-human rows"] += 1
            continue
        acc = frozenset(a.strip() for a in (r["accession"] or "").split(ACCESSION_SEP)
                        if a.strip())
        if not acc:
            audit["human rows without an accession"] += 1
            continue
        human.setdefault(sid, set()).update(acc)
        if is_moa:
            audit["human mechanism rows"] += 1
            moa.setdefault(sid, set()).update(acc)
    index = {s: (frozenset(a), frozenset(moa.get(s, ()))) for s, a in human.items()}
    audit["structures with a human target"] = len(index)
    audit["structures with a human mechanism target"] = sum(1 for _, m in index.values() if m)
    return index, audit


def drug_ids(cell: Optional[str]) -> tuple:
    """A resolution file's drugs cell -> struct ids, ascending. Positive ids are DrugCentral
    structures; negative ids are identities created by the UNII run (D-98) or from the Purple
    Book (D-46), with no DrugCentral record."""
    return tuple(sorted(int(x) for x in (cell or "").split(DRUG_SEP) if x.strip()))


def drug_tier(drugs: Iterable[int], index: Mapping) -> tuple:
    """-> (DRUG_TIERS member, the mechanism accessions of the drugs at that tier)."""
    drugs = tuple(drugs)
    if not drugs:
        return DRUG_NONE, frozenset()
    if all(d < 0 for d in drugs):
        return DRUG_UNII_ONLY, frozenset()
    moa = frozenset().union(*(index[d][1] for d in drugs if d in index))
    if moa:
        return DRUG_MOA_TARGET, moa
    if any(d in index for d in drugs):
        return DRUG_HUMAN_TARGET, frozenset()
    return DRUG_NO_TARGET, frozenset()


_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def _squash(text: str) -> str:
    return _NON_ALNUM.sub(" ", text.casefold()).strip()


def term_key(term: str) -> str:
    """A disease name as written -> its match key: case folded, punctuation to spaces."""
    return _squash(term)


def uninverted_key(term: str) -> str:
    """MeSH inverts its headings ('Leukemia, Myeloid, Acute'); MONDO writes them in natural
    order ('acute myeloid leukemia'). -> the key of the comma parts in reverse order."""
    parts = [p for p in (term or "").split(",") if p.strip()]
    return _squash(" ".join(reversed(parts)))


def mondo_index(rows: Iterable[Mapping]) -> tuple:
    """mondo_xref rows -> (exact, reordered): {key: MONDO ids}. `exact` keys every name and
    exact synonym as written; `reordered` adds each one's un-inverted key."""
    exact, reordered = {}, {}
    for r in rows:
        mid = r["mondo_id"]
        names = [r["name"] or ""] + (r["exact_synonyms"] or "").split(MONDO_SYNONYM_SEP)
        for n in names:
            if not n.strip():
                continue
            k = term_key(n)
            exact.setdefault(k, set()).add(mid)
            reordered.setdefault(k, set()).add(mid)
            reordered.setdefault(uninverted_key(n), set()).add(mid)
    freeze = lambda d: {k: frozenset(v) for k, v in d.items() if k}  # noqa: E731
    return freeze(exact), freeze(reordered)


def disease_tier(terms: Iterable[str], exact: Mapping, reordered: Mapping) -> str:
    terms = [t for t in terms if (t or "").strip()]
    if not terms:
        return DISEASE_NO_TERMS
    if any(term_key(t) in exact for t in terms):
        return DISEASE_EXACT
    if any(term_key(t) in reordered or uninverted_key(t) in reordered for t in terms):
        return DISEASE_REORDERED
    return DISEASE_UNMAPPED


def is_candidate(drug: str, disease: str) -> bool:
    """Both halves exist: the trial could carry a genetic-support value."""
    return drug == DRUG_MOA_TARGET and disease in DISEASE_MAPPED


def target_count_bucket(n: int) -> str:
    for lo, hi, name in TARGET_COUNT_BUCKETS:
        if n >= lo and (hi is None or n <= hi):
            return name
    raise ValueError(f"a candidate has {n} mechanism targets; expected 1 or more")


def share(ids: Iterable, flag) -> tuple:
    """-> (n, n flagged) over ids."""
    ids = list(ids)
    return len(ids), sum(1 for n in ids if flag(n))


def share_by_label(ids: Iterable, label: Mapping, flag) -> dict:
    """{0: (n, n flagged), 1: (n, n flagged)} over ids that carry a label."""
    out = {0: [0, 0], 1: [0, 0]}
    for n in ids:
        if n in label:
            b = out[int(label[n])]
            b[0] += 1
            b[1] += int(bool(flag(n)))
    return {k: tuple(v) for k, v in out.items()}


def _frac(nk) -> Optional[float]:
    n, k = nk
    return k / n if n else None


def swing(shares: Mapping) -> Optional[float]:
    """max - min over the eras that have trials; None with fewer than two."""
    vals = [v for v in (_frac(nk) for nk in shares.values()) if v is not None]
    return max(vals) - min(vals) if len(vals) >= 2 else None


def verdict(train: tuple, by_label: Mapping, era_swing: Optional[float],
            max_swing: float) -> list:
    """D-134's rules for one target -> the reasons it fails (empty = passes). `train` is
    (n, candidates) on the training side; `by_label` share_by_label of the mechanism-target
    flag there; `era_swing` the candidate share's swing across readout eras."""
    why = []
    s = _frac(train)
    if s is None:
        return ["no training-side trials"]
    if s < CEILING_MIN_SHARE:
        why.append(f"ceiling: {s:.1%} of training trials are candidates, under "
                   f"{CEILING_MIN_SHARE:.1%}")
    p1, p0 = _frac(by_label.get(1, (0, 0))), _frac(by_label.get(0, (0, 0)))
    if p1 is not None and p0 is not None and abs(p1 - p0) > LABEL_GAP_MAX:
        why.append(f"outcome-following: mechanism targets on {p1:.1%} of label-1 trials, "
                   f"{p0:.1%} of label-0 (gap over {LABEL_GAP_MAX:.0%})")
    if era_swing is not None and era_swing >= max_swing:
        why.append(f"era drift: candidate share swings {era_swing:.2f} across readout eras "
                   f"(D-127's limit {max_swing:.2f})")
    return why


SIDE_OTHER = "other"               # undeterminable, and advancement's before-left-cut
SIDES_SHOWN = (SIDE_TRAIN, SIDE_TEST, SIDE_STRADDLER, SIDE_OTHER)


def side_of(target: str, data, nct: str) -> str:
    """A labelled trial's side under the decided split (training_design.split_side_for);
    anything but train, test or straddler is SIDE_OTHER. `data` is run_inputs.Labelled."""
    if nct not in data.start:
        return SIDE_OTHER
    s = D.split_side_for(target, data.readout[nct], *data.start[nct])[0]
    return s if s in (SIDE_TRAIN, SIDE_TEST, SIDE_STRADDLER) else SIDE_OTHER
