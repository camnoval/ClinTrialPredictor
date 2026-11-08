"""Learned codes contradicted by co-occurrence (Handoff section 6, section 7 step 3, D-71). Pure.

A development code learned from the registry (D-47, D-50) says "code C is another name of
drug set S". A trial that lists C as one intervention and S as ANOTHER intervention is
naming two things, so there C cannot be S's alias. The known case: 'SHR-1210' was learned
as apatinib, but SHR-1210 is camrelizumab, which trials give together with apatinib
(D-50's 2026-10-19 correction). Such a code passes all three D-44 alias tests when an
intervention named only by the code lists its partner as its single resolving other name.

What counts, each part fixed before the probe runs (D-71):
  - the CODE intervention: its own name, resolved exactly as the resolver's pass 2 resolves
    an own name, resolves as a WHOLE name through a learned code (never as a component of
    a combination name, never through an other name);
  - the DRUG intervention: a different intervention of the same trial whose own name,
    resolved WITHOUT any learned code (the resolver's pass 1), holds every drug of S,
    fully or as a resolved part;
  - neither may mention a placebo-type control: double-dummy designs list 'placebo of X'
    beside the code of X, which is not a second drug;
  - one trial is enough (the rule in section 6 says "cannot be"). The arm relation is
    recorded for reading the examples, never to change the count: in the SAME arm the two
    are given together (a partner); in DIFFERENT arms only they are compared (a biosimilar
    against its reference product, a new formulation against the old one, where the code
    may still name the moiety).

The verdict reads section 7's rule: under MAX_LABEL_SHARE of the headline market labels
touched -> a known limitation; otherwise fix. "Touched" (a labelled trial with a tested
agent resolved through a contradicted code) bounds "moved" from above, because removing a
code can only make an agent unresolved, which can only remove a label or leave it; so the
verdict errs toward fixing.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable, Mapping, NamedTuple, Optional

from trial_pos.services.drug_dictionary import SRC_LEARNED_CODE
from trial_pos.services.drug_names import compact, is_placebo, key
from trial_pos.services.drug_resolution import (
    AGENT_RESOLVED, HOW_WHOLE, KEY_SEP, MATCHING_STATUSES, STEP_SEP, NameResult,
)

# Handoff section 7 step 3: "under 1% of market labels moved -> limitation, else fix".
MAX_LABEL_SHARE = 0.01
VERDICT_LIMITATION = "LIMITATION: under the share; recorded in section 6, nothing changes"
VERDICT_FIX = "FIX: at or over the share; contradicted codes are to be refused"

# Arm relations, in precedence order: a trial showing several is read as the first.
RELATION_SAME_ARM = "same arm"
RELATION_OTHER_ARMS = "different arms only"
RELATION_NO_ARM_LINK = "no arm link"
RELATIONS = (RELATION_SAME_ARM, RELATION_OTHER_ARMS, RELATION_NO_ARM_LINK)
# The label under which agents whose learned code cannot be told are counted.
UNIDENTIFIED = "(code not identified)"

_WORD = re.compile(r"[a-z]+")


class Item(NamedTuple):
    """One intervention of one trial, as the probe reads it."""
    intervention_id: int
    code: Optional[str]        # the learned code its own whole name resolves through
    drugs: frozenset           # its own name's drugs without learned codes (resolved or part)
    arms: frozenset            # design-group ids it is linked to
    placebo: bool              # its name mentions a placebo-type control


def mentions_placebo(name) -> bool:
    """True when any word of the name is a placebo-type control ('apatinib placebo',
    'sacubitril/valsartan matching placebo'); drug_names.is_placebo alone reads only a
    placebo-LED name."""
    return any(is_placebo(w) for w in _WORD.findall(key(name)))


def is_source(source: str, wanted: str) -> bool:
    """The resolver's own test for a deciding source (resolve_trial_drugs.py)."""
    return wanted in (source or "").split(STEP_SEP)


def is_whole_hit(result: NameResult) -> bool:
    """A name resolved as a WHOLE name (never as components)."""
    return result.status == AGENT_RESOLVED and result.how == HOW_WHOLE


def code_of(pass2: NameResult, learned: Mapping[str, frozenset]) -> Optional[str]:
    """The learned code an own name resolves through as a WHOLE name in pass 2, else None.
    Raises when the hit's drugs are not the code's learned drugs: the dictionary would then
    not be the one the resolver used."""
    if not is_whole_hit(pass2) or pass2.source != SRC_LEARNED_CODE:
        return None
    c = compact(pass2.matched_key)
    if c not in learned:
        raise ValueError(f"whole-name learned-code hit {pass2.matched_key!r} is not a learned "
                         "code")
    if pass2.drugs != learned[c]:
        raise ValueError(f"learned code {c!r} resolved to {sorted(pass2.drugs)}, learned as "
                         f"{sorted(learned[c])}")
    return c


def drugs_without_codes(pass1: NameResult) -> frozenset:
    """Drugs an own name names with no learned code in the dictionary: resolved, or the
    resolved parts of a partial match."""
    if pass1.status not in MATCHING_STATUSES:
        return frozenset()
    if is_source(pass1.source, SRC_LEARNED_CODE):
        raise ValueError("pass-1 result decided by a learned code: the dictionary holds codes")
    return frozenset(pass1.drugs)


def relation(a: Item, b: Item) -> str:
    if a.arms and b.arms:
        return RELATION_SAME_ARM if a.arms & b.arms else RELATION_OTHER_ARMS
    return RELATION_NO_ARM_LINK


def contradictions(trials: Mapping[str, Iterable[Item]],
                   learned: Mapping[str, frozenset]) -> dict:
    """-> {code: {nct_id: relation}} for every learned code that some trial lists beside its
    learned drugs as a separate intervention. Codes never contradicted are absent."""
    out = defaultdict(dict)
    for nct in sorted(trials, key=lambda s: s.encode("utf-8")):
        items = sorted(trials[nct], key=lambda i: i.intervention_id)
        for a in items:
            if a.code is None or a.placebo:
                continue
            want = learned[a.code]
            found = [relation(a, b) for b in items
                     if b.intervention_id != a.intervention_id and not b.placebo
                     and b.code != a.code and want <= b.drugs]
            if found:
                best = min(found, key=RELATIONS.index)
                prev = out[a.code].get(nct)
                if prev is None or RELATIONS.index(best) < RELATIONS.index(prev):
                    out[a.code][nct] = best
    return {c: dict(sorted(v.items(), key=lambda kv: kv[0].encode("utf-8")))
            for c, v in sorted(out.items())}


def agent_codes(source: str, matched_key: str, learned: Mapping[str, frozenset]
                ) -> Optional[frozenset]:
    """The learned codes an agent row of trial_drug_agents.csv resolved through: an empty
    set when its source names none; None when its source names a learned code but no part
    of its matched key is one (callers count it as touched: fail closed)."""
    if not is_source(source, SRC_LEARNED_CODE):
        return frozenset()
    found = frozenset(c for c in (compact(p) for p in (matched_key or "").split(KEY_SEP))
                      if c in learned)
    return found or None


def touched_trials(agent_code_sets: Iterable[tuple], bad: Iterable[str]) -> dict:
    """agent_code_sets: (nct_id, intervention_id, codes or None) for every agent that
    resolved through a learned code. -> {nct_id: sorted intervention ids touched}: an agent
    is touched when it used a contradicted code, or when its code could not be told."""
    bad = frozenset(bad)
    out = defaultdict(set)
    for nct, iid, codes in agent_code_sets:
        if codes is None or codes & bad:
            out[nct].add(iid)
    return {n: tuple(sorted(v)) for n, v in sorted(out.items(), key=lambda kv: kv[0].encode())}


def prior_approval_flips(approval_rows: Iterable[tuple], touched: Mapping[str, tuple],
                         registered: Mapping[str, object], prior) -> set:
    """Trials whose D-69 prior_fda_approval value would change if their touched agents did
    not resolve (an unresolved agent contributes no approval date, trial_features).
    approval_rows: (nct_id, intervention_id, dates). `prior`: trial_features.prior_approval,
    passed in so the feature's own rule decides."""
    every, kept = defaultdict(list), defaultdict(list)
    for nct, iid, dates in approval_rows:
        every[nct] += list(dates)
        if iid not in touched.get(nct, ()):
            kept[nct] += list(dates)
    return {n for n in touched
            if prior(every.get(n, ()), registered.get(n)) != prior(kept.get(n, ()),
                                                                   registered.get(n))}


def verdict(n_touched: int, n_labelled: int, max_share: float = MAX_LABEL_SHARE
            ) -> Optional[str]:
    """Section 7's rule on the headline market labels. None when there is no label to judge
    (the caller stops: fail closed)."""
    if n_labelled <= 0 or n_touched < 0 or n_touched > n_labelled:
        return None
    return VERDICT_LIMITATION if n_touched / n_labelled < max_share else VERDICT_FIX
