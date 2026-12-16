"""Genetic support's inputs, assembled once for the probe and the comparison (D-140, D-143).

Reads the pinned Open Targets release (every file verified first, each dataset through its
allow-list), the drug and disease halves on disk, and the target's labelled trials; makes one
pass over the nine genetic sources. Moved verbatim from audit/probe_genetic_support.py (its
output is unchanged: `log` receives the lines it printed), so the comparison computes exactly
the feature the probe measured. The Parquet reader is passed in.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from trial_pos.services import genetic_support as G
from trial_pos.services import open_targets as O
from trial_pos.services import ot_coverage as C
from trial_pos.services import ot_inputs as OI
from trial_pos.services import repo_files as RF
from trial_pos.services import run_inputs as I
from trial_pos.services import target_coverage as T
from trial_pos.services import trial_features as F
from trial_pos.services.aact_fields import output_name
from trial_pos.services.population import parse_date

FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
MONDO_XREF = Path("data") / "ontology" / "mondo_xref.csv"
MONDO_ENCODING = "utf-8-sig"
DC_IDENTIFIER = Path("data") / "drugcentral" / "dc_identifier.csv"
UNII_DIR = Path("data") / "UNII_Data_20260804"
SUBMITTED = output_name("studies", "study_first_submitted_date")
JOIN_NEEDS = {O.MOLECULE_DATASET: ("id", "parentId", "inchiKey", "name", "synonyms",
                                   "tradeNames"),
              O.MECHANISM_DATASET: ("chemblIds", "targets", "curation")}
BATCH_ROWS = 1 << 16


def required_paths(conditions: Path) -> tuple:
    return (FIELDS, conditions, MONDO_XREF, DC_IDENTIFIER, UNII_DIR)


def assemble(root: Path, release: str, pq, target: str, label_column: str, conditions: Path,
             mesh_list_type: str, log=print, data=None) -> SimpleNamespace:
    """-> everything the probe's sections and the comparison read, as attributes. `data`: a
    run_inputs.Labelled already loaded (D-147: late_split.load_presence, which never parses a
    late-test label); None loads the target's labels as before. Only its keys, readouts and
    starts are read here."""
    files, manifest = OI.verified_files(root, release)
    log(f"  release {manifest['release']}: {sum(len(v) for v in files.values())} files "
          f"verified ({sum(f['bytes'] for f in manifest['files']):,} bytes), downloaded "
          f"{manifest['finished_utc']}")
    for ds in (O.MOLECULE_DATASET, O.MECHANISM_DATASET, "disease"):
        if ds not in files:
            raise I.MissingInput(f"the pinned release has no {ds}")
    read = {}
    for ds, allowed, need in ((O.MOLECULE_DATASET, O.MOLECULE_FIELDS, JOIN_NEEDS[O.MOLECULE_DATASET]),
                              (O.MECHANISM_DATASET, O.MECHANISM_FIELDS,
                               JOIN_NEEDS[O.MECHANISM_DATASET]),
                              ("disease", G.DISEASE_FIELDS, G.DISEASE_NEEDS)):
        rows, cols, refused = OI.read_allowed(pq, files[ds], ds, allowed, need)
        read[ds] = rows
        log(f"  {ds}: {len(rows):,} rows; read {cols}; REFUSED (never read): {refused}")
    mol = C.molecule_index(read[O.MOLECULE_DATASET])
    mech = C.mechanism_index(read[O.MECHANISM_DATASET], mol["parent"], O.ALLOWED_CURATIONS)
    dis = G.disease_index(read["disease"])
    log(f"  curations used {O.ALLOWED_CURATIONS}; parents with mechanism targets {len(mech):,}")
    log(f"  diseases {len(dis.ids):,}; broad (therapeutic areas and above) {len(dis.broad):,}")
    ident = list(I.read_rows(DC_IDENTIFIER, ("identifier", "id_type", "struct_id")))
    by_struct = C.chembl_by_struct(ident, sorted({r["id_type"] for r in ident
                                                  if "chembl" in r["id_type"].casefold()}))
    unii_key = OI.unii_inchikeys(UNII_DIR)
    xref = list(I.read_rows(MONDO_XREF, ("mondo_id", "name", "exact_synonyms", "efo"),
                            encoding=MONDO_ENCODING))
    exact, reordered = T.mondo_index(xref)
    efo = G.efo_xrefs(xref)
    log(f"  MONDO name keys {len(exact):,}; MONDO ids with an EFO cross-reference {len(efo):,}")

    labels_dir, features_dir, _ = I.target_dirs(target)
    if data is None:
        data, _ = I.load_labelled(labels_dir / RF.TARGETS, FIELDS, features_dir / RF.FEATURES,
                                  label_column)
    ids = sorted(data.label)
    drugs = {r["nct_id"]: T.drug_ids(r["drugs"])
             for r in I.read_rows(labels_dir / RF.DRUG_RESOLUTION, ("nct_id", "drugs"))
             if r["nct_id"] in data.label}
    created, unii_name = OI.unii_inputs(labels_dir)
    registered = {r["nct_id"]: parse_date(r[SUBMITTED])
                  for r in I.read_rows(FIELDS, ("nct_id", SUBMITTED)) if r["nct_id"] in data.label}
    terms = defaultdict(list)
    for r in I.read_rows(conditions, ("nct_id", "mesh_type", "downcase_mesh_term")):
        if r["mesh_type"] == mesh_list_type and r["nct_id"] in data.label:
            terms[r["nct_id"]].append(r["downcase_mesh_term"])
    log(f"  {target}: {len(ids):,} labelled ({labels_dir}); registration dates "
          f"{sum(1 for n in ids if registered.get(n)):,}")

    def resolve(d):
        return C.resolve_drug(d, by_struct, created, unii_key, unii_name, mol)

    side = {n: T.side_of(target, data, n) for n in ids}
    by_side = {s: [n for n in ids if side[n] == s] for s in T.SIDES_SHOWN}
    train = by_side[T.SIDE_TRAIN]
    tier, targets, mondo, ot_ids, missing, dset = {}, {}, {}, {}, {}, {}
    for n in ids:
        tier[n], targets[n], _ = C.trial_tier(drugs.get(n, ()), resolve, mech)
        mondo[n] = G.trial_mondo_ids(terms.get(n, ()), exact, reordered)
        ot_ids[n], missing[n] = G.bridge(mondo[n], efo, dis)
        dset[n] = G.disease_set(ot_ids[n], dis)
    wanted_targets = set().union(*targets.values()) if targets else set()
    wanted_diseases = set().union(*dset.values()) if dset else set()

    # ---- the evidence: one pass over every genetic source -------------------------------------
    ev = G.EvidenceIndex(wanted_targets, wanted_diseases)
    dating = {}
    refused_by_source = {}
    for s in O.GENETIC_SOURCES:
        ds = O.EVIDENCE_PREFIX + s
        if ds not in files:
            raise I.MissingInput(f"the pinned release has no {ds}")
        d = G.SourceDating(s)
        for p in files[ds]:
            cols, refused = OI.allowed_columns(pq.read_schema(p).names, G.EVIDENCE_FIELDS,
                                               G.EVIDENCE_NEEDS, ds)
            refused_by_source[s] = refused
            at = {c: i for i, c in enumerate(cols)}
            for batch in pq.ParquetFile(p).iter_batches(columns=cols, batch_size=BATCH_ROWS):
                col = {c: batch.column(i).to_pylist() for c, i in at.items()}
                src = col.get("datasourceId")
                pub = col.get("publicationDate")
                for k in range(batch.num_rows):
                    if src is not None and src[k] != s:
                        raise ValueError(f"{p}: datasourceId {src[k]!r} in {ds}")
                    when = d.add(col["evidenceDate"][k], pub[k] if pub is not None else None)
                    ev.add(s, col["targetId"][k], col["diseaseId"][k], when)
        dating[s] = d
    log(f"  evidence rows kept for these trials' targets and diseases: {ev.kept:,}")
    for s in O.GENETIC_SOURCES:
        log(f"    {s:20s} REFUSED (never read): {refused_by_source.get(s, [])}")
    return SimpleNamespace(files=files, manifest=manifest, mech=mech, dis=dis, data=data,
                           ids=ids, side=side, by_side=by_side, train=train, tier=tier,
                           targets=targets, mondo=mondo, ot_ids=ot_ids, missing=missing,
                           dset=dset, registered=registered, ev=ev, dating=dating,
                           refused_by_source=refused_by_source, labels_dir=labels_dir)


def served_specs(features_dir: Path, models_dir: Path, target: str) -> tuple:
    """The served model's features as specs, in the bundle's order, and its family. Fails
    closed on any difference between the bundle, the features manifest and the code."""
    manifest = json.loads((Path(features_dir) / RF.FEATURES_MANIFEST).read_text(encoding="utf-8"))
    names = [f["name"] for f in manifest["features"]]
    specs = F.build_specs(F.disease_codes_from_names(names))
    if [s.name for s in specs] != names:
        raise I.MissingInput("the features manifest does not match the code's feature list")
    bundle = I.load_served(models_dir, target)
    by_name = {s.name: s for s in specs}
    missing = [n for n in bundle["features"] if n not in by_name]
    if missing:
        raise I.MissingInput(f"the served model names features the manifest lacks: {missing[:5]}")
    return tuple(by_name[n] for n in bundle["features"]), bundle["family"]

