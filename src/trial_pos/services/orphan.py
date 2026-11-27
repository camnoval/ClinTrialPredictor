"""FDA orphan drug designations (OOPD) as of a date (D-95, D-102). Pure.

Source: the owner's `data\\orphan_designations.csv`, converted outside the repo from the saved
OOPD results page by `convert_orphan_html.py` (D-95), sorted by designation date.

What may be read: the generic name and the designation date. The status column is TODAY's
status ('Designated/Approved' reveals the approval): the reader checks it is filled, counts
its values for the audit, and keeps it in no returned object, so nothing downstream can
read it. A withdrawal or revocation has no date, so a designation counts from its own date
for ever after (D-95).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Callable, Iterable, NamedTuple, Optional

ORPHAN_COLUMNS = ("row_number", "generic_name", "orphan_designation", "designation_date",
                  "designation_status")
DATE_FORMAT_NOTE = "YYYY-MM-DD"


class Designation(NamedTuple):
    generic_name: str
    indication: str                 # the designation's wording; free text
    designated: date                # the only date a designation has


def read_orphan_designations(rows: Iterable) -> tuple:
    """Rows as lists, header first -> (tuple of Designation in file order, audit). Stops on a
    changed header, a short row, a blank name, an unreadable date, a blank status, or a
    repeated or non-integer row number."""
    it = iter(rows)
    header = tuple(str(c or "").replace("\ufeff", "").strip() for c in next(it, ()))
    if header != ORPHAN_COLUMNS:
        raise ValueError(f"orphan designations header changed: expected {ORPHAN_COLUMNS}, "
                         f"found {header}")
    col = {c: i for i, c in enumerate(ORPHAN_COLUMNS)}
    out, audit, seen = [], Counter(), set()
    for n, r in enumerate(it, start=2):
        if len(r) != len(ORPHAN_COLUMNS):
            raise ValueError(f"orphan designations line {n}: {len(r)} fields, expected "
                             f"{len(ORPHAN_COLUMNS)}")
        num = r[col["row_number"]].strip()
        if not num.isdigit() or num in seen:
            raise ValueError(f"orphan designations line {n}: row number {num!r} is not a new "
                             "integer")
        seen.add(num)
        name = r[col["generic_name"]].strip()
        if not name:
            raise ValueError(f"orphan designations line {n}: blank generic name")
        try:
            when = date.fromisoformat(r[col["designation_date"]].strip())
        except ValueError as exc:
            raise ValueError(f"orphan designations line {n}: date "
                             f"{r[col['designation_date']]!r} is not {DATE_FORMAT_NOTE}") from exc
        status = r[col["designation_status"]].strip()
        if not status:
            raise ValueError(f"orphan designations line {n}: blank status")
        audit[f"status (today's, never read further): {status}"] += 1
        out.append(Designation(name, r[col["orphan_designation"]].strip(), when))
    if not out:
        raise ValueError("orphan designations file is empty")
    audit["designations"] = len(out)
    audit["repeated (name, designation, date) rows"] = sum(
        k - 1 for k in Counter(out).values() if k > 1)
    return tuple(out), audit


def first_designations(designations: Iterable[Designation],
                       resolve: Callable[[str], frozenset]) -> tuple:
    """-> ({drug id: earliest designation date}, audit). `resolve` maps a generic name to
    its drug ids (empty when it does not resolve). Each distinct name is resolved once, in
    sorted order."""
    by_name = defaultdict(list)
    for x in designations:
        by_name[x.generic_name].append(x.designated)
    first, audit = {}, Counter()
    for name in sorted(by_name):
        drugs = resolve(name)
        audit["names resolved" if drugs else "names not resolved"] += 1
        audit["designations resolved" if drugs else "designations not resolved"] += \
            len(by_name[name])
        when = min(by_name[name])
        for x in sorted(drugs):
            if x not in first or when < first[x]:
                first[x] = when
    return dict(sorted(first.items())), audit


def designated_before(drugs: Iterable[int], registered: Optional[date],
                      first: dict) -> Optional[bool]:
    """A tested drug held a designation dated strictly before the trial's registration.
    None without a registration date; False for drugs never designated or not resolved,
    as D-69 reads prior approval (resolution itself must not show through)."""
    if registered is None:
        return None
    return any(first[x] < registered for x in drugs if x in first)


# ---- D-106: DIAGNOSTIC ONLY. Never a feature, never a label rule, never read by features ----
# The status is today's: 'Approved' means FDA approved the drug for the designation at some
# date the file does not give. It is used only to LIST contradictions with the labels (a drug
# the labels say never reached the market), for a person to judge.
KNOWN_STATUSES = ("Designated", "Designated/Approved",
                  "Designated/Approved/Designation Withdrawn or Revoked",
                  "Designated/Designation Withdrawn or Revoked")
STATUS_SEP, STATUS_APPROVED_PART = "/", "Approved"


def approved_designation_names(rows: Iterable) -> tuple:
    """DIAGNOSTIC ONLY (D-106). Rows as lists, header first -> (sorted generic names with an
    approved designation today, audit). Stops on a status this file has not shown before."""
    it = iter(rows)
    header = tuple(str(c or "").replace("\ufeff", "").strip() for c in next(it, ()))
    if header != ORPHAN_COLUMNS:
        raise ValueError(f"orphan designations header changed: found {header}")
    col = {c: i for i, c in enumerate(ORPHAN_COLUMNS)}
    names, audit = set(), Counter()
    for n, r in enumerate(it, start=2):
        status = r[col["designation_status"]].strip()
        if status not in KNOWN_STATUSES:
            raise ValueError(f"orphan designations line {n}: status {status!r} not in "
                             f"{KNOWN_STATUSES}")
        if STATUS_APPROVED_PART in status.split(STATUS_SEP):
            names.add(r[col["generic_name"]].strip())
            audit["approved designations"] += 1
    audit["distinct approved names"] = len(names)
    return tuple(sorted(names)), audit


# ---- D-102: the feature, as of registration -------------------------------------------------
ORPHAN_FEATURE = "orphan_designation_before_registration"
GROUP_ORPHAN = "orphan designation"
ORPHAN_SOURCES = (("orphan_designations", "designation_date"),)


def orphan_spec():
    """The feature's spec, shaped as trial_features' candidates (tri-state)."""
    from trial_pos.services.trial_features import KIND_TRISTATE, FeatureSpec
    return FeatureSpec(ORPHAN_FEATURE, GROUP_ORPHAN, KIND_TRISTATE, ORPHAN_SOURCES,
                       "a resolved tested agent's drug held an orphan designation dated "
                       "strictly before the trial's registration (D-102)")


def trial_orphan_values(agent_rows: Iterable[dict], registered: dict, first: dict,
                        resolved_status: str, drug_sep: str) -> dict:
    """{trial: True / False / None}. A trial's drugs are those of its RESOLVED tested agents;
    an unresolved agent adds nothing (reads False, as D-69 reads prior approval); None only
    without a registration date."""
    drugs = defaultdict(set)
    trials = set()
    for r in agent_rows:
        trials.add(r["nct_id"])
        if r.get("agent_status") == resolved_status:
            drugs[r["nct_id"]] |= {int(x) for x in (r.get("drugs") or "").split(drug_sep)
                                   if x.strip()}
    return {n: designated_before(drugs.get(n, ()), registered.get(n), first)
            for n in sorted(trials)}
