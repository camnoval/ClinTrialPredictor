# Handoff archive 3: the decision log of the 2026-12-10 session

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-10 (D-139), never edited again;
`docs/Handoff.md` records this file's SHA-256. It opens with D-133, the previous session's
closing entry, then D-134 to D-138 with every figure, quote and correction as logged that day.
Search by decision number.

**D-133 (2026-12-09, owner) The session closes; the next one starts from a snapshot made on
the owner's machine.** The owner, asked to confirm the genetic-support probe: "yes is it worth
starting new conversation?" The assistant's answer: yes, at this clean boundary (Part 2 done,
the era work recorded, genetic support not started).
- This session's log (D-123 to D-132) moved verbatim to `docs/Handoff_archive_2.md`, frozen
  and hashed like the first archive, with one repair noted in its header (D-124's heading,
  lost to an edit in v11). The summary above replaces it here.
- `scripts/make_snapshot.py` zips the codebase (no data, no environment, no gate record)
  into `trial_pos_full_<yyyymmdd>.zip` beside the repo, with the owner's
  `requirements-lock.txt` and `data_sources.json`, which only that machine holds. The next
  session starts from that zip and this file.

**The 2026-12-10 session** (from D-134; base snapshot `trial_pos_full_20261210.zip`, gate
1353 GREEN in the sandbox at the start).

**D-134 (2026-12-10, assistant; rules fixed before the run) Genetic support, step 0: a
coverage probe on what is on disk; the plan's later steps wait for its result.**
- **Found in the code, not in the docs:** no DrugCentral target table was ever extracted
  (`extract_drugcentral.py`'s WANTED holds 12 tables, none with targets); `act_table_full`
  is only in the pinned `.pgdump`, so the probe streams it out with `pg_restore -f -` after
  checking the release's SHA-256 against `data_sources.json` (nothing written under `data\`).
  Negative drug ids are identities the UNII run created, with no DrugCentral record
  [CORRECTED by D-135: or the Purple Book step (D-46) created]. The
  disease half is a NAME match (AACT's `browse_conditions` keeps MeSH names, not descriptor
  ids; `mondo_xref.csv` holds MONDO names, synonyms and EFO ids), so it is a lower bound;
  that file carries a byte-order mark (read as `utf-8-sig`). Advancement starts capped:
  DrugCentral moieties keyed 47% of early trials (D-37).
- **The literature** (Minikel et al., Nature 2024): genetic support raises the probability of
  success about 2.6-fold; its impact is largest in phases II and III, least in phase I, which
  favours endpoint met and market over advancement; most genetic support was discovered
  after the drug programmes, so dating it as of registration (D-118) will thin it on the
  older training side: D-127's era trap, measured at step 2.
- **Step 0's rules** (`services/target_coverage.py`). A candidate is a labelled trial with a
  tested drug that has a HUMAN mechanism-of-action target (`moa` = 1) AND a condition term
  matched to MONDO. A target is NOT GOOD if: under a third of its training trials are
  candidates (the ceiling); mechanism-target coverage differs by more than 10 points between
  label 1 and label 0, either way (DrugCentral's curation follows the outcome); or the
  candidate share swings 0.30 or more across readout eras (D-127's limit). Test-side labels
  are never read.
- **The plan after step 0, each with its "not good if":** (1) the sources, pinned: an Open
  Targets Platform release, the GWAS Catalog for publication dates, MeSH descriptors for the
  MeSH-to-MONDO/EFO bridge; not good if a fixed release cannot be pinned, or the bridge maps
  fewer trials than step 0's name match; if step 0 finds outcome-following coverage, targets
  come from a source covering failed drugs too (ChEMBL mechanisms), not DrugCentral. (2) the
  as-of feature (associations published before registration; the leakage registry); not
  good if its share swings 0.30 or more across eras, or fewer than about 100 training trials
  are supported; today's-knowledge support only as a printed diagnostic, never served.
  (3) the training-side comparison (D-125/D-127's pattern: both looks, both families,
  adopted only if better everywhere, scored once); not good if the gain comes with a shift
  in mean predictions (coverage acting as an era proxy).
- **Built:** `services/target_coverage.py` (15 tests), `audit/probe_target_coverage.py`,
  `scripts/run_target_coverage.ps1`. A sandbox smoke run on real-shaped copies with a stand-in
  `pg_restore` ran end to end (no figures: its inputs were fabricated).

**D-134 RESULT (2026-12-10, owner's run `20261210_1016_target_coverage`, v1; gate 1368 GREEN,
skipped as unchanged since the hand-run at 10:13).** Release verified (1,378,106,682 bytes);
pg_restore 18.6 (`pgtools`). `act_table_full` 22,364 rows: 2,632 structures with a human
target, 1,780 with a human mechanism target. `mondo_xref.csv` 90,373 name keys. Labelled:
market 4,064 (UNII labels), endpoint met 13,487, advancement 29,871.

| target | training trials | candidates | mech. target, label 1 / label 0 | era swing | rules |
|---|---|---|---|---|---|
| market | 1,639 | 759 (46.3%) | 81.4% / 41.8% | 0.15 | FAILS: outcome-following |
| endpoint met | 7,303 | 2,525 (34.6%) | 52.1% / 45.8% | 0.16 | passes |
| advancement | 10,587 | 2,452 (23.2%) | 53.6% / 29.6% | 0.19 | FAILS: ceiling, outcome-following |

- **The disease half is not the limit:** a MONDO name match for 64-75% of trials in every
  era (exact 52-60% by side; un-inverting adds 10-15 points). **The drug half is:** market's training
  side has 22.7% UNII-only drugs (not in DrugCentral; test side 38.2%) [CORRECTED by
  D-135: "created identities", UNII or Purple Book; the probe's tier was mislabelled]; endpoint met's and
  advancement's frozen labels have no resolved tested drug for 42.4% and 59.1%.
- **Outcome-following, also in time:** market's mechanism-target share falls from 65.8%
  (2005-07 readouts) to 47.0% (2017+), advancement's from 53.5% (<=2004) to 26.5%: newer
  drugs, not yet approved, are not yet curated. The same mechanism as the label gap.
- **Endpoint met passes narrowly:** 34.6% against the 33.3% ceiling (test side 27.0%); its
  label gap is 6.3 points (under the 10). Step 2's dating can only thin it further.
- **Polypharmacology:** candidates with 4+ mechanism targets: market 12.9%, endpoint met
  14.3%, advancement 26.1%.
- **By the rules fixed before the run:** endpoint met proceeds to step 1; market proceeds
  only with targets from a source that covers failed drugs; advancement drops out of genetic
  support.
- **The source this points to** (searched 2026-12-10): Open Targets Platform 26.12 (3
  December 2026) keeps ChEMBL's curated mechanisms and adds 2,434 electronically inferred
  mechanisms for 2,024 parent drugs that had none, flagged by curation type; ChEMBL curates
  mechanisms for approved drugs, which is the gap measured here. Its target-disease
  evidence now also holds Clinical Precedence (trials of drugs, through their mechanisms):
  that is the trials themselves and must never enter genetic support; only the genetic
  datasources may.
- **Proposed step 1a (not built; the owner to approve):** a listing probe, downloading only
  metadata: Open Targets 26.12's files and sizes, its licence, the mechanism dataset's
  curation-type field, the genetic evidence's dating fields; and on disk, whether
  DrugCentral's `identifier` table carries ChEMBL ids and whether the UNII records give a
  join for the UNII-only drugs. Not good if: no field dates a genetic association (then the
  GWAS Catalog's publication dates are needed); or the mechanism dataset joins fewer of
  market's training trials than DrugCentral did. Then step 0's rules are rerun on Open
  Targets' mechanisms, curated and inferred apart, before any feature.

**D-135 (2026-12-10, owner; rules fixed before the run) Step 1a approved; Open Targets'
licence accepted; a probe of everything under `data\`.** The owner: "i read open targets
license we're good on that", "im okay downloading but looks like we have a lot of data i
wonder how much of it relevant. add a probe to see all the files in my ./data/ folder to make
sure its all being used but i agree with your plan". On "failing the tests": the gate's 1368
tests pass and the served models are unchanged; what failed is D-134's rules for building
genetic support, for market and advancement.
- **The data probe** (`audit/probe_data_usage.py`, `services/data_usage.py`): every file under
  `data\` against the D-122 manifest (declared by tier, excluded by rule with its reason,
  undeclared), by size; whether live code NAMES a file or folder in a string literal. A weak
  signal: readers build names (DrugCentral's tables come through the extractor's manifest,
  AACT's as `rows__<table>.csv`), so "not named" means look before deleting, never unused.
  Hashes nothing; deletes nothing.
- **Step 1a** (`audit/probe_open_targets.py`, `services/open_targets.py`): the newest release
  at or after 26.12; its datasets; the parts and size of what 1b would pin (mechanisms,
  molecules, disease, target, any study or credible-set index, each evidence source with its
  class: genetic / from the trials themselves, NEVER used / other); schemas from one Parquet
  footer each, read by HTTP range (a server that ignores ranges is refused); the mechanism
  dataset's curation values; on disk, how market's and endpoint met's training-side drugs
  could join (a ChEMBL id in DrugCentral's `identifier` table, an InChIKey in the UNII
  records, or by name only). Downloads no dataset; prints the bytes fetched.
- **Step 1a is NOT GOOD if** (`open_targets.verdict_1a`): no genetic source and no study index
  carries a DATE field (PubMed ids alone date nothing without a further lookup: then the
  GWAS Catalog's or Europe PMC's dates are needed before step 2); or the mechanism dataset
  does not mark which mechanisms are inferred.
- **Step 1b's rule, fixed now:** D-134's three rules rerun on Open Targets' mechanisms, curated
  alone and curated plus inferred, for market and endpoint met. A market-join threshold first
  drafted for 1a was dropped before delivery: Purple Book identities can only join by name,
  which needs the molecule dataset itself.
- **Corrected (D-134):** negative drug ids are created by the UNII run (D-98) OR the Purple
  Book step (D-46); the coverage probe's tier is renamed; its figures stand.
- `side_of` moved from the coverage probe into `services/target_coverage.py` (both probes use
  it; the coverage probe's output is byte-identical on the sandbox fixture).

**D-135 RESULT, partial (2026-12-10, owner's run `20261210_1051_source_probes`, v3; gate 1383
GREEN by hand).** **Data:** 1,992 files, 30.73 GB; declared 70 (1.76 GB: run 185.11 MB,
frozen 303.56 MB, the DrugCentral dump 1.28 GB), excluded 1,922 (28.97 GB), undeclared 0;
no declared file absent. Largest excluded: `data/pg/` 1,845 files 21.47 GB (the AACT
restore), `data/aact/` 36 files 4.62 GB (the pulls the pipeline reads),
`data/aact_snapshots/` 2.37 GB (the pinned archive), `labels_unii/` 260.74 MB,
`Drugcentral_2026-09-25.tables.sql` 191.23 MB (an intermediate pg_restore regenerates), then
about 6 MB of retired or superseded models and Gen-1 ontology files. Three rules match
nothing on disk (`aact_live_20261005/`, `aact_rebuild/`, `record_history/`).
- **The "named in live code" column of that run was WRONG** (the assistant's error): it read
  `data_registry.py`, whose exclusion list names every excluded file, and the Gen-1
  `inspect_data_dir.py`. Fixed in v4 (`data_usage.REGISTRY_FILES`, tested); on the same code
  the retired and Gen-1 items are now named only in `archive/` or not at all, matching their
  written reasons. Sizes and classes were right.
- **Open Targets:** the release list read (50 releases; newest 25.12, 26.03, 26.06, 26.09,
  26.12); the next request died ("Remote end closed connection without response"). v4
  retries dropped connections, timeouts, 429 and 5xx after 2, 5, 15 and 30 s
  (`open_targets.with_retries`, tested); a 4xx is never retried. Step 1a is rerun.
- **Open, the owner's call [DECIDED by D-136: deleted]:** `data/pg/` (70% of `data\`) is needed only to pull NEW AACT
  fields, and is rebuilt from the pinned archive by `restore_aact_snapshot.py` (1,390 s, archive
  §4); no step now planned (1b, 2, the sponsor step, the live mode) is known to need a new
  AACT field.

**D-136 (2026-12-10, owner) The AACT database `data\pg\` is deleted (21.47 GB, 70% of
`data\`).** The owner, on the data probe: "lets delete data\pg\". The server is stopped
first if `pg_ctl status` finds it running. Nothing planned needs a new AACT field; it is
rebuilt from the pinned archive when one does (§7). `data_registry`'s rule for `data/pg/`
stays, for when it is rebuilt.

**D-135 RESULT, continued (owner's run `20261210_1059_source_probes`, v4; gate 1386 GREEN by
hand).** The data probe's corrected column read as its written reasons on the owner's disk
(the retired and Gen-1 items named only in `archive/`). **Open Targets 26.12** lists 64
datasets; evidence is NOT one `evidence` dataset as in 25.03 but one dataset per source
(`evidence_gwas_credible_sets`, `evidence_eva`, ...), so the probe stopped (fail closed) on
the assistant's assumption from the 25.03 documentation. v5 reads both layouts (refusing a
release with both) and marks the datasets never used for a feature: Mira's clinical datasets
(`clinical_indication`, `clinical_report`, `clinical_target`), `evidence_clinical_precedence`,
and post-approval safety data (`drug_warning`, `pharmacovigilance`); it also flags the drug
datasets' outcome fields (phase, approval, withdrawal, indications, linked diseases: the label
itself), which are never used; only identity fields and mechanisms are.

**D-135 RESULT, step 1a (owner's run `20261210_1110_source_probes`, v5; gate 1389 GREEN by
hand; `data\` now 147 files, 9.27 GB after D-136): PASSES.** 1.4 MB fetched. 26.12's
mechanisms: 8,526 rows, curation manual 6,092 / electronic 2,434 (the blog's inferred count).
Every genetic source carries `publicationDate` and `evidenceDate`; the study index
`publicationDate`. Sizes: mechanisms 423 KB, molecules 6.7 MB, disease 6.4 MB, target 20 MB,
study 107 MB, the nine genetic sources about 400 MB (GWAS 183 MB, ClinVar/eva 208 MB);
credible_set_variant 4.0 GB and europepmc 5.4 GB are not needed. On disk, market's training
trials join by a ChEMBL id 77.2%, an InChIKey 15.4%, a name only 7.3%; endpoint met's by a
ChEMBL id 56.6% (42.4% have no resolved tested drug, its cap).
- **Missed (the assistant's error):** the probe printed "outcome fields: none" for the
  molecule dataset, which holds `maximumClinicalStage` (a drug's highest phase: the label);
  the blocklist looked for "phase". Replaced by ALLOW-LISTS (`open_targets.MOLECULE_FIELDS`,
  `MECHANISM_FIELDS`): only named identity and mechanism columns are ever read.

**D-137 (2026-12-10, assistant; rules fixed before the run, under D-135's approval) Step 1b:
pin Open Targets 26.12's drug, disease, target and study datasets and the nine germline
genetic sources; rerun D-134's rules on its mechanisms.**
- **Pinned** (`scripts/download_open_targets.py`): `open_targets.download_datasets` into
  `data\open_targets\26.12\`; each part `.partial`, size-checked, hashed, renamed; a manifest
  of every file's URL, size and SHA-256; a rerun resumes, and once pinned only verifies.
  Excluded in the registry with that reason until a feature on it is adopted (D-122).
- **The join** (`services/ot_coverage.py`): a DrugCentral structure through its ChEMBL ids; a
  UNII identity through its InChIKey, else its display name; Purple Book identities not
  joined (counted); every molecule through its parent; a key naming more than one parent is
  REFUSED. The disease half is unchanged (D-134's MONDO match): only the drug source moves.
- **The rule:** D-134's three (ceiling a third; label gap 10 points either way; era swing
  0.30), on manual mechanisms alone and on manual plus electronic. Reported beside them:
  each genetic source's date fill and publication years, for step 2's as-of rule.
- **Not good if, beyond the rules:** a target passes only with the ELECTRONIC mechanisms:
  how Open Targets inferred them is not yet read; if from trial reports, they may carry
  information from after registration. Step 2 uses them only once that is checked.
- `audit/probe_ot_coverage.py`, `scripts/run_open_targets_1b.ps1`; tested on a stand-in
  release (download with a dropped connection, resume, a tampered file refused, the
  refused fields printed).
- **The owner's first 1b run (`20261210_1124_open_targets_1b`, v6; gate 1397 GREEN by hand):**
  seven parts (about 141 MB) in 10 s, then the first ClinVar part stalled for 20 minutes:
  a trickle never trips a read timeout, and the retry lines were not flushed to the log. v7
  cuts a part that misses `open_targets.download_deadline` (60 s plus its size at 256 KB/s;
  about 8 minutes for a 104 MB part) and retries it; progress and retry lines are flushed.

**D-137 RESULT (2026-12-10, owner's run `20261210_1524_open_targets_1b`, v7; gate 1398 GREEN by
hand).** Pinned 26.12: 16 files, 541.0 MB (567,240,344 bytes), in about 7 minutes (the large
parts at about 1 MB/s). Read through the allow-lists; refused: molecules' `description`,
`maximumClinicalStage`, `molblock`; mechanisms' `references`. Market's training-side drugs
joined by a ChEMBL id 78.6%, an InChIKey 10.9%, a name 4.7%; not found 5.4%; refused as
ambiguous 0.4%. Endpoint met's: a ChEMBL id 98.3%.

| target, mechanisms | candidates (train) | mech. target label 1 / 0 | gap | era swing | rules |
|---|---|---|---|---|---|
| market, DrugCentral (D-134) | 46.3% | 81.4% / 41.8% | 39.6 | 0.15 | fails |
| market, manual | 57.2% | 81.8% / 71.3% | 10.5 | 0.11 | FAILS: outcome-following |
| market, manual + electronic | 59.1% | 82.8% / 74.4% | 8.4 | 0.10 | passes |
| endpoint met, manual | 34.9% | 52.8% / 46.6% | 6.2 | 0.15 | passes |
| endpoint met, manual + electronic | 35.2% | 53.1% / 46.7% | 6.4 | 0.15 | passes |

Genetic evidence dates: `evidenceDate` filled 100% for ClinGen and ClinVar (`eva`), whose
`publicationDate` is 0% and 1.0%; elsewhere both are filled alike (GWAS 99.8-100%, 2006-2026;
gene burden 99.9%, 2019-2026; Genomics England 71.6%; the rest 91.8-99.0%).

**D-138 (2026-12-10, assistant; applying §1 and D-118) Electronic mechanisms are never used;
market has no genetic support; endpoint met goes to step 2 on manual mechanisms.**
- **The electronic mechanisms are an LLM's output:** Open Targets' documentation ("AI and
  machine learning"; "Clinical report") says Claude Opus 5.5 infers them from the
  ClinicalTrials.gov registrations of the trials testing a drug and from publications,
  using the AACT archive of 3 November 2026, released at confidence 0.80 or more. That is
  information from after readout (D-118), produced by a model that has read which drugs
  succeeded (§1); the extracting model is the same as this session's assistant. Enforced in
  code: `open_targets.ALLOWED_CURATIONS = (manual,)`, tested.
- **So market fails** on manual mechanisms (gap 10.5 points, limit 10). The rule was fixed
  before the run; moving it after the result is the tuning D-113 forbids. Market's limitation
  in §5.
- **Dating (for step 2):** `evidenceDate` for every source. For ClinVar it is, per Open
  Targets' forum, the RCV's first submission (the SCV's DateCreated): the first public
  appearance, so never early. Step 2 checks this in the data before using it.
- **Step 2's plan (endpoint met), each with its "not good if":** a trial is SUPPORTED when a
  tested drug's manual mechanism target has germline genetic evidence (the nine sources)
  for the trial's disease (its MONDO match, and Open Targets' descendants of it) with an
  `evidenceDate` before the trial's registration. Not good if: (a) any source's earliest
  date is before the source existed (ClinVar before 2012, GWAS before 2005): the date is not
  an as-of date; (b) fewer than about 100 supported training trials; (c) the supported share
  swings 0.30 or more across eras (D-127's limit; most support was found after the
  programmes, Minikel 2024); (d) the training-side comparison (D-125/D-127's pattern) gains
  only with a shift in mean predictions. Support from today's knowledge is printed beside it
  as a diagnostic, never served.
