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

**Genetic support (D-138):** market has none: no mechanism source passes D-134's rules
for it without LLM-inferred mechanisms. Endpoint met's is built on ChEMBL-curated ones.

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
**NEXT SESSION STARTS HERE: step 2 for endpoint met, the as-of genetic-support feature**
(D-138 in archive 3; the owner's go, D-139). A trial is SUPPORTED when a tested drug's
MANUAL mechanism target (`open_targets.ALLOWED_CURATIONS`) has germline evidence (the nine
sources pinned in `data\open_targets\26.12\`) for the trial's disease (D-134's MONDO match
and Open Targets' descendants) with an `evidenceDate` before registration. Not good if: a
source's earliest date predates the source (ClinVar before 2012, GWAS before 2005); fewer
than about 100 supported training trials; the supported share swings 0.30 or more across
eras; the training-side gain comes with a shift in mean predictions. Today's-knowledge
support is a printed diagnostic only.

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
