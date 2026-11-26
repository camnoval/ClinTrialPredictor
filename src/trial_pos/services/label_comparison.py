"""Frozen labels against labels rebuilt with UNII names (D-101). Pure; the audit script
`audit/compare_market_labels.py` reads the files and prints.

A trial's STATE under one target column set is its label ('1' or '0') when it has one,
otherwise 'unlabelled: <reason>' (or 'absent' when the file has no row for it), so a
transition table shows both how labels moved and why trials gained or lost one.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Iterable, Optional

from trial_pos.services.unii import NAME_CLASSES

LABELS = ("1", "0")
ABSENT = "absent"
UNLABELLED = "unlabelled: "

# How a trial's labelled drugs were found (D-98), most specific first.
ROUTE_CREATED = "a new UNII identity"
ROUTE_UNII_NAME = "an existing drug, through a UNII name"
ROUTE_EXISTING = "existing sources only"
ROUTES = (ROUTE_CREATED, ROUTE_UNII_NAME, ROUTE_EXISTING)
CLASS_ORDER = tuple(reversed(NAME_CLASSES))      # least official first: a trial takes the least


def state(row: Optional[dict], label_col: str, reason_col: str) -> str:
    if row is None:
        return ABSENT
    lab = (row.get(label_col) or "").strip()
    if lab in LABELS:
        return lab
    return UNLABELLED + ((row.get(reason_col) or "").strip() or "no reason recorded")


def column_differences(old: dict, new: dict, columns: Iterable[str]) -> list:
    """Sorted trial ids whose values differ in any column, or present in one file only."""
    cols = tuple(columns)
    out = []
    for n in sorted(set(old) | set(new)):
        a, b = old.get(n), new.get(n)
        if a is None or b is None or any((a.get(c) or "") != (b.get(c) or "") for c in cols):
            out.append(n)
    return out


def transitions(old: dict, new: dict, label_col: str, reason_col: str) -> Counter:
    """Counter of (old state, new state) over every trial in either file."""
    return Counter((state(old.get(n), label_col, reason_col),
                    state(new.get(n), label_col, reason_col))
                   for n in sorted(set(old) | set(new)))


def summary(rows: dict, label_col: str) -> tuple:
    """(labelled, positives)."""
    labs = [(r.get(label_col) or "").strip() for r in rows.values()]
    return sum(1 for x in labs if x in LABELS), sum(1 for x in labs if x == LABELS[0])


def band_of(readout: Optional[date], band_years: int) -> Optional[int]:
    return None if readout is None else readout.year - readout.year % band_years


def band_rates(rows: dict, label_col: str, readout_col: str, band_years: int,
               parse) -> dict:
    """{band start year: (labelled, positives)}, sorted; trials without a readout skipped.
    `parse` turns the readout text into a date or None."""
    out = defaultdict(lambda: [0, 0])
    for r in rows.values():
        lab = (r.get(label_col) or "").strip()
        b = band_of(parse(r.get(readout_col)), band_years)
        if lab not in LABELS or b is None:
            continue
        out[b][0] += 1
        out[b][1] += lab == LABELS[0]
    return {b: tuple(v) for b, v in sorted(out.items())}


def band_shares(rows: dict, reason_col: str, readout_col: str, reason: str,
                band_years: int, parse, among: Iterable[str]) -> dict:
    """{band: (trials in `among`, of them with `reason`)}: e.g. the still-unresolved share."""
    keep = set(among)
    out = defaultdict(lambda: [0, 0])
    for n, r in rows.items():
        if n not in keep:
            continue
        b = band_of(parse(r.get(readout_col)), band_years)
        if b is None:
            continue
        out[b][0] += 1
        out[b][1] += (r.get(reason_col) or "").strip() == reason
    return {b: tuple(v) for b, v in sorted(out.items())}


def trial_routes(agent_rows: Iterable[dict], created: Iterable[int], unii_source: str,
                 resolved_status: str, drug_sep: str, source_sep: str) -> dict:
    """{trial: route} over trials with a resolved tested agent: a new UNII identity among its
    drugs; else an agent resolved through a UNII name; else existing sources only."""
    created = frozenset(created)
    seen = defaultdict(set)
    for r in agent_rows:
        if r.get("agent_status") != resolved_status:
            continue
        drugs = {int(x) for x in (r.get("drugs") or "").split(drug_sep) if x.strip()}
        if drugs & created:
            seen[r["nct_id"]].add(ROUTE_CREATED)
        elif unii_source in (r.get("source") or "").split(source_sep):
            seen[r["nct_id"]].add(ROUTE_UNII_NAME)
        else:
            seen[r["nct_id"]].add(ROUTE_EXISTING)
    return {n: next(x for x in ROUTES if x in s) for n, s in sorted(seen.items())}


def trial_name_class(agent_rows: Iterable[dict], class_of: dict, resolved_status: str,
                     drug_sep: str) -> dict:
    """{trial: name class} over trials with a new UNII identity: the LEAST official class
    among their new identities, so 'official' means a restriction to INN, USAN or coded
    substances would keep the trial's every new identity."""
    out = {}
    for r in agent_rows:
        if r.get("agent_status") != resolved_status:
            continue
        for x in (r.get("drugs") or "").split(drug_sep):
            if not x.strip() or int(x) not in class_of:
                continue
            c = class_of[int(x)]
            prev = out.get(r["nct_id"])
            if prev is None or CLASS_ORDER.index(c) < CLASS_ORDER.index(prev):
                out[r["nct_id"]] = c
    return dict(sorted(out.items()))


def rate(labelled: int, positives: int) -> Optional[float]:
    return None if not labelled else positives / labelled


def band_rates_by_group(rows: dict, group_of: dict, label_col: str, readout_col: str,
                        band_years: int, parse) -> dict:
    """{group: {band: (labelled, positives)}}: band_rates within each group of trials
    (`group_of`: {trial: group}); trials in no group are left out."""
    by = defaultdict(dict)
    for n, r in rows.items():
        g = group_of.get(n)
        if g is not None:
            by[g][n] = r
    return {g: band_rates(v, label_col, readout_col, band_years, parse)
            for g, v in sorted(by.items())}
