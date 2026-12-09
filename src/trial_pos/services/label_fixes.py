"""D-124 (2026-12-07, owner): market's label fixes, one batch (D-118 B), applied to the UNII
run only (the resolver's --label-fixes d124; off by default, so the frozen pipeline cannot
change).

Two kinds, both decided on the resolver's whole-name key (drug_names.compact), EXACT names
only, each one seen in the owner's sizing run (audit/size_label_fixes.py, 2026-12-07):
- REFUSED: a name known to resolve to the wrong substance is not resolved at all. Fail
  closed: the trial then carries no market label rather than a wrong one. An agent whose
  other name resolves correctly still resolves through it.
- ALIASES: a name looked up as another, when the right identity already resolves (the
  sizing shows 'ferric derisomaltose' resolved), so its wrong 0s can take the right label.
The combination rule (ALL new moieties) is the matcher's --combination-rule new-moieties."""
from __future__ import annotations

import re
from typing import NamedTuple, Optional

from trial_pos.services.drug_names import compact, key

FIXES_D124 = "d124"
FIX_SETS = ("none", FIXES_D124)
_BRACKETS = re.compile(r"\([^)]*\)")

_GENERIC_PROTEIN = ("a generic protein name; it reaches a natural-protein record never "
                    "approved instead of the approved recombinant product, and which "
                    "product a trial meant is unknown")
REFUSED = {
    "soc": "'SOC' is 'standard of care', read as sodium chlorite through a UNII name",
    # generic protein names (opener item 6)
    "gcsf": _GENERIC_PROTEIN, "rhgcsf": _GENERIC_PROTEIN,
    "granulocytecolonystimulatingfactor": _GENERIC_PROTEIN,
    "interleukin2": _GENERIC_PROTEIN, "il2": _GENERIC_PROTEIN, "rhil2": _GENERIC_PROTEIN,
    "interleukin2il2": _GENERIC_PROTEIN,
    "rhtpo": _GENERIC_PROTEIN, "tpo": _GENERIC_PROTEIN, "thrombopoietin": _GENERIC_PROTEIN,
    # UNII data quirks (opener item 9)
    "lx201": "UNII files LX201 on an alkaloid record",
    "neoton": "UNII files the brand Neoton under creatinolfosfate",
    "ri002": "UNII files RI-002 under the RespiGam record; RI-002 is Asceniv",
    "asceniv": "reaches the RespiGam record through the same UNII link as RI-002",
    # withdrawn approvals missing from our files (opener item 5): without their approval,
    # their trials read as never approved
    "exubera": "Exubera (inhaled insulin, 2006, withdrawn 2007) has no approval in our files",
    "inhaledinsulin": "Exubera's generic description; same as 'exubera'",
    "inhaledhumaninsulin": "Exubera's generic description; same as 'exubera'",
    "streptase": "Streptase (streptokinase, licensed 1977) has no approval in our files",
    "streptokinase": "Streptase's substance; same as 'streptase'",
    # ReFacto AF / Xyntha (opener item 4): undated, so their trials read as never approved
    "refacto": "ReFacto (moroctocog alfa) is undated in our files",
    "refactoaf": "ReFacto AF (moroctocog alfa) is undated in our files",
    "xyntha": "Xyntha (moroctocog alfa) is undated in our files",
    "moroctocogalfa": "moroctocog alfa is undated in our files",
    "moroctocogalfaafcc": "moroctocog alfa (AF-CC) is undated in our files",
}
ALIASES = {
    # renamed drugs (opener item 2): 'iron isomaltoside 1000' was renamed 'ferric
    # derisomaltose' (Monoferric, US 2020); UNII keeps two records, so two identities
    "ironisomaltoside": "ferric derisomaltose",
    "ironisomaltoside1000": "ferric derisomaltose",
    "ironisomaltosideferricderisomaltose": "ferric derisomaltose",
}


class Applied(NamedTuple):
    refused: Optional[str]              # the reason, when refused
    name: str                           # the name to look up (an alias's target, or as given)


def apply(name, fix_set: str) -> Applied:
    """The fixes for one looked-up name; with fix_set 'none', the name unchanged. The whole
    name is tried, then with bracketed parts removed ('iron isomaltoside 1000 (Monofer®)')."""
    if fix_set not in FIX_SETS:
        raise ValueError(f"unknown fix set {fix_set!r}")
    if fix_set == "none":
        return Applied(None, name)
    for k in dict.fromkeys((compact(name), compact(_BRACKETS.sub(" ", key(name))))):
        if k in REFUSED:
            return Applied(REFUSED[k], name)
        if k in ALIASES:
            return Applied(None, ALIASES[k])
    return Applied(None, name)
