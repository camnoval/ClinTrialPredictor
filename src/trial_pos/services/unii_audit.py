"""D-104 (pre-registered 2026-11-16): how many resolutions and market labels three candidate
guards against false UNII matches would touch. Pure; `audit/size_unii_matches.py` reads and
prints. Nothing here chooses a guard.

The three mechanisms seen in the owner's first UNII run (D-101's output, 2026-11-16):
  R1 a SHORT UNII name: 'IVA' (a common name of a yarrow flower), 'S-1', 'M2', 'D1', 'R21',
     'C-11', 'ISIS'. UNII writes every name in capitals, so D-20's capitalised limit applies to
     all of them, and digits count, because codes are what these are;
  R2 a match through a WEAK name type only: a common, brand, systematic or undocumented name
     ('select' and 'rugby' are pesticide brands), never the display name, an official name or
     a research code;
  R3 a new identity with no INN, USAN, official name or code (D-98's 'other' class): target
     proteins ('PROGRAMMED CELL DEATH PROTEIN 1', 'NEPRILYSIN'), plants, cells, vehicles.
R1 and R2 concern a UNII name, so they apply to any identity reached through one; R3 concerns
a new identity only.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Iterable, NamedTuple

from trial_pos.services.drug_dictionary import (
    LINK_STRONG_TYPES, UNII_DISPLAY, UNII_KIND_CREATED, UNII_KIND_NAME, UNII_SHORT_NAME_MAX,
)
from trial_pos.services.drug_names import compact, key
from trial_pos.services.drug_resolution import KEY_SEP
from trial_pos.services.unii import NAME_CLASSES, NAME_CODE, NAME_OFFICIAL

DISPLAY = UNII_DISPLAY                    # the record's display name, typed as the dictionary does
SHORT_KEY_MAX = UNII_SHORT_NAME_MAX       # D-105 adopted R1 for new identities at this limit
STRONG_NAME_TYPES = (DISPLAY, NAME_OFFICIAL, NAME_CODE)
CLASS_OTHER = NAME_CLASSES[-1]            # unii.name_class's 'other'
EXACT, COMPACT = "exact", "compact"
RULE_SHORT = "R1 short UNII name"
RULE_WEAK = "R2 weak name type only"
RULE_SCOPE = "R3 new identity without INN, USAN, official name or code"
RULES = (RULE_SHORT, RULE_WEAK, RULE_SCOPE)


class UniiName(NamedTuple):
    unii: str
    name: str
    kind: str                 # DISPLAY or a Names-file type
    identity_kind: str        # drug_dictionary.UNII_KINDS
    name_class: str           # unii.NAME_CLASSES
    drugs: frozenset


class UniiMatch(NamedTuple):
    component: str            # the matched key of one component
    names: tuple              # the UniiName entries that give it


def name_index(identities: Iterable[dict], names: dict, drug_sep: str) -> dict:
    """{EXACT | COMPACT: {key: tuple of UniiName}} over every UNII given an identity.
    `identities`: rows of unii_identities.csv; `names`: unii.UniiData.names."""
    out = {EXACT: defaultdict(list), COMPACT: defaultdict(list)}
    for r in identities:
        drugs = frozenset(int(x) for x in r["drugs"].split(drug_sep) if x.strip())
        entries = [(r["display_name"], DISPLAY)] + list(names.get(r["unii"], ()))
        for nm, kind in entries:
            n = UniiName(r["unii"], nm, kind, r["kind"], r["name_class"], drugs)
            k = key(nm)
            if k:
                out[EXACT][k].append(n)
            c = compact(k)
            if c:
                out[COMPACT][c].append(n)
    return {i: {k: tuple(sorted(set(v))) for k, v in d.items()} for i, d in out.items()}


def unii_matches(matched_key: str, agent_drugs: frozenset, decide: Callable,
                 index: dict, unii_source: str) -> tuple:
    """The components of an agent's matched key that a UNII name decided, each with the UNII
    names giving it for one of the agent's drugs. `decide(component) -> (source, EXACT |
    COMPACT)` says which source and index matched it (None, None when nothing does)."""
    out = []
    for comp in (c for c in (matched_key or "").split(KEY_SEP) if c.strip()):
        source, idx = decide(comp)
        if source != unii_source:
            continue
        k = comp if idx == EXACT else compact(comp)
        hits = tuple(n for n in index.get(idx, {}).get(k, ()) if n.drugs <= agent_drugs)
        if hits:
            out.append(UniiMatch(comp, hits))
    return tuple(out)


def rules_hit(matches: Iterable[UniiMatch], short_max: int = SHORT_KEY_MAX) -> frozenset:
    """Which candidate guards would have stopped at least one UNII-decided component."""
    hit = set()
    for m in matches:
        if len(compact(m.component)) <= short_max:
            hit.add(RULE_SHORT)
        if all(n.kind not in STRONG_NAME_TYPES for n in m.names):
            hit.add(RULE_WEAK)
        if any(n.identity_kind == UNII_KIND_CREATED and n.name_class == CLASS_OTHER for n in m.names):
            hit.add(RULE_SCOPE)
    return frozenset(hit)


def rule_sets(rules: Iterable[str] = RULES) -> tuple:
    """Each guard alone, then every union in RULES order (R1+R2, R1+R3, R2+R3, all)."""
    rs = tuple(rules)
    out = [(r,) for r in rs]
    for i in range(len(rs)):
        for j in range(i + 1, len(rs)):
            out.append((rs[i], rs[j]))
    if len(rs) > 2:
        out.append(rs)
    return tuple(out)


def trial_unresolved(agent_rows: Iterable[dict], resolved_status: str) -> dict:
    """{trial: (tested agents resolved, tested agents not resolved)}: D-24 lets one resolved
    agent make a trial 'full', and the market label reads resolved agents only."""
    out = defaultdict(lambda: [0, 0])
    for r in agent_rows:
        out[r["nct_id"]][0 if r.get("agent_status") == resolved_status else 1] += 1
    return {n: tuple(v) for n, v in sorted(out.items())}


# ---- D-105: sizing a guard on D-98 rule 2 (links to an existing drug through a name) -------
# Every wrong link the owner's inspections found (jaktinib -> momelotinib, midomafetamine ->
# methamphetamine, dexmecamylamine -> mecamylamine) was made only through common or
# systematic names; LCZ696's right link was made through a brand (ENTRESTO).
STRONG_LINK_TYPES = LINK_STRONG_TYPES          # D-108 adopted L1' on these
LINK_GUARD = "L1 a rule-2 link made only through common, systematic or undocumented names"


def link_guard_refuses(row: dict, sep: str) -> bool:
    """An identities row whose rule-2 link (kind name_resolves) no strong name type made."""
    if row.get("kind") != UNII_KIND_NAME:
        return False
    types = {t for t in (row.get("link_name_types") or "").split(sep) if t}
    return not types & set(STRONG_LINK_TYPES)
