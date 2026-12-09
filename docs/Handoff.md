# Handoff: trial_pos (ClinTrialPredictor), current state

This is the CURRENT handoff: goals, models and their numbers, the decisions that bind, the
open limitations, the next steps and how we work. It is meant to be read whole. History
(every decision in full, every run's figures, older revisions) is in `docs/Handoff_archive.md`:
search it by decision number (`D-55`) or section (`§4`).

- **Archive:** `docs/Handoff_archive.md`, the full handoff as of 2026-12-07 (7,600 lines),
  never edited again. Archive SHA-256: 26746efe0bcf7b2cdd83493b242d7b9f80fb4bd52447a3bcafeb8a3219792247
  (`tests/test_handoff.py` fails if the archive changes).
- **Decision numbers keep their IDs.** D-1 to D-122 are in the archive's §2; new decisions are
  appended to §9 below, from D-123.
- **Split on 2026-12-07** (D-121 (h), approved by the owner; `docs/Next_session_opener.md`
  folded in here, so this file is the one place for the current state).

## 1. Goals

- **Two uses (D-113):** trial-design advice for biotech companies (which design choices
  raise a trial's odds) and trading biotech stocks (forecast readouts and approvals before
  the market prices them). Prediction comes first; design advice and investment use are the
  uses built on it (D-87).
- **Before readout (D-118):** every prediction is made before the trial reads out. Nothing
  may use information that exists only after readout.
- **A real, measured edge (D-113):** iterate freely on the training side; a final model is
  measured once on trials it never saw; the forward test is the definitive measure.
- **Never a large language model as the predictor.** It has read which past drugs
  succeeded, so any backtest on past trials is contaminated. It may turn trial text into
  features, nothing else.

## 2. Where things stand (figures from runs on the owner's machine; archive §4)

Skill is the test-side Brier skill score against the TRAINING-side phase rate (D-55's
reference and bar), with a paired-bootstrap 95% interval; the score against the test-side
phase rate is given beside it where it was reported.

| Model | Question | Status | Brier skill (95% CI) | vs test phase rate | AUROC |
|---|---|---|---|---|---|
| Endpoint met | does the pivotal trial meet its primary endpoint? (any primary, D-54) | served, attempt 3, recalibrated | +0.0963 [+0.0784, +0.1135] | +0.0843 | 0.713 |
| Advancement | does the drug reach a later phase within 3 years, same disease (D-51)? | served, attempt 3's configuration (D-92) | +0.0453 [+0.0319, +0.0594] | +0.0417 | 0.671 |
| Market | US approval within 5 years of readout (D-36) | HELD: fails the bar (D-112) | +0.0242 [-0.0455, +0.0930], attempt 2 | | 0.681 |

- **Endpoint met:** attempt 3 (D-77), without the bundle, boosting, recalibrated; served
  shift -0.1338 (D-80, built 2026-11-12). Its probability is conditional on the trial
  posting its result (§5). Middle band AUROC 0.610 (D-75).
- **Advancement:** four attempts spent on its test side; the text score is off (D-92).
  Middle band AUROC 0.563.
- **Market:** labels rebuilt with FDA's UNII substance names (D-96 to D-110), isolated in the
  `*_unii` folders (D-99). A 400-trial review puts wrong drug matches at 1.5% [0.4%, 2.5%];
  15 of 400 labels still marked as looking wrong. Attempt 2 (W=5): train 1,650, test 618;
  the W=3 sensitivity fails too (-0.0317). Out of the scoring tool and design advice (D-85).
  D-124 fixed the combination rule and six name errors (49 labels moved; 4,064 labelled,
  48.0% positive); the survival framing was not adopted (D-125); attempt 3 is HELD while
  the era artefacts are sized and fixed (D-126): models trained on older readouts overshoot
  newer ones by about 16 points.
- **D-121 reproduction (2026-12-07):** the split behind the served models is reproduced ID by
  ID by today's code (all three targets, headline and sensitivity labels); the model reruns
  match every test prediction, differing only below the fourth decimal (numpy 2.3.0 then,
  2.5.2 now).

**What exists for users:** `scripts/score_trial.py` scores endpoint met and advancement for
trials in the features file, logs every score (`data/models/scoring_log.csv`), and says
IN-SAMPLE when a trial's outcome is already known. Design advice is pre-registered (D-70,
D-72, D-78) and DEFERRED (D-87): not built. The live mode and the forward test are approved
(D-118 A, D-119), not built (§6, Part 4).

## 3. Ruled out: do not retry without a new reason, logged first

- Model-setting tuning and calibration (D-113 to D-115: gains did not survive a proper-order
  test).
- Any use of the trial's own result (D-114 to D-118: it leaks, or is not available before
  readout); this includes the after-result advancement mode (D-91).
- The chained forecast (D-117).
- The orphan-designation feature (D-112: it changed no prediction).
- The registration-text score (D-88, D-89, D-92: no forward gain).
- D-81's seven candidate feature groups (none passed; revisit about 2028, D-82).
- Code for all of these is in `archive/retired/` (README there) or marked research-only.

## 4. Decisions that bind (one line each; full text in the archive's §2)

- **Labels:** D-53 labels FROZEN (market's lifted for the UNII run only, D-99); D-54 endpoint
  met = any primary met, all-met the sensitivity; D-51 advancement label (W=3 exact disease
  headline, family the sensitivity, D-73); D-36 market W=5 headline, W=3 sensitivity; D-24
  partial matches are their own class, excluded from the market label.
- **The split and the bar:** D-57 the registry start is a left truncation; D-58 an
  unconfirmed start may place a trial on the test side; D-59 train = outcome known before
  2017-01-01, test = started on or after it, for all three; D-55 the bar is the Brier skill
  against the training-side phase rate; D-113 iterate on the training side (validation
  slice, then the early slice as a second look), score a winner once.
- **Features:** D-68 the registered outcome counts stay only with measurable skill (endpoint
  met keeps them); D-69 prior approval and track records (attempt 2's bundle); D-77 attempt 3.
- **Serving:** D-80 endpoint met's served shift; D-85 market out of the tool and of design
  advice; D-87 prediction first; D-92 the text score off.
- **Plan:** D-118 predict before readout; A: live mode (registration-only models) and the
  forward test, APPROVED (D-119); B: market's label fixes in one batch. D-119 this session's
  order. D-120 new framings and new information before the live builds.
- **This session (2026-12-06/07):** D-121 Part 1's decisions (the gate, runners, the shared
  harness, retirements, no market-window default, compact_keys_v2 built unwired, the
  handoff split; (g) Zenodo WITHDRAWN). D-122 the registry is a LOCAL integrity manifest,
  publishing parked until the owner uploads everything at the end; the `.venv` is locked.

## 5. Open limitations (dated; full text in the archive's §6)

**Market labels (Part 2 fixes or sizes each):** the combination rule (all moieties in one
product); renamed drugs split ('iron isomaltoside 1000' / 'ferric derisomaltose'); jaktinib
joins momelotinib (no INN); ReFacto AF / Xyntha undated; Exubera and Streptase missing;
generic protein names reach never-approved natural-protein records (G-CSF, IL-2,
thrombopoietin); short aliases on existing drugs ('SOC' -> sodium chlorite); Gralise lacks
'extended'; UNII data quirks (LX201, Neoton, RI-002); `drug_names.compact` drops non-ASCII
letters (`compact_keys_v2` built, to be sized); D-24's floor (a full trial with an unresolved
tested agent can still carry a 0); D-100 removes some true 0s;
residual unresolved share 41% in 2019-21.

**Era artefacts (D-126 RESULT):** approval rates are flat across eras (48-52%), so no early
era is inflated; served fields fill in over time (arms 0.43 -> 1.00, `has_dmc` 0.41 -> 0.90),
the likely cause of the 16-point overshoot (fix 2, D-127); late registration predicts
failure (already a feature); trials with long start-to-readout times rarely lead to
approval, and the test side holds mostly short ones; the planned duration needs the
record history (Part 3).

**Models:** most skill sits in the tails (D-75); advancement over-predicts its top-ranked
trials; advancement's mixed-era score is far above its temporal one; endpoint met is
conditional on posting (the user-facing sentence says so); a temporal test cannot see
serving-time skew in editable fields (D-68); track-record features are mostly missing before
results posting (about 2008), and history windows are truncated for trials registered before
late 2008; advancement keeps a residual registry-start artefact.

**Code and process:** about 40 scripts still import names from other scripts (the names now
come from `services/repo_files.py`, the readers from `services/run_inputs.py`; the imports
move when each script is next touched); the drug dictionary is built in three pipeline steps
and copied by an audit (not merged: D-123); `README.md`'s "Run it" and "Data"
sections and `config.yaml` describe the parked publishing setup and Gen-1, and are stale.

## 6. Next steps, in order (D-119, D-120)

**Part 1, sanitization: DONE 2026-12-07** (items 1 to 9; D-121, D-122).

**Part 2, D-118 B: market's label fixes in one batch.**
0. ~~Merge the drug-dictionary construction~~ DROPPED (D-123): cleanup, not needed by any
   fix; a limitation in §5.
1. DONE 2026-12-07 (D-124): sized; the combination rule (ALL new moieties) and six fixes
   built; the rebuild is the next run. Was: `audit\size_label_fixes.py` sizes the name-specific fixes (agents, trials and their
   current labels: the upper bound each can move) and item 10 by readout year; the
   combination rule's size is the matcher's section 5 (25 agents), its label moves measured
   by D-101 after the rebuild. Then size each fix before making it (agents and labels moved); the owner decides where a fix is
   a rule: the combination rule (ALL new moieties instead of ALL moieties: 25 agents in the
   last sizing); renamed drugs; jaktinib; ReFacto AF / Xyntha (the Purple Book proprietary
   names, including the September download); a small sourced table of withdrawn approvals
   (Exubera, Streptase); generic protein names; short aliases; Gralise; the UNII quirks; any
   cheap gain on the unresolved share; `compact_keys_v2` (D-121 f).
2. Rerun the UNII chain (`scripts\run_market_diagnostics.ps1 -Probes`); read the D-101 probe;
   redraw the review sample (`audit\carry_review_answers.py` carries the answers).
3. ~~A new market attempt~~ HELD (D-126). The survival framing was compared and not
   adopted (D-125); the era probe ran (D-126 RESULT: fix 1 dropped). Next: fix 2
   (`compare_market_feature_sets.py`, D-127); fix 3 (recency weighting) only if a gap
   remains; then attempt 3, scored once, reported by start-to-readout duration.
4. Before it is scored: `build_data_registry.py --check` and `--verify` (D-122).

**Part 3 (D-120): framings and information, training side first; each states beforehand what
would make it not good; each new source pinned (version, hash), dated as of registration,
and entered in the leakage registry.** Proposed order: the survival framing for market and
advancement first (no new download; keeps the 2019-21 readouts as censored), with the drug's
own earlier results in parallel (on disk: `results_first_submitted_date`; check D-69's
bundle first); genetic support next (Open Targets, GWAS publication dates, MeSH to
EFO/MONDO; its downloads can start during Part 2); sponsor resources third (EDGAR, the
CIK/ticker map the trading use needs anyway); TabPFN and the hierarchical model once the new
features exist.

**Part 4 (D-118 A):** the live mode (registration-only endpoint met and advancement, checked
against the served models) and the forward-test freeze (trials with a primary completion
date 6 to 18 months out, scored and frozen with the pull date and file hashes; a grader as
results arrive), on Part 3's best models.

## 7. How we work

- **Start of a session:** unzip the snapshot into the sandbox, run `python
  scripts/run_checks.py`, and report the count against `docs/delivery.json` before anything
  else. Read this file whole; the archive only by decision number. Take the date from `date`
  in the sandbox for log entries; never reuse the handoff's last date.
- **Deliveries:** one cumulative zip at repo paths every time, against the session's base
  snapshot, ATTACHED to the reply. `docs/delivery.json` names it, its base, the expected gate
  count and every file it removed (from the snapshot or from an earlier delivery);
  `Expand-Archive -Force` cannot delete, so the gate is RED while a removed file remains and
  prints the `Remove-Item` line. Never ship `data_sources.json` or `requirements-lock.txt`:
  the owner's machine writes them. Install-test over a clean copy of the snapshot and over
  the owner's current state before sending.
- **Commands:** ONE combined PowerShell line per run, starting with `Set-Location
  C:\Users\camer\Documents\Coding\novartis\ClinTrialPredictor`, with
  `.venv\Scripts\python.exe` named explicitly. Long runs go through `scripts\*.ps1`
  runners on `scripts\_runner.ps1`: the `.venv` interpreter, stderr in each output file, one
  folder per run under `probe_results\` (never overwritten), `steps.txt` and
  `environment.txt` in each.
- **The gate:** `scripts\run_checks.py`: pytest on the owner's machine, the stdlib runner in
  the sandbox; RED on a failure, a count other than the stamp's, a removed file still
  present, or (in the `.venv`) any drift from `requirements-lock.txt`. It includes the
  hygiene checks (undefined names, 3.12-only syntax, CRLF) over the source folders. Check the
  count of EVERY run the owner sends.
- **Environment (D-122):** changing the `.venv` is a decision: rewrite the lock with
  `scripts\lock_env.py --write --note "..."` and log it the same day.
- **Data (D-122):** `data_sources.json` pins every file under `data\` by size and SHA-256
  (`build_data_registry.py --check / --local / --verify`). Every new file is declared or
  excluded with a reason. The frozen tier catches a rewritten frozen file.
- **Figures:** every figure here comes from a run on the owner's machine; sandbox runs are
  smoke tests and give no figures. Verify each against the owner's output and cite its
  attempt.
- **Decisions:** logged the day they are made, in §9. Ask only when a decision has more than
  one defensible answer and is not in the log; otherwise proceed. Check the log's state
  before acting on any premise, an opener's included.
- **Code:** fail closed, tri-state where unknown; deterministic ordering, checked across hash
  seeds; no hard-coded reference values in tests; named constants with reasons; pure logic
  in services with tests, scripts thin; Python 3.11 compatible; repo files CRLF; edit
  through a newline-exact helper (`Path.read_text` turns CRLF into LF).
- **Checks:** a check is tested on what it must catch and on what it must leave alone; a
  check of the CODE must not depend on the ENVIRONMENT; a failing test names what failed.
- **Measurement:** say what would make a result not good before reading it.
- **Explaining:** plainly; own mistakes in the reply and in §8.

## 8. Lessons (the newest; older ones in the archive: §8 and the per-revision lists)

- A checker is tested on fixtures of both kinds: the first 3.12-syntax scan would have
  flagged valid 3.11 code and missed a real case.
- `Path.read_text` translates CRLF to LF; a CRLF pattern never matches and `write_text` then
  saves LF.
- `Expand-Archive -Force` cannot delete; removals must be declared and checked.
- A repo-wide check must define the repo explicitly: the sandbox holds only repo files, the
  owner's checkout does not. A failing test must say what failed.
- Never rely on the shell's `python`: one run used conda base, not the `.venv`.
- A delivery is not finished until the zip is attached to the reply.
- A check meant to prove the code must not depend on the environment (a float comparison
  across a numpy upgrade could only fail).
- Check the log's state before acting on an opener's premise (Zenodo was parked; nothing
  was ever uploaded).
- Test the CALLER on real-shaped inputs, not only the function it calls: the rule was
  tested, its loop over every agent was not, and the first test of the fix did not even
  reproduce the crash (its agent had no dated approvals). A fix's test must fail without it.
- Compare a run with the run right before it: the assistant first read 1,800 more
  unresolved agents as D-124's doing, against a figure from a run three changes earlier.
- A model's mean prediction is not a label rate. The assistant called the early era "about
  63%" from a model's mean, built fix 1 on it, and the probe found 50.5%. Read the rate.
- Check which features are SERVED before calling a feature a risk: the worst late-schema
  fields were already out of the served set (D-60).
- Older and still binding: pytest collects every `test*` callable, imported ones included;
  Excel rewrites ISO dates and reviewers can edit any cell, so scorers read only the answer
  columns and the row order; pandas reads "NA" as missing, so the pipeline reads CSVs with
  the csv module.

## 9. Decision log, from D-123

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
posting began in 2008), so Part 3's "drug's earlier results" needs an era-aware design. (2026-12-07, owner) Market's label fixes: the combination rule on ALL NEW moieties;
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
