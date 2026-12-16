# Handoff archive 5: the decision log of the 2026-12-15 session

Moved verbatim from `docs/Handoff.md` §9 at the session's close (D-153), never edited again;
`docs/Handoff.md` records this file's SHA-256. It holds D-147 to D-152 with every figure,
quote and correction as logged that day. Search by decision number.

**D-147 (2026-12-15, owner; rules fixed before the run) D-144's pins first, then 2a measures G7,
GD, SP and SF in one run.** The assistant's plan had 2a measure G7 exactly and only ceilings for
the other three (their data needs 2b's pins) and asked which order. The owner: "do 2bs pins first
so it can measure all 4, lets make these runs efficient and gather as much information as
possible to make informed decisions that are not already in the handoff, archive, prior data, or
in the scripts itself. i can run diagnostic scripts as well as needed, but dont get too bogged in
the weeds, keep it efficient".
- **Found before the build (the code and the logged runs):** (1) AACT is pinned at 2026-10-01 and
  advancement labels only closed 3-year windows, so its late test is trials started from 2020
  that read out by 2023-10-01; its late training side is readouts 2007 (D-57's cut) to 2016.
  (2) Endpoint met's late training side (outcomes before 2020) includes served-TEST trials
  started 2017-19: printed, and why D-144 is report-only. (3) `run_inputs.load_labelled` parses
  every label value, so a new loader is needed for "no late-test label". (4) The 26.12 listing
  (`20261210_1110_source_probes`) shows `credible_set` is ONE file of about 338 MB whose schema
  has `leadVariantId` and `studyType`; `target` (gene coordinates) and `study` (publication
  dates, diseases) are already pinned; `credible_set_variant` (4.0 GB) is not needed.
- **Decided (the assistant, under the owner's go; D-144's text kept wherever it speaks):**
  (i) One run: 2b lists and SIZES every file first and downloads nothing if the total is over
  `-MaxGB` (15) or would leave under 5 GB free (its plan is printed either way); then pins.
  credible_set gets its own manifest, so step 1b's (and D-145's re-test) is untouched.
  (ii) G7 exactly as D-140's rules. (iii) GD: a GWAS credible set's gene is the protein-coding
  gene whose BODY is nearest its lead variant (ties all kept; none beyond 500 kb), `studyType`
  gwas only, dated by its study's `publicationDate`, diseases from the study's `diseaseIds`
  through D-140's disease set and broad rule; read through allow-lists, L2G never. Its dating
  check: not good if no study is dated or over 1% of dated studies precede 2005 (a paper's date
  has no floor by D-140, but no GWAS predates 2005; a handful is curation, not wrong dating);
  undated studies never support. (iv) SP: D-142's tier-A match, and a periodic report filed
  strictly before registration, from the quarterly form indexes (1994Q3-2026Q3). Periodic =
  10-K, 10-Q, 20-F and their small-business, transition, pre-2003 and Canadian forms (10-KSB,
  10-QSB, 10-K405, 10-KT, 10-QT, 40-F...): small companies filed 10-KSB until 2008, so leaving it
  out would make SP an era artefact. No amendments or late-filing notices; no parent map (parents
  only as the name match finds them). (v) SF: Financial Statement Data Sets 2009Q2-2026Q3; the
  last periodic filing before registration and within 456 days of it; at its own period end,
  whole entity: cash (`CashAndCashEquivalentsAtCarryingValue`, then the ASU 2016-18 total,
  `Cash`, IFRS `CashAndCashEquivalents`) plus the first short-term investment tag; runway =
  that / the quarterly operating outflow (shortest duration reported), capped at 40 quarters;
  the cash tag used is printed by filing year (an era check). (vi) "Covers": G7 and GD
  supported, SP public before registration, SF financials found; both era rules read eras of
  50+ late-training trials (D-142's floor). (vii) No late-test label is parsed
  (`late_split.load_presence`; tested with a late-test cell that is not a number); late-training
  labels give each feature's marginal gain within its non-missing set (information, never
  ruled on). (viii) The SP/SF hand-check (100 rows, 25 largest plus 75 drawn, trial-weighted,
  D-144's question) is written by this run and scored with `--score-review`; it is needed only
  if SP or SF passes coverage. (ix) A target failing the 1,000 rule stops before its features.
- **Expected beforehand (the assistant's view, so the result can be read against it):**
  advancement is the likelier target to fail the 1,000 rule; SF will probably fail the era rule
  on endpoint met (no structured financials before mid-2009, small sponsors mid-2011, against
  registrations from the 2000s); SP is the likeliest to pass coverage; G7 not commoner on newer
  trials (D-144); GD commoner than its 0.6% L2G share of the old training side.
- **Built:** `services/late_split.py` (5 tests), `services/gwas_distance.py` (5),
  `services/sec_filings.py` (9), `scripts/download_late_sources.py`, `audit/probe_late_split.py`,
  `scripts/run_late_split.ps1`; `genetic_inputs.assemble` takes pre-loaded trials (`data`,
  default unchanged); the registry's `data/open_targets/` and `data/sec/` exclusions name the
  new manifests. Smoke-run in the sandbox (no figures): the probe end to end on fabricated,
  real-shaped files (form indexes, data-set zips, Parquet rows through a stand-in reader,
  `assemble` stubbed: it was smoke-run before), both the 1,000-rule stop and the full path,
  output identical across three hash seeds; the downloader through a stand-in `requests`
  (over budget: nothing downloaded; a short body: no manifest; the pin; verify-only rerun; a
  tampered file refused; `form.idx` where a quarter has no `form.gz`).

**D-147 RESULT (2026-12-15, owner's run `20261214_2223_late_split`, v1; gate 1472 GREEN in the
`.venv`): both targets pass the 1,000 rule; G7 and SP pass coverage on both; GD and SF are not
good on both. SP's figures carry a parser bug (below) and are recomputed in the next run.**
- **Pins (2b):** credible_set 1 file, 354,374,079 bytes; SEC 129 form indexes and 70 data sets,
  6,185,675,677 bytes (5.8 GB); both verified. The loader reproduces the served split exactly
  (endpoint met 7,303 / 3,950, advancement 10,587 / 8,149).
- **Sizes:** endpoint met late training 9,842 (766 of them on the served test side), LATE TEST
  1,717 (started 2020 601, 2021 549, 2022 327, 2023 172, 2024 60, 2025 8; 60.5% read out within
  2 years against 50.3% on late training); slices validation 1,680, early 1,686, inner 8,162;
  late training success 62.2%. Advancement late training 15,820, LATE TEST 3,381 (2020 1,423,
  2021 1,207, 2022 620, 2023 131; 85.4% within 2 years against 54.6%); slices 3,491, 3,374,
  12,329; success 15.0%.
- **Coverage, late training (covered; swing; ratio; marginal within the non-missing set,
  difference [95%] and Brier gain upper bound):**

| target | feature | covered | swing | ratio | difference | gain hi | verdict |
|---|---|---|---|---|---|---|---|
| endpoint met | G7 | 302 | 0.026 | 1.94 | +0.073 [+0.021, +0.125] | 0.00043 | passes |
| endpoint met | GD | 86 | 0.019 | inf | +0.195 [+0.123, +0.268] | 0.00061 | NOT GOOD: under 100; ratio |
| endpoint met | SP* | 2,520 | 0.096 | 1.41 | +0.015 [-0.022, +0.053] | 0.00018 | passes* |
| endpoint met | SF | 1,173 | 0.196 | inf | (runway <8q vs not +0.016 [-0.069, +0.100]) | - | NOT GOOD: ratio |
| advancement | G7 | 255 | 0.003 | 1.20 | +0.140 [+0.078, +0.201] | 0.00061 | passes |
| advancement | GD | 35 | 0.006 | inf | -0.113 [-0.230, +0.004] | 0.00012 | NOT GOOD: under 100; ratio |
| advancement | SP* | 3,001 | 0.085 | 1.53 | -0.000 [-0.023, +0.022] | 0.00004 | passes* |
| advancement | SF | 971 | 0.107 | inf | (+0.031 [-0.039, +0.100]) | - | NOT GOOD: ratio |

- **GD:** its dating check passes (57,972 of 59,228 GWAS studies with a credible set dated,
  earliest 2006-04-30, none before 2005; FINNGEN_R12's 1,256 undated never support). Genes:
  20,107 protein-coding; 1,527,162 GWAS credible sets, 971,787 inside a gene, 323,886 within
  50 kb, 199,365 at 50-500 kb, 32,124 with none, 88,898 ties. What binds is publication after
  registration: today's GD would support 904 and 492 late-training trials, as of registration
  86 and 35 (0.0% before 2008). On the late test GD covers 4.5% and 0.6%.
- **G7 on the late test:** 2.0% (endpoint met) and 0.4% (advancement) covered, under the late
  training side's 3.1% and 1.6%; candidacy falls too (unknown 67.1% to 77.2%; 77.2% to 88.7%).
- **SF:** no structured financials before 2009, so every era before 2008 is 0% and the ratio
  rule fails on both, as expected. The cash tag is `CashAndCashEquivalentsAtCarryingValue` in
  nearly every year; 36 chosen filings non-USD.
- **The bug (the assistant's):** the form-index parser applied its form filter only to form
  types that fit their column; 120,513 longer ones ("SCHEDULE 13G/A", "SEC STAFF ACTION") were
  kept, and the probe added every kept row's date to a CIK's periodic dates (the section-3
  form counts showed SEC 272 and SCHEDULE 2,624 and 1,950). SP could be "public" for a trial
  registered after such a filing and before a first real report; SF read the data sets' own
  form column and is unaffected. Fixed in v2 (the parser skips overflowing types when filtering,
  the probe checks each row's form; a test fails on v1's parser). SP's coverage and the
  hand-check sample (its first-filing column) are recomputed in the next run: this run's
  sample is NOT to be answered.
- **Read against the expectations:** advancement did NOT fail the 1,000 rule (wrong); SF fails
  the era rule (right); SP passes coverage (right, pending the fix); G7 not commoner on newer
  trials (right: rarer); D-144's "GD and SF are the likeliest to show something": neither
  reaches 2d. Every passing feature's marginal gain bound (at most 0.00061) is under what
  D-143's looks resolve (intervals of about +/-0.0006 to 0.0013): 2d will most likely be
  inside noise.

**The owner, on v2 (2026-12-15):** "im not doing the hand-check until necessary, which i dont think
it is right now. also stop unnecessarily abbreviating (SP SF etc)". Recorded in D-148 and §7.

**D-148 (2026-12-15, owner; rules fixed before the run) D-144's step 2d, for curated genetic
support and sponsor public before registration, on both targets.** v2 installed, gate 1473 GREEN
in the `.venv`.
- **The owner's decisions:** the sponsor hand-check (D-144's wrong-match rule) waits until a
  sponsor feature passes 2d; it still gates any adoption before 2e. Replies name features in
  full (curated genetic support, GWAS genes by distance, sponsor public before registration,
  sponsor financials), not by the short codes; the code keeps its names.
- **What runs (`scripts\run_late_split_2d.ps1`, `audit/compare_late_split.py`):** per target,
  V0 (its served features), V1 (V0 plus the feature: "1", "0", "" unknown) and VC (V0 plus the
  coverage-only control: the same missingness, no information), fitted on the late training
  side's own slices: validation (outcome known 2018-19, fitted on the rest), early (known
  2016-17, fitted on what was known before), both families. Curated genetic support exactly as
  D-147's run measured it; sponsor public RECOMPUTED with v2's form fix, and compared only if it
  passes D-144's coverage rule again. The late test is never fitted, scored or read.
- **Fixed before the run:** (a) a REPRODUCTION check first: endpoint met's V0 at the served
  boundary must give D-143 RESULT's Brier scores to 4 decimals (logistic 0.2191 and 0.2094,
  boosting 0.2157 and 0.2027), else the run stops before any late look; (b) a feature goes to
  2e only if V1 beats V0 AND VC on both looks in both families, and moves the mean prediction
  by at most 0.01 per 5% of scored trials covered (`late_split.selection_verdict`, tested);
  (c) the sponsor feature is registered as D-143 registered genetic support: a research group
  with one as-of source (SEC filings dated strictly before registration), each allowed only
  with the other (`trial_features`, tested).
- **Expected beforehand (the assistant's view):** nothing adopted. Every passing feature's
  marginal gain bound on the late training side is at most 0.00061 (D-147 RESULT), under what
  these looks resolve (D-143's intervals: about +/-0.0006 to 0.0013). Sponsor public's own
  difference is about 0 on both targets.
- **Built:** `audit/compare_late_split.py`, the runner, `late_split`'s shared helpers (the
  verified manifest, the CIK list, the periodic dates with each form checked, the sponsor values,
  the controls, the verdict; the 2a probe now uses them too), the registry entry; 5 tests. Smoke
  in the sandbox on fabricated files with real model fits (`served_specs` and `assemble`
  stubbed): the full path, the reproduction stopping on a V0 that differs, identical output
  across two hash seeds.
- **v4, before the run (the owner: "i just dont want it to be 45 minutes"):** one pass over the
  genetic evidence for the union of both targets' trials instead of one per target (support
  depends on the trial only, and the dating audit counts every row, so nothing changes per
  trial); the run stops if curated genetic support's late-training counts differ from D-147's
  (302 and 255); elapsed time is printed per stage. Lesson: save a step's per-trial values so
  the next step need not recompute them, and ask whether a step can change a decision before
  building it (the owner: "is such a long build that necessary?").

**D-148 RESULT (2026-12-15, owner's run `20261215_0013_late_split_2d`, v4; gate 1478 GREEN in
the `.venv`): NOTHING ADOPTED; D-144 ends at 2d and the late test is never scored (it stays
unread for a future look).** Ten minutes in all: gate 2m51s, comparison 7m13s (SEC form indexes
3m53s, the one genetic evidence pass 1m10s, the fits about 2 minutes).
- **Checks:** V0 at the served boundary reproduces D-143 exactly (0.2191, 0.2094, 0.2157,
  0.2027); curated genetic support covers 302 and 255 late-training trials as D-147 measured;
  sponsor public recomputed with the fix: 628 CIKs with a periodic report (v1 636), covered
  2,520 and 3,001, unchanged (the bug touched no late-training trial's value); its coverage
  rule passes again (swing 0.096 and 0.085, ratio 1.41 and 1.53).
- **Brier differences [95%], feature minus V0 / control minus V0 (logistic valid, logistic early,
  boosting valid, boosting early):**
  - endpoint met, curated genetic support: -0.00117 [-0.00185, -0.00048] / -0.00109; +0.00004 /
    -0.00030; -0.00064 / -0.00050; -0.00022 / -0.00023. Feature minus control within
    +/-0.00037 everywhere.
  - advancement, curated genetic support: -0.00161 [-0.00286, -0.00034] / -0.00146; -0.00233
    [-0.00359, -0.00103] / -0.00234; -0.00122 / -0.00119; -0.00409 [-0.00558, -0.00251] /
    -0.00422 [-0.00557, -0.00274]. Feature minus control within +/-0.00015.
  - sponsor public, endpoint met: +0.00031, +0.00028, -0.00019, +0.00089; advancement: +0.00001,
    +0.00003, -0.00005, +0.00016 (feature minus V0; nothing).
- **Reading:** curated genetic support's gain is its COVERAGE, not its information: the control
  (the same missingness, no genetic evidence) gains as much on every look. Whether a trial's
  drug has a curated (ChEMBL manual) mechanism target and its disease bridges carries signal,
  most on advancement, and that is a warning, not a feature: today's curation follows outcomes
  (D-134: annotation 53.6% against 29.6% by advancement label). Sponsor public before
  registration carries nothing. The hand-check is not needed (no sponsor feature passed).
- **Read against the expectation:** "nothing adopted" was right; its reason was partly wrong.
  The 0.00061 bound measured the split WITHIN the covered set and missed that the missingness
  itself is informative: the looks did resolve gains of 0.001 to 0.004, all of them the
  control's. Lesson: a marginal bound within a feature's non-missing set says nothing about
  what its missingness can do.

**The owner, after D-148 RESULT (2026-12-15):** "try the finance and distress signals i think you
should look at the data differently than we were and look at derivatives from it potentially
before full on closing it out and deleting it all since we have the data already. youre right
about the gwas, im just curious about the sec data". The GWAS credible sets are kept for a later
boundary (GWAS genes by distance: coverage 0.9% of late training, 4.5% of the late test).

**D-149 (2026-12-15, owner; rules fixed before the run) Sponsor signals derived from the pinned
SEC data, screened and selected on the late training side, before any SEC file is deleted.**
- **The signals (`sec_filings.sponsor_signals`, tested), each from filings strictly before
  registration, for a lead sponsor matched by name (tier A), unknown otherwise:** sponsor state
  (category: private, newly public, established public, gone quiet), recent financing (S-1, F-1,
  S-3, S-3ASR, F-3, F-3ASR or a 424B1/B4/B5 prospectus in the prior 365 days), newly public
  (first periodic report within 1,096 days), distress notice (NT 10-K, NT 10-Q or NT 20-F in the
  prior 730 days), gone quiet (filed before, nothing in the prior 456 days), years public
  (number), current reports in the prior year (8-K and 6-K, number). From the financial data
  sets, LOOKED AT DIFFERENTLY: only trials registered from 2011-07-01 (every filer, the smallest
  included, in XBRL), fitted and scored within that population, so the data's 2009 start cannot
  become an era signal: cash runway in quarters and liquid assets (log10 USD), both numbers.
- **Rules, fixed before the run (`audit/compare_sec_signals.py`):** (1) a descriptive screen,
  information only: late-training success by each signal's value; (2) D-144's coverage rule
  ("covered" = "1" for a flag, non-missing for a number or the category); (3) for each that
  passes, D-148's comparison and rule (V1 beats V0 and its coverage-only control on both looks
  in both families; mean shift 0.01 per 5% covered); (4) eighteen signal-target pairs are
  tested, so anything adopted is a CANDIDATE only: the sponsor hand-check, then a late test
  whose interval is Bonferroni-corrected for every candidate (stricter than D-144's 95%).
  The registry gains the data sets as a second SEC as-of source, allowed only in the sponsor
  group (tested).
- **Expected beforehand (the assistant's view):** under a 1-in-5 chance that any pair is a
  candidate; newly public and distress notices likely fail coverage (rare); if anything passes,
  more likely on advancement and from financing or the runway.
- **Built:** `audit/compare_sec_signals.py`, `scripts/run_sec_signals.ps1`, `late_split`'s one
  pass over the indexes for every form group and its financials helper, 4 tests. Smoke on
  fabricated files with real fits (`served_specs` stubbed): the full path; the restricted
  financial path forced by loosening the coverage rule in the smoke only; identical output
  across two hash seeds.

**D-149 RESULT (2026-12-15, owner's run `20261215_0042_sec_signals`, v6; gate 1482 GREEN in the
`.venv`): ONE weak candidate, recent financing on advancement; everything else not adopted.**
Nine minutes in all (gate 1m06s; index pass 1m59s; the financial data sets 2m45s; the fits
about 3 minutes). Matched CIKs 1,210; 4,123,459 index lines kept; 20,060 periodic filings in
the data sets, 4,091 chosen for a trial.
- **Coverage (late training; endpoint met / advancement):** sponsor state 3,352 / 4,663 pass;
  recent financing 1,092 / 1,386 pass; years public 2,520 / 3,001 pass; current reports 3,352 /
  4,663 pass; runway and liquid assets, registered from 2011-07-01, 939 of 4,783 / 685 of 5,511
  pass (swing 0.033 and 0.005: the era trap is gone in that population). NOT GOOD: newly public
  187 / 258 (era ratio 6.55 / 2.84), distress notice 38 / 102 (and era), gone quiet 61 / 97.
- **The screen (information only), late-training success by value:** endpoint met, recent
  financing 0.644 against 0.670 without; advancement, recent financing 0.150 against 0.181,
  liquid assets of 10^9.8 USD and more 0.129 against about 0.18 below; nothing else beyond a
  few points.
- **The candidate, advancement, recent financing; feature minus V0 [95%] / minus control:**
  logistic valid -0.00001 [-0.00026, +0.00027] / -0.00001; logistic early -0.00015 [-0.00034,
  +0.00004] / -0.00020 [-0.00039, -0.00001]; boosting valid -0.00023 [-0.00060, +0.00014] /
  -0.00016; boosting early -0.00020 [-0.00050, +0.00009] / -0.00021. It wins all eight by the
  point estimate; no feature-minus-V0 interval excludes 0; one candidate in eighteen pairs is
  what chance gives.
- **Not adopted, the rest:** every other feature-minus-V0 difference is within +/-0.001 with
  intervals across 0, or V1 is worse; nothing beats its control everywhere.
- **A design flaw (the assistant's):** advancement's early look within the from-2011 population
  fitted on 514 trials (outcome known before 2016 with registration after mid-2011: short trials
  only); boosting gave identical predictions for V0, V1 and VC there (differences exactly 0).
  No verdict depends on it (runway and liquid assets also fail on their other looks), but a
  restricted look's size should be checked before the run.
- **Read against the expectation:** "under 1 in 5 that any pair is a candidate; if one, more
  likely advancement and financing or runway": one candidate, on advancement, from financing.
- **Next, the owner to choose:** the late test for the candidate (D-149 said hand-check first;
  the assistant proposes the late test first, the hand-check only if it passes, since the
  hand-check does not depend on outcomes), or the hand-check first, or stop. The financial data
  sets (5.3 GB) can be deleted now; the form indexes stay until the candidate is resolved.

**D-150 (2026-12-15, owner; rules fixed before the run) D-144's step 2e for D-149's one candidate,
the late test FIRST, and the financial data sets deleted.** The owner: "late test first and give
me the powershell command to delete them".
- **The one look (`audit/score_late_test.py`, `scripts\run_late_test.ps1`):** the only code that
  parses advancement's late-test labels. V0 (served features) and V1 (V0 plus recent financing)
  fitted on the WHOLE late training side, scored once on the late test, both families; the
  coverage-only control reported as information.
- **The rule:** recent financing helps on newer trials only if the paired bootstrap interval of
  V1 minus V0 lies wholly below 0 in the SERVED family, at the Bonferroni level for one
  candidate (0.95); a pass goes to the sponsor hand-check (the owner moved it after the late
  test: it does not depend on outcomes); a fail closes D-144. Report-only either way.
- **Expected beforehand (the assistant's view):** does not help (the training-side gains were
  about 0.0002 with intervals across 0).
- **The deletion (`scripts/drop_sec_financials.py`):** verifies every data-set file first and
  deletes nothing if one differs; writes their URL, size and SHA-256 to
  `data\sec\late_sources.dropped.json` (enough to download and verify them again), rewrites
  `late_sources.manifest.json` with the 129 form indexes only (so later runs still verify),
  then deletes about 5.3 GB. `sec_filings.split_manifest` is tested. Smoke: a tampered file
  refused with nothing deleted, the drop, a rerun with nothing to drop, and the late test
  verifying and running after the drop.

**D-150 RESULT (2026-12-15, owner's run `20261215_1936_late_test`, v7; gate 1483 GREEN in the
`.venv`): recent financing DOES NOT HELP on newer trials; D-144 is CLOSED.** The late test was
read once (advancement, 3,381 trials, observed 0.1405), before the financial data sets were
dropped (199 SEC files verified).
- **Served family (boosting, decides):** V0 0.11694, V1 0.11722, VC 0.11695; V1 minus V0
  +0.00029 [-0.00001, +0.00058] (WORSE, not below 0); V1 minus VC +0.00027 [-0.00005,
  +0.00057]. Logistic: V0 0.11824, V1 0.11849; V1 minus V0 +0.00025 [-0.00004, +0.00053].
- **The pattern reversed:** recent financing covered 375 late-test trials (11.1%; 8.8% on late
  training). On late training those sponsors advanced less (0.150 against 0.181 without);
  on the late test they advanced MORE (0.1973 against 0.1405 overall), and V1 lowered their
  prediction (boosting 0.1735 against V0's 0.1869; logistic 0.1603 against 0.1851). D-149's one
  pass in eighteen pairs was chance, as its Bonferroni and late-test guards assumed.
- **Read against the expectation:** "does not help" was right.
- **What D-144 leaves (2026-12-14 to 15):** no genetic or sponsor feature improves newer-trial
  predictions. Curated genetic support's gain is its coverage (D-148); sponsor public, the
  derived SEC signals and sponsor financials carry nothing beyond the served features (D-148,
  D-149, D-150); GWAS genes by distance is the one feature growing into testability (D-147:
  0.9% of late training, 4.5% of the late test), with its credible sets kept for a later
  boundary. The late test at 2020-01-01 is spent for advancement; endpoint met's was never read.
- **Data:** the owner ran `scripts\drop_sec_financials.py` after this run (its output not yet
  logged); the 129 form indexes (454 MB) and the CIK list stay pinned.
- **Lesson:** a lone pass among many tested pairs earns its late test before any other cost:
  the hand-check, deferred by the owner, was never needed.
- **Deletion confirmed (the owner, 2026-12-15):** "deleted 70 data-set files (5.32 GB);
  data\sec\late_sources.manifest.json keeps 129 form indexes; the dropped entries are in
  data\sec\late_sources.dropped.json"; v8 installed, gate 1483 GREEN.

**D-151 (2026-12-15, owner; rules fixed before the run) The December check: an early
out-of-sample look at endpoint met, before Part 4's forward freeze.** The owner: "lets get
meaningfully advances now"; on Part 4: "well the data was up to october? its december now so it
should be good to test"; then "build it, ill set credentials now".
- **What it is:** trials in the October snapshot's features file WITHOUT an endpoint met label,
  held back only for want of a posted result (October reason `no_primary_analysis_posted` or
  `readout_date_is_planned_or_absent`; every other reason is a fact about the trial), that have
  posted one since. The served model scores them from their OCTOBER features, logit shift
  included, nothing refit; their December result grades it. Their outcomes were in no data the
  model was built from.
- **How:** `scripts\run_december_check.ps1`: the candidates (`audit/december_check.py
  --write-ids`); their December results from the AACT database (`pull_aact_results.py`, new
  `--ids-file`) into `data\aact_202612\` ONLY, dated the day of the pull (the October files
  are never touched; the folder is excluded in the registry, report-only); relabelled with
  build_targets.py's own functions (December's results merged with each trial's October
  registration date and primary-outcome classes, then `eligible_for_endpoint_met` and the strict
  label; `services/december_check.py`, 4 tests); scored and graded.
- **Rules fixed before the run:** a result first posted before 2026-10-01 is excluded and
  counted (the snapshot missed it); a graded trial carrying an October label stops the run
  (none should); under 200 graded trials, only the counts are printed (repeat with the next
  month's pull); the reading is the skill interval against the training side's phase rate:
  "holds" if wholly above 0, "worse" if wholly below, else "no clear edge"; reported beside
  the model's own test-side figures. Report-only: nothing is adopted or refit.
- **Caveats, stated in its output:** out-of-sample for the model, not before the market
  (press releases usually precede ClinicalTrials.gov postings); quick posters over-represented;
  endpoint met only.
- **Expected beforehand (the assistant's view):** a few hundred graded trials; skill positive
  but with a wider interval than the test side's; quick posters may skew toward trials that met.

**D-151 RESULT (2026-12-15, owner's run `20261215_2027_december_check`, v9; gate 1487 GREEN in
the `.venv`): 154 graded, UNDER the floor of 200: only the counts were read.**
- **Candidates 206,977**, every one with October reason `no_primary_analysis_posted`: eligibility
  checks for a posted result before phase and pivotal status, so every trial without a result
  carries that reason first (phase 1 trials included) and the second reason never appears. The
  assistant's filter was therefore broader than described, harmlessly: the relabelling applies
  the full rules. The pull (`--ids-file`, 206,967 rows) took about 2 minutes.
- **December:** 154 graded (first posted 2026-10 61, 2026-11 52, 2026-12 41: about 55 a month);
  none first posted before the October snapshot; not graded: still unposted 206,785, non-headline
  tier 15, not a drug trial 10, not in the pull 10, registered late 2, the gate 1. Files: model
  f7b0f3f3e1fc9f2a, October features c1c17994b2617853, December labels 1433e74469473439.
- **Next pull:** mid-January should pass 200; the runner now writes each later month to
  `data\aact_monthly\<yyyyMM>\` (registered).

**D-152 (2026-12-15, owner) The 154 are read below the floor, as indicative only.** The owner:
"lets see what the scores are with the 154, i think its worth it as a small test". The floor of
D-151 stands for the monthly repeats; this one reading is the owner's logged override
(`--min-graded`, `-MinGraded`), every line of its output marked INDICATIVE ONLY, nothing
concluded from it. With 154 trials the skill interval is about +/-0.08: it can show a gross
failure (worse than base rates), not confirm the test side's +0.0963.

**D-152 RESULT (2026-12-15, owner's run `20261215_2038_december_check`, v10; gate 1487 GREEN in
the `.venv`): INDICATIVE ONLY (154 graded, under the floor): the edge over base rates holds on
results posted since October.** Served endpoint met model, October features, logit shift
-0.1338, nothing refit. Observed 0.558 met; mean predicted 0.558 (phase rate 0.628). Brier
0.2077 (phase rate 0.2446); SKILL +0.1509 [+0.0510, +0.2430] (test side +0.0963 [+0.0784,
+0.1135]); AUROC 0.738 (phase rate 0.592; test side 0.713); log loss 0.604 (0.683); calibration
error 0.074 (test side 0.020; bands of 1 to 38 trials). Quarters: bottom 39 observed 0.282
(predicted 0.346), middle 76 0.579 (0.558), top 39 0.795 (0.769). Phases: 3 64, 2 54, 4 20,
2/3 6, others 11. Reading: no sign the model breaks on new results; the wide interval cannot
confirm the test side's figure; D-80's shift matched the observed rate exactly.
