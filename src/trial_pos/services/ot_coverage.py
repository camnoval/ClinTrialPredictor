"""Step 1b (D-137): the drug half of genetic support from Open Targets' mechanisms. Pure.

D-134 found DrugCentral's mechanism targets follow the outcome (it curates approved drugs).
This joins each trial's tested drugs to Open Targets' molecules and their mechanisms, so
D-134's rules can be rerun with only the drug source changed (the disease half, D-134's
MONDO name match, is unchanged):
  a DrugCentral structure    -> its ChEMBL ids (DrugCentral's identifier table)
  a UNII-created identity    -> the molecule with its InChIKey (UNII records), else the one
                                whose name or synonym is its display name
  a Purple Book identity     -> not joined (no chemical key; counted)
Every molecule joins through its PARENT (salts and forms share the parent's mechanism). A
key matching molecules of more than one parent is refused, not guessed (fail closed).
"""
from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping, Optional

from trial_pos.services.target_coverage import term_key

OT_NONE = "no tested drug resolved"
OT_UNJOINED = "not joined to Open Targets"
OT_NO_MECH = "joined, no mechanism"
OT_MECH = "a mechanism target"
OT_TIERS = (OT_NONE, OT_UNJOINED, OT_NO_MECH, OT_MECH)

JOIN_CHEMBL, JOIN_INCHIKEY, JOIN_NAME = "chembl id", "inchikey", "name"
REFUSED_AMBIGUOUS = "refused: the key names molecules of more than one parent"
NOT_FOUND = "not found"


def _labels(value) -> list:
    """A synonyms or tradeNames cell: a list of {'label': ...} or of strings, or None."""
    out = []
    for v in value or ():
        label = v.get("label") if isinstance(v, Mapping) else v
        if label:
            out.append(str(label))
    return out


def chembl_by_struct(identifier_rows: Iterable[Mapping], chembl_types: Iterable[str]) -> dict:
    """DrugCentral identifier rows -> {struct_id: frozenset of ChEMBL ids}."""
    types = set(chembl_types)
    out = {}
    for r in identifier_rows:
        if r["id_type"] in types and (r["identifier"] or "").strip():
            out.setdefault(int(r["struct_id"]), set()).add(r["identifier"].strip())
    return {k: frozenset(v) for k, v in out.items()}


def molecule_index(rows: Iterable[Mapping]) -> dict:
    """Open Targets molecule rows (allow-listed columns) -> {'parent': {id: parent id},
    'inchikey': {key: parent ids}, 'name': {name key: parent ids}}."""
    rows = list(rows)
    parent = {r["id"]: (r.get("parentId") or r["id"]) for r in rows}
    by_key, by_name = {}, {}
    for r in rows:
        p = parent[r["id"]]
        if r.get("inchiKey"):
            by_key.setdefault(r["inchiKey"].strip().upper(), set()).add(p)
        for n in [r.get("name") or ""] + _labels(r.get("synonyms")) + _labels(r.get("tradeNames")):
            k = term_key(n)
            if k:
                by_name.setdefault(k, set()).add(p)
    return {"parent": parent, "inchikey": by_key, "name": by_name}


def mechanism_index(rows: Iterable[Mapping], parent: Mapping, curations: Iterable[str]) -> dict:
    """Mechanism rows -> {parent molecule id: frozenset of target ids}, keeping only rows whose
    curation is in `curations`. A mechanism names molecules by chemblIds; each maps to its
    parent. An unexpected curation value raises (fail closed)."""
    from trial_pos.services.open_targets import CURATION_ELECTRONIC, CURATION_MANUAL
    keep = set(curations)
    out = {}
    for r in rows:
        cur = r.get("curation")
        if cur not in (CURATION_MANUAL, CURATION_ELECTRONIC):
            raise ValueError(f"mechanism curation {cur!r}; expected manual or electronic")
        if cur not in keep:
            continue
        targets = {t for t in (r.get("targets") or ()) if t}
        for m in r.get("chemblIds") or ():
            out.setdefault(parent.get(m, m), set()).update(targets)
    return {k: frozenset(v) for k, v in out.items() if v}


def _one_parent(found: Optional[set]):
    if not found:
        return None, NOT_FOUND
    if len(found) > 1:
        return None, REFUSED_AMBIGUOUS
    return next(iter(found)), ""


def resolve_drug(drug: int, by_struct: Mapping, created: Mapping, unii_key: Mapping,
                 unii_name: Mapping, mol: Mapping) -> tuple:
    """One tested drug -> (frozenset of parent molecule ids, how or the reason none)."""
    if drug > 0:
        ids = by_struct.get(drug)
        if not ids:
            return frozenset(), NOT_FOUND
        return frozenset(mol["parent"].get(i, i) for i in ids), JOIN_CHEMBL
    unii = created.get(drug)
    if unii is None:
        return frozenset(), NOT_FOUND                      # a Purple Book identity
    key = unii_key.get(unii)
    if key:
        p, why = _one_parent(mol["inchikey"].get(key.strip().upper()))
        if p is not None:
            return frozenset({p}), JOIN_INCHIKEY
        if why == REFUSED_AMBIGUOUS:
            return frozenset(), why
    p, why = _one_parent(mol["name"].get(term_key(unii_name.get(unii, ""))))
    return (frozenset({p}), JOIN_NAME) if p is not None else (frozenset(), why)


def trial_tier(drugs: Iterable[int], resolve, mech: Mapping) -> tuple:
    """A trial's tested drugs -> (OT_TIERS member, mechanism targets, Counter of how each drug
    joined). The best tier over its drugs; `resolve(drug)` is resolve_drug bound."""
    drugs = tuple(drugs)
    how = Counter()
    if not drugs:
        return OT_NONE, frozenset(), how
    parents = set()
    for d in drugs:
        ps, h = resolve(d)
        how[h] += 1
        parents |= ps
    if not parents:
        return OT_UNJOINED, frozenset(), how
    targets = frozenset().union(*(mech.get(p, frozenset()) for p in parents))
    return (OT_MECH if targets else OT_NO_MECH), targets, how
