#!/usr/bin/env python3
"""D-137: genetic support, step 1b: D-134's rules rerun with Open Targets' mechanisms.

Reads the release pinned by scripts\\download_open_targets.py (every file verified against
its manifest first); the drug datasets ONLY through open_targets' allow-lists (any other
field is printed as refused). Only the drug half changes from D-134: the disease half is the
same MONDO name match. Test-side labels are never read. Downloads nothing; writes nothing.
  0. inputs: the manifest verified; refused fields; the indexes' sizes;
  1. how the training sides' tested drugs joined (ChEMBL id, InChIKey, name, or not);
  2. per target (market, endpoint met) and per curation variant (manual; manual and
     electronic): coverage by side, the training side by label, the share by era;
  3. each genetic source's date fill and year range (for step 2's as-of dating);
  4. D-134's rules on each variant, fixed before the run (D-135).

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_ot_coverage.py [--release 26.12]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import ot_coverage as C  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import target_coverage as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services import unii as UN  # noqa: E402
from trial_pos.services.drug_dictionary import UNII_KIND_CREATED  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TARGETS_ORDER = (F.TARGET_MARKET, F.TARGET_ENDPOINT_MET)
VARIANTS = (("manual", (O.CURATION_MANUAL,)),
            ("manual + electronic", (O.CURATION_MANUAL, O.CURATION_ELECTRONIC)))
FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
MONDO_XREF = Path("data") / "ontology" / "mondo_xref.csv"
MONDO_ENCODING = "utf-8-sig"
DC_IDENTIFIER = Path("data") / "drugcentral" / "dc_identifier.csv"
UNII_DIR = Path("data") / "UNII_Data_20260804"
JOIN_NEEDS = {O.MOLECULE_DATASET: ("id", "parentId", "inchiKey", "name", "synonyms",
                                   "tradeNames"),
              O.MECHANISM_DATASET: ("chemblIds", "targets", "curation")}


def verified_files(release: str) -> dict:
    rdir = ROOT / O.LOCAL_ROOT / release
    path = rdir / O.DOWNLOAD_MANIFEST
    if not path.exists():
        raise I.MissingInput(f"{path} not found: run scripts\\download_open_targets.py")
    m = json.loads(path.read_text(encoding="utf-8"))
    by_ds = defaultdict(list)
    for f in m["files"]:
        status = R.verify_file(ROOT / f["path"], f["bytes"], f["sha256"])
        if status != R.STATUS_VERIFIED:
            raise I.MissingInput(f"{f['path']}: {status} against the manifest")
        by_ds[f["dataset"]].append(ROOT / f["path"])
    print(f"  {path}: release {m['release']}, {len(m['files'])} files verified "
          f"({sum(f['bytes'] for f in m['files']):,} bytes), downloaded {m['finished_utc']}")
    return {d: sorted(v) for d, v in by_ds.items()}


def read_allowed(pq, paths, dataset, allowed) -> list:
    names = pq.read_schema(paths[0]).names
    refused = O.refused_fields(names, allowed)
    need = [c for c in JOIN_NEEDS[dataset] if c not in names]
    if need:
        raise I.MissingInput(f"{dataset} lacks {need}; has {names}")
    cols = [c for c in allowed if c in names]
    rows = []
    for p in paths:
        rows += pq.read_table(p, columns=cols).to_pylist()
    print(f"  {dataset}: {len(rows):,} rows; read {cols}; REFUSED (never read): {refused}")
    return rows


def unii_inputs(labels_dir: Path) -> tuple:
    created, names = {}, {}
    ident = labels_dir / RF.UNII_IDENTITIES
    if ident.exists():
        for r in I.read_rows(ident, ("unii", "display_name", "drugs", "kind")):
            if r["kind"] == UNII_KIND_CREATED:
                for d in T.drug_ids(r["drugs"]):
                    created[d] = r["unii"]
                names[r["unii"]] = r["display_name"]
    return created, names


def unii_inchikeys() -> dict:
    import csv
    records = UN.unii_files(UNII_DIR)["records"]
    with records.open(encoding=UN.FILE_ENCODING, errors="strict", newline="") as f:
        reader = csv.reader(f, delimiter=UN.DELIMITER)
        header = [h.strip() for h in next(reader)]
        u, k = header.index("UNII"), header.index("INCHIKEY")
        return {r[u].strip(): r[k].strip() for r in reader if len(r) > max(u, k) and r[k].strip()}


def _row(name, ids, tier_of, tiers) -> str:
    c = Counter(tier_of(n) for n in ids)
    return f"    {name:9s} {len(ids):7,}  " + "  ".join(f"{pct(c.get(t, 0), len(ids)):>7}"
                                                     for t in tiers)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None, help="default: the one pinned (if only one)")
    args = ap.parse_args()
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    pinned = sorted(p.name for p in (ROOT / O.LOCAL_ROOT).glob("*")
                    if (p / O.DOWNLOAD_MANIFEST).exists()) if (ROOT / O.LOCAL_ROOT).exists() else []
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None:
        sys.exit(f"!! pinned releases {pinned}: pass --release. Nothing concluded.")
    for p in (FIELDS, CONDITIONS, MONDO_XREF, DC_IDENTIFIER, UNII_DIR):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    rule("0. INPUTS")
    files = verified_files(release)
    mol_rows = read_allowed(pq, files[O.MOLECULE_DATASET], O.MOLECULE_DATASET, O.MOLECULE_FIELDS)
    mech_rows = read_allowed(pq, files[O.MECHANISM_DATASET], O.MECHANISM_DATASET,
                             O.MECHANISM_FIELDS)
    mol = C.molecule_index(mol_rows)
    mechs = {v: C.mechanism_index(mech_rows, mol["parent"], cur) for v, cur in VARIANTS}
    print(f"  molecules {len(mol['parent']):,}; parents with mechanism targets: "
          + "; ".join(f"{v} {len(m):,}" for v, m in mechs.items()))
    ident = list(I.read_rows(DC_IDENTIFIER, ("identifier", "id_type", "struct_id")))
    by_struct = C.chembl_by_struct(ident, sorted({r["id_type"] for r in ident
                                                  if "chembl" in r["id_type"].casefold()}))
    unii_key = unii_inchikeys()
    exact, reordered = T.mondo_index(I.read_rows(
        MONDO_XREF, ("mondo_id", "name", "exact_synonyms"), encoding=MONDO_ENCODING))
    print(f"  DrugCentral structures with a ChEMBL id {len(by_struct):,}; UNII InChIKeys "
          f"{len(unii_key):,}; MONDO name keys {len(exact):,}")

    loaded = {}
    for t in TARGETS_ORDER:
        labels_dir, features_dir, _ = I.target_dirs(t)
        data, _ = I.load_labelled(labels_dir / RF.TARGETS, FIELDS, features_dir / RF.FEATURES,
                                  LABEL_COLUMN[t])
        drugs = {r["nct_id"]: T.drug_ids(r["drugs"])
                 for r in I.read_rows(labels_dir / RF.DRUG_RESOLUTION, ("nct_id", "drugs"))
                 if r["nct_id"] in data.label}
        created, unii_name = unii_inputs(labels_dir)
        loaded[t] = (labels_dir, data, drugs, created, unii_name)
    wanted = set().union(*(d.label for _, d, _, _, _ in loaded.values()))
    terms = defaultdict(list)
    for r in I.read_rows(CONDITIONS, ("nct_id", "mesh_type", "downcase_mesh_term")):
        if r["mesh_type"] == MESH_LIST_TYPE and r["nct_id"] in wanted:
            terms[r["nct_id"]].append(r["downcase_mesh_term"])

    results = {}
    for t in TARGETS_ORDER:
        labels_dir, data, drugs, created, unii_name = loaded[t]
        ids = sorted(data.label)
        side = {n: T.side_of(t, data, n) for n in ids}
        by_side = {s: [n for n in ids if side[n] == s] for s in T.SIDES_SHOWN}
        train = by_side[T.SIDE_TRAIN]
        ds = {n: T.disease_tier(terms.get(n, ()), exact, reordered) for n in ids}

        def resolve(d, created=created, unii_name=unii_name):
            return C.resolve_drug(d, by_struct, created, unii_key, unii_name, mol)

        rule(f"1. {t.upper()}: HOW THE TRAINING SIDE'S TESTED DRUGS JOINED ({labels_dir})")
        how = Counter()
        for n in train:
            for d in drugs.get(n, ()):
                how[resolve(d)[1] or "joined"] += 1
        tot = sum(how.values())
        for h, k in how.most_common():
            print(f"    {h:62s} {k:7,} drugs  {pct(k, tot):>7}")

        era = lambda n, data=data: E.year_bin(data.readout[n].year if data.readout.get(n) else None)  # noqa: E731
        for v, mech in mechs.items():
            ot = {n: C.trial_tier(drugs.get(n, ()), resolve, mech) for n in ids}
            has = lambda n, ot=ot: ot[n][0] == C.OT_MECH  # noqa: E731
            cand = lambda n, ot=ot: ot[n][0] == C.OT_MECH and ds[n] in T.DISEASE_MAPPED  # noqa: E731
            rule(f"2. {t.upper()}, mechanisms: {v}")
            print("  drug half: " + "; ".join(f"[{i}] {x}" for i, x in enumerate(C.OT_TIERS)))
            print(f"    {'side':9s} {'n':>7s}  " + "  ".join(f"{'[' + str(i) + ']':>7s}"
                                                           for i in range(len(C.OT_TIERS))))
            for s in T.SIDES_SHOWN:
                print(_row(s, by_side[s], lambda n, ot=ot: ot[n][0], C.OT_TIERS))
            print("  candidates (a mechanism target AND a mapped disease):")
            for s in T.SIDES_SHOWN:
                n_, k = T.share(by_side[s], cand)
                print(f"    {s:9s} {n_:7,}  {k:7,}  {pct(k, n_):>7}")
            print("  training side by label (test-side labels not read):")
            b = {}
            for name, flag in (("mechanism target", has), ("candidate", cand)):
                b[name] = T.share_by_label(train, data.label, flag)
                x = b[name]
                print(f"    {name:17s} label 1: {x[1][1]:6,} of {x[1][0]:6,} "
                      f"{pct(x[1][1], x[1][0]):>7}   label 0: {x[0][1]:6,} of {x[0][0]:6,} "
                      f"{pct(x[0][1], x[0][0]):>7}")
            per_era = {e: T.share([n for n in ids if era(n) == e], cand) for e in E.bin_labels()}
            per_era = {e: q for e, q in per_era.items() if q[0]}
            print("  candidate share by readout era (every side): " + "; ".join(
                f"{e} {pct(k, n_)}" for e, (n_, k) in per_era.items()))
            sw = T.swing(per_era)
            results[(t, v)] = T.verdict(T.share(train, cand), b["mechanism target"], sw,
                                        E.ERA_SWING_MAX)

    rule("3. GENETIC EVIDENCE: date fill and publication years (for step 2)")
    for s in O.GENETIC_SOURCES:
        paths = files.get(O.EVIDENCE_PREFIX + s, [])
        rows, filled, years = 0, Counter(), []
        for p in paths:
            pf = pq.ParquetFile(p)
            cols = [c for c in O.EVIDENCE_DATE_FIELDS if c in pq.read_schema(p).names]
            for batch in pf.iter_batches(columns=cols):
                for i, c in enumerate(cols):
                    vals = batch.column(i).to_pylist()
                    filled[c] += sum(1 for x in vals if x is not None)
                    if c == "publicationDate":
                        years += [int(str(x)[:4]) for x in vals if x is not None]
                rows += batch.num_rows
        span = f"{min(years)}-{max(years)}" if years else "none"
        print(f"  {s:20s} {rows:10,} rows  " + "  ".join(
            f"{c} {pct(filled[c], rows)}" for c in O.EVIDENCE_DATE_FIELDS)
              + f"  publication years {span}")

    rule("4. D-134's RULES ON OPEN TARGETS' MECHANISMS, fixed before this run (D-135)")
    for (t, v), why in results.items():
        print(f"  {t:13s} {v:22s} {T.VERDICT_PASS if not why else 'FAILS'}")
        for w in why:
            print(f"      - {w}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
