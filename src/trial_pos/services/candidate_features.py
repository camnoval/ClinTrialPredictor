"""Candidate features for the D-81 screen: factors beyond the drug, each read AS OF the trial's
own registration. Pure: the screen script reads the files and calls these.

Seven groups, each judged on its own by the screen (never on the test side):
  A stop history         how often the sponsor's, the sites', the countries' and the drug's
                         EARLIER trials stopped early, and why (accrual, efficacy or safety,
                         business), counting only stops already known at registration;
  B site track record    the share of the sites' earlier trials that met their endpoints,
                         from results public before registration;
  C title design         what the title says the trial is: non-inferiority, equivalence,
                         bioequivalence, pharmacokinetic, extension, first in human, dose
                         escalation, pilot, refractory population, adjuvant or maintenance;
  D development pace     days since the drug's previous trial, how many sponsors and how
                         many disease categories its earlier trials spread over;
  E disease track record the share of earlier trials of the same phase and disease category
                         that met their endpoints;
  F site environment     competing trials at the same sites in the same disease in the year
                         before; the share of sites the sponsor has used before; how focused
                         the sponsor is on this disease;
  G eligibility detail   inclusion and exclusion items counted apart; a performance-status
                         requirement; a prior-therapy condition; laboratory thresholds.

Rules every group keeps (D-81): another trial's facts count only from the day they were
public; the trial's own status, dates after registration and results are never read; shares
are Laplace-shrunk (trial_features.laplace_share), so one earlier trial cannot read 0 or 1;
no earlier trial gives None (unknown), never 0.
"""
from __future__ import annotations

import re
import statistics
from bisect import bisect_left
from datetime import date, timedelta
from typing import Iterable, Mapping, NamedTuple, Optional

from trial_pos.services.eligibility import years_after
from trial_pos.services.trial_features import (
    KIND_NUMERIC, KIND_TRISTATE, FeatureSpec, _LIST_ITEM, laplace_share,
)

GROUP_STOP = "cand_stop_history"
GROUP_SITE_RECORD = "cand_site_track_record"
GROUP_TITLE = "cand_title_design"
GROUP_PACE = "cand_development_pace"
GROUP_DISEASE_RECORD = "cand_disease_track_record"
GROUP_SITE_ENV = "cand_site_environment"
GROUP_ELIGIBILITY = "cand_eligibility_detail"
CANDIDATE_GROUPS = (GROUP_STOP, GROUP_SITE_RECORD, GROUP_TITLE, GROUP_PACE,
                    GROUP_DISEASE_RECORD, GROUP_SITE_ENV, GROUP_ELIGIBILITY)

# ---- A: closures (how an earlier trial ended, and from when that was public) ----------------
STOPPED_STATUSES = frozenset({"terminated", "withdrawn", "suspended"})
COMPLETED_STATUSES = frozenset({"completed"})
DATE_ACTUAL = "actual"
# 42 CFR 11.64(a)(1)(ii): a change in overall recruitment status must be updated on
# ClinicalTrials.gov within 30 calendar days. A stop counts from its actual completion date
# plus this; a stop with no actual date counts from the record's last public update, which
# is never earlier than the stop became public.
STATUS_UPDATE_DAYS = 30
REASON_ACCRUAL = "accrual"
REASON_EFFICACY_SAFETY = "efficacy_or_safety"
REASON_BUSINESS = "business"
REASON_OTHER = "other_or_none"
_REASONS = (
    (REASON_ACCRUAL, re.compile(r"enrol|enroll|accru|recruit|participants? (were|was) not|"
                                r"lack of (patients|subjects|participants)", re.I)),
    (REASON_EFFICACY_SAFETY, re.compile(r"futil|efficacy|interim analysis|lack of (benefit|"
                                        r"effect)|safety|adverse|toxicit|risk", re.I)),
    (REASON_BUSINESS, re.compile(r"business|sponsor decision|strategic|funding|financ|"
                                 r"portfolio|commercial|company decision|budget", re.I)),
)


class Closure(NamedTuple):
    known: date                   # the day the ending was public
    stopped: bool
    reason: str                   # one of the REASON_* (REASON_OTHER for a completion)


def stop_reason(why) -> str:
    """The first matching class of a why_stopped text, in _REASONS order."""
    t = str(why or "")
    for name, pattern in _REASONS:
        if pattern.search(t):
            return name
    return REASON_OTHER


def closure(status, completion: Optional[date], completion_type, primary: Optional[date],
            primary_type, last_update_posted: Optional[date], why) -> Optional[Closure]:
    """How a trial ended and from when that was public; None if it has not ended or the day
    cannot be told."""
    s = str(status or "").strip().casefold()
    if s not in STOPPED_STATUSES | COMPLETED_STATUSES:
        return None
    lag = timedelta(days=STATUS_UPDATE_DAYS)
    actual = None
    if completion is not None and str(completion_type or "").casefold() == DATE_ACTUAL:
        actual = completion
    elif primary is not None and str(primary_type or "").casefold() == DATE_ACTUAL:
        actual = primary
    known = actual + lag if actual is not None else last_update_posted
    if known is None:
        return None
    stopped = s in STOPPED_STATUSES
    return Closure(known, stopped, stop_reason(why) if stopped else REASON_OTHER)


class PrefixHistory:
    """key -> dated 0/1 events, answered by prefix sums: (events, positives) strictly before
    a day. Built once; each query is a binary search, so it scales to sites with thousands
    of earlier trials. The asking trial's own event is removed by the caller's `own`."""

    def __init__(self, entries: Iterable[tuple]):
        by = {}
        for key, when, positive in entries:
            if key in ("", None) or when is None:
                continue
            by.setdefault(key, []).append((when.toordinal(), 1 if positive else 0))
        self._days, self._cum = {}, {}
        for k in sorted(by):
            ev = sorted(by[k])
            self._days[k] = [d for d, _p in ev]
            total, cum = 0, []
            for _d, p in ev:
                total += p
                cum.append(total)
            self._cum[k] = cum

    def counts(self, key, before: date, own: Optional[tuple] = None) -> tuple:
        """(n, positives) of events strictly before `before`; `own` = (day, positive) of the
        asking trial's own event under this key, removed when it falls inside."""
        days = self._days.get(key)
        if not days:
            return 0, 0
        i = bisect_left(days, before.toordinal())
        n, pos = i, (self._cum[key][i - 1] if i else 0)
        if own is not None and own[0] is not None and own[0] < before:
            n, pos = n - 1, pos - (1 if own[1] else 0)
        return n, pos

    def share(self, key, before: date, own: Optional[tuple] = None) -> Optional[float]:
        n, pos = self.counts(key, before, own)
        return laplace_share(pos, n) if n > 0 else None


def median_share(history: PrefixHistory, keys: Iterable, before: Optional[date],
                 own: Optional[tuple] = None) -> Optional[float]:
    """Median over keys (sites, countries) of each key's share; keys without an earlier event
    are left out; None when none has one."""
    if before is None:
        return None
    vals = [v for v in (history.share(k, before, own) for k in sorted(set(keys))
                        if k not in ("", None)) if v is not None]
    return float(statistics.median(vals)) if vals else None


def largest_share(history: PrefixHistory, keys: Iterable, before: Optional[date],
                  own: Optional[tuple] = None) -> Optional[float]:
    """The share under the key with the most earlier events (a drug's several name keys name
    one drug, so pooling would count its trials two or three times); ties by key order."""
    if before is None:
        return None
    best = None
    for k in sorted(set(keys) - {"", None}):
        n, pos = history.counts(k, before, own)
        if n > 0 and (best is None or n > best[0]):
            best = (n, pos)
    return laplace_share(best[1], best[0]) if best else None


# ---- C: title design ----------------------------------------------------------------------
TITLE_TERMS = (
    ("title_non_inferiority", r"non[- ]?inferior"),
    ("title_equivalence", r"(?<!bio)(?<!bio-)equivalen"),
    ("title_bioequivalence", r"bio[- ]?equivalen|bio[- ]?availab"),
    ("title_pharmacokinetic", r"pharmacokinetic|(?<![a-z])pk(?![a-z])"),
    ("title_extension", r"(?<![a-z])extension(?![a-z])|long[- ]term (safety|follow)"),
    ("title_first_in_human", r"first[- ]in[- ](human|man)"),
    ("title_dose_escalation", r"dose[- ](escalation|finding|ranging)"),
    ("title_pilot", r"(?<![a-z])pilot(?![a-z])|feasibility"),
    ("title_refractory", r"refractory|relapsed|recurrent|resistant|previously treated|"
                         r"second[- ]line"),
    ("title_adjuvant_or_maintenance", r"adjuvant|maintenance"),
)
_TITLE = tuple((n, re.compile(p, re.I)) for n, p in TITLE_TERMS)


def title_features(brief, official) -> dict:
    """Flags over the brief and official titles together; None for every flag when both are
    blank."""
    t = " ".join(str(x or "") for x in (brief, official)).strip()
    if not t:
        return {n: None for n, _p in _TITLE}
    return {n: bool(p.search(t)) for n, p in _TITLE}


# ---- D: development pace ------------------------------------------------------------------
class DrugTimeline:
    """name key -> earlier trials (registered, nct_id, lead sponsor, disease codes)."""

    def __init__(self, entries: Iterable[tuple]):
        by = {}
        for key, registered, nct, sponsor, codes in entries:
            if key in ("", None) or registered is None:
                continue
            by.setdefault(key, {})[nct] = (registered, nct, sponsor or "", frozenset(codes))
        self._by = {k: sorted(v.values()) for k, v in sorted(by.items())}
        self._days = {k: [e[0] for e in v] for k, v in self._by.items()}

    def pace(self, keys: Iterable, registered: Optional[date], own_nct: str,
             lookback_years: int) -> dict:
        keys = sorted(set(keys) - {"", None})
        none = {"drug_days_since_previous_trial": None, "drug_prior_sponsors": None,
                "drug_prior_disease_categories": None}
        if not keys or registered is None:
            return none
        lo = years_after(registered, -lookback_years)
        seen = {}
        for k in keys:
            ds = self._days.get(k, [])
            for e in self._by.get(k, [])[bisect_left(ds, lo):bisect_left(ds, registered)]:
                if e[1] != own_nct:
                    seen[e[1]] = e
        if not seen:
            return {"drug_days_since_previous_trial": None, "drug_prior_sponsors": 0,
                    "drug_prior_disease_categories": 0}
        latest = max(e[0] for e in seen.values())
        return {"drug_days_since_previous_trial": (registered - latest).days,
                "drug_prior_sponsors": len({e[2] for e in seen.values() if e[2]}),
                "drug_prior_disease_categories": len(set().union(*(e[3] for e in
                                                                    seen.values())))}


# ---- F: site environment ------------------------------------------------------------------
COMPETITION_WINDOW_YEARS = 1      # trials recruiting the same patients at the same time


class DatedIndex:
    """key -> sorted registration days; counts in a half-open window [lo, hi)."""

    def __init__(self, entries: Iterable[tuple]):
        by = {}
        for key, when in entries:
            if key not in ("", None) and when is not None:
                by.setdefault(key, []).append(when.toordinal())
        self._days = {k: sorted(v) for k, v in sorted(by.items())}

    def count(self, key, lo: date, hi: date) -> int:
        d = self._days.get(key, [])
        return bisect_left(d, hi.toordinal()) - bisect_left(d, lo.toordinal())


def site_competition(index: DatedIndex, sites: Iterable[str], codes: Iterable[str],
                     registered: Optional[date],
                     window_years: int = COMPETITION_WINDOW_YEARS) -> Optional[float]:
    """Median over the trial's sites of the most trials registered at that site in one of its
    disease categories in the window before registration (the trial itself is registered ON
    the window's end, so it is never counted). None without a site, a category or a date."""
    sites, codes = sorted(set(sites) - {""}), sorted(set(codes))
    if not sites or not codes or registered is None:
        return None
    lo = years_after(registered, -window_years)
    return float(statistics.median(max(index.count((s, c), lo, registered) for c in codes)
                                   for s in sites))


def sponsor_familiarity(index: DatedIndex, sponsor: str, sites: Iterable[str],
                        registered: Optional[date], lookback_years: int) -> Optional[float]:
    """Share of the trial's sites at which the same lead sponsor registered a trial in the
    lookback before this one."""
    sites = sorted(set(sites) - {""})
    if not sites or not sponsor or registered is None:
        return None
    lo = years_after(registered, -lookback_years)
    return sum(index.count((sponsor, s), lo, registered) > 0 for s in sites) / len(sites)


def ratio(part, whole) -> Optional[float]:
    """part / whole from two feature cells; None when either is unknown or whole is 0."""
    try:
        p, w = float(part), float(whole)
    except (TypeError, ValueError):
        return None
    return p / w if w > 0 else None


# ---- G: eligibility detail ------------------------------------------------------------------
_EXCLUSION_HEAD = re.compile(r"exclusion criteria", re.I)
_PERFORMANCE = re.compile(r"(?<![a-z])(ecog|karnofsky|zubrod|lansky|performance status)"
                          r"(?![a-z])", re.I)
_PRIOR_THERAPY = re.compile(r"previously (treated|untreated)|prior (systemic )?(therapy|"
                            r"treatment|chemotherapy|regimen)|treatment[- ]na[i\u00ef]ve|"
                            r"first[- ]line|second[- ]line|refractory", re.I)
_LAB = re.compile(r"(?<![a-z])(uln|upper limit of normal|x ?10\^?9|/mm3|/\u00b5l|/ul|mg/dl|"
                  r"g/dl|\u00b5mol/l|umol/l|ml/min)(?![a-z])", re.I)


def eligibility_detail(criteria) -> dict:
    t = str(criteria or "").strip()
    names = ("n_inclusion_items", "n_exclusion_items", "performance_status_required",
             "prior_therapy_condition", "n_lab_thresholds")
    if not t:
        return {n: None for n in names}
    m = _EXCLUSION_HEAD.search(t)
    inc, exc = (t[:m.start()], t[m.end():]) if m else (t, "")
    items = lambda s: sum(bool(_LIST_ITEM.match(line)) for line in s.splitlines())  # noqa: E731
    return {"n_inclusion_items": items(inc), "n_exclusion_items": items(exc) if m else None,
            "performance_status_required": bool(_PERFORMANCE.search(t)),
            "prior_therapy_condition": bool(_PRIOR_THERAPY.search(t)),
            "n_lab_thresholds": len(_LAB.findall(t))}


# ---- the specs the screen fits ----------------------------------------------------------------
_SRC_OTHER_TRIALS = (("other_trials", "status_dated_by_actual_completion"),)
_SRC_OUTCOMES = (("other_trials", "endpoint_outcome_dated_by_results_posting"),)
_SRC_REGISTRY = (("other_trials", "registration_date"),)


def candidate_specs() -> tuple:
    """Every candidate feature, grouped. Sources name OTHER trials' dated facts, or the
    trial's own registration text."""
    num, tri = KIND_NUMERIC, KIND_TRISTATE
    s = []
    for who in ("sponsor", "site", "country", "drug"):
        s.append(FeatureSpec(f"{who}_prior_stop_share", GROUP_STOP, num, _SRC_OTHER_TRIALS,
                             f"{who}'s earlier trials that stopped early (shrunk share)"))
    for who, reason in (("sponsor", REASON_ACCRUAL), ("site", REASON_ACCRUAL),
                        ("drug", REASON_EFFICACY_SAFETY), ("sponsor", REASON_BUSINESS)):
        s.append(FeatureSpec(f"{who}_prior_{reason}_stop_share", GROUP_STOP, num,
                             _SRC_OTHER_TRIALS, f"{who}'s earlier stops for {reason}"))
    s.append(FeatureSpec("site_track_record", GROUP_SITE_RECORD, num, _SRC_OUTCOMES,
                         "median over sites of their earlier endpoint-met share"))
    for n, _p in TITLE_TERMS:
        s.append(FeatureSpec(n, GROUP_TITLE, tri, (("studies", "brief_title"),
                                                   ("studies", "official_title")), n))
    for n in ("drug_days_since_previous_trial", "drug_prior_sponsors",
              "drug_prior_disease_categories"):
        s.append(FeatureSpec(n, GROUP_PACE, num, _SRC_REGISTRY, n))
    s.append(FeatureSpec("disease_track_record", GROUP_DISEASE_RECORD, num, _SRC_OUTCOMES,
                         "earlier endpoint-met share in the same phase and category"))
    for n in ("site_competition", "sponsor_site_familiarity", "sponsor_disease_focus"):
        s.append(FeatureSpec(n, GROUP_SITE_ENV, num, _SRC_REGISTRY, n))
    for n, k in (("n_inclusion_items", num), ("n_exclusion_items", num),
                 ("performance_status_required", tri), ("prior_therapy_condition", tri),
                 ("n_lab_thresholds", num)):
        s.append(FeatureSpec(n, GROUP_ELIGIBILITY, k, (("eligibilities", "criteria"),), n))
    return tuple(s)


def specs_of(group: str) -> tuple:
    if group not in CANDIDATE_GROUPS:
        raise ValueError(f"{group!r} is not a candidate group")
    return tuple(x for x in candidate_specs() if x.group == group)


# ---- D-81's screen rule ---------------------------------------------------------------------
def screen_level(n_groups: int, base_level: float) -> float:
    """Bonferroni: one interval level that keeps the chance of ANY false pass among the
    groups judged for one target at about 1 - base_level."""
    if n_groups < 1 or not 0 < base_level < 1:
        raise ValueError("need at least one group and a level strictly between 0 and 1")
    return 1 - (1 - base_level) / n_groups


def passes_screen(valid_interval: tuple, early_difference: Optional[float]) -> Optional[bool]:
    """D-81: a group passes when the interval of (with it minus without it) validation Brier
    lies wholly below 0 AND the earlier inner slice moves the same way. None when either
    cannot be computed (it does not pass)."""
    lo, hi = valid_interval
    if early_difference is None or any(v != v for v in (lo, hi, early_difference)):
        return None
    return hi < 0 and early_difference < 0
