#!/usr/bin/env python3
"""D-135: genetic support, step 1a: Open Targets' listing and schemas, and the on-disk joins.

Downloads no dataset: index pages, HEAD requests and the footer byte ranges of one Parquet
part per dataset (services/open_targets.py RangeFile); the total fetched is printed. A
server answering a range request with the whole file is refused. Writes nothing.
  0. the releases on the server, and the one probed (the newest at or after 26.12);
  1. the release's datasets;
  2. the datasets step 1b would pin, and every evidence source with its class (genetic /
     from the trials themselves, never used / other), in either evidence layout:
     parts and approximate size; the datasets never used for a feature;
  3. schemas from one footer each: the mechanism and molecule datasets, any study or
     credible-set index, every genetic source; date, citation and curation fields marked;
     the mechanism dataset's curation values counted across its parts;
  4. on disk: how market's and endpoint met's training-side tested drugs could join Open
     Targets (a ChEMBL id in DrugCentral's identifier table, an InChIKey in the UNII
     records, or by name only);
  5. D-135's rules for step 1a, fixed before this run.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_open_targets.py
  .venv\\Scripts\\python.exe audit\\probe_open_targets.py --release 26.12
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import target_coverage as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import unii as UN  # noqa: E402
from trial_pos.services.drug_dictionary import UNII_KIND_CREATED  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TIMEOUT_SECONDS = 60
USER_AGENT = "trial_pos genetic-support probe (academic research; reads listings and footers)"
HTTP_PARTIAL = 206
EXTRA_DATASETS = ("disease", "target")
STUDY_WORDS = ("study", "credible")
MAX_FIELDS_SHOWN = 80
FIELD_DEPTH = 2
FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
DC_IDENTIFIER = Path("data") / "drugcentral" / "dc_identifier.csv"
UNII_DIR = Path("data") / "UNII_Data_20260804"
JOIN_TARGETS = (F.TARGET_MARKET, F.TARGET_ENDPOINT_MET)
JOIN_CHEMBL = "a DrugCentral structure with a ChEMBL id"
JOIN_INCHIKEY = "a UNII identity with an InChIKey"
JOIN_NAME = "by name only (no ChEMBL id or InChIKey)"
JOIN_NONE = "no tested drug resolved"
JOINS = (JOIN_CHEMBL, JOIN_INCHIKEY, JOIN_NAME, JOIN_NONE)


class WebError(RuntimeError):
    """A request failed, or the server would not serve a byte range."""


class Web:
    def __init__(self, requests):
        self._r = requests
        self.s = requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.fetched = 0

    def _once(self, method, url, **kw):
        try:
            resp = method(url, timeout=TIMEOUT_SECONDS, **kw)
        except (self._r.ConnectionError, self._r.Timeout) as e:
            raise O.TransientError(f"{url}: {e}") from e
        except self._r.RequestException as e:
            raise WebError(f"{url}: {e}") from e
        if resp.status_code in O.TRANSIENT_STATUS:
            raise O.TransientError(f"{url}: HTTP {resp.status_code}")
        if resp.status_code >= 400:
            raise WebError(f"{url}: HTTP {resp.status_code}")
        return resp

    def _call(self, method, url, **kw):
        try:
            return O.with_retries(lambda: self._once(method, url, **kw), sleep=time.sleep,
                                  log=print)
        except O.TransientError as e:
            raise WebError(f"{e} (after {len(O.RETRY_WAITS_SECONDS)} retries)") from e

    def text(self, url: str) -> str:
        resp = self._call(self.s.get, url)
        self.fetched += len(resp.content)
        return resp.text

    def size(self, url: str) -> int:
        resp = self._call(self.s.head, url, allow_redirects=True)
        if "Content-Length" not in resp.headers:
            raise WebError(f"{url}: no Content-Length")
        return int(resp.headers["Content-Length"])

    def fetcher(self, url: str):
        def fetch(start: int, n: int) -> bytes:
            resp = self._call(self.s.get, url,
                              headers={"Range": f"bytes={start}-{start + n - 1}"})
            if resp.status_code != HTTP_PARTIAL:
                raise WebError(f"{url}: a range request was answered with HTTP "
                               f"{resp.status_code}, not {HTTP_PARTIAL}; refusing to read "
                               "the whole file")
            self.fetched += len(resp.content)
            return resp.content
        return fetch


def _size(n) -> str:
    for unit, div in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= div:
            return f"{n / div:,.1f} {unit}"
    return f"{n:,} B"


def flat_fields(schema, types) -> list:
    """Field paths to FIELD_DEPTH: struct children as a.b, list-of-struct children as a[].b."""
    out = []

    def walk(prefix, typ, depth):
        if depth >= FIELD_DEPTH:
            return
        if types.is_list(typ) or types.is_large_list(typ):
            typ, prefix = typ.value_type, prefix + "[]"
        if types.is_struct(typ):
            for i in range(typ.num_fields):
                f = typ.field(i)
                out.append(f"{prefix}.{f.name}")
                walk(f"{prefix}.{f.name}", f.type, depth + 1)

    for f in schema:
        out.append(f.name)
        walk(f.name, f.type, 0)
    return out


def footer(web, pq, url):
    rf = O.RangeFile(web.size(url), web.fetcher(url))
    return pq.ParquetFile(rf)


def show_schema(web, pq, types, base, name, entries) -> tuple:
    """Prints one dataset's schema from its first part -> (fields, parts, the first part's
    ParquetFile)."""
    parts = O.parquet_parts(entries)
    if not parts:
        print(f"  {name}: no Parquet parts listed")
        return [], parts, None
    pf = footer(web, pq, base + parts[0])
    fields = flat_fields(pf.schema_arrow, types)
    dated = O.fields_with(O.DATE_WORDS, fields)
    cited = O.fields_with(O.CITATION_WORDS, fields)
    print(f"  {name}: {len(parts)} parts; first part {pf.metadata.num_rows:,} rows; "
          f"{len(fields)} fields")
    print(f"      date fields: {dated or 'none'}; citation fields (datable via PubMed): "
          f"{cited or 'none'}")
    shown = fields[:MAX_FIELDS_SHOWN]
    print("      fields: " + ", ".join(shown) + (" ..." if len(fields) > len(shown) else ""))
    return fields, parts, pf


def on_disk_joins() -> None:
    for p in (DC_IDENTIFIER, FIELDS, UNII_DIR):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
    rows = list(I.read_rows(DC_IDENTIFIER, ("identifier", "id_type", "struct_id")))
    types = Counter(r["id_type"] for r in rows)
    chembl_types = sorted(t for t in types if "chembl" in t.casefold())
    print(f"  {DC_IDENTIFIER}: {len(rows):,} rows; id types: " + ", ".join(
        f"{t} {n:,}" for t, n in sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))))
    print(f"  ChEMBL id types: {chembl_types or 'NONE'}")
    with_chembl = {int(r["struct_id"]) for r in rows if r["id_type"] in chembl_types}

    records = UN.unii_files(UNII_DIR)["records"]
    with records.open(encoding=UN.FILE_ENCODING, errors="strict", newline="") as f:
        reader = csv.reader(f, delimiter=UN.DELIMITER)
        header = [h.strip() for h in next(reader)]
        if "UNII" not in header or "INCHIKEY" not in header:
            raise I.MissingInput(f"{records} lacks UNII or INCHIKEY: {header}")
        u, k = header.index("UNII"), header.index("INCHIKEY")
        inchikey = {r[u].strip(): bool(r[k].strip()) for r in reader if len(r) > max(u, k)}
    print(f"  {records.name}: {len(inchikey):,} records, {sum(inchikey.values()):,} with an "
          "InChIKey")

    for t in JOIN_TARGETS:
        labels_dir, features_dir, _ = I.target_dirs(t)
        data, _ = I.load_labelled(labels_dir / RF.TARGETS, FIELDS, features_dir / RF.FEATURES,
                                  LABEL_COLUMN[t])
        drugs = {r["nct_id"]: T.drug_ids(r["drugs"])
                 for r in I.read_rows(labels_dir / RF.DRUG_RESOLUTION, ("nct_id", "drugs"))
                 if r["nct_id"] in data.label}
        created = {}
        ident = labels_dir / RF.UNII_IDENTITIES
        if ident.exists():
            for r in I.read_rows(ident, ("unii", "drugs", "kind")):
                if r["kind"] == UNII_KIND_CREATED:
                    for d in T.drug_ids(r["drugs"]):
                        created[d] = r["unii"]

        def join(n):
            ds = drugs.get(n, ())
            if not ds:
                return JOIN_NONE
            if any(d in with_chembl for d in ds if d > 0):
                return JOIN_CHEMBL
            if any(inchikey.get(created.get(d, ""), False) for d in ds if d < 0):
                return JOIN_INCHIKEY
            return JOIN_NAME

        train = [n for n in sorted(data.label) if T.side_of(t, data, n) == T.SIDE_TRAIN]
        c = Counter(join(n) for n in train)
        print(f"\n  {t} ({labels_dir}), training side {len(train):,}; UNII identities "
              f"{'read' if ident.exists() else 'absent (negative ids are Purple Book)'}")
        for j in JOINS:
            print(f"    {j:44s} {c.get(j, 0):7,}  {pct(c.get(j, 0), len(train)):>7}")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None, help="e.g. 26.12 (default: the newest at or "
                                                    "after %d.%02d)" % O.MIN_RELEASE)
    args = ap.parse_args()
    try:
        import pyarrow.parquet as pq
        import pyarrow.types as types
        import requests
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    web = Web(requests)

    rule("0. RELEASES")
    names = [e.name for e in O.index_entries(web.text(O.FTP_ROOT)) if e.is_dir]
    releases = sorted((n for n in names if O.release_key(n)), key=O.release_key)
    print(f"  {O.FTP_ROOT}: {len(releases)} releases; newest: {', '.join(releases[-5:])}")
    release = args.release or O.choose_release(releases)
    if release is None or release not in releases:
        sys.exit(f"!! no release {args.release or 'at or after %d.%02d' % O.MIN_RELEASE} on "
                 "the server. Nothing concluded.")
    base = f"{O.FTP_ROOT}{release}/{O.OUTPUT}"
    print(f"  probing {release}: {base}")

    rule("1. DATASETS IN THE RELEASE")
    datasets = sorted(e.name for e in O.index_entries(web.text(base)) if e.is_dir)
    print(f"  {len(datasets)}: " + ", ".join(datasets))
    print(f"  NEVER used for a feature (from the trials, or after approval): "
          f"{', '.join(O.never_used(datasets)) or 'none'}")
    missing = [d for d in (O.MECHANISM_DATASET, O.MOLECULE_DATASET) if d not in datasets]
    try:
        layout, per_source = O.evidence_layout(datasets)
    except ValueError as e:
        sys.exit(f"!! {release}: {e}. Nothing concluded.")
    if missing or layout is None:
        sys.exit(f"!! {release} lacks {missing + ([] if layout else ['evidence'])}. "
                 "Nothing concluded.")
    wanted = [d for d in (O.MECHANISM_DATASET, O.MOLECULE_DATASET) + EXTRA_DATASETS
              if d in datasets]
    wanted += [d for d in datasets if any(w in d for w in STUDY_WORDS) and d not in wanted
               and not d.startswith(O.EVIDENCE_PREFIX)]     # evidence is listed by source

    rule("2. WHAT STEP 1b WOULD PIN: parts and approximate size (the index rounds)")
    listing = {}
    for d in wanted:
        listing[d] = O.index_entries(web.text(f"{base}{d}/"))
        b, unknown = O.approx_bytes(listing[d])
        print(f"  {d:34s} {len(O.parquet_parts(listing[d])):5,} parts  ~{_size(b):>10s}"
              + (f"  ({unknown} without a size)" if unknown else ""))
    if layout == O.LAYOUT_DATASETS:
        src_url = {s: f"{base}{name}/" for s, name in per_source.items()}
    else:
        ev = O.index_entries(web.text(f"{base}{O.EVIDENCE_DATASET}/"))
        src_url = {e.name[len(O.SOURCE_PREFIX):]:
                   f"{base}{O.EVIDENCE_DATASET}/{O.SOURCE_PREFIX}{e.name[len(O.SOURCE_PREFIX):]}/"
                   for e in ev if e.is_dir and e.name.startswith(O.SOURCE_PREFIX)}
    sources = sorted(src_url)
    print(f"\n  evidence sources ({len(sources)}; layout: {layout}):")
    genetic_total, src_entries = 0, {}
    for s in sources:
        src_entries[s] = O.index_entries(web.text(src_url[s]))
        b, unknown = O.approx_bytes(src_entries[s])
        cls = O.source_class(s)
        genetic_total += b if cls == O.SOURCE_GENETIC else 0
        print(f"    {s:30s} {cls:20s} {len(O.parquet_parts(src_entries[s])):5,} parts "
              f"~{_size(b):>10s}")
    absent = [s for s in O.GENETIC_SOURCES if s not in sources]
    print(f"  genetic sources: ~{_size(genetic_total)} in all; expected but absent: "
          f"{absent or 'none'}")

    rule("3. SCHEMAS, from one footer each")
    dated, curation = [], []
    for d in wanted:
        fields, parts, pf = show_schema(web, pq, types, f"{base}{d}/", d, listing[d])
        if d in (O.MECHANISM_DATASET, O.MOLECULE_DATASET):
            print(f"      outcome fields, NEVER used: "
                  f"{O.fields_with(O.OUTCOME_FIELD_WORDS, fields) or 'none'}")
        if any(w in d for w in STUDY_WORDS) and O.fields_with(O.DATE_WORDS, fields):
            dated.append(d)
        if d == O.MECHANISM_DATASET and pf is not None:
            curation = O.fields_with(O.CURATION_WORDS, fields)
            print(f"      curation-type fields: {curation or 'NONE'}")
            top = [c for c in curation if "." not in c and "[]" not in c]
            if top:
                counts, rows = Counter(), 0
                for part in parts:
                    one = footer(web, pq, f"{base}{d}/{part}")
                    rows += one.metadata.num_rows
                    counts.update(str(v) for v in one.read(columns=[top[0]]).column(0)
                                  .to_pylist())
                print(f"      {top[0]} over all {len(parts)} parts ({rows:,} rows): "
                      + ", ".join(f"{v} {n:,}" for v, n in counts.most_common()))
    for s in sources:
        if O.source_class(s) == O.SOURCE_GENETIC:
            fields, _, _ = show_schema(web, pq, types, src_url[s], f"evidence {s}",
                                       src_entries[s])
            if O.fields_with(O.DATE_WORDS, fields):
                dated.append(s)

    rule("4. ON DISK: how the training-side tested drugs could join Open Targets")
    on_disk_joins()

    rule("5. D-135's RULES FOR STEP 1a, fixed before this run")
    why = O.verdict_1a(dated, curation)
    print(f"  dated: {dated or 'none'}; curation-type: {curation or 'none'}")
    print("  step 1a " + ("passes: step 1b may pin and download" if not why else "FAILS"))
    for w in why:
        print(f"      - {w}")
    print(f"\n  fetched from the server in all: {_size(web.fetched)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except WebError as e:
        sys.exit(f"!! {e}. Nothing concluded.")
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
