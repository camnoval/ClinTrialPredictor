"""Tests for code_cooccurrence (D-71). Plain asserts so tests/_run_stdlib.py works."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from trial_pos.services import code_cooccurrence as C
from trial_pos.services.drug_dictionary import (
    SRC_LEARNED_CODE, SRC_STRUCTURE, DrugDictionary,
)
from trial_pos.services.drug_resolution import KEY_SEP, STEP_SEP, resolve_one_name
from trial_pos.services.trial_features import prior_approval

ROOT = Path(__file__).resolve().parent.parent
CODE, PARTNER, OTHER = "abc123", 1, 2
LEARNED = {CODE: frozenset({PARTNER}), "xyz789": frozenset({PARTNER, OTHER})}
ARM_A, ARM_B = 10, 20


def _item(iid, code=None, drugs=(), arms=(), placebo=False):
    return C.Item(iid, code, frozenset(drugs), frozenset(arms), placebo)


def _dictionary():
    d = DrugDictionary({})
    d.add(SRC_STRUCTURE, "partnerinib", (PARTNER,))
    d.add(SRC_STRUCTURE, "otherumab", (OTHER,))
    return d


# ---- reading names through the real resolver -------------------------------------------------
def test_a_code_is_read_only_as_a_whole_own_name_through_a_learned_code():
    d = _dictionary()
    before = resolve_one_name(d, "ABC-123", whole_intervention_name=True)
    assert C.code_of(before, LEARNED) is None
    for c in sorted(LEARNED):
        d.add(SRC_LEARNED_CODE, c, LEARNED[c])
    for name in ("ABC-123", "abc 123", "ABC-123 200 mg"):
        assert C.code_of(resolve_one_name(d, name, whole_intervention_name=True),
                         LEARNED) == CODE, name
    combo = resolve_one_name(d, "ABC-123 + otherumab", whole_intervention_name=True)
    assert C.is_source(combo.source, SRC_LEARNED_CODE)
    assert C.code_of(combo, LEARNED) is None            # a component, not its own intervention
    drug = resolve_one_name(d, "partnerinib", whole_intervention_name=True)
    assert C.code_of(drug, LEARNED) is None


def test_a_learned_hit_naming_other_drugs_than_learned_fails_closed():
    d = _dictionary()
    d.add(SRC_LEARNED_CODE, CODE, {OTHER})
    r = resolve_one_name(d, "ABC-123", whole_intervention_name=True)
    try:
        C.code_of(r, LEARNED)
    except ValueError:
        return
    raise AssertionError("a mismatched learned hit was accepted")


def test_drugs_without_codes_keeps_resolved_parts_and_refuses_a_code_source():
    d = _dictionary()
    part = resolve_one_name(d, "partnerinib + unknownib", whole_intervention_name=True)
    assert C.drugs_without_codes(part) == {PARTNER}
    none = resolve_one_name(d, "unknownib", whole_intervention_name=True)
    assert C.drugs_without_codes(none) == frozenset()
    d.add(SRC_LEARNED_CODE, CODE, LEARNED[CODE])
    coded = resolve_one_name(d, "ABC-123", whole_intervention_name=True)
    try:
        C.drugs_without_codes(coded)
    except ValueError:
        return
    raise AssertionError("a code-decided pass-1 result was accepted")


def test_placebo_is_read_anywhere_in_the_name_not_only_at_its_start():
    for name in ("partnerinib placebo", "Placebo matching ABC-123",
                 "sacubitril/valsartan matching placebo", "normal saline"):
        assert C.mentions_placebo(name), name
    for name in ("partnerinib", "ABC-123", "placentrex"):
        assert not C.mentions_placebo(name), name


# ---- the contradiction rule ---------------------------------------------------------------
def test_a_code_beside_its_drug_in_the_same_arm_is_contradicted_as_a_partner():
    trials = {"NCT1": [_item(1, CODE, arms={ARM_A}), _item(2, None, {PARTNER}, {ARM_A})]}
    assert C.contradictions(trials, LEARNED) == {CODE: {"NCT1": C.RELATION_SAME_ARM}}


def test_every_relation_counts_and_the_closest_one_is_recorded():
    trials = {
        "NCT2": [_item(1, CODE, arms={ARM_A}), _item(2, None, {PARTNER}, {ARM_B})],
        "NCT3": [_item(1, CODE), _item(2, None, {PARTNER, OTHER})],
        "NCT4": [_item(1, CODE, arms={ARM_A}), _item(2, None, {PARTNER}, {ARM_B}),
                 _item(3, None, {PARTNER}, {ARM_A})],
    }
    assert C.contradictions(trials, LEARNED) == {CODE: {
        "NCT2": C.RELATION_OTHER_ARMS, "NCT3": C.RELATION_NO_ARM_LINK,
        "NCT4": C.RELATION_SAME_ARM}}


def test_no_contradiction_without_every_learned_drug_in_one_other_intervention():
    trials = {
        # a fixed-dose code against one of its own moieties (LCZ696 against valsartan)
        "NCT5": [_item(1, "xyz789", arms={ARM_A}), _item(2, None, {PARTNER}, {ARM_B})],
        # its moieties split over two interventions are not one intervention holding both
        "NCT6": [_item(1, "xyz789"), _item(2, None, {PARTNER}), _item(3, None, {OTHER})],
        # two doses of the same code
        "NCT7": [_item(1, CODE), _item(2, CODE)],
        # a placebo of the drug (double dummy), and a placebo of the code
        "NCT8": [_item(1, CODE), _item(2, None, {PARTNER}, placebo=True)],
        "NCT9": [_item(1, CODE, placebo=True), _item(2, None, {PARTNER})],
        # the code alone
        "NCT10": [_item(1, CODE)],
    }
    assert C.contradictions(trials, LEARNED) == {}


# ---- agents, labels, features -------------------------------------------------------------
def test_agent_codes_reads_the_matched_key_and_fails_closed_when_it_cannot():
    assert C.agent_codes(SRC_STRUCTURE, "partnerinib", LEARNED) == frozenset()
    assert C.agent_codes(SRC_LEARNED_CODE, CODE, LEARNED) == {CODE}
    both = KEY_SEP.join(("abc 123", "otherumab"))
    assert C.agent_codes(STEP_SEP.join((SRC_LEARNED_CODE, SRC_STRUCTURE)), both,
                         LEARNED) == {CODE}
    assert C.agent_codes(SRC_LEARNED_CODE, "not a code", LEARNED) is None


def test_touched_trials_take_contradicted_and_unidentified_agents_only():
    sets = [("NCT1", 1, frozenset({CODE})), ("NCT1", 2, frozenset({"xyz789"})),
            ("NCT2", 1, None), ("NCT3", 4, frozenset({"xyz789"}))]
    assert C.touched_trials(sets, {CODE}) == {"NCT1": (1,), "NCT2": (1,)}


def test_prior_approval_flips_only_when_the_touched_agent_held_the_only_earlier_date():
    reg = {"NCT1": date(2015, 1, 1), "NCT2": date(2015, 1, 1), "NCT3": date(2015, 1, 1)}
    early, late = date(2010, 1, 1), date(2020, 1, 1)
    rows = [("NCT1", 1, (early,)),                              # only touched date: flips
            ("NCT2", 1, (early,)), ("NCT2", 2, (early,)),       # another agent keeps it
            ("NCT3", 1, (late,))]                               # nothing earlier: no change
    touched = {"NCT1": (1,), "NCT2": (1,), "NCT3": (1,)}
    assert C.prior_approval_flips(rows, touched, reg, prior_approval) == {"NCT1"}


def test_the_verdict_reads_strictly_under_the_share_and_refuses_no_labels():
    n = 10 * round(1 / C.MAX_LABEL_SHARE)
    at = round(n * C.MAX_LABEL_SHARE)
    assert C.verdict(at - 1, n) == C.VERDICT_LIMITATION
    assert C.verdict(at, n) == C.VERDICT_FIX
    assert C.verdict(0, 0) is None and C.verdict(n + 1, n) is None


# ---- determinism ----------------------------------------------------------------------------
_SNIPPET = """
from trial_pos.services import code_cooccurrence as C
learned = {f"c{i}": frozenset({i, -i - 1}) for i in range(1, 40)}
trials = {}
for i in range(1, 40):
    for j in range(3):
        trials[f"NCT{i:03d}{j}"] = [
            C.Item(2, f"c{i}", frozenset(), frozenset({j}), False),
            C.Item(1, None, frozenset({i, -i - 1, 99}), frozenset({j, j + 1} if j else {7}),
                   False)]
print(repr(C.contradictions(trials, learned)))
print(repr(C.touched_trials([(n, 2, frozenset({f"c{k}"})) for n in sorted(trials)
                             for k in range(1, 4)], set(learned))))
"""


def test_output_order_is_the_same_under_every_hash_seed():
    outs = set()
    for seed in ("0", "1", "123", "4242"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(ROOT / "src")}
        outs.add(subprocess.run([sys.executable, "-c", _SNIPPET], env=env, check=True,
                                capture_output=True, text=True).stdout)
    assert len(outs) == 1
