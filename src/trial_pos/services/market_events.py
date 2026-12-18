"""D-159 (2026-12-16): step 2 of the market reaction test, the announcement day, by SEC's
full-text search (efts.sec.gov). Pure; the caller owns the network and the cache.

Per reachable US-route trial, at most two queries in order: its NCT number, then its drug names
AND a direction-blind readout phrase, both restricted to the trial's company (CIK) and search
window. A hit counts only when its filing's root form is an 8-K or 6-K (or an amendment); the
event is the earliest counted hit's filing date. Drug names come from the registration (the
experimental arms' interventions), used only to find the day, never as an input.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from datetime import date
from typing import Iterable, Mapping, NamedTuple, Optional

EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
READOUT_PHRASES = ("topline", "top-line", "primary endpoint", "results from the Phase")
EVENT_FORMS = frozenset({"8-K", "8-K/A", "6-K", "6-K/A"})
DRUG_TYPES = frozenset({"DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION_PRODUCT"})
EXPERIMENTAL = "EXPERIMENTAL"
NOT_A_DRUG = re.compile(
    r"\b(placebo|vehicle|saline|sham|standard of care|standard care|usual care|"
    r"best supportive care|soc)\b", re.IGNORECASE)
# D-159 RESULT (before any event was read): AACT names often carry the dose form or the dose
# ("Fexofenadine tablet dosing", "Drug X 10 mg"), which a press release does not repeat.
DOSE_WORDS = frozenset("""tablet tablets capsule capsules injection injections infusion oral
    solution suspension cream gel ointment spray patch drops dose doses dosing dosage mg mcg ug
    g ml kg iu formulation powder lotion film coated extended release immediate modified
    subcutaneous intravenous intramuscular topical""".split())
UNITS = ("mg", "mcg", "ug", "g", "ml", "iu", "%", "mg/kg", "mg/m2")
DOSE_AMOUNT = re.compile(r"^\d+(\.\d+)?(" + "|".join(re.escape(u) for u in UNITS) + r")$",
                         re.IGNORECASE)            # a number with its unit attached: "80mg"
BARE_NUMBER = re.compile(r"^\d+(\.\d+)?$")
# D-159 RESULT (the diagnosis, 2026-12-16): SEC's network edge refuses a query whose text reads
# like database commands; "Mucinex Allegra Select Rugby" beside OR and quotes was refused while a
# plain query passed. Words a firewall reads as commands are dropped from names (they are never
# what identifies a drug); runs of hyphens are collapsed.
FIREWALL_WORDS = frozenset("""select union insert update delete drop exec execute declare cast
    alter create truncate script having where""".split())
MIN_NAME_CHARS = 4
MAX_NAMES = 10
MAX_PAGES = 5                      # pages per query; a query past it is marked truncated
HOW_NCT, HOW_DRUG = "NCT number", "drug name and readout phrase"
HANDCHECK_ROWS = 50
HANDCHECK_SEED = 20261216
MAX_MALFORMED_SHARE = 0.01


def _norm(t: Optional[str]) -> str:
    return re.sub(r"[^A-Z0-9]", "_", (t or "").strip().upper())


def clean_name(name: Optional[str]) -> Optional[str]:
    """A searchable drug name, or None: doses and dose-form words dropped (DOSE_WORDS,
    DOSE_AMOUNT), and words a firewall reads as database commands (FIREWALL_WORDS); letters,
    digits, spaces and hyphens kept (quotes, brackets and other query
    syntax dropped), whitespace collapsed; None for a placebo-like name or one left under
    MIN_NAME_CHARS characters."""
    if not name or NOT_A_DRUG.search(name):
        return None
    raw = [w.strip(",;") for w in name.split()]
    # a dose goes ("80mg", or "200" followed by "mg"); a code name's digits stay ("MK 3475")
    words = [w for i, w in enumerate(raw)
             if not DOSE_AMOUNT.match(w)
             and not (BARE_NUMBER.match(w) and i + 1 < len(raw) and raw[i + 1].lower() in UNITS)]
    s = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9\- ]", " ", " ".join(words))).strip(" -")
    s = re.sub(r"-{2,}", "-", s)
    s = " ".join(w for w in s.split()
                 if w.lower() not in DOSE_WORDS and w.lower() not in FIREWALL_WORDS).strip(" -")
    return s if len(s.replace(" ", "")) >= MIN_NAME_CHARS else None


def name_parts(name: Optional[str]) -> list:
    """AACT often writes "Zanubrutinib (BGB-3111)"; a press release uses one or the other. ->
    the text outside the brackets, then each bracketed part, as separate names."""
    if not name:
        return []
    inner = re.findall(r"\(([^()]*)\)", name)
    outer = re.sub(r"\([^()]*\)", " ", name)
    return [outer] + inner


def drug_names(nct: str, interventions: Iterable[Mapping], other_names: Iterable[Mapping],
               groups: Iterable[Mapping], links: Iterable[Mapping]) -> tuple:
    """One trial's searchable drug names: interventions typed drug, biological, genetic or
    combination product in its EXPERIMENTAL arms (all of them when no arm is typed experimental),
    then their other names; a bracketed name split into its parts (name_parts); de-duplicated
    case-insensitively, at most MAX_NAMES, AACT order kept.
    The rows passed are this trial's only."""
    ivs = [r for r in interventions if _norm(r.get("intervention_type")) in DRUG_TYPES]
    exp = {g["id"] for g in groups if _norm(g.get("group_type")) == EXPERIMENTAL}
    in_exp = {l["intervention_id"] for l in links if l.get("design_group_id") in exp}
    if in_exp:
        ivs = [r for r in ivs if r["id"] in in_exp]
    keep = {r["id"] for r in ivs}
    raw = [r.get("name") for r in ivs] + [o.get("name") for o in other_names
                                          if o.get("intervention_id") in keep]
    out, seen = [], set()
    for n in (part for r in raw for part in name_parts(r)):
        c = clean_name(n)
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return tuple(out[:MAX_NAMES])


def nct_query(nct: str) -> str:
    return f'"{nct}"'


# D-159 RESULT 2: the first form, ("a" OR "b") AND ("topline" OR ...), found nothing in about
# 7,900 queries: SEC's search does not recognise AND (every term is required by default) and does
# not document brackets (efts-faq, 2026-12-16). The form is now chosen at the start of each run
# by recall on positive controls (choose_form), from these:
FLAT, GROUPED = "flat", "grouped"            # the FAQ's form; brackets without AND
QUERY_FORMS = (FLAT, GROUPED)
FORMS_FILTER = "8-K,8-K/A,6-K,6-K/A"
VARIANTS = ((FLAT, True), (FLAT, False), (GROUPED, True), (GROUPED, False))   # the tie order
CONTROL_DRAWS = 20
CONTROL_SEED = 20261217


def drug_query(names: Iterable[str], form: str = FLAT) -> Optional[str]:
    """The drug names OR'd, then the readout phrases OR'd, both required; None without a name.
    FLAT: "a" OR "b" "topline" OR "top-line" ... (SEC's FAQ: terms are required by default, OR
    between alternatives). GROUPED: ("a" OR "b") ("topline" OR ...). Never AND."""
    names = list(names)
    if not names:
        return None
    left = " OR ".join(f'"{n}"' for n in names)
    right = " OR ".join(f'"{p}"' for p in READOUT_PHRASES)
    if form == FLAT:
        return f"{left} {right}"
    if form == GROUPED:
        return f"({left}) ({right})"
    raise ValueError(f"query form {form!r}")


def request_params(q: str, cik: int, first: date, last: date, offset: int = 0,
                   forms: bool = False) -> dict:
    p = {"q": q, "dateRange": "custom", "startdt": first.isoformat(),
         "enddt": last.isoformat(), "ciks": f"{int(cik):010d}", "from": str(offset)}
    if forms:
        p["forms"] = FORMS_FILTER
    return p


def choose_form(recall: Mapping) -> Optional[tuple]:
    """{(form, forms filter): controls found} -> the variant with the most, ties in VARIANTS
    order (the filter first: it cuts pages; the FAQ's form first); None when none found any."""
    best = max(recall.get(v, 0) for v in VARIANTS)
    if best <= 0:
        return None
    return next(v for v in VARIANTS if recall.get(v, 0) == best)


def control_draw(nct_ids: Iterable[str], draws: int = CONTROL_DRAWS, seed: int = CONTROL_SEED) -> list:
    """Positive controls: trials whose announcement filing the NCT search found."""
    ks = sorted(set(nct_ids))
    return sorted(random.Random(seed).sample(ks, min(draws, len(ks))))


def cache_name(params: Mapping) -> str:
    """The cache file for a request: the SHA-256 of its sorted parameters."""
    blob = json.dumps(dict(sorted(params.items())), separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest() + ".json"


class Hit(NamedTuple):
    filed: date
    forms: tuple          # the filing's root forms
    adsh: str             # accession number
    file: str             # the matching document
    cik: str


def parse_page(body: bytes) -> tuple:
    """An EFTS response -> (hits, total, malformed hits). Raises ValueError when it is not one
    (not JSON, or no hits list): the caller stops rather than read an error page as 'nothing'."""
    try:
        doc = json.loads(body.decode("utf-8"))
        block = doc["hits"]
        rows = block["hits"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as e:
        raise ValueError(f"not an EDGAR full-text search response: {e!r}") from None
    if not isinstance(rows, list):
        raise ValueError("hits is not a list")
    total = block.get("total", {})
    total = total.get("value", len(rows)) if isinstance(total, dict) else int(total or 0)
    out, bad = [], 0
    for h in rows:
        try:
            src = h["_source"]
            adsh, _, fname = str(h["_id"]).partition(":")
            filed = date.fromisoformat(str(src["file_date"])[:10])
            forms = tuple(src.get("root_forms") or [src.get("form") or ""])
            ciks = src.get("ciks") or [""]
        except (KeyError, TypeError, ValueError):
            bad += 1
            continue
        out.append(Hit(filed, tuple(str(f).strip().upper() for f in forms), adsh, fname,
                       str(ciks[0])))
    return out, int(total), bad


def counted(hits: Iterable[Hit], first: date, last: date) -> list:
    """Hits on an 8-K or 6-K (or amendment) filed inside [first, last], earliest first."""
    return sorted((h for h in hits if EVENT_FORMS & set(h.forms) and first <= h.filed <= last),
                  key=lambda h: (h.filed, h.adsh, h.file))


def document_url(h: Hit) -> str:
    return (f"https://www.sec.gov/Archives/edgar/data/{int(h.cik)}/"
            f"{h.adsh.replace('-', '')}/{h.file}")


def handcheck_sample(events: Iterable[str], rows: int = HANDCHECK_ROWS,
                     seed: int = HANDCHECK_SEED) -> list:
    """`rows` found trials (NCT numbers) drawn without replacement, the same on every machine."""
    ks = sorted(set(events))
    return sorted(random.Random(seed).sample(ks, min(rows, len(ks))))
