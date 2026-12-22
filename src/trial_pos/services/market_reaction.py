"""D-154 (2026-12-16): the model against the stock market's reaction to readout announcements,
on test-side trials (D-153, signed with the owner's changes). Pure; the callers own files and
the network.

THE QUESTION. At a sponsor's readout announcement, does the abnormal return of its stock rise
with the model's prediction? A market that had already priced what the model knows shows no
slope. Report-only: nothing here is a feature, nothing is adopted or refit.

AVAILABLE AT PREDICTION, OR NOT USED (the owner, D-154). The prediction is made after the trial's
primary completion and before its announcement. So the POPULATION is defined only by facts
known then, and never by whether or when a result was posted (posting comes after the readout
and follows the outcome):
  - a drug trial (its registered intervention types);
  - registered on or before its primary completion (registration date, primary completion);
  - an ACTUAL start on or after the split boundary (D-59's test side: the model never saw it);
  - an ACTUAL primary completion no later than LATEST_PRIMARY_COMPLETION, so the whole search
    window lies inside the pinned form indexes (sec_filings.LAST_QUARTER).
Endpoint met's posting rules (a posted analysis, a headline tier) and its endpoint gate (which
reads the current primary outcome titles, editable after a readout) are NOT applied. Labels are
read only to check selection (step 1) and the events (step 4's validity check).

SMALL AND BIG SPONSORS (the owner: three measurements, small, big and combined; the size rule
splits, it never filters). A matched sponsor is SMALL when it led at most SMALL_MAX_OTHER_TRIALS
other phase 2-or-later trials REGISTERED in the SIZE_LOOKBACK_YEARS before this trial's own
registration (half-open: same-day trials and the trial itself excluded), all matched to the
same CIK: known at registration. BIG otherwise.

THE REACH FUNNEL (step 1, counts only). Each trial stops at the first stage it fails:
industry lead sponsor; matched to an SEC filer by name (D-142's tier A); a periodic report in
the STALE_DAYS before its primary completion (still a reporting company then); a current report
(8-K or 6-K) inside the search window; a CURRENT ticker (SEC's ticker file keeps survivors
only, so this stage is where delisted and acquired companies leave: measured, by label).

THE RULE OF STEP 1, fixed before the run: NOT GOOD if the reachable share of the population
differs by more than LABEL_GAP_MAX between trials that met and trials that did not (D-134's
rule): reaching a stock would then follow the outcome. There is no size floor (the owner).
"""
from __future__ import annotations

import json
import math
import random
from bisect import bisect_left
from collections import Counter
from datetime import date, timedelta
from typing import Iterable, Mapping, NamedTuple, Optional

from trial_pos.services import sec_filings as SEC
from trial_pos.services import sponsor_coverage as S
from trial_pos.services.aact_fields import registered_after_primary_completion
from trial_pos.services.advancement_label import PHASE_RANK
from trial_pos.services.eligibility import normalize_phase
from trial_pos.services.population import is_actual_date, parse_date, tribool
from trial_pos.services.training_design import SPLIT_BOUNDARY

# ---- the search window and the population -----------------------------------------------
# A readout announcement follows primary completion by weeks to months; a trial stopped early
# can announce just before its recorded date.
WINDOW_BEFORE_DAYS = 30
WINDOW_AFTER_DAYS = 365


def quarter_end(year: int, quarter: int) -> date:
    """The last day of a calendar quarter."""
    nxt = date(year + 1, 1, 1) if quarter == 4 else date(year, 3 * quarter + 1, 1)
    return nxt - timedelta(days=1)


LAST_INDEX_DAY = quarter_end(*SEC.LAST_QUARTER)       # 2026-09-30, the last pinned quarter's
LATEST_PRIMARY_COMPLETION = LAST_INDEX_DAY - timedelta(days=WINDOW_AFTER_DAYS)
STARTED_FROM = SPLIT_BOUNDARY

IN_POPULATION = ""
NOT_DRUG = "not a drug trial"
NO_REGISTRATION = "registration date unknown"
REGISTERED_LATE = "registered after its primary completion"
TIMING_UNKNOWN = "registration against primary completion unknown"
START_BEFORE = "started before the split boundary (training era)"
START_NOT_ACTUAL = "start absent or not actual"
COMPLETION_NOT_ACTUAL = "primary completion absent or not actual"
COMPLETION_TOO_LATE = "primary completion after the last date the pinned indexes can cover"
NO_FEATURES = "not in the features file"
POPULATION_REASONS = (NOT_DRUG, NO_REGISTRATION, REGISTERED_LATE, TIMING_UNKNOWN,
                      START_NOT_ACTUAL, START_BEFORE, COMPLETION_NOT_ACTUAL,
                      COMPLETION_TOO_LATE, NO_FEATURES)
# The columns the population reads, and nothing else: a test checks a row holding only these.
POPULATION_COLUMNS = ("is_drug_trial", "start_date", "start_date_type",
                      "primary_completion_date", "primary_completion_date_type")


def population_reason(row: Mapping, registered: Optional[date], has_features: bool) -> str:
    """'' when the trial is in the pre-readout population, else the first reason it is not.
    `row` is the trial's AACT row (POPULATION_COLUMNS); `registered` its first-submitted date."""
    if tribool(row.get("is_drug_trial")) is not True:
        return NOT_DRUG
    if registered is None:
        return NO_REGISTRATION
    late = registered_after_primary_completion(registered.isoformat(),
                                               row.get("primary_completion_date"),
                                               row.get("primary_completion_date_type"))
    if late is None:
        return TIMING_UNKNOWN
    if late:
        return REGISTERED_LATE
    start = parse_date(row.get("start_date"))
    if start is None or is_actual_date(row.get("start_date_type")) is not True:
        return START_NOT_ACTUAL
    if start < STARTED_FROM:
        return START_BEFORE
    done = parse_date(row.get("primary_completion_date"))
    if done is None or is_actual_date(row.get("primary_completion_date_type")) is not True:
        return COMPLETION_NOT_ACTUAL
    if done > LATEST_PRIMARY_COMPLETION:
        return COMPLETION_TOO_LATE
    if not has_features:
        return NO_FEATURES
    return IN_POPULATION


# ---- D-167 (2026-12-18): the widened population -------------------------------------------------
# The owner: the population is every trial whose outcome was unknown when the model was trained,
# not only those started after the boundary. A trial that started before the boundary but
# completed its primary endpoint on or after it (D-58's straddler) is as unseen by the model as a
# test-side trial: the model trained only on outcomes known before the boundary. A trial whose
# outcome WAS known before the boundary (it trained the model) is never in it.
POPULATION_BASE, POPULATION_WIDENED = "base", "widened"
POPULATIONS = (POPULATION_BASE, POPULATION_WIDENED)
COMPLETED_BEFORE = "primary completion before the split boundary (outcome could have trained the model)"
TRAINED_ON = "on the model's training side (its outcome was known before the boundary)"
START_ABSENT = "start date absent"
WIDENED_REASONS = (NOT_DRUG, NO_REGISTRATION, REGISTERED_LATE, TIMING_UNKNOWN, START_ABSENT,
                   START_NOT_ACTUAL, COMPLETION_NOT_ACTUAL, COMPLETED_BEFORE, COMPLETION_TOO_LATE,
                   TRAINED_ON, NO_FEATURES)


def population_reason_widened(row: Mapping, registered: Optional[date], has_features: bool,
                              trained_on: bool) -> str:
    """D-167: '' when the trial is in the widened population, else the first reason it is not.
    As population_reason, except the start: any start before the boundary (ACTUAL or not) is
    kept when the primary completion is ACTUAL and on or after the boundary; a start on or after
    the boundary must be ACTUAL, as before. `trained_on`: the trial is on the target's training side."""
    if tribool(row.get("is_drug_trial")) is not True:
        return NOT_DRUG
    if registered is None:
        return NO_REGISTRATION
    late = registered_after_primary_completion(registered.isoformat(),
                                               row.get("primary_completion_date"),
                                               row.get("primary_completion_date_type"))
    if late is None:
        return TIMING_UNKNOWN
    if late:
        return REGISTERED_LATE
    start = parse_date(row.get("start_date"))
    if start is None:
        return START_ABSENT
    if start >= STARTED_FROM and is_actual_date(row.get("start_date_type")) is not True:
        return START_NOT_ACTUAL
    done = parse_date(row.get("primary_completion_date"))
    if done is None or is_actual_date(row.get("primary_completion_date_type")) is not True:
        return COMPLETION_NOT_ACTUAL
    if done < STARTED_FROM:
        return COMPLETED_BEFORE
    if done > LATEST_PRIMARY_COMPLETION:
        return COMPLETION_TOO_LATE
    if trained_on:
        return TRAINED_ON
    if not has_features:
        return NO_FEATURES
    return IN_POPULATION


# ---- D-187 (2026-12-21): the history population, step 3a of D-181's plan -------------------------
# Readouts of 2009 to 2016, each scored by its own rolling-origin model (D-186): every drug trial
# registered before its primary completion, that completion ACTUAL and inside 2009 to 2016 (2008 has
# no model), with a features row. A trial completing in year Y was never in origin Y's training set
# (its outcome could not be known before 1 January Y), so no training-side exclusion is needed.
POPULATION_HISTORY = "history"
POPULATIONS = (POPULATION_BASE, POPULATION_WIDENED, POPULATION_HISTORY)
HISTORY_FROM, HISTORY_TO = date(2009, 1, 1), date(2017, 1, 1)
COMPLETED_OUTSIDE_HISTORY = "primary completion outside 2009 to 2016 (no rolling-origin model)"
HISTORY_REASONS = (NOT_DRUG, NO_REGISTRATION, REGISTERED_LATE, TIMING_UNKNOWN, START_ABSENT,
                   COMPLETION_NOT_ACTUAL, COMPLETED_OUTSIDE_HISTORY, NO_FEATURES)


def population_reason_history(row: Mapping, registered: Optional[date], has_features: bool) -> str:
    """D-187: '' when the trial is in the history population, else the first reason it is not."""
    if tribool(row.get("is_drug_trial")) is not True:
        return NOT_DRUG
    if registered is None:
        return NO_REGISTRATION
    late = registered_after_primary_completion(registered.isoformat(),
                                               row.get("primary_completion_date"),
                                               row.get("primary_completion_date_type"))
    if late is None:
        return TIMING_UNKNOWN
    if late:
        return REGISTERED_LATE
    if parse_date(row.get("start_date")) is None:
        return START_ABSENT
    done = parse_date(row.get("primary_completion_date"))
    if done is None or is_actual_date(row.get("primary_completion_date_type")) is not True:
        return COMPLETION_NOT_ACTUAL
    if not HISTORY_FROM <= done < HISTORY_TO:
        return COMPLETED_OUTSIDE_HISTORY
    if not has_features:
        return NO_FEATURES
    return IN_POPULATION


# D-188 (2026-12-21): in the history population a company gone since keeps no current ticker, yet its
# releases are in SEC's archive. Such a trial (it passed every SEC stage and failed only the ticker) is
# kept for the corpus with no ticker; its ticker is dated at pricing from the release's own text, the
# filer's name on the filing date and the price source's record (D-187), or the event is not priced.
NO_TICKER_BASIS = "no current ticker: dated at pricing (D-188)"


def dated_at_pricing(r) -> bool:
    """D-188: a trial that failed ONLY the current-ticker stage (a Reach with its CIK)."""
    return r.stage == STAGE_TICKER and r.cik is not None


def in_base_population(row: Mapping) -> bool:
    """True when a widened-population trial is also in D-154's base population (an ACTUAL start on
    or after the boundary): the run reports both, so the base figures stay comparable."""
    start = parse_date(row.get("start_date"))
    return start is not None and start >= STARTED_FROM and is_actual_date(row.get("start_date_type")) is True


def search_window(primary_completion: date) -> tuple:
    """-> (first day, last day), both inclusive."""
    return (primary_completion - timedelta(days=WINDOW_BEFORE_DAYS),
            primary_completion + timedelta(days=WINDOW_AFTER_DAYS))


# ---- SEC's current ticker file ------------------------------------------------------------
TICKER_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
LOCAL_DIR = "data/market"
TICKER_FILE = "company_tickers_exchange.json"
TICKER_MANIFEST = "tickers.manifest.json"
TICKER_FIELDS = ("cik", "ticker", "exchange")
MAX_MALFORMED_SHARE = 0.001


def parse_tickers(body: bytes) -> tuple:
    """SEC's company_tickers_exchange.json -> ({cik: ((ticker, exchange), ...) sorted}, audit).
    Raises ValueError when it is not that file (not JSON, no fields or data, a field missing,
    no row, or over MAX_MALFORMED_SHARE malformed rows)."""
    try:
        doc = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"not JSON: {e}") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("fields"), list) \
            or not isinstance(doc.get("data"), list):
        raise ValueError("no 'fields' and 'data' lists: not SEC's ticker file")
    missing = [f for f in TICKER_FIELDS if f not in doc["fields"]]
    if missing:
        raise ValueError(f"fields {missing} missing from {doc['fields']}")
    at = {f: doc["fields"].index(f) for f in TICKER_FIELDS}
    out, bad = {}, 0
    for row in doc["data"]:
        try:
            cik = int(row[at["cik"]])
            ticker = str(row[at["ticker"]] or "").strip().upper()
            exchange = str(row[at["exchange"]] or "").strip()
        except (TypeError, ValueError, IndexError):
            bad += 1
            continue
        if cik <= 0 or not ticker:
            bad += 1
            continue
        out.setdefault(cik, set()).add((ticker, exchange))
    rows = len(doc["data"])
    if not rows or not out:
        raise ValueError("no ticker row")
    if bad / rows > MAX_MALFORMED_SHARE:
        raise ValueError(f"{bad:,} of {rows:,} rows malformed")
    return ({k: tuple(sorted(v)) for k, v in out.items()},
            {"rows": rows, "malformed": bad, "ciks": len(out)})


# ---- small and big sponsors ----------------------------------------------------------------
SIZE_LOOKBACK_YEARS = 3
SIZE_MIN_PHASE_RANK = PHASE_RANK["PHASE2"]
SMALL_MAX_OTHER_TRIALS = 5
SMALL, BIG, SIZE_UNKNOWN = "small", "big", "size unknown"
GROUPS = (SMALL, BIG)
COMBINED = "combined"


def counts_toward_size(phase) -> bool:
    """A phase 2-or-later trial (PHASE2, PHASE2/PHASE3, PHASE3, PHASE4)."""
    return PHASE_RANK.get(normalize_phase(phase) or "", -1) >= SIZE_MIN_PHASE_RANK


def sponsor_trials(trials: Iterable[tuple]) -> dict:
    """(nct_id, cik, registered date, phase) rows -> {cik: sorted ((date, nct_id), ...)} for the
    trials that count toward size (dated, phase 2 or later)."""
    out = {}
    for nct, cik, reg, phase in trials:
        if cik is not None and reg is not None and counts_toward_size(phase):
            out.setdefault(cik, []).append((reg, nct))
    return {k: tuple(sorted(v)) for k, v in out.items()}


def years_before(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:                 # 29 February
        return d.replace(year=d.year - years, day=28)


def other_trials(nct: str, registered: Optional[date], dated: tuple) -> Optional[int]:
    """How many of the sponsor's counted trials (other than `nct`) were registered in the
    SIZE_LOOKBACK_YEARS before `registered`, half-open: [registered - years, registered)."""
    if registered is None:
        return None
    lo = bisect_left(dated, (years_before(registered, SIZE_LOOKBACK_YEARS), ""))
    hi = bisect_left(dated, (registered, ""))
    return sum(1 for _, n in dated[lo:hi] if n != nct)


def size_class(n_other: Optional[int]) -> str:
    if n_other is None:
        return SIZE_UNKNOWN
    return SMALL if n_other <= SMALL_MAX_OTHER_TRIALS else BIG


# ---- the reach funnel ----------------------------------------------------------------------
STAGE_INDUSTRY = "industry lead sponsor"
STAGE_MATCHED = "matched to an SEC filer (tier A)"
STAGE_REPORTING = "a periodic report in the 456 days before primary completion"
STAGE_CURRENT = "an 8-K or 6-K inside the search window"
STAGE_TICKER = "a current ticker"
STAGES = (STAGE_INDUSTRY, STAGE_MATCHED, STAGE_REPORTING, STAGE_CURRENT, STAGE_TICKER)
REACHABLE = "reachable"
CURRENT_GROUP = "current"
PERIODIC_GROUP = "periodic"
FORM_GROUPS = {PERIODIC_GROUP: SEC.PERIODIC_FORMS, CURRENT_GROUP: SEC.CURRENT_FORMS}


class Reach(NamedTuple):
    stage: str                       # REACHABLE, or the first stage failed
    cik: Optional[int]
    current_in_window: int           # 8-K and 6-K filings dated inside the window
    tickers: tuple                   # ((ticker, exchange), ...)


def reach(match: S.TrialMatch, filings: Optional[Mapping], primary_completion: date,
          tickers: Mapping) -> Reach:
    """One trial through the funnel. `filings`: {group: sorted dates} for its CIK."""
    if match.status in (S.NO_LEAD, S.NOT_INDUSTRY):
        return Reach(STAGE_INDUSTRY, None, 0, ())
    if match.status != S.MATCHED:
        return Reach(STAGE_MATCHED, None, 0, ())
    cik = int(match.cik)
    filings = filings or {}
    if not SEC.still_reporting(filings.get(PERIODIC_GROUP), primary_completion):
        return Reach(STAGE_REPORTING, cik, 0, ())
    first, last = search_window(primary_completion)
    k = sum(1 for d in filings.get(CURRENT_GROUP, ()) if first <= d <= last)
    if not k:
        return Reach(STAGE_CURRENT, cik, 0, ())
    t = tuple(tickers.get(cik, ()))
    if not t:
        return Reach(STAGE_TICKER, cik, k, ())
    return Reach(REACHABLE, cik, k, t)


def passed(trial_stage: str, stage: str) -> bool:
    """Did a trial whose funnel result is `trial_stage` (REACHABLE or the first stage it
    failed) get past `stage`? Raises on a name that is neither."""
    rank = {s: i for i, s in enumerate(STAGES + (REACHABLE,))}
    if trial_stage not in rank or stage not in STAGES:
        raise ValueError(f"unknown stage {trial_stage!r} or {stage!r}")
    return rank[trial_stage] > rank[stage]


def funnel(stages: Iterable[str]) -> list:
    """Each trial's stage (REACHABLE or the first failed) -> [(stage, trials still in after
    passing it)], in STAGES order, starting from the population."""
    c = Counter(stages)
    left = sum(c.values())
    out = [("population", left)]
    for s in STAGES:
        left -= c[s]
        out.append((s, left))
    return out


# ---- D-155: who leaves, and why (mapping facts, not outcomes) -------------------------------
STOPPED = "stopped periodic reports before the 456 days"
NOT_YET = "first periodic report after primary completion"
NEVER = "no periodic report ever (pinned indexes)"
GAP_ONLY = "reports before and after, none in the 456 days"
NOT_REPORTING_KINDS = (STOPPED, NOT_YET, NEVER, GAP_ONLY)


def not_reporting_kind(periodic: Optional[Iterable[date]], primary_completion: date) -> str:
    """Why a matched CIK fails the reporting stage: it stopped before the window (a subsidiary's
    or an acquired company's old CIK), began after the trial completed (a spin-off's or a
    newly listed company's new CIK), never filed a periodic report, or paused."""
    dates = sorted(periodic or ())
    if not dates:
        return NEVER
    floor = primary_completion - timedelta(days=SEC.STALE_DAYS)
    if dates[-1] < floor:
        return STOPPED
    if dates[0] >= primary_completion:
        return NOT_YET
    return GAP_ONLY


FILING_AFTER = "still filing after the search window"
FILING_ENDED = "last filing inside the search window"
NO_TICKER_KINDS = (FILING_AFTER, FILING_ENDED)


def no_ticker_kind(filings: Optional[Mapping], window_last: date) -> tuple:
    """For a reporting CIK without a current ticker -> (kind, its last filing of any kind).
    Filings ending inside the window mean the company went (acquired, delisted, deregistered)
    around the readout; filing after it means it went later, or never listed."""
    last = max((d for v in (filings or {}).values() for d in v), default=None)
    return (FILING_AFTER if last is not None and last > window_last else FILING_ENDED), last


# ---- D-157: one ticker per company, by a stated rule --------------------------------------
# D-154 RESULT: the alphabetically first ticker stood GSK's and Novo Nordisk's OTC lines in for
# their NYSE listings, and rights (CELG-RI) sat beside common stock.
US_EXCHANGES = ("NYSE", "Nasdaq")


def chosen_ticker(tickers: Iterable[tuple]) -> Optional[tuple]:
    """(ticker, exchange) pairs -> the one to price: a plain symbol (no '-' suffix: rights,
    warrants, units, preferred) before a suffixed one; a US exchange before OTC and others;
    then alphabetical. None when there is none."""
    pairs = sorted(set(tickers))
    if not pairs:
        return None
    return min(pairs, key=lambda te: ("-" in te[0], te[1] not in US_EXCHANGES, te[0], te[1]))


# ---- D-157: who the unreached industry trials belong to (census and sample) ----------------
# The frame: every industry-led trial in the population that does not reach a stock, keyed by
# its sponsor: the AACT lead name(s) when no CIK was matched, else the CIK. Keys with at least
# CENSUS_MIN_TRIALS trials are a census (D-155 rule 2: each gets a sourced fix or a stated reason);
# the rest, the tail, is sampled: SAMPLE_DRAWS draws with probability proportional to trials,
# with replacement and a fixed seed, so a draw's class share estimates the tail's share of TRIALS.
# The lines carry trial counts only: no label (D-155).
CENSUS_MIN_TRIALS = 10
SAMPLE_DRAWS = 100
SAMPLE_SEED = 20261216
KEY_NAME, KEY_CIK = "name", "cik"
# Each sampled sponsor is classified by hand, as of the median primary completion of its
# trials in the frame, with a public source per sponsor.
PRIVATE = "private: no listed stock"
US_LISTED = "on NYSE or Nasdaq, itself or its parent"
OTC_ADR = "listed outside the US, with a US OTC ADR"
ABROAD = "listed outside the US only"
UNKNOWN_CLASS = "not identifiable from public sources"
CLASSES = (PRIVATE, US_LISTED, OTC_ADR, ABROAD, UNKNOWN_CLASS)


def sponsor_key(match: S.TrialMatch) -> tuple:
    """(KEY_CIK, cik) for a matched sponsor, else (KEY_NAME, its lead names joined)."""
    if match.status == S.MATCHED:
        return (KEY_CIK, str(int(match.cik)))
    return (KEY_NAME, " / ".join(match.names))


def split_census(counts: Mapping) -> tuple:
    """{key: trials} -> (census keys, tail keys), each sorted by trials descending then key."""
    order = sorted(counts, key=lambda k: (-counts[k], k))
    return ([k for k in order if counts[k] >= CENSUS_MIN_TRIALS],
            [k for k in order if counts[k] < CENSUS_MIN_TRIALS])


def pps_sample(counts: Mapping, keys: Iterable, draws: int = SAMPLE_DRAWS,
               seed: int = SAMPLE_SEED) -> list:
    """`draws` keys drawn with replacement, probability proportional to trials; the same
    input gives the same draws on every machine (keys sorted first, a fixed seed)."""
    ks = sorted(keys)
    if not ks:
        return []
    return random.Random(seed).choices(ks, weights=[counts[k] for k in ks], k=draws)


def wilson(k: int, n: int, z: float = 1.96) -> tuple:
    """A share k/n with its Wilson 95% interval -> (share, low, high)."""
    if n <= 0:
        raise ValueError("no draw")
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, mid - half), min(1.0, mid + half)


# ---- D-158: the funnel with the dated parent table ---------------------------------------
OTC = "OTC ADR"
GROUPS_MAPPED = (SMALL, BIG, OTC)


def table_applies(match: S.TrialMatch) -> bool:
    """The parent table re-routes industry-led trials only (its keys come from them)."""
    return match.status not in (S.NO_LEAD, S.NOT_INDUSTRY)


def pick_reporting(candidates: tuple, filings_of: Mapping, day: Optional[date]) -> Optional[int]:
    """One CIK from a name's candidates: itself when there is one; else the only candidate
    filing periodic reports in the STALE_DAYS before `day`; else None (D-158 RESULT)."""
    if len(candidates) == 1:
        return candidates[0]
    if day is None:
        return None
    live = [c for c in candidates
            if SEC.still_reporting((filings_of.get(c) or {}).get(PERIODIC_GROUP), day)]
    return live[0] if len(live) == 1 else None


def reach_mapped(match: S.TrialMatch, row, cik: Optional[int], filings: Optional[Mapping],
                 primary_completion: date, tickers: Mapping) -> Reach:
    """One trial through the funnel with its sponsor's parent-table row for the day (D-158).
    No row: the D-154 funnel, unchanged. An OTC row: the trial reaches its ADR (no SEC stage
    exists for it). A US row: the resolved company's filings must pass the reporting and window
    stages, and the stock is the row's ticker at the readout (not the current ticker file);
    `filings` are then the resolved company's, `cik` its CIK (None: the row did not resolve)."""
    if row is None or not table_applies(match):
        return reach(match, filings, primary_completion, tickers)
    if row.route == "otc":
        return Reach(REACHABLE, None, 0, ((row.ticker, "OTC"),))
    if cik is None:
        return Reach(STAGE_MATCHED, None, 0, ())
    filings = filings or {}
    if not SEC.still_reporting(filings.get(PERIODIC_GROUP), primary_completion):
        return Reach(STAGE_REPORTING, cik, 0, ())
    first, last = search_window(primary_completion)
    k = sum(1 for d in filings.get(CURRENT_GROUP, ()) if first <= d <= last)
    if not k:
        return Reach(STAGE_CURRENT, cik, 0, ())
    exchange = dict(tickers.get(cik, ())).get(row.ticker, "")
    return Reach(REACHABLE, cik, k, ((row.ticker, exchange),))


# ---- the rule ------------------------------------------------------------------------------
LABEL_GAP_MAX = S.LABEL_GAP_MAX          # D-134's: 10 points
# A trial without an endpoint met label has no posted result, or one outside endpoint met's
# rules (a non-headline tier, the gate): either way its outcome is not read here.
MET, NOT_MET, UNLABELLED = "met", "not met", "no endpoint met label"
LABEL_GROUPS = (MET, NOT_MET, UNLABELLED)


def label_group(cell: Optional[str]) -> str:
    """An endpoint met label cell -> MET, NOT_MET or UNLABELLED (empty or absent). Raises on
    anything else: a label is never guessed."""
    c = "" if cell is None else str(cell).strip()
    if c == "1":
        return MET
    if c == "0":
        return NOT_MET
    if c == "":
        return UNLABELLED
    raise ValueError(f"endpoint met label {cell!r} is not 1, 0 or empty")


def label_gap(reachable: Mapping, population: Mapping) -> Optional[float]:
    """|reachable share among met - among not met|, or None when either has no trial."""
    if not population.get(MET) or not population.get(NOT_MET):
        return None
    return abs(reachable.get(MET, 0) / population[MET]
               - reachable.get(NOT_MET, 0) / population[NOT_MET])


def gap_verdict(gap: Optional[float]) -> str:
    if gap is None:
        return "cannot be read (no met or no not-met trial)"
    if gap > LABEL_GAP_MAX:
        return (f"NOT GOOD: reaching a stock follows the outcome (gap {gap:.3f} over "
                f"{LABEL_GAP_MAX:.2f})")
    return f"passes (gap {gap:.3f}, at most {LABEL_GAP_MAX:.2f})"
