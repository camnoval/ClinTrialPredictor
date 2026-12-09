"""Size D-118 B's market label fixes before making any (2026-12-07, opener Part 2).

For each fix: the agents it would touch (matched on the resolver's name_used, through
drug_names.compact), the trials holding them, and those trials' current market labels. A
fix can move at most the LABELLED trials it touches, so that count is the upper bound the
owner decides on. The combination rule is sized by the matcher itself (its section 5).
Also: agents whose names compact drops letters from (D-121 f), short resolved names (the
'SOC' -> sodium chlorite pattern, generalised), and the unresolved share by readout year
with its most frequent names (the cheap-gain search for item 10)."""
from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping, NamedTuple

from trial_pos.services.drug_names import compact, compact_keys_v2
from trial_pos.services.drug_resolution import AGENT_RESOLVED, AGENT_UNRESOLVED
from trial_pos.services.market_label import REASON_TESTED_UNRESOLVED

EXACT, CONTAINS = "exact", "contains"
# A resolved name this short (after compact) is more likely an abbreviation of something
# else ('SOC' = standard of care) than a drug name; the review found one such case.
SHORT_ALIAS_MAX = 3
TOP_NAMES = 8                           # most frequent names printed per fix


class Fix(NamedTuple):
    fix_id: str
    what: str
    patterns: tuple                     # (EXACT or CONTAINS, name)


FIXES = (
    Fix("renamed", "renamed drugs split into two identities",
        ((CONTAINS, "isomaltoside"), (CONTAINS, "derisomaltose"))),
    Fix("jaktinib", "jaktinib (no INN) joined to momelotinib", ((CONTAINS, "jaktinib"),)),
    Fix("refacto", "ReFacto AF / Xyntha (moroctocog alfa) undated",
        ((CONTAINS, "refacto"), (CONTAINS, "xyntha"), (CONTAINS, "moroctocog"))),
    Fix("withdrawn", "withdrawn approvals missing (Exubera, Streptase)",
        ((CONTAINS, "exubera"), (CONTAINS, "streptase"), (CONTAINS, "streptokinase"),
         (CONTAINS, "inhaledinsulin"))),
    Fix("generic_protein", "generic protein names reach natural-protein records",
        ((CONTAINS, "granulocytecolonystimulating"), (EXACT, "gcsf"), (EXACT, "rhgcsf"),
         (CONTAINS, "interleukin2"), (EXACT, "il2"), (EXACT, "rhil2"),
         (CONTAINS, "thrombopoietin"), (EXACT, "tpo"), (EXACT, "rhtpo"))),
    Fix("soc", "'SOC' (standard of care) read as sodium chlorite", ((EXACT, "soc"),)),
    Fix("gralise", "Gralise (gabapentin ER) lacks 'extended'", ((CONTAINS, "gralise"),)),
    Fix("unii_quirks", "UNII data quirks (LX201, Neoton, RI-002)",
        ((CONTAINS, "lx201"), (CONTAINS, "neoton"), (CONTAINS, "creatinolfosfate"),
         (CONTAINS, "ri002"), (CONTAINS, "asceniv"))),
)


def matches(name: str, patterns: Iterable) -> bool:
    key = compact(name)
    if not key:
        return False
    for kind, p in patterns:
        p = compact(p)
        if (kind == EXACT and key == p) or (kind == CONTAINS and p in key):
            return True
    return False


class Size(NamedTuple):
    fix_id: str
    what: str
    agents: int
    trials: int
    labels: dict                        # current label ('1', '0', '' = unlabelled) -> trials
    statuses: dict                      # agent_status -> agents
    top_names: list                     # [(name_used, agents)]


def _size(fix_id: str, what: str, hit_agents: list, label_of: Mapping) -> Size:
    trials = sorted({a["nct_id"] for a in hit_agents})
    labels = Counter(label_of.get(n, "") for n in trials)
    return Size(fix_id, what, len(hit_agents), len(trials),
                dict(sorted(labels.items())),
                dict(sorted(Counter(a["agent_status"] for a in hit_agents).items())),
                Counter(a["name_used"] for a in hit_agents).most_common(TOP_NAMES))


def size_fixes(agents: list, label_of: Mapping, fixes: Iterable = FIXES) -> list:
    """agents: rows of trial_drug_agents.csv; label_of: nct_id -> market label cell."""
    out = [_size(f.fix_id, f.what, [a for a in agents if matches(a["name_used"], f.patterns)],
                 label_of) for f in fixes]
    out.append(_size("non_ascii", "names compact drops letters from (compact_keys_v2 differs)",
                     [a for a in agents
                      if compact_keys_v2(a["name_used"]) != (compact(a["name_used"]),)],
                     label_of))
    out.append(_size("short_alias", f"RESOLVED names of {SHORT_ALIAS_MAX} or fewer letters "
                                    "and digits (the 'SOC' pattern, generalised)",
                     [a for a in agents if a["agent_status"] == AGENT_RESOLVED
                      and 0 < len(compact(a["name_used"])) <= SHORT_ALIAS_MAX], label_of))
    return out


def unresolved_by_year(targets: list, agents: list, reason_col: str, years: Iterable) -> list:
    """[(year, trials with a market verdict, with reason a_tested_agent_not_resolved, top
    unresolved names in those trials)] for each readout year."""
    unresolved = {}
    for a in agents:
        if a["agent_status"] == AGENT_UNRESOLVED:
            unresolved.setdefault(a["nct_id"], []).append(a["name_used"])
    out = []
    for y in years:
        rows = [t for t in targets if (t.get("readout_date") or "")[:4] == str(y)
                and t.get(reason_col)]
        hit = [t["nct_id"] for t in rows if t[reason_col] == REASON_TESTED_UNRESOLVED]
        names = Counter(n for nct in hit for n in unresolved.get(nct, []))
        out.append((y, len(rows), len(hit), names.most_common(TOP_NAMES)))
    return out


def label_transitions(old_rows: list, new_rows: list, column: str) -> tuple:
    """-> (Counter of (old label, new label) over trials in both, trials only in old, only in
    new). A label cell is '1', '0' or '' (unlabelled)."""
    old = {r["nct_id"]: r[column] for r in old_rows}
    new = {r["nct_id"]: r[column] for r in new_rows}
    both = sorted(set(old) & set(new))
    return (Counter((old[n], new[n]) for n in both), len(set(old) - set(new)),
            len(set(new) - set(old)))
