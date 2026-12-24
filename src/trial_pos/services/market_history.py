"""D-192 (2026-12-22): step 3(b) and 3(c) for readouts of 2009 to 2016, and the 2017 to 2025 extension. Pure
logic; the script is audit/link_assign_history.py.

What it does. D-173's scorer, fitted on the 2017 to 2025 hand labels exactly as D-173 fitted it (reproduced
first, else nothing is written), scores the history pairs (the history corpus, the history any-filer
documents, BioSpace 2008 to 2018); nothing is refitted on history. Every link is then verified by hand
(D-182, D-184), so the scorer's precision costs only labelling, and recall is what decides.

The rules, fixed before the run (D-192):
  THRESHOLD  PROPOSED_THRESHOLD (0.30, the bottom of D-169's grid) when its lean gap (phase 2 or later
             trials with an event, met minus not met) is within LEAN_LIMIT (D-159's 0.10); otherwise the
             lowest grid threshold above it that is; none -> nothing is written.
  QUEUE      every phase 2 or later trial with an assigned release gets ALL its assigned releases on the
             sheet, in filing order (ties by url). The labeller answers them in that order up to the first
             yes and leaves the rest blank; the trial's event is its earliest yes. A wrong first release
             can no longer hide a right later one (2017 to 2025: 53 of D-184's 109 rejected events had
             another assigned release that was never labelled).
  EXTENSION  2017 to 2025 trials of phase 2 or later with a release assigned at the threshold and no D-184
             yes; a trial whose 0.50 event was left off D-182's sheet (over $10 billion at the readout, or
             unpriced) stays out; D-184's labels stand and its rejected pairs leave the queue.
  BLIND      no return, price, prediction, ticker, size, probability or registry label on any sheet;
             trials ordered by a hash of the NCT number.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

PROPOSED_THRESHOLD = 0.30
LEAN_LIMIT = 0.10                     # D-159's rule on the share with an event, met against not met
HISTORY_FIRST, HISTORY_END = date(2009, 1, 1), date(2017, 1, 1)     # D-187's population, end exclusive
D173_THRESHOLD = 0.50

# D-173 RESULT (run 20261220_1435_market_assign): the fit and the events the history assignment must reproduce
D173_REFERENCE = {
    "trials": 10846, "documents": 21898, "pairs": 63329, "labelled pairs": 2415, "labelled right": 210,
    "accepted at 0.50": 210, "precision at 0.50": 0.82, "recall at 0.50": 0.82,
    "events at 0.50": 848, "phase 2 or later events at 0.50": 761,
}

YES, NO = "yes", "no"
STATE_EVENT, STATE_NONE, STATE_OPEN = "event", "no event", "unanswered before the first yes"


def reproduction_diffs(observed: Mapping, reference: Mapping = D173_REFERENCE) -> list:
    """Every reference figure the observed run does not match exactly (precision and recall at two
    decimals, as logged), as 'name: observed X, logged Y'; an absent figure is a difference."""
    out = []
    for k, ref in reference.items():
        got = observed.get(k)
        if isinstance(ref, float):
            same = got is not None and got == got and round(float(got), 2) == round(ref, 2)
        else:
            same = got == ref
        if not same:
            out.append(f"{k}: observed {got}, logged {ref}")
    return out


def outside_history(completions: Mapping, first: date = HISTORY_FIRST, end: date = HISTORY_END) -> list:
    """NCT numbers whose primary completion is missing or outside [first, end): the history run refuses them."""
    return sorted(n for n, d in completions.items() if d is None or not first <= d < end)


def held_hit_rows(hit_urls: Iterable[str], corpus_rows: Iterable[Mapping], have: Iterable[str]) -> list:
    """D-192's repair: the history any-filer search skipped documents already held in the 2017 to 2025
    corpus, so a hit document held only there reached neither history source. -> those corpus rows
    (hit by a history trial, held by no history source), in the corpus's order, each url once."""
    want, seen, out = set(hit_urls) - set(have), set(), []
    for r in corpus_rows:
        u = r.get("url")
        if u in want and u not in seen:
            seen.add(u)
            out.append(r)
    return out


def lean_gap(events: Iterable[str], labels: Mapping, later: Iterable[str], met: str, not_met: str) -> float:
    """Share of phase 2 or later trials with an event, met minus not met (nan if a group is empty)."""
    ev, later = set(events), list(later)
    share = {}
    for g in (met, not_met):
        pool = [n for n in later if labels.get(n) == g]
        share[g] = sum(1 for n in pool if n in ev) / len(pool) if pool else float("nan")
    return share[met] - share[not_met]


def choose_threshold(lean_by_threshold: Mapping, proposed: float = PROPOSED_THRESHOLD,
                     limit: float = LEAN_LIMIT) -> Optional[float]:
    """THRESHOLD: the proposed one if its lean gap is within the limit, else the lowest grid threshold
    above it that is; a nan gap never passes; None when none does."""
    for t in sorted(t for t in lean_by_threshold if t >= proposed - 1e-9):
        g = lean_by_threshold[t]
        if g == g and abs(g) <= limit:
            return t
    return None


class Item(NamedTuple):
    filed: date
    url: str
    probability: float
    tier: int


def build_queues(assigned: Iterable[Sequence], keep: Optional[Iterable[str]] = None) -> dict:
    """QUEUE: assigned rows (nct, filed, url, probability, tier) -> {nct: (Item, ...) in filing order,
    ties by url}; a pair assigned twice appears once; `keep` limits the trials."""
    keep = set(keep) if keep is not None else None
    by = {}
    for n, filed, url, p, tier in assigned:
        if keep is not None and n not in keep:
            continue
        by.setdefault(n, {})[url] = Item(filed, url, float(p), int(tier))
    return {n: tuple(sorted(v.values(), key=lambda i: (i.filed, i.url))) for n, v in by.items()}


def trial_order_key(nct: str) -> str:
    return hashlib.sha256(f"queue|{nct}".encode("utf-8")).hexdigest()


def sheet_order(queues: Mapping) -> list:
    """(nct, position from 1, length) for every queued pair: trials by a hash of the NCT number, each
    trial's releases in filing order."""
    out = []
    for n in sorted(queues, key=trial_order_key):
        q = queues[n]
        out += [(n, i, len(q)) for i in range(1, len(q) + 1)]
    return out


class QueueResult(NamedTuple):
    events: dict              # nct -> url of the earliest yes
    state: dict               # nct -> STATE_EVENT, STATE_NONE or STATE_OPEN
    problems: list            # (nct, url, what) for answers the rule does not allow


def queue_events(queues: Mapping, answers: Mapping) -> QueueResult:
    """The event of each queue from the labels: answers in filing order up to the first yes. A blank or
    unreadable answer before the first yes leaves the trial open (fail closed); an answer after the
    first yes is a problem (the rule asks for none); every no -> no event."""
    events, state, problems = {}, {}, []
    for n in sorted(queues):
        urls = [i.url if isinstance(i, Item) else i for i in queues[n]]
        st = STATE_NONE
        for k, u in enumerate(urls):
            a = (answers.get((n, u)) or "").strip().lower()
            if a == YES:
                events[n], st = u, STATE_EVENT
                problems += [(n, v, "answered after the first yes") for v in urls[k + 1:]
                             if (answers.get((n, v)) or "").strip()]
                break
            if a != NO:
                st = STATE_OPEN
                problems += [(n, v, "answered after an unanswered earlier release") for v in urls[k + 1:]
                             if (answers.get((n, v)) or "").strip()]
                break
        state[n] = st
    return QueueResult(events, state, problems)


def labelled_rows(queues: Mapping, answers: Mapping) -> list:
    """The (nct, url) pairs a finished queue sheet must have answered: each queue's answers up to and
    including the first yes (all of it when there is none). The spot-check draw is made from these."""
    out = []
    for n in sorted(queues):
        for i in queues[n]:
            u = i.url if isinstance(i, Item) else i
            out.append((n, u))
            if (answers.get((n, u)) or "").strip().lower() == YES:
                break
    return out


def labelling_scope(priced_rows: Iterable[Mapping], excluded_sizes: Iterable[str]) -> set:
    """D-200 (built by D-201): the trials the sheets are labelled for, as (sheet, nct): a release priced (it has a
    symbol) and of a known size under $10 billion, i.e. a size not in excluded_sizes (over $10 billion; unknown)."""
    ex = set(excluded_sizes)
    return {(r["sheet"], r["nct_id"]) for r in priced_rows
            if (r.get("symbol") or "").strip() and (r.get("size") or "") not in ex}


def scope_queues(queues: Mapping, answers: Mapping, scope: Iterable[str]) -> tuple:
    """D-201: (the queues of the trials in D-200's scope, problems), fail closed: a trial in scope without a queue is
    a problem, and so is any answer to a queue outside the scope (it was never to be labelled)."""
    scope = set(scope)
    problems = [(n, "", "in the labelling scope but has no queue") for n in sorted(scope - set(queues))]
    for n in sorted(set(queues) - scope):
        for i in queues[n]:
            u = i.url if isinstance(i, Item) else i
            if (answers.get((n, u)) or "").strip():
                problems.append((n, u, "answered outside the labelling scope"))
    return {n: q for n, q in queues.items() if n in scope}, problems


def extension_queues(queues: Mapping, known: Mapping, excluded: Iterable[str], later: Iterable[str]) -> dict:
    """EXTENSION: queues of phase 2 or later trials not excluded and without a known yes; pairs already
    known no leave the queue; an emptied queue is dropped. known: {(nct, url): 'yes' or 'no'}."""
    excluded, later = set(excluded), set(later)
    has_yes = {n for (n, _u), a in known.items() if (a or "").strip().lower() == YES}
    out = {}
    for n, q in queues.items():
        if n not in later or n in excluded or n in has_yes:
            continue
        rest = tuple(i for i in q if (known.get((n, i.url)) or "").strip().lower() != NO)
        if rest:
            out[n] = rest
    return out


# the release's own exchange and symbol: "(NASDAQ: ABCD)", "(Nasdaq GM: ABCD)", "(NYSE American: ABC)",
# "(NYSE MKT: ABC)", "(AMEX: ABC)", "(OTCQB: ABCD)", "(NASDAQ: ABCD; TSX: ABC)"
_TICKER = re.compile(
    r"\b(NASDAQ|Nasdaq|NYSE|AMEX|OTCQB|OTCQX|OTCBB|OTC)(?:\s+(?:American|MKT|Amex|Arca|GM|GS|CM|Global\s+Market|"
    r"Global\s+Select\s+Market|Capital\s+Market|Global\s+Select|Markets?))?\s*:\s*\"?([A-Z]{1,5}(?:\.[A-Z])?)\b")
_EXCHANGE = {"NASDAQ": "Nasdaq", "NYSE": "NYSE", "AMEX": "NYSE American", "OTCQB": "OTC", "OTCQX": "OTC",
             "OTCBB": "OTC", "OTC": "OTC"}


def stated_tickers(text: str) -> tuple:
    """(exchange, symbol) pairs the text states, in order, each once; exchanges normalised (AMEX and
    'NYSE American' or 'NYSE MKT' -> 'NYSE American'). For sizing 3(d) only: nothing is priced here."""
    out = []
    for m in _TICKER.finditer(text or ""):
        raw = m.group(0)
        ex = _EXCHANGE[m.group(1).upper()]
        if ex == "NYSE" and re.search(r"NYSE\s+(American|MKT|Amex)", raw):
            ex = "NYSE American"
        pair = (ex, m.group(2))
        if pair not in out:
            out.append(pair)
    return tuple(out)
