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
- **Market reaction (D-153, D-154):** the model against the stock market's reaction to readout
  announcements, report-only; every input available at prediction or used only to reach the
  stock; the population never asks about posting; small, big and combined sponsors measured
  separately; no size floor. D-164: the 72% precision accepted as dilution, with three conditions;
  D-165: three legs (run-up, announcement, after), verdicts at 98.3%, an edge only if both looks agree.
- **This session (2026-12-06/07):** D-121 Part 1's decisions (the gate, runners, the shared
  harness, retirements, no market-window default, compact_keys_v2 built unwired, the
  handoff split; (g) Zenodo WITHDRAWN). D-122 the registry is a LOCAL integrity manifest,
  publishing parked until the owner uploads everything at the end; the `.venv` is locked.
- **Genetic support (2026-12-10/11):** D-138 manual mechanisms only, market has none; D-140
  GWAS credible sets never an input while their genes come from L2G, rule (a) on
  submission-dated sources, broad disease nodes do not pass support down.
- **Reopened (2026-12-14):** D-143 genetic support and sponsors get a fair test: step 3 on the
  served split (built), then D-144's research split for newer trials (rules PROPOSED, the
  owner signed it as written, D-146). The handoff's line cap is 1,000 (D-143). D-147: 2b's pins
  before 2a, one run measuring all four features (the owner).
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
(D-146); 2b and 2a RAN 2026-12-15 (D-147 RESULT): G7 and SP go on to 2d, GD and SF are not
good; 2d RAN (D-148 RESULT): NOTHING adopted, D-144 CLOSED with its late test unread; open: what
D-149 and D-150 RAN: D-144 CLOSED, no genetic or sponsor feature helps
newer trials; kept for later: the GWAS credible sets (a later boundary) and the SEC form
indexes; the financial data sets dropped (5.32 GB, confirmed); the December check RAN (D-151,
D-152: indicative, the edge holds on 154 new results; repeat monthly from mid-January);
NEXT SESSION STARTS AT D-153: the model against the market's reaction to readout announcements
(Yahoo's historical prices), then the registration-only model's calibration and Part 4's
forward freeze; D-154 (2026-12-16) SIGNED its plan with the owner's changes and built step 1
(sizing: `scripts\run_market_reaction.ps1`); D-154 RESULT: step 1's rule NOT GOOD (combined
gap 0.101, big 0.109; small passes, 0.033): by the rule the retrospective route closes, and
whether small sponsors go on as a logged override is the owner's to decide; D-155: a diagnostic of
who leaves each mapping stage and why, before any new mapping (rules fixed before it is read);
D-155 RESULT: three failures (names missing their listed parent, companies listed outside the
US, the current ticker file); D-156: the owner chose all three, research first (done: the
announcement source per market is the binding cost); D-157: the census and the 100-draw sample of
the unreached industry trials' sponsors (`run_market_reaction.ps1`, section 7); D-157 RESULT:
US exchanges could reach at most 48.9% [46.5%, 52.2%] of industry-led trials (24.5% now); D-158:
OTC ADRs in as their own measurement, listed abroad only out for now; the dated parent table (110
census sponsors) built into `run_market_reaction.ps1` (section 8), step 1's rule rerun on it;
D-158 RESULT: reach of industry-led trials 24.5% to 47.4%; the rule as fixed fails (0.115) but
cannot be passed by any full mapping (ceiling 0.141); inside industry-led trials 0.026; the
re-basing is the owner's to decide; 7 unresolved rows fixed in the sandbox, not yet delivered;
D-159: the rule re-based to industry-led trials (the owner); step 2 built (announcement days by
SEC full-text search, one query per trial), run with step 1 in `run_market_reaction.ps1`;
D-159 RESULT: step 1 PASSES on the industry-led base (0.032; reach 9,850); step 2 stopped on
HTTP 403; v11 slows to 3 a second, waits out SEC's block, and resumes from the cache; v11's
run was refused again at the same point ("Access Denied", the network edge's page, not SEC's
rate-limit page): v12's diagnosis: a plain query passed, that query was refused (its text);
v13 drops firewall-trigger words from names and carries on past a refused query; D-159
RESULT 2: step 2 ran to the end, found 512 of 8,391, ALL by NCT number: the drug query's form
was wrong (SEC's search ignores AND); v15 picks the form by recall on positive controls;
D-159 RESULT 3: v15 found 6,549 of 8,391 (78%) and the hand-check FAILS (at least 19 of 50
wrong); the drug form did not require the drug; D-160 rebuilds step 2 as a corpus of readout
press releases (built, v16) and a local matcher (next); D-160 RESULT: corpus 9,595 documents of
388 companies, 436 of 512 controls in it; D-161: the matcher built (v17), run locally; D-161
RESULT: 455 of 4,948 phase 2+ trials matched (gap 0.023), the owner's hand-check 32 yes of 50:
FAILS; D-162: the matcher tightened (acronym, condition words, phase conflict; v18), the owner's 50
now the development sample, a fresh sheet the test; D-162 RESULT: sheet 3 at 78% (39 of 50, the
assistant's calls, the owner accepting them): FAILS; D-163: the last matcher cycle (v19); D-163
RESULT (2026-12-18): sheet 4 at 72% (36 of 50): NOT GOOD; D-159 to D-163 moved to archive 8; D-164:
the owner accepts the precision as dilution; D-165: steps 3 and 4 built with three legs
(`scripts\run_market_reading.ps1`): NEXT is that run, then guidance timing; (3) the training-side importance report (proposed 2026-12-14);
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

- **Writing to the owner (D-148):** name features in full (curated genetic support, GWAS genes by
  distance, sponsor public before registration, sponsor financials); no short codes in replies.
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
- **A delivery carries something to run (D-158, the owner):** "dont show me zips that require
  running between sessions if they dont add any info". A change that only logs (a result, a
  decision) rides with the next delivery that has a run; the log stays current in the sandbox
  meanwhile. A delivery that has a run says what the run adds.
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

- A rehearsal on the development sample is not a test: D-163's rehearsal kept 30 of 32 right rows
  and dropped 13 of 18 wrong ones, and the fresh sheet came in at 72%, below the cycle before (78%).
  Once the errors need information the rules are not given (sibling registrations with the same
  text, a topline outside the corpus), another cycle fits the development rows, not the population.
- Check every reasonable base before saying a verdict does not depend on one: the assistant
  checked the population and the matched stage, wrote "does not rest on the base", and the
  industry stage between them passes (D-154 RESULT, corrected the same day).
- A control check needs both halves: a positive control (what must be found is found) and a
  negative control (what must not match does not). D-159 RESULT 3: recall alone passed a query
  that did not require the drug at all.
- Test a query against the live service before a bulk run: D-159 RESULT 2's drug search used AND
  and brackets, which SEC's search does not recognise, and ~7,900 queries found nothing; a
  positive control (a filing known to exist) now decides the form first.
- Send a zip only when it carries a run that adds information; a log-only change waits for the
  next delivery with a run (D-158: v8 cost the owner an install for nothing).
- A summary line must not rest on an arbitrary order: step 1's "first listed ticker" was the
  alphabetically first, so GSK's and Novo Nordisk's OTC lines stood in for their NYSE listings
  (D-154 RESULT). Pick the representative by a stated rule, or print all of them.

- A step can only measure what its inputs hold: D-146's 2a was to give "coverage of each
  feature" before 2b pinned the data three of them need (the owner reordered, D-147). Check a
  plan's order against what each step reads.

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

Full entries, with every figure, quote and correction: D-140 to D-146 verbatim in
`docs/Handoff_archive_4.md`. Archive 4 SHA-256: 14d4f7a833443b36363622243ffb4723e2b0bbf0e029da9330201cd07771a5b2

**The 2026-12-15 session** (D-147 on; base snapshot `trial_pos_full_20261214.zip`; gate 1452
GREEN in the sandbox at the start; `date` gave 2026-12-15 02:24 UTC, the evening of 14 December on
the owner's clock).
- **D-147** D-144's step 2b's pins come before 2a, so 2a measures all four features in one run
  (`scripts\run_late_split.ps1`); the choices D-144 left open fixed before the run; built,
  sandbox smoke only.
- **D-147 RESULT** Both targets pass the 1,000 rule (late tests 1,717 and 3,381); G7 and SP pass
  coverage, GD (under 100; era) and SF (era) do not. SP carried a form-index bug, fixed in v2;
  its coverage and the hand-check sample are recomputed in the next run.
- **D-148** 2d for curated genetic support and sponsor public on both targets, with a
  reproduction check of D-143 first; the sponsor hand-check waits until a sponsor feature
  passes 2d (the owner); replies name features in full.
- **D-148 RESULT** Nothing adopted: curated genetic support's gain equals its coverage-only
  control's (coverage, not information); sponsor public carries nothing. D-144 ends at 2d; the
  late test is never scored.
- **D-149** Sponsor signals derived from the SEC data (state, financing, distress, age, filing
  activity; runway and liquid assets on trials registered from mid-2011), screened and selected
  on the late training side before any SEC file is deleted; built.
- **D-149 RESULT** One weak candidate (recent financing on advancement: wins every look by the
  point estimate, no interval excludes 0); all else not adopted.
- **D-150** The late test first for recent financing on advancement (served family, interval
  wholly below 0); the hand-check only if it passes; the financial data sets deleted with a
  record to restore them.
- **D-150 RESULT** Recent financing does not help on newer trials (served family +0.00029
  [-0.00001, +0.00058]; its training-side direction reversed); D-144 closed.
- **D-151** The December check: October's unlabelled trials that have posted a result since,
  scored from their October features by the served endpoint met model and graded; built.
- **D-151 RESULT** 154 graded, under the floor of 200 (about 55 new results a month); repeat
  monthly from mid-January.
- **D-152** The owner reads the 154 below the floor, as indicative only.
- **D-152 RESULT** Indicative only: skill +0.1509 [+0.0510, +0.2430], AUROC 0.738, predicted
  0.558 against observed 0.558: no sign the model breaks on new results.
- **D-153** Next phase, in a new conversation: the model against the stock market's reaction to
  readout announcements on past trials, with Yahoo's historical prices.

Full entries, with every figure, quote and correction: D-147 to D-152 verbatim in
`docs/Handoff_archive_5.md`. Archive 5 SHA-256: 6d864b0022df59a44f569fb460bd2de08f62c35ceab19093df1a55db588bbfce

**The 2026-12-16 session** (D-154 on; base snapshot `trial_pos_full_20261215.zip`; gate 1488
GREEN in the sandbox at the start; `date` gave 2026-12-16 02:17 UTC, the evening of 15 December on
the owner's clock).
- **D-154** D-153's plan SIGNED with four changes: every input available at prediction (the
  population never asks about posting; the served model's editable fields left out); no size
  floor; small, big and combined sponsors as three measurements; the 50-event hand-check kept,
  the owner checking it. Step 1 built.
- **D-154 RESULT** Step 1's rule NOT GOOD, narrowly: reaching a stock follows the outcome
  (combined gap 0.101, big 0.109); small sponsors pass on their own (0.033). By the rule the
  retrospective route closes; the owner decides whether small sponsors go on as an override.
- **D-155** A better trial-to-stock mapping (the owner); first a diagnostic of who leaves each
  stage and why, with the rules for any mapping fix fixed before it is read. Built. The assistant
  corrected D-154 RESULT: from the industry stage the combined gap is 0.075 (passes).
- **D-155 RESULT** Three different mapping failures, each with its own fix: names that miss
  their listed parent, companies listed outside the US (no SEC filings at all), and the current
  ticker file losing companies acquired after the readout. The owner chooses the scope.
- **D-156** All three fixes (the owner), assumptions researched first: non-US sponsors span
  Europe, China and Hong Kong, Japan and Korea; a US ADR gives a price but not the announcement
  day; each market's disclosure archive differs in cost and depth; Yahoo drops delisted stocks.
- **D-157** The owner asked what share of trials and companies are private or academic; half the
  population is not industry-led (21,077 of 41,731); within industry, private against listed
  is measured by a census and a proportional sample of the unreached sponsors (built), then the
  parent table and the cheap fixes, then testing continues.
- **D-157 RESULT** Of 20,654 industry-led trials: reached now 24.5%; unreached but on NYSE or
  Nasdaq 24.4%; abroad with a US OTC ADR 7.6%; abroad only 17.0%; private 24.2%; not identified
  2.3%. US exchanges could reach at most 48.9% [46.5%, 52.2%]; with OTC ADRs 56.6%.
- **D-158** OTC ADRs included as a separate measurement beside small and big; listed abroad only
  omitted for now; no zip that needs running unless the run adds information (the owner). The
  dated parent table built; step 1 reruns on it under D-154's rule.
- **D-158 RESULT** Reach of industry-led trials 24.5% to 47.4% (9,781). D-154's rule fails, 0.115,
  but it measures the industry-led share by label (a 14.1-point gap known at registration) as much
  as selection: no full mapping could pass it. Inside industry-led trials the gap is 0.026 (US
  exchanges alone 0.061; small 0.048, big 0.005). The base is the owner's to decide.
- **D-159** The rule re-based to industry-led trials, the 10-point limit kept (the owner, after
  the result, on the arithmetic); step 2's rules fixed before its run; built.
- **D-159 RESULT** Step 1 passes: among industry-led trials the reachable share is 70.3% of met
  and 67.1% of not met (gap 0.032; small 0.054, big 0.005); every US row resolved. Step 2 stopped
  on an HTTP 403 from the full-text search; it resumes from the cache in v11.
- **D-159 RESULT 2** Step 2 ran to the end: 512 of 8,391 found, all by NCT number; the drug-name
  query form was wrong (SEC's search ignores AND); v15 chooses the form by recall on positive controls.
- **D-159 RESULT 3** v15 found 6,549 of 8,391 and the hand-check FAILS (at least 19 of 50 wrong): the
  chosen form did not require the drug; a negative control had been missing.
- **D-160** Step 2 rebuilt: a corpus of readout press releases per company from SEC's archive (v16),
  then a local matcher with its rules fixed first; phase 1 measured apart.
- **D-160 RESULT** The corpus: 9,595 documents of 388 companies; 436 of the 512 controls in it.
- **D-161** The matcher (v17): the company's earliest readout document in the window naming the trial
  by NCT number, or by drug with its condition; portfolio releases dropped; controls first.
- **D-161 RESULT** 455 of 4,948 phase 2 or later trials matched (gap 0.023); the owner's sheet 2: 32 of
  50 right (64%): NOT GOOD.
- **D-162** Tightened (acronym, condition words, phase conflict, amendments skipped; v18); sheet 2 the
  development sample.
- **D-162 RESULT** 364 matched (gap 0.010); sheet 3, the assistant's calls accepted by the owner: 39 of
  50 (78%): NOT GOOD.
- **D-163** The last matcher cycle (v19): without an acronym the condition must be in the headline;
  update releases are not results; sheets 2 and 3 the development sample, sheet 4 the test.

Full entries, with every figure, quote and correction: D-153 to D-155 RESULT verbatim in
`docs/Handoff_archive_6.md`. Archive 6 SHA-256: e9d17ef8b7929009e418cbb619a233b374a9bc6a6e9e4c67ff6dd2e9fed14d3b
Full entries of D-156 to D-158 RESULT verbatim in `docs/Handoff_archive_7.md`. Archive 7 SHA-256: 0b3648c6bff00f1e8092e1beb3dd02a25385dd517db66121755bc19ce4353b6f
Full entries of D-159 to D-163 verbatim in `docs/Handoff_archive_8.md`. Archive 8 SHA-256: f169eff8bddfc10b811be799518b6df6726b7032b39925d8f3e31b81b849c3f9

**The 2026-12-18 session** (D-163 RESULT on; base snapshot `trial_pos_full_20261217.zip`; gate 1553
GREEN in the sandbox at the start; `date` gave 2026-12-18 03:14 UTC, the evening of 17 December on the
owner's clock). First, D-159 to D-163 moved verbatim to archive 8 (this file was at 972 of 1,000 lines).

**D-163 RESULT (2026-12-18, owner's run of v19 in `20261216_2253_market_reaction`; gate 1553 GREEN):
matched; sheet 4 FAILS at 72%.** Negative control 0; positive controls 154 matched again, 44 to the
same document. Development check: sheet 2 (the owner's) yes -> same document 28, another 1, none 3;
no -> same 2, another 7, none 9; sheet 3 (the assistant's) yes -> same 36, another 2, none 1; no ->
same 7, another 2, none 2. Phase 2 or later: found 345 of 4,948 (met 103 of 1,096, 9.4%; not met 44
of 556, 7.9%; gap 0.015, passes); small 209 of 1,180 (gap 0.018), big 136 of 3,768 (gap 0.022);
phase 1 or none 24 of 3,443; by NCT 31, by drug 338.
- **Sheet 4** (50 rows, seed 20261220, phase 2 or later, sheets 2 and 3 excluded; 36 small, 14 big,
  16 with an acronym): the owner asked the assistant to judge it and accepted its reading in advance.
  Read from each document's opening in the corpus beside the trial's title, acronym, conditions, phase
  and drugs, with same-company documents nearby; four registry facts checked by web search (rows 3,
  12, 26, 39). The trial links in the sheet could not be opened: the fetch tool refused them
  (PERMISSIONS_ERROR, links only from a message or a search result), against the owner's note.
- **36 right, 14 wrong: precision 72% [58%, 83%], NOT GOOD** (the rule allows 5). With an acronym 11
  of 16, without 25 of 34; small 26 of 36, big 10 of 14. Across the cycles: 64% (v17), 78% (v18), 72%
  (v19), each on a fresh 50; no gain since v18 beyond sampling noise.
- **The wrong 14:** (a) the same drug's other trial at the same company, 7: rows 1 (OSMO, not the
  safety-syringe study), 20 (AGAVE-201, not the phase 1/2), 24 (the phase 2, not its extension), 25
  (notalgia paresthetica, not cholestatic pruritus: one word of two sufficed, D-163's allowance), 33
  (GEMINI, not EVOLVE, named in the title), 36 (CAHtalyst adult, not pediatric, named in the title),
  39 (Study 501, not 502: the registrations share title, condition and drug; only the sponsor's study
  id differs); (b) not a result, 4: rows 11 (last patient visit), 19 (year-end update, results "on
  track"), 30 (an emergency use authorisation), 46 (data to be released in two days); (c) the right
  trial, the wrong document, 3: rows 27 (a deck six months after a topline not in the corpus), 32
  (updated data at a congress), 35 (blinded pooled data a month before the topline, which is in the
  corpus). All five acronym errors are (b) or (c).
- **Counted right, judgement calls:** row 21 (an interim week-8 topline; the week-16 primary came
  later), 17 (a congress release; the abstract may have been public days earlier), 26 (an early-stop
  notice came a month before the topline).
- **Day 0, beside the question:** 3 of the 36 right documents were filed 3 to 6 days after the release
  they carry (rows 3, 4, 37: a 6-K filed late, a release first filed with quarterly results, an 8-K on
  its fourth business day). D-159 fixed day 0 as the filing date, so D-154's -1 to +1 window would
  miss those reactions. Not sized on the population (a sandbox count gives no figure).
- Kept as `docs/market_reaction/handcheck_4_assistant.csv`. No further matcher cycle (D-163). The
  owner decides whether the precision is accepted as dilution; the assistant recommended accepting it
  as a logged override for a report-only reading, with the attenuation stated, a second look on the
  107 hand-verified pairs of sheets 2 to 4, and day 0 taken from the release's own date where the
  document gives an earlier one, all fixed before any price is read.

**D-164 (2026-12-18, owner; after D-163 RESULT) The precision is accepted as dilution; steps 3 and 4
go ahead under three conditions.** The owner: "i agree, this is all just to justify the historical value
of the model's market predictions, its better to have the investor news be accurate than any signal
exist (false positives are worse here than false negatives) ... these trial results are really only
being used for their dates so we can see buying before/after. remember the core mission here, the model
isnt using this data to predict whether its a success or not".
- **An override of D-154's 10% rule for step 2's hand-check, logged as made after the result** (the
  second, after D-159's re-basing). Report-only, as D-154. Read: a wrong pair mostly pulls the reading
  toward zero (a false negative); the one route to a false positive is a sibling trial's news, so the
  conditions below guard that side.
- **Conditions, fixed in step 3's build before any price is read:** (1) the reading states the
  attenuation (about 28% wrong pairs on sheet 4); (2) a second look on the 107 hand-verified pairs of
  sheets 2 to 4, and an edge is claimed only if both looks agree in sign; (3) day 0 is the release's
  own date where the document gives one earlier than the filing, else the filing date.
- **Unchanged (D-154 (d), D-118):** announcements give only the day; labels are read only for step 4's
  validity check; the prediction is the registration-only model's.

**D-165 (2026-12-18, owner; rules fixed before any price is read) Steps 3 and 4 built, with D-164's
conditions and three legs; guidance timing next.** The owner asked when readouts are known in real
life and whether a trade could be timed as one would be ("the purchasing pattern should be similar to
what the best move would be in real life"), chose "Go now with the three legs (fixed offsets); guidance
timing built next", then: "do what you proposed and step 3 and 4 with it built in. take your time, i can
give diagnostic runs as well especially of the data. i want progress and i want it truly measured. i
think those compilation sites would be very useful, but im sure theres a free version out there
somewhere of the catalyst calendars".
- **Day 0 (D-164 (3)):** the earliest date the document's opening states 1 to 14 days before the
  filing in a dateline-like context (a newswire dateline, "On <date>, the Company announced", "press
  release dated <date>", "Issued: <date>", an 8-K cover's period of report); else the filing date; a
  weekend or holiday moves to the next trading day. Rehearsed on documents only: sheet 4's rows 3, 4
  and 37 move to their release dates; row 14's balance-sheet date does not move anything.
- **The legs (D-165), in XBI trading days, close to close, abnormal return against XBI:** run-up (-60
  to -2), announcement (-2 to +1: D-154's days -1 to +1), after (+1 to +20); hold-through (-60 to +20)
  printed with no verdict; the S&P 500 beside on the announcement leg. Fixed offsets assume the date
  was roughly known (roughly true for small biotechs; slightly optimistic); guidance timing comes next.
- **Step 3, prices:** Yahoo's daily chart (adjusted closes), one request per symbol for 2015-01-01 to
  2026-12-15, at most one a second, each response cached in `data\market\prices\` and pinned by
  SHA-256 (`prices.manifest.jsonl`); XBI and the S&P 500 checked first. Excluded and printed: a symbol
  Yahoo holds no data for; a parent-table symbol whose Yahoo company shares no distinctive word with
  our row (a reused symbol); anything not a USD equity; D-154's split check. **The rule (D-154,
  unchanged):** NOT GOOD if over 10% of v19's phase 2 or later events lack days -1 to +1; step 4 then
  does not run. Expected beforehand: Yahoo drops many delisted and acquired companies (D-156), so the
  rule may fail; the run lists every symbol lost by events, to choose a second source on evidence.
- **Step 4, the reading:** the registration-only endpoint met model refitted on the training side with
  the served attempt's family and candidate (`metrics.json`); it must reproduce that file's
  registration-only Brier and AUROC within 0.001, else the run stops. (a) D-154's validity check on the
  announcement leg (met minus not met, company-clustered interval wholly above 0, else stop). (b) Per
  leg: Spearman and the top-minus-bottom quarter gap with company-clustered intervals; the verdict on
  the quarter gap at 98.3% (95% shared among three legs: the owner's false-positive preference): NOT
  PRICED if wholly above 0; PRICED if below the no-pricing benchmark (the quarters' predicted gap
  times the leg's met-minus-not-met); else INCONCLUSIVE. An edge is claimed for a leg only if it is
  NOT PRICED, the phase-rate control shows no slope, and the 107 hand-verified pairs
  (`docs/market_reaction/verified_pairs.csv`) agree in sign on both statistics. Combined, phase 2 or
  later decides; small and big apart; phase 3 beside; phase 1 apart; OTC ADR has no events (D-159).
- **Expected (the assistant's view):** (a) passes if the days are real; most legs INCONCLUSIVE at this
  size; if anything, the run-up leg is where information the market already holds would show.
- **Built:** `services/market_prices.py`, `services/market_reading.py` (19 tests; ten planted
  breakages caught, after two tests were strengthened), `audit/fetch_prices.py`,
  `audit/read_market_reaction.py`, `scripts/run_market_reading.ps1`. Smoke on fabricated, real-shaped
  files: step 3's rule failing (exit 3), (a) failing, the reproduction check failing, each stopping
  as written; a stand-in for Yahoo (a 429 waited out, a no-data answer cached, an error page refused
  and never cached, a dropped connection waited out); identical output across hash seeds.
- **Catalyst calendars (researched for the guidance step):** free ones exist (Benzinga's FDA calendar
  with estimated readout dates and a historical tab; RTTNews' 30-day list; Fintel's; community
  scrapers built from the registry and 8-Ks). Their history shows the final date, not what was
  expected then: a look-ahead in a backtest. The as-of sources are the companies' own dated guidance
  (in the corpus's cached full texts) and archived snapshots of a free calendar (the Internet
  Archive; coverage and terms to check); for the forward test, a free calendar saved daily is as-of
  by construction.
