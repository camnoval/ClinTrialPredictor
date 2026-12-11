# Handoff archive 2: the decision log of the 2026-12-06 to 2026-12-09 session

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-09 (D-133), never edited again;
`docs/Handoff.md` records this file's SHA-256. D-121 and D-122 are in
`docs/Handoff_archive.md` §2. Search by decision number.

One repair on moving (2026-12-09): D-124 stands LAST. An edit of the assistant's in v11
replaced its opening `**D-124` while inserting D-125 ahead of it, so from v11 to v15 its text
followed D-132's last line without a heading. The text is unchanged; only the heading and
its blank line are restored.

**D-123 (2026-12-07, owner) Less infrastructure, more progress.** The owner: "we arent
making meaningful progress right now youre caught in the weeds". Part 2 keeps only what
changes market's labels: the dictionary-construction merge is dropped (a limitation, §5);
one sizing run (`audit\size_label_fixes.py`, read-only, seconds) covers the name-specific
fixes; the combination rule is decided on principle with its size known (25 agents), its
label moves measured by D-101 after the rebuild; then one rebuild and market attempt 3.

**D-125 (2026-12-09, assistant; fixed before any real result) The survival comparison tests
the framing only; survival is adopted if it is no worse; shorter runs.**
- **Why the rule changed:** the sandbox smoke run showed survival's extra trials (3-year
  outcome known before a look's cutoff, 5-year not) are, by construction, exactly the
  trials that look scores (VALIDATION_YEARS = 2 = 5 - 3), which the leakage guard rightly
  excludes. So the training side can test the FRAMING (two interval hazards against one
  classifier), never its extra data, which reaches the model only at the real boundary
  (2012-14 readouts that started before 2017). D-124's "strictly better on both looks" is
  replaced, before the owner's run, by: survival is ADOPTED only if, in BOTH families, it is
  NO WORSE than today on both looks; else attempt 3 keeps today's framing.
- **Not good if** (at attempt 3, if survival is adopted): its test-side gain over today's
  framing comes with mean predictions far above the test side's observed rate (the extra
  rows only moving the base rate); reported beside it.
- **Shorter runs (the owner: "these are taking long"):** runners skip the gate when no source
  file, the lock, the stamp or the interpreter changed since the last GREEN run on this
  machine (`services/gate_cache.py`; a hand-run gate is always full); the review-sample
  draw is opt-in (`-Draw`); the UNII chain is not rerun for attempt 3.

**D-125 RESULT (2026-12-09, owner's run `20261209_1257_market_framing_choice`, v11; gate 1338
GREEN): the survival framing is NOT adopted; attempt 3 would use today's framing.** Features
rebuilt from the D-124 labels (`data\features_unii`, 222,329 rows, 111 features; market sides
train 1,639, test 621, straddler 1,792). Training side (W=5) 1,639; may train under survival
3,466; extra trials per look 1 (as D-125 predicted: none by construction).

| family | look (n, observed) | today: Brier, mean predicted | survival - today [95%] |
|---|---|---|---|
| logistic | validation (513, 0.511) | 0.2776, 0.472 | -0.0042 [-0.0118, +0.0032] |
| logistic | early (541, 0.473) | 0.2759, 0.637 | +0.0078 [-0.0039, +0.0201] |
| boosting | validation (513, 0.511) | 0.2302, 0.531 | +0.0100 [+0.0002, +0.0190] |
| boosting | early (541, 0.473) | 0.2843, 0.631 | -0.0152 [-0.0300, -0.0008] |

The sign flips between the looks in both families: no framing effect. **What the run shows
instead:** in the early look both families predict a mean of 0.63-0.64 against 0.473
observed, a 16-point overshoot by models trained on older readouts; boosting's early Brier
(0.2843) is worse than always predicting the observed rate (0.473 x 0.527 = 0.249). In the
validation look the mean is close (boosting 0.531 against 0.511). Market's limit is a base
rate that differs between eras, not label noise (about 1.5%, D-124) or the framing.
- **Kept for the live mode (not as a headline):** the survival framing gives the probability
  of approval within 3 and 5 years (and, extended, 1 and 2), so the forward test can grade a
  market prediction before its 5-year window closes; a 5-year-only model cannot be graded
  for 5 years.

**D-126 (2026-12-09, owner) Market attempt 3 is HELD; the era artefacts are sized, then
fixed at their sources, before any attempt.** The owner, on the drift: "we know long term
that market approval should increase overtime", then "how can we account best for this setup
and the data artefacts", then "yes build that probe, account for everything and record all
of this information as well as prior in the handoff".
- **The owner's prior, and the evidence.** Partly supported, not as a steady rise. Wong, Siah
  and Lo (Biostatistics 2019; about 186,000 trials, 2000-2015): approval rates fell between
  2005 and 2013 and have trended upward since; oncology fell to 1.7% in 2012, then 2.5%
  (2014) and 8.3% (2015). TD Cowen (Phase III success 2005-2020): rates fluctuate over time;
  its regression projects Phase III to approval for 2021-2023 readouts at 56%, 51% and 47%
  (a projection, not a measurement).
- **Our labels** (pivotal, a new drug approved within 5 years of readout): readouts before
  about 2008, about 63% (the mean the models trained on them predict; D-125) [CORRECTED by
  D-126 RESULT: that was a model's mean prediction, not a label rate; the labels' rate before
  2008 is 50.5-51.3%]; 2008-10, 47.3%
  (early slice); 2010-12, 51.1% (validation slice); attempt 2's test side (started 2017+,
  read out by October 2021), 44.8% (D-112). The 2008-12 dip and partial recovery match the
  literature; the pre-2008 level and the test side are where the artefacts sit.
- **The four artefacts, the fix for each, and the order:**
  1. [REFUTED by D-126 RESULT] *The early registry era is inflated:* before mandatory registration (ICMJE 2005, FDAAA
     2007) the pivotal trials registered were a selected group. Trials registered after
     their primary completion are already excluded from every label (rev 9 §12.20); the
     rest of the registration-timing gradient is not. Fix: train market on trials
     registered prospectively; a left cut near 2007 (as advancement's D-57) is the
     fallback. Note: `start_minus_registration_days` is already a feature.
  2. *Fields that did not exist yet:* in market's training trials `is_fda_regulated_drug`
     is filled for 1.5% against 98.9% on the test side, `plan_to_share_ipd` 9.2% against
     66.5%, `sponsor_track_record` 7.1% against 47.5%, `drug_track_record` 0.5% against
     15.1% (`build_features_unii_aact20261001.txt`, 2026-12-09); endpoint met shows the same
     (`is_fda_regulated_drug` 7.5% against 99.4%). A tree can read "missing" as "old era".
     Fix: an era-invariant feature set (drop such fields, or encode them so absent and
     present mean the same in every era); to be checked for the served models too.
  3. *Real base-rate drift* (the dip, the mix of oncology and small sponsors, expedited
     pathways): only if 1 and 2 leave a gap, recency weighting, logged with the measured gap
     as its new reason (close to the calibration D-113 to D-115 ruled out).
  4. *The test side favours fast readouts:* a trial started in 2017 or later has a closed
     5-year window only if it read out by October 2021, which favours short and stopped
     trials [CORRECTED by D-126 RESULT: short trials have the HIGHER approval rate]. Fix: report test results by start-to-readout duration; the forward test is the
     true measure.
  Order: 1 and 2 remove FALSE signal first; 3 corrects real drift only after; 4 is reporting.
  Attempt 2's calendar-time variant scored worse (-0.0487, D-112), most likely because it
  learned the slope from the inflated early era.
- **The probe** (`audit\probe_market_eras.py`, `services/era_probe.py`; read-only):
  approval rate by readout era (bins at the registration milestones) and registration
  timing (by start + 21 days, the FDAAA grace; 22 days to 1 year late; over 1 year late),
  training-side and straddler trials only; the test side's timing and durations as counts
  (its labels are never read); the features whose coverage swings most across eras; the
  rate by start-to-readout duration. **Not good if** (for fix 1): the early era's excess is
  NOT concentrated in late-registered trials; then the left cut, not the timing filter, is
  the candidate.

**D-126 RESULT (2026-12-09, owner's run of `audit\probe_market_eras.py`, v12; gate 1343
GREEN).** W=5 labelled 4,064: not the test side 3,443 (labels read), test side 621 (not).
- **Approval rate by readout era is flat** (n, rate): <=2004 76, 51.3%; 2005-07 509, 50.5%;
  2008-10 810, 48.0%; 2011-13 755, 52.3%; 2014-16 764, 48.3%; 2017+ (straddlers: long trials
  started before 2017) 529, 41.8%. The early era is NOT inflated: the assistant's "about
  63%" was the early look's mean PREDICTION (D-125), not a rate.
- **Late registration predicts FAILURE**, in every era (registered by start + 21 days / 22
  days to 1 year late / over 1 year late): 2005-07 60.1% / 43.2% / 38.6%; 2008-10 49.2% /
  48.1% / 25.8%; 2011-13 55.3% / 32.8% / 22.2%; 2014-16 51.9% / 15.3% / 0.0% (n 692 / 59 / 9);
  2017+ 45.1% / 20.9% / 6.7%. The share registered on time rose from 43% (2005-07) to 88%
  (2017+). Fix 1 (train on prospective registrations) and the left cut lose their premise
  (the rule fixed before the run): DROPPED. The signal is real and already a feature
  (`start_minus_registration_days`). Test side: on time 575, 22 days to 1 year 45, later 1.
- **Coverage drift is large** (share filled, <=2004 -> 2017+): arm fields 0.43 -> 1.00
  (0.97 from 2008-10); `has_dmc` 0.41 -> 0.90; outcome counts 0.54 -> 1.00 (0.93 from
  2005-07); `responsible_party_type` 0.59 -> 1.00; `sponsor_track_record` 0.00 -> 0.47;
  `plan_to_share_ipd` 0.03 -> 0.57; `is_fda_regulated_*` 0.04 -> 0.72. With flat rates, the
  likely mechanism of the 16-point overshoot: the model learns "complete record ->
  approval" where complete records were the minority, then every record is complete. NOTE:
  the late-fields group (`is_fda_regulated_*`, `plan_to_share_ipd`, `is_us_export`,
  `ipd_url_present`) and calendar time are never served (D-60); the SERVED era-dependent
  fields are the arms, outcome counts, `has_dmc`, `responsible_party_type`, track records.
- **Duration from start to readout is a strong signal** (not the test side): 0-2 years
  2,033 at 55.5%; 2-4 years 1,070 at 42.9%; 4-6 years 237 at 26.2%; 6+ years 82 at 13.4%. The
  test side is 70.4% 0-2 years (437) and 29.6% 2-4 years (184), against 59.0% and 31.1%: it
  favours the HIGHER-rate short trials. The actual duration is post-readout; the PLANNED
  duration at registration is not in the snapshot (AACT keeps only the current completion
  date, which becomes the actual one), so it needs ClinicalTrials.gov's record history: a
  Part 3 candidate with a measured gradient.

**D-127 (2026-12-09, assistant; rules fixed before the run) Fix 2: an era-invariant feature
set for market, on the training side** (`audit\compare_market_feature_sets.py`).
Era-dependent = SERVED features whose filled share differs by 0.30 or more between readout
eras (coverage only, never labels; `era_probe.ERA_SWING_MAX`). V0 today's specs (attempt 2's,
with the bundle); V1 without the era-dependent features. Same two looks and both families as
D-125. **Adopted only if** V1 beats V0 on BOTH looks in BOTH families. **Not good if** the
early look's overshoot (+0.16) does not shrink by at least half: then coverage drift is not
the mechanism. Cost: the track records are dropped (era-dependent by construction: results
posting began in 2008), so Part 3's "drug's earlier results" needs an era-aware design.

**D-127 RESULT (2026-12-09, owner's run, v13; gate 1345 GREEN): V1 ADOPTED by the rule; the
overshoot is NOT halved, so coverage drift explains only part of it.** V0 101 served features,
V1 79: dropped 22 (swing): the arm fields (11, 0.56), `has_dmc` 0.51, `sponsor_track_record`
0.52, the outcome counts (3, 0.46), `responsible_party_type` 0.41, the four masking fields
(0.40), `n_other_names` 0.35.

| family | look (n, observed) | V0: Brier, mean pred. | V1: Brier, mean pred. | V1 - V0 [95%] |
|---|---|---|---|---|
| logistic | validation (513, 0.511) | 0.2776, 0.472 | 0.2475, 0.504 | -0.0300 [-0.0419, -0.0187] |
| logistic | early (541, 0.473) | 0.2759, 0.637 | 0.2663, 0.579 | -0.0096 [-0.0245, +0.0052] |
| boosting | validation (513, 0.511) | 0.2302, 0.531 | 0.2274, 0.534 | -0.0028 [-0.0121, +0.0056] |
| boosting | early (541, 0.473) | 0.2843, 0.631 | 0.2837, 0.572 | -0.0006 [-0.0118, +0.0106] |

- V1 beats V0 on both looks in both families: ADOPTED as market's feature set. The gain is
  large for logistic (its validation interval excludes 0) and negligible for boosting (both
  intervals span 0); boosting V1 has the lowest validation Brier (0.2274).
- The early overshoot fell from +0.164 to +0.105 (logistic) and +0.158 to +0.099 (boosting),
  about 36%: not halved, so by the rule fixed before the run coverage drift is NOT the whole
  mechanism. The rest sits in the look that trains only on readouts before 2008; the
  deployment-like validation look is calibrated (boosting V1 +0.023, logistic V1 -0.007). A
  likely real component: the on-time-registered trials' rate fell from 60.1% (2005-07) to
  49.2% (2008-10) (D-126 RESULT), a change in who registers on time.
- **In the code (2026-12-09):** `training_design.ERA_DEPENDENT_FEATURES[market]` holds the 22
  as a FIXED list and `train_target.py` drops them from market's served sets
  (`without_era_dependent`); endpoint met and advancement are unchanged (tested).

**D-128 (2026-12-09, owner) Market attempt 3 stays HELD; Part 3 starts with the planned
duration, from the record as first registered; the cleanup continues.** The owner, on
holding attempt 3 and starting with planned duration: "i agree, lets keep cleaning this up".
- **Why planned duration:** the largest effect measured (D-126 RESULT: approval within 5
  years 55.5% for start-to-readout under 2 years down to 13.4% over 6). The ACTUAL duration
  is post-readout. AACT keeps only each record's current dates, so the PLANNED primary
  completion is overwritten by the actual one; the plan survives only in the record's
  history.
- **The source:** ClinicalTrials.gov keeps every version of every record; its public API
  serves only the latest. The R package cthist (Carlisle 2022, PLOS ONE,
  doi:10.1371/journal.pone.0270909; CRAN 2.1.12, 2025-08-29; AGPL, used only as a
  downloader) fetches historical versions, and `clinicaltrials_gov_download(...,
  earliest = TRUE)` fetches only version 0, resumably. Rejected: a prebuilt Hugging Face
  version-history dataset (gated; commercial licensing by inquiry, a risk for the trading
  use); writing a client for the site's undocumented internal API.
- **The as-of rule (fixed now):** a feature from the record history uses VERSION 0 only (the
  record as first registered). Trials registered after their primary completion are
  already excluded from every label (rev 9 §12.20), so version 0 never carries an actual
  completion date for a labelled trial; a version-0 date typed ACTUAL is refused (fail
  closed).
- **Beyond duration, the same source cleans D-68's limitation:** every editable field
  (enrolment, dates, arms) could be read as first registered rather than as last edited.
  Not in scope until the duration feature has been measured.
- **Steps:** (1) a pilot of 2 trials (`scripts\download_record_history.R`) to see version
  0's columns; (2) the full pull for market's trials (labelled at W=5 or W=3, test side
  included), pinned in `data_sources.json` (D-122) with cthist's and R's versions; (3) the
  feature (planned months from start to primary completion), its leakage-registry entry,
  and a training-side comparison against V1, both looks, both families, with its "not good
  if" fixed before the run.

**D-129 (2026-12-09, owner) The record history serves two hypotheses; A now, B with the
live mode.** The owner asked whether the information would meaningfully matter ("whats the
hypothesis this information tests, planned completion date and not following through with
it? is that useful?"), then: "yeah lets do what you reccomend".
- The measured gradient (D-126 RESULT) is on ACTUAL duration, which mixes the planned length
  with slippage (slow enrolment, amendments, trouble).
- **Hypothesis A, planned length** (version 0 only; knowable at registration; useful for
  design advice): probably the weaker half, since phase, disease area and planned enrolment
  may already carry it. Measured now on market's training side against V1.
- **Hypothesis B, slippage so far** (the original plan against the current expected
  completion, enrolment revisions, the number of amendments, status changes, as of a
  prediction date before readout): plausibly the stronger signal and the trading question
  ("the probability now, 12 months out"). It needs the FULL version history and training
  features rebuilt as they stood at a fixed point before each readout: designed with Part
  4's live mode, not as a registration-time feature.
- The pilot's first attempt (2026-12-09): gate 1347 GREEN; `install.packages('cthist')` on
  the owner's R 4.4: "package 'cthist' is not available for this version of R". cthist needs
  no compilation, so a source install (or from its GitHub) is the next try.

**D-130 (2026-12-09, assistant) The record history via cthist is CLOSED: ClinicalTrials.gov
refuses it; hypothesis A pauses; B moves to Part 4 on AACT's monthly archive; next, the
drug's earlier results.** The owner's second pilot: cthist 2.1.12 installed from GitHub (no
compilation; three DLLs in use were kept at their older versions, harmless); the download
failed: `https://clinicaltrials.gov/api/int/studies/NCT00942747?history=true` returned HTTP
403 Forbidden, and cthist then stopped. A 403 is a deliberate refusal; working around it
(e.g., posing as a browser) would sidestep an access control and could break at any time:
NOT done.
- **AACT's monthly archive** (the publisher we already pin) keeps a permanent static copy of
  the whole database from the first of each month; each holds every record as it stood that
  month (a September 2024 copy is mirrored on Zenodo with checksums, about 1.5 GB). The plan
  as registered = the first monthly copy after registration; slippage = later copies
  against it. OPEN: the archive's earliest month (asked of the owner) decides whether A is
  recoverable for market's pre-2014 training trials; each copy is 1.5 to 2 GB.
- **Hypothesis A** pauses (back if the archive reaches early enough). **Hypothesis B** is
  designed with Part 4's live mode, on AACT's monthly archive.
- **Next:** Part 3's drug's earlier results (on disk: `results_first_submitted_date`), built
  era-aware (results posting began in 2008; D-127 dropped `sponsor_track_record` for exactly
  that drift).

**D-131 (2026-12-09, owner) The record history from the published reconstruction on Hugging
Face, for hypothesis testing; then the drug's earlier results.** The owner: "do #1 this is
academic we're good and its just for hypothesis testing start with huggingfaces and the
drug's earlier results after".
- **Source:** `brbk/clinical_trials_history` (gated): per-trial versions aligned with
  ClinicalTrials.gov's version index, with `start_date`, `primary_completion_date`,
  `last_update_submit_date` (when each version was submitted), `study_first_submit_date`.
  Its page directs commercial licensing to its author. The owner accepted its conditions for
  ACADEMIC HYPOTHESIS TESTING; any trading use of a feature built on it needs that licence
  first (a limitation, §5). Considered and set aside: ClinicalTrials.gov's internal history
  endpoint (403 to cthist, D-130); asking ClinicalTrials.gov (slow; kept as the fallback);
  AACT's monthly archive (official; earliest month still unknown).
- **Pinned** by the dataset's commit hash (the folder `data\record_history\<revision>\`,
  excluded from the integrity manifest with that reason until a feature on it is adopted).
  No new package: `huggingface_hub` 1.29.0 and `pyarrow` 25.0.1 are in the lock.
- **Step 1, the probe** (`scripts\probe_record_history.py`): the revision, files and sizes,
  the licence field, and the columns and first rows of the smallest file. Then the pull,
  the version-0 extraction (as-of rule: version 0 only; a version-0 completion typed ACTUAL
  refused), the planned-duration feature for A, and its training-side test against V1.

**D-132 (2026-12-09, owner + assistant) The record history is PARKED; Part 3 item 5 was
already built; next, genetic support (item 4).** The owner: "maybe not use it, does it change
anything meaningfully? lets do AACT's monthly archive if its easy?"
- **The record history:** hypothesis A (planned length) is the weaker half, likely carried
  already by phase, disease area, outcome counts and planned enrolment; hypothesis B
  (slippage) is the trading question and belongs to Part 4's live mode. AACT's monthly
  archive is the right source for B (official, no licence question; each copy 1.5-2 GB,
  `studies.txt` only needed; a quarterly series over several years is tens of GB),
  designed with the live mode. Nothing downloaded; `probe_record_history.py` stays, unused.
- **Item 5 (the drug's earlier results) already exists:** D-69's `drug_track_record`
  (results public before registration) is served in the bundle but nearly blank on every
  training side (filled: market 0.5% train / 15.1% test, advancement 1.4% / 13.0%,
  endpoint met 9.7% / 26.8%; features rebuild 2026-12-09), so it fails the opener's own
  pre-set test (results posting began in 2008); the registration-based history is served
  (`drug_prior_trials`, `drug_prior_max_phase`, `drug_prior_same_disease`, 3-year
  lookback). What remains (a longer lookback, earlier completions) adds little new.
- **Next: genetic support** (D-120 item 4), the largest literature-backed effect and new to
  the model. First a plan with a "not good if" per step, and a coverage probe: the share of
  market's pivotal trials with a tested drug that has a known target in DrugCentral (on
  disk). Low coverage would cap what genetic support can add; learned before any download.

**D-124 (2026-12-07, owner) Market's label fixes: the combination rule on ALL NEW moieties;
the combination rule and six small fixes in one rebuild; attempt 3 chooses its framing on the
training side.** The sizing run (owner's machine, 2026-12-07, `size_label_fixes.py`, 4,083
W=5 labels): the name-specific fixes touch at most 36 labelled trials, all now 0 (generic
protein names 14, renamed 7, ReFacto/Xyntha 5, withdrawn 5, UNII quirks 4, SOC 1); jaktinib
and Gralise touch none; the short-name pattern is almost all correct abbreviations (5-FU, RBV,
BCG, SOF, TAF), so only 'SOC' is refused; non-ASCII names touch 32 labelled (26 already 1);
the combination rule flips 25 pivotal agents (matcher section 5). Item 10's reason
(`a_tested_agent_not_resolved`) is about 0% in every year 2016-21, so the 41% is another
measure, not chased. Together these touch about 1.5% of the labels, too little to explain
market's failure; era drift and a small test side (D-112) are what the survival framing
addresses.
- **Built:** the matcher's `--combination-rule new-moieties` (`form_approval.
  new_moieties_approval`: an agent not approved before readout, mixing moieties approved
  before it with new ones, takes the approvals of a product holding all its NEW moieties);
  the resolver's `--label-fixes d124` (`services/label_fixes.py`): exact whole names known
  to resolve wrongly are REFUSED (fail closed: no label rather than a wrong one; an agent
  with a correct other name still resolves), and 'iron isomaltoside (1000)' is looked up as
  'ferric derisomaltose'. Both are off by default; `run_market_diagnostics.ps1` passes them,
  keeps the targets file from before the rebuild and prints the label moves
  (`compare_label_versions.py`).
- **Not good if:** the rebuild moves far more labels than the sizing's bound (about 60),
  or D-101's endpoint-met comparison shows any difference.
- **Skipped (a limitation):** jaktinib, Gralise, `compact_keys_v2` wiring, a general
  short-name rule. Refusing Exubera, Streptase, ReFacto/Xyntha and Asceniv drops trials
  that may truly be 1s; dating them from a sourced table would keep them (a later fix).
- **First rebuild (2026-12-09, v9) STOPPED at the matcher:** gate 1327 GREEN; the resolver
  ran with `d124`; the matcher raised a TypeError applying the rule to an agent with dated
  approvals and NO readout (section 5 only ever sees pivotal agents, which all have one;
  the assistant's loop covered every agent). Nothing was written past the resolver; the
  targets file is still the pre-fix one. Fixed in v10: the loop is
  `form_approval.apply_combination_rule`, which skips agents without a readout, with a
  test that reproduces the owner's exact error when the guard is removed. The resolver
  also now prints how many lookups each fix decided (it printed the dictionary's audit
  before resolution, so the counts never showed).
- **Second rebuild (2026-12-09, v10): DONE and within bounds.** Gate 1328 GREEN. Fix lookups:
  generic protein names 5,772, SOC 254, Exubera 64 + 140, Streptase 16 + 78, ReFacto/Xyntha
  10 + 12 + 28, LX201 8, RI-002 5, Neoton 20; 'iron isomaltoside' as 'ferric derisomaltose'
  160. The combination rule replaced the approvals of 300 pivotal agents (1,072 others); 25
  pivotal agents flip within 5 years, as section 5 sized. Label moves at W=5: 49 trials (0
  -> 1 18, none -> 1 6, 0 -> none 25); labelled 4,083 -> 4,064, positives 1,927 -> 1,951,
  rate 47.2% -> 48.0%. W=3: 46 trials (0 -> 1 14, none -> 1 5, 0 -> none 27). D-101:
  endpoint met differs in 0 trials. The review-sample draw refused to overwrite the filled
  sheet (its guard); not needed before attempt 3, now opt-in.
- **Next:** attempt 3 compares, on the training side, today's framing on the fixed labels
  with a survival framing (Part 3 item 1), and scores the winner once.
