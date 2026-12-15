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

**In plain terms (assembled 2026-12-14 at the owner's request, from the served runs'
outputs in `probe_results\`: `train_endpoint_met_20261001_attempt3_d80.txt`,
`train_advancement_20261001_d92.txt`, `probe_middle_band_20261001_attempt3.txt`).** Brier skill
alone "means nothing relatively" (the owner); these are the same test sides, scored once.
- **Endpoint met** (3,950 test trials started 2017 on; 59.1% met): AUROC 0.713 against 0.616 for
  the phase rate and 0.5 for a coin; log loss 0.608 against 0.657; Brier 0.210 against 0.233
  (0.250 for a coin); calibration error 0.020 against 0.036. By quarter of the prediction: the
  bottom quarter (988) met 35.2%, the middle half (1,974) 60.4%, the top quarter (988) 80.6%.
  Reliability after the shift: predicted 0.3-0.4 observed 28.7% (401); 0.6-0.7 65.3% (856);
  0.8-0.9 86.2% (426); 0.9-1.0 96.1% (51). Positive skill in every phase (phase 3 +0.081 over
  1,607 trials; phase 2 +0.096 over 1,417). Inside the middle half AUROC is 0.610 [0.585,
  0.636]: it says little about the typical trial.
- **Advancement** (8,149 test trials; 14.1% advanced): AUROC 0.671 against 0.516 for the phase
  rate; bottom quarter 5.8%, top quarter 24.8% (4.3 times); over-confident at the top
  (predicted 0.5-0.6, observed 42.3%; 0.6-0.7, 52.6%); middle-band AUROC 0.563.
- **Market:** AUROC 0.681 but skill +0.024 [-0.046, +0.093]: no demonstrated edge; held.
- **Edge over BASE RATES, not over the MARKET.** Every figure here beats what an analyst
  using historical phase-success tables would assume. Prices (stock, options) carry far more
  (disclosures, interim data, analysts); no comparison with market-implied odds exists. The
  test belongs in the forward test (Part 4): record market-implied odds beside each frozen
  prediction (needs the current ticker map and a price source), then score both against what
  happens. Published models with higher AUROCs mostly use the trial's own outcome, status and
  duration (Lo et al. 2019, D-69), which D-114 to D-118 forbid: not comparable.

**What the served models contain (inventory, 2026-12-14; `services/trial_features.py`).** About
100 registration-time features each:
- design: phase, allocation, intervention model, masking and who is masked, primary purpose,
  sex, age limits and groups, healthy volunteers, data monitoring committee, arm count and
  types (placebo, active comparator, sham, no intervention), intervention types;
- sponsor: lead agency class (industry, NIH, other), responsible-party type, collaborator
  count, industry or NIH collaborator;
- counts and identifiers: conditions, keywords, condition MeSH terms, interventions, drug
  interventions, other names, secondary ids, EU registration, acronym;
- editable fields: sites, US sites and share, site countries, countries and removed ones, IPD
  sharing, expanded access, start minus registration days; endpoint met also keeps the
  registered outcome counts (D-68);
- disease: one flag per MeSH C category and their number; eligibility text: length, item count,
  biomarker selection;
- the drug's history as of registration: prior trials, highest prior phase, prior trials in the
  same disease, the disease's crowding;
- advancement only: prior FDA approval and the drug and sponsor track records (adopted by a
  0.0001 validation margin: noise, D-77 RESULT). Market's held model: 79 features, the 22
  era-drifting ones removed (D-127).
- **No per-feature importance has ever been measured**: boosting has no weights, and the log
  holds group-level with/without comparisons only. A training-side permutation report per
  feature and per group was proposed (2026-12-14) for a coming session.

**Tried and kept:** the registration feature set itself (attempt 1: endpoint met +0.089,
advancement +0.049: nearly all the skill); endpoint met's recalibration (+0.091 -> +0.096,
calibration error 0.035 -> 0.020, D-77); endpoint met's registered outcome counts (+0.002,
D-68); market's era-invariant set (D-127, training side). **Tried and not kept:** the
intervention MeSH count (a look-ahead, removed although it carried about 0.007 for
advancement, D-76/D-77); prior approval and track records for endpoint met (neutral, D-77);
sponsor and site experience (inside noise); registration year (never served, D-60); post-2017
fields (a leak: filled on 7.5% of training trials and 99.4% of test trials); D-81's seven
groups; the registration-text score (D-88, D-89, D-92); orphan designation (D-112); tuning
(D-113 to D-115); market's survival framing (D-125); the trial's own result, the after-result
mode and the chained forecast (D-114 to D-118); DrugCentral targets (D-134); sponsor name
matching (D-142 RESULT). Genetic support is REOPENED (D-143). Every addition since attempt 1
moved the score by about 0.005 or less: the information at registration is the limit, not
the model type (D-120).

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
- Sponsors matched to SEC filers by NAME alone, undated (D-142 RESULT): a match means "filed
  something with SEC at some time" (subsidiaries, foreign companies, the 2021 Organon's CIK
  on trials that read out before 2017), and big pharma matches by name format. The dated version is in D-144.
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
- **Genetic support (2026-12-10/11):** D-138 manual mechanisms only, market has none; D-140
  GWAS credible sets never an input while their genes come from L2G, rule (a) on
  submission-dated sources, broad disease nodes do not pass support down.
- **Reopened (2026-12-14):** D-143 genetic support and sponsors get a fair test: step 3 on the
  served split (built), then D-144's research split for newer trials (rules PROPOSED, the
  owner signed it as written, D-146). The handoff's line cap is 1,000 (D-143).
- **STANDING, at every data refresh (D-145):** run `scripts\run_genetic_retest.ps1` (genetic
  support's steps 2, 3 and 3b) and log the result here with its run folder. If step 3's rule
  passes, genetic support becomes a candidate FEATURE (via a logged test-side attempt) and the
  targeted adjustment retires; otherwise step 3b decides whether the adjustment stands.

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

**Genetic support (D-138, D-140):** market has none: no mechanism source passes D-134's rules
for it without LLM-inferred mechanisms. Endpoint met's is built on ChEMBL-curated ones.
Open Targets 26.12's GWAS evidence assigns loci to genes by an L2G model retrained on approved
and clinical-stage drug targets, so it follows the outcome: a diagnostic only, never an
input (D-140). ClinVar fails as-of dating in the data (D-140 RESULT: 21,335 rows dated
before 2012, back to 1915) and is out. Curated panels are dated by the paper but kept by
today's curators. Endpoint met's as-of support passes every rule but is THIN: 226 training
trials (3.1%), 218 of them through UniProt's literature evidence; its in-sample gain beyond
candidacy is about 0.0002 Brier (D-140 RESULT); the direct test (step 3) agrees: not adopted,
every difference inside noise except boosting's small loss from any added column (D-143
RESULT). REOPENED by D-143: a feature rare on the
training side gets little weight however much it matters later, so its fair test is where it
is common (D-144). The seven sources are NOT commoner in newer trials (3.1% train, 2.4% test,
2.4% of trials registered from 2017); GWAS is (0.6% train, 4.8% test, as of registration).

**Sponsor resources (D-142 RESULT):** an undated name match to SEC's CIK list says "filed
something", not "public company"; structured financials begin mid-2011 for small companies
(SEC's 2009 XBRL rule), so they are a newer-trial signal too (D-144).

**Target annotations (D-134 RESULT):** DrugCentral's mechanism targets follow the outcome
(market's training side: 81.4% of label-1 trials, 41.8% of label-0; advancement 53.6% /
29.6%): it curates approved drugs; neither the annotation nor its absence may be a feature.

**Record history (D-131):** used under the Hugging Face dataset's conditions for academic
hypothesis testing only; trading use needs its author's licence.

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
   (`compare_market_feature_sets.py`, D-127): V1 ADOPTED (D-127 RESULT), in the code;
   fix 3 (recency weighting) not taken: the deployment-like look is calibrated. Attempt 3
   stays HELD (D-128) for Part 3's planned duration; reported by start-to-readout duration
   when it runs.
4. Before it is scored: `build_data_registry.py --check` and `--verify` (D-122).

**Part 3, where it stands (D-132):** the record history is PARKED (hypothesis B, slippage,
moves to Part 4 on AACT's monthly archive); item 5 (the drug's earlier results) was already
built (D-69) and is nearly blank on the training sides. **Genetic support (item 4), D-134:**
step 0 RAN (D-134 RESULT): endpoint met passes; market fails on outcome-following coverage
(DrugCentral's targets), so by the rule its targets must come from a source covering failed
drugs; advancement fails the ceiling and drops out. Step 1a PASSED (D-135 RESULT); step 1b
built (D-137) and RAN: Open Targets 26.12 pinned (541.0 MB). By D-138, features use manual
mechanisms only; on them **endpoint met passes and market fails** (gap 10.5 points).

**NEXT SESSION STARTS HERE (D-143, D-144, D-145).** In order: (0) DONE 2026-12-14: the first
re-test ran; the adjustment is NOT adopted, failing only part (a), narrowly (D-145 RESULT); (1) DONE 2026-12-14: genetic support's step 3 RAN, NOT adopted
(D-143 RESULT: inside noise on the served split, as expected); (2) D-144 SIGNED as written
(D-146): build its step 2a, the size and coverage probe (no labels read on the late test; stop
if the late test holds under 1,000 labelled trials for a target), and plan 2b's pins; (3) the training-side importance report (proposed 2026-12-14);
(4) Part 4. Market stays held.

**At every data refresh (STANDING, D-145):** a new AACT snapshot, a new Open Targets release
pinned, or relabelled targets triggers `scripts\run_genetic_retest.ps1`, logged here each time.
Genetic support is a newer signal (the owner, D-145): as newer trials read out and join the
training side it may earn its weight, and this run decides by rules fixed before any result.
Beside it, D-82's re-screen of D-81's candidates at each refresh (planned, not built).

**Genetic support: REOPENED (D-143; it was closed by D-141).** Step 2 passed every rule
(D-140 RESULT); step 3, the direct with/without test D-141 skipped, is built: V0 the served
features, V1 plus the feature, VC plus a candidate-only control (the same missingness, no
genetic information), both looks, both families; ADOPTED only if V1 beats V0 and VC on both
looks in both families and moves the mean prediction by at most 0.01. 2d (GWAS by distance) is
revived inside D-144. The rules step 2 ran under (`scripts\run_genetic_support.ps1`): a trial
is SUPPORTED when a tested drug's MANUAL mechanism target has evidence from a HEADLINE source
(the eight germline sources, seven after 2a dropped ClinVar; GWAS credible sets a diagnostic
only, D-140) for a disease in its set (D-134's MONDO match, then
Open Targets' ids and their descendants; therapeutic areas and anything above them count only
for evidence on themselves), dated strictly before `study_first_submitted_date`. Rules fixed
before the run: 2a, a submission-dated source is DROPPED if its earliest `evidenceDate` is
before it existed (ClinVar 2012, ClinGen 2013, GWAS 2005) or if over 1% of its rows with both
dates have the evidence date first; paper-dated sources have no floor. 2b, the bridge must
carry 90% of 1b's training candidates to an Open Targets disease, or 2c waits. 2c, (b) at
least 100 supported training trials, (c) a swing under 0.30 across readout eras. Then step 3
(D-125/D-127's pattern), not good if: (d) the gain comes with a shift in mean predictions; a
candidate-only flag gains as much (coverage, not genetics); the variants with and without
ClinVar disagree in direction. Left open: a disease-level genetic flag for market (Mendelian,
from the dated curated sources), its own plan if ever.

**Sponsor resources (D-120 item 6): step 0 RAN (D-142 RESULT: undated name matching fails as
a meaning, not only as a number); REOPENED inside D-144 with a DATED public-company flag and
financials.** Step 0 as built
(`scripts\run_sponsor_coverage.ps1`). It pins SEC's cumulative CIK list (about 13 MB, data\sec\)
and matches each labelled trial's INDUSTRY lead sponsor by name (tier A: legal forms dropped;
tier B, a diagnostic: trailing industry words too; a name naming two CIKs refused). Rules fixed
before the run, per target: matched under a third of the training side; a label gap over 10
points; an era swing of 0.30 or more, or highest era over twice the lowest (eras of 50+
trials); over 5% wrong matches in the hand-checked sample (25 largest sponsors plus 75 drawn,
trial-weighted; scored with `--score-review`). Printed beside them: the marginal gain of
"matched" within industry-led training trials, with its interval. Later steps, each planned
after the one before: dating by the filing indexes (1994Q3 on); XBRL financials (mid-2011 on
for small sponsors); the current ticker map for trading.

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
results arrive), on Part 3's best models. The freeze also records the two genetic
covariates of D-141, with their caveats.

## 7. How we work

- **At every data refresh (D-145):** before anything is retrained on the refreshed data, run
  `scripts\run_genetic_retest.ps1` and log its verdicts in §9 with the run folder; D-82's
  re-screen belongs to the same moment once built. A refresh without these logged is not
  finished.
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
- **PostgreSQL programs** (pg_restore 18.6, initdb, pg_ctl): the `pgtools` conda
  environment, `$HOME\miniconda3\envs\pgtools\Library\bin`; not on PATH. Pass the
  folder or the program explicitly (`-PgRestore`, `--pg-bin`); never activate it for a run.
- **The AACT database `data\pg\` was deleted (D-136).** The pulls in `data\aact\` are
  what the pipeline reads. To pull a NEW AACT field, rebuild it from the pinned archive
  first: `.venv\Scripts\python.exe scripts\restore_aact_snapshot.py --pg-bin <pgtools bin>`
  (about 23 minutes; it verifies `data\aact_snapshots\`'s zip against the pin).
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

- A feature rare on the training side gets almost no weight however much it matters later:
  closing it on training-side arithmetic alone was not a fair test (the owner, D-143). Test a
  feature where it is common, and say which era a closing figure speaks for.
- Decide what a match MEANS before designing its review: "is this the right company?" passes
  Organon & Co. by name, yet its CIK belongs to the 2021 spin-off and 99 of the trials it
  matched read out before 2017 (D-142 RESULT).
- Before building a comparison, work out the gain it could show from figures already printed,
  with its interval, and call it marginal, not a bound: endpoint met's genetic support passed
  every rule and its gain beyond candidacy was 0.0002 [0.00002, 0.0006] (D-140 RESULT).
- Recheck a claim against the decision itself before repeating it: the assistant wrote that
  D-134 ruled candidacy out for endpoint met; D-134 passed it there (D-141).
- A forum post about how a field is made is a hypothesis: ClinVar's "first submission, never
  early" date reached back to 1915 in the data. Read the method paper (for Open Targets'
  dates, Falaguera et al. 2026), then check it in the data.
- Read a source's release notes for HOW it builds a field, not only which fields it has:
  26.12's GWAS evidence looked dated and germline, and its gene assignment had been retrained
  on approved drug targets (found in the release post, not the schema). Likewise a probe
  that prints years from one date column says nothing about the sources dated by another
  (1b printed `publicationDate` years; ClinVar and ClinGen date only by `evidenceDate`).
- A check of "is this named in code" must not read the code that LISTS every file: the
  data probe's first run found every exclusion rule "named", by the registry's own list
  (and the Gen-1 inventory's). Test a signal on a case where the answer is known to be no.
- Before sending a run that needs an outside program, find where the repo used it last:
  `restore_aact_snapshot.py`'s usage line named the `pgtools` folder, and two of the owner's
  runs went to finding it.
- Smoke-run a new reader on real-shaped files, not only synthetic ones: the repo's copy of
  `mondo_xref.csv` starts with a byte-order mark, which the fail-closed header check caught
  in the sandbox; the owner's run would otherwise have stopped there. "Appended" means
  after the last entry: D-134 was first inserted ahead of D-133 (moved before delivery).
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
- An anchor-based edit that replaces its anchor must put it back. Inserting D-125 ahead of
  D-124 ate D-124's heading for four deliveries; a test now checks every summarised
  decision has its heading in an archive.
- Older and still binding: pytest collects every `test*` callable, imported ones included;
  Excel rewrites ISO dates and reviewers can edit any cell, so scorers read only the answer
  columns and the row order; pandas reads "NA" as missing, so the pipeline reads CSVs with
  the csv module.

## 9. Decision log, from D-123

**The 2026-12-06 to 2026-12-09 session** (D-121 to D-133). Full entries, with every figure and
quote: D-121 and D-122 in `docs/Handoff_archive.md` §2; D-123 to D-132 verbatim in
`docs/Handoff_archive_2.md`. Archive 2 SHA-256: bd9130161ae74b1c0d96919d80d2f3ab5be85a312ba4edb8623381b3b722fdaa
- **D-121** Part 1 (sanitization) done: the gate (hygiene checks, delivery stamp, removed
  files), runners on `_runner.ps1`, the shared harness (`training_side`, `run_inputs`),
  retirements to `archive/retired/`, no market-window default, the handoff split. The
  split reproduced ID by ID on the owner's data; the reruns matched every test prediction.
- **D-122** `data_sources.json` is a LOCAL integrity manifest (70 files, a frozen tier);
  publishing parked; the `.venv` locked (`requirements-lock.txt`, 59 distributions,
  Python 3.13.0; the gate is RED on drift).
- **D-123** Less infrastructure, more progress (the owner).
- **D-124** Market's label fixes: the combination rule on ALL NEW moieties and six name
  fixes (fail-closed refusals; iron isomaltoside -> ferric derisomaltose). 49 labels moved
  at W=5; 4,064 labelled, 48.0% positive; endpoint met unchanged.
- **D-125** The survival framing: no consistent effect on the training side (the sign flips
  between looks); NOT adopted as a headline; kept for the live mode's earlier grading.
  Models trained on older readouts overshoot newer ones by about 16 points.
- **D-126** Era artefacts sized (`probe_market_eras.py`): approval rates FLAT across eras
  (48-52%); late registration predicts failure (already a feature); served fields fill in
  over time; long start-to-readout trials rarely lead to approval (55.5% under 2 years,
  13.4% over 6); the test side is mostly short trials. Two of the assistant's claims were
  refuted and are marked corrected in archive 2.
- **D-127** Fix 2 ADOPTED: market drops 22 era-dependent served features
  (`training_design.ERA_DEPENDENT_FEATURES`, in the code). Logistic gained a lot, boosting
  little; the overshoot fell about 36%, not halved, so drift is only part of it.
- **D-128 to D-132** Market attempt 3 HELD (boosting's training-side gain from V1 is within
  noise). The record history: cthist refused (403), the Hugging Face reconstruction set
  aside, PARKED; hypothesis B (slippage, the trading signal) moves to Part 4 on AACT's
  monthly archive. Part 3 item 5 (the drug's earlier results) was already built (D-69),
  and its results part is nearly blank on every training side.
- **D-133** The session closes: this summary, archive 2, `scripts/make_snapshot.py` for the
  next session's base snapshot (made on the owner's machine, holding the lock and the
  manifest).

**The 2026-12-10 session** (D-134 to D-139; base snapshot `trial_pos_full_20261210.zip`). Full
entries, with every figure, quote and correction: D-133 to D-138 verbatim in
`docs/Handoff_archive_3.md`. Archive 3 SHA-256: 1d49a50d200207589db8397eaf849faa7d85c013894c6393f781d5cf48b3bc4d
- **D-134** Genetic support, step 0, on DrugCentral's targets: endpoint met passes; market
  fails on outcome-following (mechanism targets on 81.4% of label-1 training trials, 41.8%
  of label-0: DrugCentral curates approved drugs); advancement fails the ceiling too. The
  disease half (a MONDO name match) maps 64-75% of trials in every era.
- **D-135** Step 1a approved and the Open Targets licence accepted (the owner); a probe of
  `data\` (30.73 GB; every file declared or excluded); 26.12's evidence is one dataset per
  source; datasets from the trials or after approval are never used; step 1a passed (every
  genetic source dated; mechanisms marked by curation). Two corrections of the assistant's:
  negative drug ids include Purple Book identities; a "named in code" check had read the
  registry's own list.
- **D-136** `data\pg\` deleted (21.47 GB, the owner); rebuilt from the pinned archive when a
  new AACT field is needed (§7).
- **D-137** Step 1b: Open Targets 26.12 pinned (541.0 MB, a manifest of every file's SHA-256);
  drug datasets read through allow-lists only (a blocklist had missed
  `maximumClinicalStage`); the join through ChEMBL ids, InChIKeys and names, ambiguity
  refused. On manual mechanisms market's gap fell from 39.6 to 10.5 points, still over the
  limit; endpoint met passes.
- **D-138** Electronic mechanisms are never used: an LLM (Claude Opus 5.5) inferred them from
  registrations and publications of November 2026 (D-118, §1). So market has no genetic
  support; endpoint met goes to step 2 on manual mechanisms, with the plan in §6.
- **D-139** The session closes: this summary, archive 3, a fresh base snapshot.

**D-139 (2026-12-10, owner) The session closes; the next one starts at step 2 from a snapshot
made on the owner's machine.** The owner, asked whether to close here and whether to start
step 2: "yes do the archive and yeah lets start a new session". Read as the go for step 2,
which opens the next session.
- This session's log (D-133's full entry and D-134 to D-138) moved verbatim to
  `docs/Handoff_archive_3.md`, frozen and hashed like the others (`tests/test_handoff.py`);
  the summary above replaces it here.
- The base snapshot keeps the name `trial_pos_full_<yyyymmdd>.zip`; this session's own base
  of the same date is renamed `trial_pos_full_20261210_start.zip` first (the snapshot script
  refuses to overwrite).

**The 2026-12-11 session** (D-140 on; base snapshot `trial_pos_full_20261210.zip`; gate 1400
GREEN in the sandbox at the start; `date` gave 2026-12-11 01:24 UTC, the evening of 10 December
on the owner's clock).
- **D-140** Step 2's plan and rules, fixed before the run: GWAS credible sets out of the
  headline (L2G retrained on drug targets); rule (a) on submission-dated sources only; broad
  disease nodes do not pass support down; built and smoke-run on a fabricated release.
  RESULT: passes (226 supported training trials, swing 0.053); ClinVar dropped by rule (a);
  the gain it could show is about 0.0002 Brier beyond candidacy [0.00002, 0.0006].
- **D-141** Genetic support CLOSED for the trained models without step 3; 2d dropped; two
  covariates for the forward-test freeze; sponsor resources next, step 0 proposed. The
  assistant's claims rechecked against primary sources; four corrected.
- **D-142** Sponsor resources step 0 built as proposed (the owner's go); sandbox smoke only.
  RESULT (owner's run 2026-12-14): endpoint met and market pass coverage, advancement fails;
  the gain beyond agency class is under 0.001 except market's (0.001 [0.00006, 0.0031]); the
  match means "filed something", so the review was not done.
- **D-143** The owner reopens genetic support and sponsors for a fair test; step 3 built;
  benchmarks and the variable inventory added to §2; the line cap raised to 1,000.
- **D-143 RESULT** Step 3 ran: genetic support NOT adopted on the served split; the supported
  trials are under-predicted by about 2 to 7 points and V1 corrects much of that, but 36 to 52
  scored trials cannot move a slice's Brier. Newer trials remain D-144's question.
- **D-145** A targeted adjustment for genetically supported trials (the served model untouched,
  every other prediction identical), built with its rules; and the STANDING re-test of
  genetic support at every data refresh (`scripts\run_genetic_retest.ps1`), noted in §4, §6, §7.
- **D-145 RESULT** First re-test: steps 2 and 3 reproduce exactly; the adjustment fails only
  (a): the out-of-fold under-prediction of supported trials is 4.4 points, shift +0.253
  [-0.050, +0.594]; (b) to (d) pass on both looks. Not adopted; the next refresh re-tests it.
- **D-146** The owner signs D-144 as written (cutoff 2020); the session closes; the next one
  starts at D-144's step 2a from a new snapshot.
- **D-144** SIGNED (D-146): a research split for newer trials (train on outcomes before 2020, test on
  trials started from 2020), report-only, for the genetic and sponsor features.

**D-140 (2026-12-11, owner; rules fixed before the run) Genetic support, step 2 for endpoint
met: the plan, three decisions, and the build.** The owner, asked for recommendations: "the
GWAS would probably be very useful but i think that it might not be useable as an input
(though they can probably check yes/no that it has a genetic component in their editing and
it would really help with market indications)"; then "i agree, carry forward with this plan".
- **Found before the plan (the code, the 1b output, the source):** (1) Open Targets' 26.12
  release post says L2G was retrained on a gold standard rebuilt each release from approved
  and clinical-stage drug targets, high-confidence rare-variant evidence and curated effector
  genes: which gene a GWAS locus points to follows the outcome and is dated 2026 whatever the
  study's date; none of D-138's checks (a)-(d) could catch it. (2) 1b's section 3 printed
  years from `publicationDate` only; ClinVar and ClinGen date by `evidenceDate` alone (100%
  filled), so rule (a) for them was unseen ("1915-2026" for eva is the 1% with a paper date).
  (3) ClinVar's date is the first submission, its classification today's. (4) `mondo_xref`
  writes `MONDO:`, Open Targets `MONDO_`; MONDO's root carries the synonyms "disease",
  "disorder", "condition". (5) Rule (c) cannot fail while the supported share stays under
  0.30 in every era; the era risk then rests on (d).
- **Decided (the assistant's recommendations, the owner's go):** (i) GWAS credible sets are
  a diagnostic, never the headline; the headline is the eight other germline sources. GWAS
  returns as step 2d with genes assigned by DISTANCE (nearest gene to the lead variant), which
  a benchmark against drug outcomes for 445 diseases found no worse than L2G or eQTL
  colocalisation; it needs `credible_set` pinned (the pinned evidence holds only genes past
  an L2G threshold). (ii) Rule (a) applies to submission-dated sources (ClinVar 2012, ClinGen
  2013, GWAS 2005); a paper's date is an as-of date; a failing source is dropped, not the
  step. (iii) Therapeutic areas and the nodes above them count only for evidence on
  themselves.
- **On the owner's yes/no idea:** a user-ticked "genetic component" is never a model input
  (today's knowledge, self-reported by a party with a reason to tick yes: serving would differ
  from training). Today's full Open Targets data, L2G included, exists before a LIVE trial's
  readout, so D-118 allows it at serving; it cannot be trained or backtested. It goes into
  the forward-test freeze as a recorded covariate (Part 4), measured only there. For market,
  GWAS does not lift the blocker (the drug half, D-138); a DISEASE-level flag needs no drug
  target and is the one genetic route open to it: planned after step 2.
- **Step 3's added rules, fixed now:** not good if a candidate-only flag gains as much (the
  gain would be coverage: endpoint met's 6.2-point label gap, D-137 RESULT); not adopted if
  the variants with and without ClinVar disagree in direction.
- **Built:** `services/genetic_support.py` (22 tests: each rule triggered and left alone, the
  id forms, partial dates to the END of their period, the hash seed), `services/ot_inputs.py`
  (4 tests; the readers 1b keeps copies of, moved when 1b is next touched),
  `audit/probe_genetic_support.py`, `scripts/run_genetic_support.ps1`. Evidence, disease and
  drug datasets are read through allow-lists. Smoke-run end to end in the sandbox on a
  fabricated release through a stand-in Parquet reader (no pyarrow there; no figures): the
  pass path, a ClinVar date before 2012 (dropped), a bridge failure (2c waits), a tampered
  file (refused); output identical across three hash seeds.
- Seen in the snapshot: `.github/modernize/.runtime/` (a VS Code extension's agent hooks
  with telemetry senders) is picked up by `make_snapshot.py`'s blocklist; not repo code, not
  shipped.

**D-140 RESULT (2026-12-11, owner's run `20261210_2122_genetic_support`, v1; gate 1426 GREEN
by hand in the `.venv`, then skipped as unchanged): step 2 PASSES every rule fixed before the
run.** Release verified (16 files, 567,240,344 bytes). Disease index 46,288 ids, 27 broad.
Endpoint met: 13,487 labelled, every one with a registration date; 283,069 evidence rows kept
for their targets and diseases.
- **2a:** ClinGen passes (2016-05-06 to 2026-11-10; it never dates a training trial). ClinVar
  (`eva`) is DROPPED: 21,335 rows before 2012, the earliest 1915-12-01, and evidenceDate before
  publicationDate on 406 of 35,010 rows with both (1.2%). GWAS fails too (93,246 of 4,064,990,
  2.3%; a diagnostic anyway). Paper-dated sources pass (gene2phenotype, genomics_england
  from 1949; orphanet 1975; UniProt 1957). Headline: seven sources.
  [CORRECTS D-138: its reading that ClinVar's evidenceDate is the first submission and
  "never early" came from a forum post; the data refute "never early" for 21,335 rows (0.6%).
  REFINED by D-141: Open Targets' dating method (Falaguera et al., Nat Commun 2026) dates
  curated sources by the curation SUBMISSION and falls back to the primary publication when
  there is none, which fits: most ClinVar rows may be submission-dated, a minority paper-dated.
  The rule fixed before the run drops the source either way.]
- **2b passes:** 2,496 of 2,550 training candidates bridged (97.9%); 2,550 is 1b's count, so
  the drug and disease halves reproduce. 120 MONDO ids reach no Open Targets id (the MONDO
  root among them). The broad rule touches 6 trials (4 only broad).
- **2c passes:** supported train 226 (3.1%), test 96 (2.4%), straddler 71 (3.2%); unknown
  65.8% of train (no manual mechanism target 7,083 trials, no Open Targets disease 2,138, every
  side). Readout-era share 0.0% (up to 2004) to 5.3% (2005-07), 2.7% from 2014: swing
  0.053. As-of over today's knowledge on the training side: 226 / 320 (70.6%). Sources:
  uniprot_literature 218 (the only one for 92), uniprot_variants 115, genomics_england 95,
  orphanet 66, gene2phenotype 62, ClinGen and gene_burden 0 (their dates begin in 2016 and
  2019). 144 through a matched id itself, 82 only through descendants.
- **Training side by label (read, not the measure):** supported 3.7% of label 1 and 2.1% of
  label 0; candidates 36.6% and 30.0%. Success: supported 75.2%, candidates not supported
  66.9%, unknown 60.9%.
- **What step 3 could find (the assistant's arithmetic from these figures, in sample, the
  feature on its own):** support's between-group Brier gain is 0.00046; candidacy alone
  0.00103; support BEYOND candidacy 0.00019. D-81's looks resolve about 0.001. Candidacy is
  the coverage D-134 ruled out as a feature, so step 3's control rule would see a control
  five times stronger than the feature. [CORRECTED by D-141: (1) these are MARGINAL in-sample
  gains, not a bound: adjusting for the served features could make the conditional effect
  larger or smaller. With its 95% interval the within-candidate success gap is 8.3 points
  [2.4, 14.3], a gain of 0.0002 [0.00002, 0.0006]; 0.001 would need 18.8 points. (2) D-81
  RESULT's own reading: about a thousandth AT BEST, its intervals +/-0.002 to 0.003 for
  endpoint met. (3) D-134 did NOT rule candidacy out for endpoint met: its mechanism-target
  gap (6.2 points) passed the 10-point rule; it failed for market and advancement. Candidacy is
  a coverage signal (drug annotated and disease mapped), not a ruled-out one.]
- **The GWAS diagnostic (L2G; never an input):** as of registration it supports 0.6% of
  training trials and 4.8% of test trials, against 11.5% and 9.5% today. Most GWAS support
  was published after the trials registered, so DATING, not the gene assignment, limits a
  GWAS feature on the training side. [QUALIFIED by D-141: today's 11.5% is itself partly
  L2G's drug-target training, so the gap overstates what was published later; Open Targets'
  GWAS includes GWAS Catalog studies without summary statistics (PICS credible sets, NAR
  2026), so older loci are present. The as-of count (42 training trials) is measured with L2G
  genes; nearest-gene assignment usually names fewer genes per locus, so it would likely be
  tens of trials too: under rule (b)'s 100 alone, and small beside the 226.] Its readout-era swing is 0.037 for an eightfold rise
  between the sides: rule (c) cannot see a relative drift at shares this small, as found
  before the run (D-140 finding 5).
- **Moot:** step 3's rule on the variants with and without ClinVar (ClinVar is out).
- **Composition:** ClinGen and gene burden never fire on the training side but can at
  serving (their dates begin in 2016 and 2019), so the feature's make-up would differ
  between training and live use.
- **Dating of the source carrying the feature (found by D-141):** Open Targets' schema
  describes `publicationDate` as the date of the EARLIEST publication supporting the
  evidence (as mirrored for 26.06; Open Targets' own page not yet read). UniProt's rows carry
  evidenceDate = publicationDate (1957-2024), so the 218 UniProt-supported trials are dated by
  the earliest cited paper, while today's curators chose which papers to cite. D-140's
  "paper-dated sources" label was the assistant's assumption; the method paper (above) says
  curated sources are curation-dated where a date exists, so the pre-database rows (gene2phenotype
  and Genomics England from 1949) are the fallback to the paper.

**D-141 (2026-12-11, owner) Genetic support is closed for the trained models; step 3 is not
run; 2d is dropped; sponsor resources come next.** The owner: "dont do step 3, lets keep going
with the other recommendations, double check your logic and assumptions with all this though
especially based after the forum post fiasco".
- **Closed, not refuted:** endpoint met's as-of support passed every rule of step 2 and is too
  thin to measure (D-140 RESULT). [REOPENED by D-143: the owner judged it not given a fair
  chance; step 3 runs and D-144 tests it where it is common.] The code stays (`services/genetic_support.py`, the probe)
  for the live mode. Revisit only with a source that dates more support before registration.
- **2d dropped** (GWAS by distance): its training-side support would be tens of trials.
- **For the forward-test freeze (Part 4), recorded beside every frozen prediction, never in a
  trained model:** the seven-source support and today's GWAS (L2G) support, both from the
  release pinned at the freeze. Caveats fixed now: L2G is trained on approved AND
  clinical-stage targets, so for a live trial it partly measures that its target is in
  development; manual mechanisms are thin for new drugs, so most live trials will be unknown;
  whether LLM-extracted (electronic) mechanisms may be used for LIVE trials is Part 4's
  decision (section 1 allows an LLM to turn text into features; D-138 refused them for
  history, where they carry later information).
- **Rechecked (the owner's request), against primary sources rather than summaries:**
  D-81 RESULT's resolution (confirmed, and coarser than the assistant said); D-134's verdict for
  endpoint met (the assistant was WRONG: candidacy passed there); Open Targets' dating method
  (Falaguera et al., Nat Commun 2026: curation date first, paper as fallback); the meaning of
  `publicationDate` (earliest supporting paper, from a schema mirror); GWAS coverage (NAR 2026:
  GWAS Catalog studies without summary statistics are included); the arithmetic (marginal, with
  its interval, not a bound). Each correction is marked in D-140 RESULT.
- **Sponsor resources (D-120 item 6), facts checked before any plan:** structured (XBRL)
  financials began for fiscal periods ending on or after 15 June 2009 for the largest filers
  and 15 June 2011 for all others, smaller reporting companies included (SEC's 2009 rule), so
  a small sponsor has no structured financials before mid-2011: an era trap for the training
  side. SEC's list of every CIK with its names is historically cumulative and keeps entities
  that no longer file; `company_tickers.json` maps CURRENT tickers only, so matching history
  through it would keep the survivors (outcome-following). Filing indexes run from 1994Q3.
  Step 0 is PROPOSED in §6, not built.

**D-142 (2026-12-11, owner; rules fixed before the run) Sponsor resources, step 0, as D-141
proposed.** The owner: "lets test this first and see the numbers have that be the powershell
command".
- **Built:** `services/sponsor_coverage.py` (16 tests; four planted breakages each caught),
  `scripts/download_sec_cik_list.py`, `audit/probe_sponsor_coverage.py`,
  `scripts/run_sponsor_coverage.ps1`; `data/sec/` excluded in the registry with its reason
  until a feature on it is adopted (D-122). Only LEAD rows count, industry only; AACT's
  collaborators never.
- **SEC's contact rule:** automated requests must declare a contact email in the
  User-Agent. The runner takes `-Contact`, else this repo's `git config user.email`; the email
  goes to SEC only and is not written to the manifest. A list that does not parse (an error
  page) is refused and nothing is pinned; once pinned, the list is only verified.
- **Known limit, stated before the run:** AACT keeps each record's CURRENT lead sponsor, so a
  biotech bought after a good readout may carry its buyer's name; the label-gap rule is the
  check, the record history (D-131) the fix.
- Smoke-run in the sandbox on fabricated inputs with a stand-in `requests` (no network; no
  figures): an error page refused, a placeholder contact refused, the pin, the verify-only
  rerun, the probe, the scorer reading answers by row order only; output identical across
  three hash seeds.

**D-142 RESULT (2026-12-14, owner's run `20261214_1254_sponsor_coverage`, v4; gate 1442 GREEN in
the `.venv`).** SEC's list pinned: 40,638,389 bytes, 1,071,150 entries (4 without a name); tier
A keys 1,037,023, 18,913 naming more than one CIK. Lead sponsors for 461,824 trials.
- **Endpoint met:** training side matched 2,487 of 7,303 (34.1%; tier B 32.5%); by label
  35.4% / 31.7%; era shares 31.3% to 45.5% (swing 0.187, ratio 1.45): coverage PASSES. Gain
  within industry-led training trials (4,868): success matched 0.657, not 0.701; difference
  -0.044 [-0.070, -0.017]; Brier gain 0.00032 [0.00005, 0.00081].
- **Advancement:** 3,225 of 10,587 (30.5%): FAILS the ceiling and the relative era rule
  (9.0% up to 2004 against 32.5% in 2008-10: ratio 3.60). Gain 0.00001 [0, 0.00009].
- **Market:** 675 of 1,639 (41.2%); by label 40.2% / 42.2%; swing 0.149, ratio 1.42: PASSES.
  Gain 0.00100 [0.00006, 0.00311] (success matched 0.484, not 0.550), against D-81 intervals
  of about +/-0.009 for market.
- **What a match is (the top of the sample, read by the assistant):** GSK, Pfizer, Lilly,
  Sanofi, BMS, Amgen, Novo Nordisk, Gilead match their parents; Hoffmann La Roche Inc and Bayer
  Corp are US arms of parents that are not US-listed; Otsuka and Chong Kun Dang have CIKs
  without a US listing; Organon & Co.'s CIK (0001821825) is the 2021 spin-off's, yet it matched
  131 labelled trials, 99 of them on endpoint met's training side (outcomes before 2017);
  MedImmune Ltd's (0001790714) is recent too. Unmatched or
  refused: AstraZeneca and Merck Sharp & Dohme (ambiguous), Novartis Pharmaceuticals,
  Boehringer Ingelheim (private), Takeda, the Janssen and J&J subsidiaries, and names AACT
  holds as sentences ("Pfizer's Upjohn has merged with Mylan to form Viatris Inc."). So within
  industry "matched" sorts which big companies' names line up; the negative success gaps
  likely reflect those companies, not resources.
- **The review was not done (the owner asked whether it was needed; the assistant said no):**
  its question ("is this the right company?") cannot see a wrong-era CIK or a non-public
  filer, and the gains decided step 0 without it. The assistant's design error: dating was in
  step 1, but step 0's rules could not pass without it.

**D-143 (2026-12-14, owner) Genetic support and sponsors are reopened for a fair test; step 3 is
built; the conversation's context goes into the handoff.** The owner, after the D-142 result
and the inventory (§2): "i agree but what does this mean for our current stats in terms of
predictive value. what is going into it variable wise, what variables have we tried and
failed, what have we tried and added as weights successfully"; then: "genetic support and
sponsor matching were each closed? does this mean they werent meaningfully changing the scores
or just not explored in this converastion yet? and give me more of the benchmarks besides
brier skill because +0.096 meaning 10% lower brier means nothing to me relatively, i want to
see the edge it has on the market"; then: "i think that genetic support should be included
because its more important in newer trials. same thing with sponsors. i dont think either was
given a fair chance. lets do that first"; then: "build step 1 now and draft step 2's rules, add
all of this extensively to the handoff, i dont card if it goes above the 600 line rule this is
very important context, as well as the rest of this conversation."
- **The assistant's answers, as given:** both were closed on an ESTIMATE (the marginal,
  in-sample gain from the printed figures), not on a model test: genetic support was explored
  to step 2 (feature built and run; step 3 skipped), sponsors to step 0 (coverage only; dated
  public status and financials never built). The benchmarks are in §2 (plain terms); the
  model's edge is over base rates, never yet measured against market-implied odds.
- **On "more important in newer trials" (checked in the logged figures):** the seven curated
  sources are not commoner on newer trials (3.1% train, 2.4% test, 2.4% registered from 2017);
  GWAS is (0.6% train, 4.8% test, as of registration; L2G genes); sponsor financials exist only
  from mid-2011 for small companies. The crux: a model learns a feature's weight from training
  trials (outcomes before 2017), where these are rare, so adding them to the served model would
  change almost nothing. The fair test is where they are common: D-144.
- **Step 1 = genetic support's step 3, BUILT** (rules fixed before the run, in
  `genetic_support.step3_verdict`): V0 the served features (names from
  `data\models\endpoint_met\final_model.pkl`, checked against the features manifest and the
  code); V1 V0 plus `genetic_support` ("1" supported, "0" a candidate without, "" unknown); VC V0
  plus `genetic_candidate` ("0" for every candidate, "" unknown); fitted on the inner training
  trials, scored on the validation slice (2015-16 readouts) and the early slice (2013-14), both
  families. ADOPTED only if V1 beats V0 AND VC on both looks in both families and its mean
  prediction moves by at most 0.01 (a 3%-prevalence feature with a 12-point effect moves it
  by under 0.005). Adoption makes it a candidate for a separately logged test-side attempt
  (endpoint met's fourth); nothing is served by this step. Expected beforehand (D-140 RESULT's
  arithmetic): inside noise.
- **Built with it:** `services/genetic_inputs.py` (step 2's assembly moved verbatim from the
  probe, so the comparison computes exactly the probed feature; the probe's output is
  byte-identical on the sandbox fixture); the leakage registry's genetic entry
  (`trial_features.GROUP_GENETIC`, `AS_OF_GENETIC`: allowed in that group only, the group takes
  nothing else, never served, never registration-only; tested); `audit/compare_genetic_support.py`,
  `scripts/run_genetic_step3.ps1`; 6 tests. Smoke-run end to end on a fabricated release and
  fabricated features (the stand-in Parquet reader); identical across two hash seeds.
- **The handoff cap** (`tests/test_handoff.py`) is raised from 600 to 1,000 lines on the
  owner's instruction; it stays a cap so a new session can still read the file whole.

**D-144 (2026-12-14, assistant; proposed at the owner's request; SIGNED as written by D-146)
A research split for newer trials: genetic support and sponsors where they exist.**
- **Purpose:** test the genetic and sponsor features where they are common. REPORT-ONLY: the
  served models, their test-side scores and their attempt counts are untouched; nothing here
  chooses a served model.
- **Targets:** endpoint met and advancement. Market is out: its 5-year window has not closed
  for trials started from 2020.
- **The split:** train = outcome known before 2020-01-01 (D-59's rule with the boundary moved,
  as D-67's rolling diagnostic does: `training_side.split_sides(boundary=...)`); late test =
  started on or after 2020-01-01. The late test trials are a subset of today's test side,
  scored several times in aggregate but never fitted on: logged as a limitation, and why this
  is a research report, not an attempt. The newest trials skew short (long ones have not read
  out): printed by duration band.
- **Features, each with a coverage-only control (the same missingness, no information):**
  G7 the seven curated genetic sources as of registration (D-140's rules unchanged); GD GWAS
  with genes by DISTANCE (nearest gene to the lead variant, from Open Targets' `credible_set`,
  dated by the study's publication date; L2G never; a 2a-style dating check first); SP sponsor
  PUBLIC before registration (its CIK filed a 10-K, 10-Q or 20-F before the trial registered,
  from SEC's quarterly filing indexes, 1994Q3 on; parents through the name match); SF sponsor
  financials as of the last filing before registration (cash and short-term investments; cash
  runway in quarters from the operating cash flow), from SEC's Financial Statement Data Sets
  (2009Q2 on), dated by the FILING date, never the period end.
- **Steps, each logged before the next:** 2a sizes and coverage per side (no labels on the
  late test); 2b the pins (OT `credible_set` and SEC's indexes and data sets, each sized by a
  listing first); 2c the features; 2d selection on the late training side's own slices
  (validation 2018-19, early 2016-17), D-143's rule per feature (beat V0 and its control on
  both looks in both families; mean shift at most 0.01 per 5% of trials covered); 2e the late
  test scored ONCE for V0 and each feature that 2d adopted.
- **"Helps on newer trials" only if** 2e's paired interval of the Brier difference (feature
  minus V0) lies wholly below 0, in the family 2d chose.
- **Not good if:** the late test has fewer than 1,000 labelled trials for a target (printed
  in 2a, before any model); a feature covers fewer than 100 late-training trials (D-138's b);
  its coverage swings 0.30 or more, or more than twice, across readout eras WITHIN the late
  training side (the era trap again); its control gains as much as it does (coverage, not
  information); SP's or SF's hand-checked match sample (100, trial-weighted, the question now
  "did this CIK, or the sponsor's parent, file a periodic report before the trial
  registered?") is over 5% wrong; GD's dating check fails.
- **Expected beforehand (the assistant's view, recorded so the result can be read against
  it):** GD and SF are the likeliest to show something; G7 is not commoner on newer trials;
  the late test's interval width, not the features, may decide the verdict.

**D-143 RESULT (2026-12-14, owner's run `20261214_1406_genetic_step3`, v5; gate 1448 GREEN in
the `.venv`, then skipped as unchanged): genetic support is NOT adopted on the served split, by
the rule fixed before the run.** Inputs as step 2 read them (283,069 evidence rows kept; 2a
drops ClinVar and GWAS; seven headline sources). V0 98 features, V1 and VC 99; training side
7,303. Supported: 190 of the 5,667 fitted for the validation look (3.4%), 36 of the 1,636
scored (2.2%); 138 of 4,100 and 52 of 1,567 for the early look.

| family | look | V0 Brier | V1 - V0 [95%] | V1 - VC [95%] | VC - V0 [95%] |
|---|---|---|---|---|---|
| logistic | validation | 0.2191 | -0.00010 [-0.00070, +0.00049] | -0.00002 [-0.00029, +0.00026] | -0.00008 [-0.00063, +0.00047] |
| logistic | early | 0.2094 | +0.00036 [-0.00061, +0.00130] | +0.00006 [-0.00042, +0.00052] | +0.00030 [-0.00052, +0.00112] |
| boosting | validation | 0.2157 | +0.00099 [+0.00016, +0.00185] | +0.00022 [-0.00045, +0.00092] | +0.00078 [-0.00000, +0.00156] |
| boosting | early | 0.2027 | +0.00112 [-0.00024, +0.00249] | +0.00067 [-0.00068, +0.00197] | +0.00045 [-0.00076, +0.00163] |

- **The rule:** V1 fails to beat V0 on three of four looks and VC on four of four; the
  mean-prediction limit was never approached (shifts of 0.001 at most).
- **The one interval clear of zero is a LOSS, and it is the column, not genetics:** boosting on
  validation, V1 worse than V0 by 0.00099 [+0.00016, +0.00185]; VC, with no genetic content,
  is worse by nearly as much (0.00078), and V1 minus VC is inside noise. The shallow boosted
  model spends splits on a sparse three-state column.
- **What the feature does on the trials it covers (read, not ruled on):** the served features
  UNDER-predict supported trials: observed 0.722 on validation's 36 against V0 0.671
  (logistic) and 0.650 (boosting); 0.712 on early's 52 against 0.689 and 0.676. V1 moves them
  up: 0.714 and 0.665 on validation, 0.750 and 0.752 on early (overshooting there). The
  direction matches the literature; the size cannot show: even a perfect correction on 36 to 52
  trials is worth under 0.0001 of a slice's Brier (the assistant's arithmetic from these
  figures).
- **As expected beforehand** (D-143: "inside noise"). This settles the SERVED split; it says
  nothing about newer trials, where the feature is not commoner for the seven sources but
  GWAS is: D-144 is the fair test the owner asked for. Nothing is served or changed.

**D-145 (2026-12-14, owner; rules fixed before the run) A targeted adjustment for genetically
supported trials, and a standing re-test of genetic support at every data refresh.** The owner,
after D-143 RESULT: "is there a way to accommodate these findings and allow for the genetic
support without serving as a detriment to the other trials? it is a relatively new datapoint.
looks like it will be a signal longterm in the newer data but not the old which is a tough
situation"; on the assistant's proposal: "i agree, make sure that the re-test at every data
refresh is noted in the handoff".
- **Why an adjustment, not a feature:** step 3 showed the served model UNDER-predicts supported
  trials on every look (by 2 to 7 points) while a sparse added column costs the boosted model
  splits for everyone (VC alone +0.00078 on validation). Correcting the subgroup outside the
  model keeps every other trial's prediction identical, by construction.
- **The design (`genetic_support.shrunk_shift`, `adjust`, `adjustment_verdict`;
  `audit/compare_genetic_adjustment.py`):** the served features and family; the logit shift
  that makes the OUT-OF-FOLD predictions of supported trials (D-80's sponsor-grouped folds,
  `grouped_split.assign_folds`) average their observed rate (`recalibration.matching_shift`),
  with a 2,000-replicate bootstrap interval (`shift_interval`); shrunk toward 0 by that
  interval: raw x max(0, 1 - se^2/raw^2), so never larger than raw nor of the other sign.
- **The rule, fixed before the run:** ADOPTED only if (a) over the whole training side the
  shift's interval lies wholly above 0; and on EACH look (validation 2015-16, early 2013-14),
  with the shift learned from that look's own fitting pool only, (b) the shrunk shift lowers
  the supported scored trials' Brier, (c) it is positive, (d) they are not over-predicted after
  it (mean shifted prediction at most the observed rate). The script asserts that every
  unsupported trial's prediction is identical. Adoption makes it a candidate for a separately
  logged test-side attempt (endpoint met's fourth), where the test side's supported trials are
  REPORTED as observed against predicted, never used to tune it.
- **Known before the run:** step 3's printed residuals (the direction) were seen before this
  rule was written, so the training side is not a clean judge of the direction; the clean
  checks are the test side's 96 supported trials and the forward test. The aggregate Brier
  cannot move much (about 3% of trials): the benefit is per trial, for the trials a user scores
  or trades.
- **The STANDING re-test (the owner's instruction):** at EVERY data refresh (a new AACT
  snapshot, a new Open Targets release pinned, or relabelled targets), before anything is
  retrained on the refreshed data, run `scripts\run_genetic_retest.ps1`: step 2's probe (its
  dating and bridge rules re-checked on the new data), step 3 (the feature; D-143's rule) and
  step 3b (the adjustment; this rule). Then: if step 3 passes, genetic support becomes a
  candidate FEATURE for a logged test-side attempt and the adjustment retires; if not, step 3b
  decides whether the adjustment stands or is withdrawn. Every run is logged in §9 with its run
  folder; the GWAS question stays with D-144. Noted in §4, §6 and §7. A runner, not yet wired
  into `train_target.py`: the owner runs it at the refresh.
- **Built:** the service functions (4 tests), `services/genetic_inputs.served_specs` (moved out
  of step 3's script so neither script imports the other), `audit/compare_genetic_adjustment.py`,
  `scripts/run_genetic_retest.ps1`. Smoke-run end to end on the fabricated release and
  features: unsupported predictions identical (asserted), the verdict printed, identical across
  two hash seeds; step 3's output byte-identical after the move.

**D-145 RESULT (2026-12-14, owner's run `20261214_1438_genetic_retest`, v7; gate 1452 GREEN in
the `.venv`, then skipped as unchanged): the first standing re-test. The adjustment is NOT
adopted: it fails part (a) only, and narrowly.**
- **Steps 2 and 3 reproduce exactly** (every figure of D-140 RESULT and D-143 RESULT), so the
  re-test's tooling is stable across runs.
- **(a) fails:** over the whole training side (sponsor folds, largest group 365), the 226
  supported trials met their endpoint 75.2% of the time against 70.8% out of fold: an
  under-prediction of 4.4 points, logit shift +0.253 [-0.050, +0.594], shrunk +0.146. The
  interval crosses 0 by 0.05: the direction is consistent, the size not yet sure.
- **(b) to (d) pass on both looks** (each shift from its own pool): validation shrunk +0.153,
  the 36 supported scored trials 0.650 -> 0.678 predicted against 0.722 observed, their Brier
  0.1968 -> 0.1924; early shrunk +0.181, the 52 trials 0.676 -> 0.709 against 0.712, Brier
  0.1679 -> 0.1678. Not over-predicted on either. Every other trial's prediction identical
  (asserted). Whole slices: -0.00010 [-0.00030, +0.00011] and -0.00000.
- **Reading:** the closest a genetic result has come. (a) asks whether 226 trials are enough
  to rule out chance, and they are not quite; each refresh adds supported trials, which is
  what the standing re-test is for. Nothing is served or changed.

**D-146 (2026-12-14, owner) D-144 is signed as written; the session closes; the next one starts
at D-144's step 2a from a new snapshot.** The owner, after D-144 was explained plainly: "i like
it, research is good especially if it improves the edge long term. should this be a new
conversation".
- **Signed as written:** the 2020-01-01 cutoff; endpoint met and advancement; G7, GD, SP, SF with
  their coverage-only controls; report-only; its "not good if" list unchanged.
- **Next session:** build step 2a (sizes per side and per target, coverage of each feature by
  side and by readout era within the late training side; no label read on the late test), the
  owner runs it, then 2b's pins are planned from listings (sizes first). The genetic re-test
  (D-145) runs at every data refresh meanwhile.
- **The snapshot:** after installing v9 the owner runs `scripts\make_snapshot.py`; it writes
  `trial_pos_full_20261214.zip` in the repo's PARENT folder (it refuses to overwrite). That zip is
  the next session's base. `.github/modernize/` (a VS Code extension's hooks, seen 2026-12-11) is
  still picked up by its blocklist: harmless, not repo code.
- **This session in one line (2026-12-10/11/14):** genetic support built, dated, tested directly
  and as a targeted adjustment (not adopted; the adjustment narrowly, D-145 RESULT), with a
  standing re-test at every refresh; sponsor name matching shown to mean "filed something"
  (D-142 RESULT); benchmarks in plain terms and the variable inventory in §2; D-144's research
  split signed. The served models are unchanged throughout: endpoint met +0.096, advancement
  +0.045, market held. The handoff is about 930 lines of its 1,000; the next session should
  archive this session's log entries (D-140 to D-146) into a fourth archive file at its close,
  as D-139 did, if D-144's entries would pass the cap.
