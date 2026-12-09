"""D-126 (2026-12-09): size the era artefacts in market's labels before fixing any.

Three read-only measures, from the files attempt 3 would use:
1. registration timing against the start: a trial registered well after it started was
   registered knowing more, and in the voluntary-registration era (before ICMJE 2005 and
   FDAAA 2007) mostly by choice. Trials registered after their primary completion are
   already excluded from every label (eligibility, rev 9 §12.20); this measures the rest;
2. feature coverage by readout year: fields the registry added in later schema versions
   are empty for old trials, so a model can read 'missing' as 'old era';
3. time from start to readout: the test side (started 2017+, 5-year window closed by the
   snapshot) can only hold trials that read out fast.
Test-side LABELS are never read: test-side trials appear in counts and coverage only."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Iterable, Mapping, Optional

# FDAAA 801: a trial must be registered within 21 days of enrolling its first participant.
PROSPECTIVE_GRACE_DAYS = 21
# Beyond a year after the start, registration is no longer an administrative lag: the trial
# was registered well into its run.
LATE_REGISTRATION_DAYS = 365
BUCKET_PROSPECTIVE = "registered by start + 21 days"
BUCKET_DURING = "registered 22 days to 1 year after start"
BUCKET_LATE = "registered more than 1 year after start"
BUCKET_UNKNOWN = "registration or start date unknown"
BUCKETS = (BUCKET_PROSPECTIVE, BUCKET_DURING, BUCKET_LATE, BUCKET_UNKNOWN)
BUCKET_SHORT = {BUCKET_PROSPECTIVE: "by start+21d", BUCKET_DURING: "22d to 1y late",
                BUCKET_LATE: "over 1y late", BUCKET_UNKNOWN: "dates unknown"}
# Start-to-readout, in years: the bounds the duration table reports.
DURATION_BOUNDS = (2, 4, 6)
DAYS_PER_YEAR = 365.25


def registration_bucket(submitted: Optional[date], start: Optional[date]) -> str:
    if submitted is None or start is None:
        return BUCKET_UNKNOWN
    lag = (submitted - start).days
    if lag <= PROSPECTIVE_GRACE_DAYS:
        return BUCKET_PROSPECTIVE
    return BUCKET_DURING if lag <= LATE_REGISTRATION_DAYS else BUCKET_LATE


def duration_bucket(start: Optional[date], readout: Optional[date]) -> str:
    if start is None or readout is None:
        return "unknown"
    years = (readout - start).days / DAYS_PER_YEAR
    low = 0
    for b in DURATION_BOUNDS:
        if years < b:
            return f"{low}-{b}y"
        low = b
    return f"{DURATION_BOUNDS[-1]}y+"


def duration_labels() -> tuple:
    edges = (0,) + DURATION_BOUNDS
    return tuple(f"{a}-{b}y" for a, b in zip(edges, edges[1:])) + (f"{DURATION_BOUNDS[-1]}y+",
                                                                    "unknown")


def rates(ids: Iterable, label: Mapping, group_of) -> dict:
    """{group: (n, positives)} over trials with a label."""
    out = defaultdict(lambda: [0, 0])
    for n in ids:
        if n in label:
            g = group_of(n)
            out[g][0] += 1
            out[g][1] += int(label[n])
    return {g: tuple(v) for g, v in out.items()}


def coverage_by_year(rows: Mapping, ids: Iterable, year_of, features: Iterable) -> dict:
    """{feature: {year: share of trials with a non-empty value}} over `ids` that have a
    features row and a year."""
    per_year = defaultdict(list)
    for n in ids:
        y = year_of(n)
        if y is not None and n in rows:
            per_year[y].append(rows[n])
    out = {}
    for f in features:
        out[f] = {y: sum(1 for r in rs if (r.get(f) or "") != "") / len(rs)
                  for y, rs in sorted(per_year.items())}
    return out


def largest_swings(coverage: Mapping, top: int) -> list:
    """[(feature, max share - min share, {year: share})], largest swing first, ties by name."""
    rows = [(f, (max(c.values()) - min(c.values())) if c else 0.0, c)
            for f, c in coverage.items()]
    return sorted(rows, key=lambda r: (-r[1], r[0]))[:top]


def counts(ids: Iterable, group_of) -> Counter:
    return Counter(group_of(n) for n in ids)


# Readout-year bins at the registration milestones: ICMJE required registration from 2005,
# FDAAA from late 2007; then three-year bins; 2017 is the split and FDAAA's final rule.
YEAR_BINS = ((None, 2004), (2005, 2007), (2008, 2010), (2011, 2013), (2014, 2016), (2017, None))


def _bin_name(lo, hi) -> str:
    if lo is None:
        return f"<={hi}"
    return f"{lo}+" if hi is None else f"{lo}-{hi}"


def year_bin(year) -> Optional[str]:
    """The YEAR_BINS name holding `year`; None without a year."""
    if year is None:
        return None
    for lo, hi in YEAR_BINS:
        if (lo is None or year >= lo) and (hi is None or year <= hi):
            return _bin_name(lo, hi)
    return None


def bin_labels() -> tuple:
    return tuple(_bin_name(lo, hi) for lo, hi in YEAR_BINS)


# D-127 (2026-12-09): a feature whose filled share differs by this much between two readout
# eras cannot mean the same thing in both (the probe: arms fields 0.43 before 2008, 1.00
# after; is_fda_regulated 0.00-0.12 until 2016, 0.72 after). Decided on coverage only, never
# on labels.
ERA_SWING_MAX = 0.30


def era_dependent(coverage: Mapping, max_swing: float = ERA_SWING_MAX) -> list:
    """Sorted names of the features whose coverage swing across eras is max_swing or more."""
    return sorted(f for f, c in coverage.items()
                  if c and max(c.values()) - min(c.values()) >= max_swing)


def adopt_feature_set(today: Mapping, variant: Mapping) -> Optional[bool]:
    """D-127's rule, fixed before the run: the variant beats today on BOTH looks.
    {'valid': Brier, 'early': Brier}; None when one is missing."""
    try:
        return bool(variant["valid"] < today["valid"] and variant["early"] < today["early"])
    except KeyError:
        return None


def overshoot_halved(gap_today: float, gap_variant: float) -> bool:
    """D-127's 'not good if': the early look's calibration gap (mean predicted - observed)
    must shrink by at least half in size."""
    return abs(gap_variant) <= abs(gap_today) / 2
