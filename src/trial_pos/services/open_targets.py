"""Open Targets Platform for genetic support, step 1a (D-135): reading a release's listing and
Parquet footers without downloading the data. Pure; the caller owns the network.

Layout since 25.03 (platform-docs, "Datasets"): each dataset is a folder of Parquet parts
under platform/<release>/output/<dataset>/. Evidence was one dataset split by source
(output/evidence/sourceId=<source>/); in 26.12 each source is its own dataset,
output/evidence_<source>/ (the owner's run 20261210_1059). Both are read; a release holding
both is refused as ambiguous. The EBI server lists folders as an HTML index.

A Parquet file's schema and row count sit in its footer, so a probe reads two small ranges
of one part (RangeFile, with the caller's HTTP range fetch) instead of the whole file.
"""
from __future__ import annotations

import html
import io
import re
from typing import Callable, Iterable, NamedTuple, Optional
from urllib.parse import unquote

FTP_ROOT = "https://ftp.ebi.ac.uk/pub/databases/opentargets/platform/"
OUTPUT = "output/"
# D-135: 26.12 (3 December 2026) is the first release with electronically inferred
# mechanisms for clinical candidates that had none (the Open Targets blog); market needs
# mechanisms for drugs that failed (D-134 RESULT).
MIN_RELEASE = (26, 12)
MECHANISM_DATASET = "drug_mechanism_of_action"
MOLECULE_DATASET = "drug_molecule"
EVIDENCE_DATASET = "evidence"
SOURCE_PREFIX = "sourceId="
EVIDENCE_PREFIX = "evidence_"
LAYOUT_DATASETS = "one dataset per source"        # 26.12: output/evidence_<source>/
LAYOUT_FOLDERS = "one dataset, a folder per source"  # 25.03: output/evidence/sourceId=<s>/
PARQUET_SUFFIX = ".parquet"
# Germline genetic evidence: Open Targets' genetic_association datatype. Somatic sources
# (cancer gene census, IntOGen, somatic ClinVar) are not germline support.
GENETIC_SOURCES = ("clingen", "eva", "gene2phenotype", "gene_burden", "genomics_england",
                   "gwas_credible_sets", "orphanet", "uniprot_literature", "uniprot_variants")
# Evidence built from the trials themselves (drug -> mechanism -> target, D-134 RESULT):
# never part of genetic support, whatever it is called.
TRIAL_DERIVED_SOURCES = ("chembl", "clinical_precedence")
SOURCE_GENETIC, SOURCE_TRIALS, SOURCE_OTHER = "genetic", "from trials: NEVER", "other"
# Whole datasets that carry the outcome or the trials themselves, never read for a feature:
# Open Targets Mira's clinical datasets (drug-indication reports from trials, 26.03 on), and
# post-approval safety data (warnings and withdrawals; adverse-event reports).
NEVER_DATASETS = ("clinical_indication", "clinical_report", "clinical_target",
                  "drug_warning", "pharmacovigilance")
# Fields of the drug datasets that record a drug's later fate (its highest phase, approval,
# withdrawal, indications, warnings, linked diseases): the label itself. Only identity fields (ids, names,
# InChIKey, cross-references) and mechanisms may be used.
OUTCOME_FIELD_WORDS = ("phase", "approv", "withdrawn", "indication", "warning", "blackbox",
                       "linkeddisease")
# A date field dates evidence directly; a citation field (PubMed ids) only through a further
# lookup of each paper's date, so it does not pass step 1a's dating rule on its own.
DATE_WORDS = ("date", "year")
CITATION_WORDS = ("literature", "pmid", "pubmed")
CURATION_WORDS = ("curation", "infer")

_RELEASE = re.compile(r"^(\d{2})\.(\d{2})(?:\.(\d+))?/?$")
_LINK = re.compile(r'<a\s+href="([^"]+)"[^>]*>.*?</a>(.*?)(?=<a\s|\Z)', re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_SIZE = re.compile(r"^(\d+(?:\.\d+)?)([KMGTP]?)$")
_UNITS = {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30, "T": 1 << 40, "P": 1 << 50}


# EBI's server drops connections now and then (the owner's run 20261210_1051: "Remote end
# closed connection without response" on the second request; Open Targets' forum has
# threads on it). A transient failure is retried after these waits; a 4xx never is.
RETRY_WAITS_SECONDS = (2, 5, 15, 30)
TRANSIENT_STATUS = frozenset({429, 500, 502, 503, 504})


class TransientError(RuntimeError):
    """A failure worth retrying: a dropped connection, a timeout, a 429 or 5xx answer."""


def with_retries(call: Callable, waits: Iterable[float] = RETRY_WAITS_SECONDS,
                 sleep: Callable[[float], None] = None, log: Callable[[str], None] = None):
    """call() until it returns; on TransientError wait and retry, once per wait. Any other
    error, or the last TransientError, propagates (fail closed)."""
    waits = tuple(waits)
    for i in range(len(waits) + 1):
        try:
            return call()
        except TransientError as e:
            if i == len(waits):
                raise
            if log is not None:
                log(f"    retry {i + 1}/{len(waits)} in {waits[i]}s: {e}")
            if sleep is not None:
                sleep(waits[i])


class Entry(NamedTuple):
    name: str               # unquoted, without a trailing '/'
    is_dir: bool
    size_text: str          # the index's size column ('12M', '-', '' when absent)


def index_entries(page: str) -> list:
    """An Apache-style HTML index -> its entries, in page order. Sort links ('?C=N'),
    absolute links and the parent link are skipped."""
    out = []
    for m in _LINK.finditer(page):
        href = m.group(1)
        if href.startswith(("?", "/", "#")) or "://" in href or href in ("../", ".."):
            continue
        rest = html.unescape(_TAG.sub(" ", m.group(2))).split()
        size = rest[-1] if rest and (_SIZE.match(rest[-1]) or rest[-1] == "-") else ""
        out.append(Entry(unquote(href).rstrip("/"), href.endswith("/"), size))
    return out


def parse_size(text: str) -> Optional[int]:
    """'12M' -> bytes (approximate: the index rounds); '-' or '' -> None."""
    m = _SIZE.match(text or "")
    return int(float(m.group(1)) * _UNITS[m.group(2)]) if m else None


def release_key(name: str) -> Optional[tuple]:
    m = _RELEASE.match(name)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def choose_release(names: Iterable[str], minimum: tuple = MIN_RELEASE) -> Optional[str]:
    """The newest release at or after `minimum`, or None."""
    ok = [(release_key(n), n) for n in names if release_key(n) is not None]
    ok = [(k, n) for k, n in ok if k[:2] >= tuple(minimum)]
    return max(ok)[1] if ok else None


def parquet_parts(entries: Iterable[Entry]) -> list:
    return sorted(e.name for e in entries if not e.is_dir and e.name.endswith(PARQUET_SUFFIX))


def approx_bytes(entries: Iterable[Entry]) -> tuple:
    """-> (bytes summed over parts with a size, parts without one)."""
    total, unknown = 0, 0
    for e in entries:
        if e.is_dir or not e.name.endswith(PARQUET_SUFFIX):
            continue
        b = parse_size(e.size_text)
        if b is None:
            unknown += 1
        else:
            total += b
    return total, unknown


def source_class(source: str) -> str:
    if source in TRIAL_DERIVED_SOURCES:
        return SOURCE_TRIALS
    return SOURCE_GENETIC if source in GENETIC_SOURCES else SOURCE_OTHER


def evidence_layout(datasets: Iterable[str]) -> tuple:
    """A release's dataset names -> (layout, {source: dataset name}). LAYOUT_DATASETS maps
    each source to its evidence_<source> dataset; LAYOUT_FOLDERS returns an empty map (the
    sources are folders inside 'evidence'); (None, {}) when the release has no evidence.
    Raises when both layouts appear (fail closed)."""
    names = sorted(set(datasets))
    per = {n[len(EVIDENCE_PREFIX):]: n for n in names if n.startswith(EVIDENCE_PREFIX)}
    if per and EVIDENCE_DATASET in names:
        raise ValueError("the release holds both 'evidence' and evidence_<source> datasets: "
                         "ambiguous; pass the layout explicitly")
    if per:
        return LAYOUT_DATASETS, per
    if EVIDENCE_DATASET in names:
        return LAYOUT_FOLDERS, {}
    return None, {}


def never_used(datasets: Iterable[str]) -> list:
    """The datasets of a release that may never feed a feature, sorted: NEVER_DATASETS and the
    evidence of trial-derived sources, in either layout's name."""
    out = []
    for d in datasets:
        src = d[len(EVIDENCE_PREFIX):] if d.startswith(EVIDENCE_PREFIX) else None
        if d in NEVER_DATASETS or (src is not None and src in TRIAL_DERIVED_SOURCES):
            out.append(d)
    return sorted(out)


def fields_with(words: Iterable[str], fields: Iterable[str]) -> list:
    """Field paths containing any of `words` (case folded), sorted."""
    words = tuple(w.casefold() for w in words)
    return sorted(f for f in fields if any(w in f.casefold() for w in words))


class RangeFile(io.RawIOBase):
    """A read-only, seekable file over `fetch(start, length) -> bytes` (an HTTP range
    request). Counts what it fetched, so a probe can say how little it read."""

    def __init__(self, size: int, fetch: Callable[[int, int], bytes]):
        super().__init__()
        if size < 0:
            raise ValueError(f"size {size} is negative")
        self._size, self._fetch, self._pos = size, fetch, 0
        self.fetched_bytes = 0
        self.requests = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self._size}[whence]
        pos = base + offset
        if pos < 0:
            raise ValueError(f"seek to {pos}, before the start")
        self._pos = pos
        return pos

    def readinto(self, buf) -> int:
        n = min(len(buf), self._size - self._pos)
        if n <= 0:
            return 0
        data = self._fetch(self._pos, n)
        if len(data) != n:
            raise IOError(f"range fetch at {self._pos} returned {len(data)} bytes, not {n}")
        buf[:n] = data
        self._pos += n
        self.fetched_bytes += n
        self.requests += 1
        return n


def verdict_1a(dated_sources: Iterable[str], curation_fields: Iterable[str]) -> list:
    """D-135's rules for step 1a, fixed before the run -> the reasons it is not good (empty =
    go to 1b). `dated_sources`: genetic sources (or the study index) carrying a date-like
    field; `curation_fields`: the mechanism dataset's curation-type fields. Whether Open
    Targets' mechanisms reach market's drugs is step 1b's question: Purple Book identities
    can only join by name, which needs the molecule dataset itself."""
    why = []
    if not list(dated_sources):
        why.append("dating: no genetic source or study index carries a date-like field; "
                   "the GWAS Catalog's publication dates are needed before step 2")
    if not list(curation_fields):
        why.append("curation: the mechanism dataset does not say which mechanisms are "
                   "inferred, so curated and inferred cannot be tested apart")
    return why

# ---- step 1b (D-137): what is pinned, and which columns may ever be read -------------------
# The drug, disease and target indexes, the study index (GWAS publication dates) and the
# germline genetic evidence: about 540 MB of 26.12 (the owner's run 20261210_1110). Not:
# credible_set and credible_set_variant (4.3 GB; the GWAS evidence already carries target,
# disease and dates), europepmc (5.4 GB of text mining), anything in never_used().
CORE_DATASETS = (MECHANISM_DATASET, MOLECULE_DATASET, "disease", "target", "study")
LOCAL_ROOT = "data/open_targets"
DOWNLOAD_MANIFEST = "download.manifest.json"
PARTIAL_SUFFIX = ".partial"
# Allow-lists, fail closed: a drug dataset is read ONLY through these columns. A blocklist
# failed open on 26.12's molecule dataset ('maximumClinicalStage', a drug's highest phase:
# the label itself, missed by the word 'phase').
MECHANISM_FIELDS = ("actionType", "chemblIds", "curation", "mechanismOfAction", "targetName",
                    "targetType", "targets")
MOLECULE_FIELDS = ("canonicalSmiles", "childChemblIds", "crossReferences", "drugType", "id",
                   "inchiKey", "name", "parentId", "synonyms", "tradeNames")
CURATION_MANUAL, CURATION_ELECTRONIC = "manual", "electronic"
# D-138: features use MANUAL (ChEMBL-curated) mechanisms only. The electronic ones are
# inferred by an LLM (Claude Opus 5.5) from ClinicalTrials.gov registrations and
# publications in the AACT archive of 3 November 2026 (platform-docs, "AI and machine
# learning"; "Clinical report"): information from after readout (D-118), and by a model
# that has read which drugs succeeded (Handoff §1).
ALLOWED_CURATIONS = (CURATION_MANUAL,)
EVIDENCE_DATE_FIELDS = ("publicationDate", "evidenceDate")
# A part must finish within DEADLINE_FLOOR_SECONDS + its size / MIN_RATE, else the connection
# is cut and the part retried. The owner's run 20261210_1124: seven parts (141 MB) in 10 s,
# then one ClinVar part stuck for 20 minutes on a trickle a read timeout never trips.
MIN_RATE_BYTES_PER_SECOND = 256 * 1024
DEADLINE_FLOOR_SECONDS = 60
PROGRESS_EVERY_BYTES = 16 << 20


def download_deadline(expected_bytes: int) -> float:
    """Seconds a part of `expected_bytes` may take; an unknown size (-1) gets the floor plus
    a gigabyte's allowance (fail closed toward cutting a stall, not toward waiting)."""
    size = expected_bytes if expected_bytes >= 0 else 1 << 30
    return DEADLINE_FLOOR_SECONDS + size / MIN_RATE_BYTES_PER_SECOND


def download_datasets(datasets: Iterable[str]) -> list:
    """The datasets step 1b pins, in a fixed order: CORE_DATASETS, then each germline
    genetic source's evidence. Only the one-dataset-per-source layout (26.12); raises when a
    core dataset or a genetic source is absent (fail closed)."""
    names = set(datasets)
    layout, per = evidence_layout(names)
    if layout != LAYOUT_DATASETS:
        raise ValueError(f"step 1b reads the one-dataset-per-source layout; found {layout}")
    missing = [d for d in CORE_DATASETS if d not in names]
    missing += [EVIDENCE_PREFIX + s for s in GENETIC_SOURCES if s not in per]
    if missing:
        raise ValueError(f"the release lacks {missing}")
    return list(CORE_DATASETS) + [per[s] for s in GENETIC_SOURCES]


def local_dir(release: str, dataset: str) -> str:
    return f"{LOCAL_ROOT}/{release}/{dataset}"


def refused_fields(fields: Iterable[str], allowed: Iterable[str]) -> list:
    """Top-level fields of a schema outside the allow-list: never read, printed as refused."""
    allowed = set(allowed)
    return sorted({f.split(".")[0].split("[")[0] for f in fields} - allowed)

