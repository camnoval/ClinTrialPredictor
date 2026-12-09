"""D-124: market's label fixes (refusals and aliases), off unless asked for."""
from __future__ import annotations

from trial_pos.services import label_fixes as F


def test_off_by_default_nothing_changes():
    for name in ("SOC", "G-CSF", "Iron isomaltoside 1000"):
        assert F.apply(name, "none") == F.Applied(None, name)


def test_refused_names_are_refused_by_their_whole_name_only():
    for name in ("SOC", "SoC", "G-CSF", "rhTPO", "Interleukin-2 (IL-2)", "Exubera", "Neoton",
                 "RI-002", "Xyntha", "Moroctocog alfa (AF-CC)", "Streptokinase"):
        assert F.apply(name, F.FIXES_D124).refused, name
    for name in ("associated care", "socs3", "filgrastim", "aldesleukin",
                 "interleukin-2 receptor antibody", "pegfilgrastim"):
        assert F.apply(name, F.FIXES_D124) == F.Applied(None, name), name


def test_renamed_drug_is_looked_up_as_its_current_name():
    for name in ("Iron Isomaltoside 1000", "iron isomaltoside 1000 (Monofer®)",
                 "Iron isomaltoside/ferric derisomaltose"):
        assert F.apply(name, F.FIXES_D124) == F.Applied(None, "ferric derisomaltose"), name


def test_an_unknown_fix_set_fails_closed():
    try:
        F.apply("SOC", "d999")
    except ValueError:
        return
    raise AssertionError("an unknown fix set must not run")


def test_every_fix_key_is_already_compact_and_no_key_is_both():
    from trial_pos.services.drug_names import compact
    assert all(compact(k) == k for k in (*F.REFUSED, *F.ALIASES))
    assert not set(F.REFUSED) & set(F.ALIASES)


def test_the_dictionary_applies_the_fixes_only_when_asked():
    from trial_pos.services.drug_dictionary import HIT_NONE, HIT_RESOLVED, build_dictionary
    synonyms = [{"id": "1", "lname": "sodium chlorite"}, {"id": "1", "lname": "soc"},
                {"id": "2", "lname": "ferric derisomaltose"}]
    structures = [{"id": "1", "name": "sodium chlorite"}, {"id": "2", "name": "ferric derisomaltose"}]
    d = build_dictionary(synonyms, structures, [], [], [], [], [])
    hit, _v = d.resolve("SOC", allow_short=True)
    assert hit.status == HIT_RESOLVED                     # the bug, with the fixes off
    assert d.resolve("iron isomaltoside 1000")[0].status == HIT_NONE
    d.label_fix_set = F.FIXES_D124
    assert d.resolve("SOC", allow_short=True)[0].status == HIT_NONE
    hit, _v = d.resolve("iron isomaltoside 1000 (Monofer®)")
    assert hit.status == HIT_RESOLVED and hit.drugs == frozenset({2})
