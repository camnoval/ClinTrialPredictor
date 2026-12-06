# Opening brief: trial_pos (ClinTrialPredictor)

I'm attaching `trial_pos_full_20261118.zip`, the complete codebase (no data) as of
`session_20261118_all_v15.zip`, and `docs/Handoff.md`. Read this brief first, then the handoff in
the order given in section 3.

## 1. What the project is for

Predict how clinical trials will turn out, **before they read out**, for two end uses:

1. **Trial-design advice for biotech companies:** which design choices raise a trial's odds.
2. **Trading biotech stocks:** forecast readouts and approvals before the market prices them.

Both predict BEFORE a trial reads out (decision D-118). Nothing may use information that exists
only after readout. The project's aim is a real, measured edge, not a good-looking backtest.

## 2. Where things stand (all figures from runs on my machine; details in the handoff, §4)

| Model | Question | Status | Test skill vs phase rate (BSS) | AUROC |
|---|---|---|---|---|
| Endpoint met | does the pivotal trial meet its primary endpoint? | served | +0.0963 [+0.0784, +0.1135] (recalibrated) | 0.713 |
| Advancement | does the drug reach the next phase? | served | +0.0453 [+0.0319, +0.0594] | 0.671 |
| Market | US approval within 5 years of readout | held (fails the bar) | +0.0242 [-0.0455, +0.0930] (attempt 2) | 0.681 |

- Market's labels were rebuilt with FDA's UNII substance names (D-96 to D-110). A 400-trial
  review puts wrong drug matches at 1.5% [0.4%, 2.5%]; 15 labels are still marked wrong.
- **Ruled out, do not retry without a new reason:**
  - model-setting tuning and calibration (D-113 to D-115: gains did not survive a
    proper-order test);
  - any use of the trial's own result (D-114 to D-118: it leaks or is not available
    pre-readout);
  - the chained forecast (D-117);
  - the orphan-designation feature (D-112).
- **Planned (D-120):** new model framings (survival, TabPFN, hierarchical) and new
  information (genetic support for the target, the drug's earlier results, sponsor track
  record and resources), before the live builds.
- **Approved, waiting (D-118 A, D-119):** a live mode (registration-only models for running
  trials) and a forward test (freeze predictions for trials reading out in 6 to 18 months,
  grade them as results arrive).

## 3. How to start

1. Unzip `trial_pos_full_20261118.zip` into your sandbox and run `python scripts/run_checks.py`.
   **Expected: 1259 passed.** Report any other count before anything else.
   - Your deliveries stay cumulative against THIS snapshot: every changed file since it, at
     repo paths.
   - Keep the snapshot and your latest zip, so a sandbox reset can be rebuilt in one step.
2. Read `docs/Handoff.md` selectively; it is about 7,400 lines and cannot be held whole:
   - §1 (the top summary);
   - §2's newest entries, D-113 to D-119;
   - §6 (limitations) and §7 (the queue);
   - anything older only when a task needs it (search by decision number).
3. Check the date with `date` in your sandbox and use it for new log entries. Do not reuse the
   handoff's last date; that mistake happened twice.

## 4. This session's plan, in order (D-119, D-120)

### Part 1: sanitization and bug fixes

**Propose before you edit:** a prioritized list, what each change touches, its risk, and which
items need my decision. Then work through it. Known items:

1. **Make hygiene checks part of the gate,** so they run on both machines:
   - no undefined names (a `symtable` walk);
   - no Python 3.12-only syntax (my machine runs 3.11+; e.g. same-quote nested f-strings);
   - pytest/stdlib collection parity (already `tests/test_collection_rules.py`).
   These lived as throwaway scripts in your sandbox and were lost when it reset.
2. **Duplicated data loading in the audit scripts.** `edge_sweep.py`, `score_tuned.py`,
   `screen_orphan_market.py`, `size_unii_matches.py`, `diagnose_market_labels.py`,
   `draw_review_sample.py` and `compare_market_labels.py` each reload features, targets,
   fields and served models and re-derive D-81's slices. Factor into one tested service.
   `read_csv` is defined in at least six scripts.
3. **Code from ruled-out experiments:** retire it, or mark it research-only with the
   decision that closed it:
   - `score_tuned.py` (its `TUNED` setting failed; sections 2 to 4 are ruled out by D-118);
   - `edge_sweep.py`;
   - the one-off review helpers (`fill_review_prescreen.py` has hard-coded rows).
4. **Stale constants and captions:**
   - `eligibility.DEFAULT_MARKET_WINDOW_YEARS` is 3, against W=5 (callers pass W
     explicitly);
   - check every printed caption and docstring against the current decisions; one was
     already wrong (D-112).
5. **`drug_names.compact` drops non-ASCII letters** ('tβ4').
6. **PowerShell runners** (`scripts/*.ps1`) have never run in your sandbox (no PowerShell
   there). Review stderr handling under 5.1, `$LASTEXITCODE` after pipes, and output-file
   naming (`_20261001` means the AACT snapshot date, but some names carry session dates).
7. **Scripts smoke-tested only on synthetic data** in your sandbox: list them and add tests
   for their pure parts.
8. **The handoff itself.** Propose a split: a short current `Handoff.md` (goals, models and
   numbers, active decisions, limitations, next steps, how we work) and an unchanged
   `Handoff_archive.md`. Decision numbers keep their IDs. **My approval first.** Old
   timelines (§7 items below "NOW", the rev 8 to 10 sections after §8) belong in the
   archive.
9. **Reproducibility gap:** the UNII files, the orphan table and the Purple Book export are not
   in the pinned Zenodo bundle (`data_registry.BUNDLE`).

### Part 2: D-118 B, market's label fixes in one batch

Size each before fixing (counts of agents and labels moved); the decisions are mine where a
fix is a rule:

1. **The combination rule** (matcher section 5). Today a combination counts as approved only
   when one product contains ALL its moieties. The alternative is ALL its NEW moieties:
   ixabepilone + capecitabine, azilsartan combinations, lenalidomide + dexamethasone,
   durvalumab + tremelimumab. That alternative flipped 25 agents in the last sizing.
2. **Renamed drugs split:** 'iron isomaltoside 1000' and 'ferric derisomaltose' (Monoferric,
   2020-01) are separate UNII records, so they are separate identities.
3. **Jaktinib → momelotinib:** jaktinib has no INN, so L1' misses it.
4. **ReFacto AF / Xyntha** (moroctocog alfa) is undated: its brand is not among the Purple
   Book brand links. Check the proprietary names in my Purple Book file.
5. **Withdrawn approvals missing from our files:** Exubera (2006, withdrawn 2007) and
   Streptase (licensed 15 Oct 1977). Perhaps a small sourced table.
6. **Generic protein names** reach natural-protein records, never approved, instead of the
   approved recombinant products: G-CSF, interleukin-2, thrombopoietin.
7. **Short alias names on existing drugs:** 'SOC' (standard of care) → sodium chlorite. R1
   only covers new identities.
8. **Gralise** (gabapentin ER) lacks 'extended' in its Drugs@FDA form.
9. **UNII data quirks:** LX201 sits on an alkaloid record; the Neoton brand under
   creatinolfosfate; RI-002 under the RespiGam record (it is Asceniv).
10. **Residual unresolved share,** 41% in 2019-21 (a limitation; note any cheap gain).

Then:
- rerun the UNII chain (`scripts\run_market_diagnostics.ps1 -Probes`);
- read the D-101 label probe;
- redraw the review sample (`audit\carry_review_answers.py` carries my previous answers);
- a new market attempt, chosen on the training side and scored once.

### Part 3: raise the edge, with new model framings and new information (D-120)

**The diagnosis (D-120).** Different model types score about the same (logistic within 0.003
Brier of boosting for endpoint met), and tuning gave nothing that survived (D-115). So the
limit is mostly the INFORMATION the models get, and how the question is framed, not the
model's flexibility.

**The method.**
- Everything is run on the training side first (D-113's harness: validation slice, then the
  early slice as a second look).
- Each item states beforehand what would make it not good.
- Each new data source needs: a pinned download (version and hash), an as-of rule (only what
  was public before the trial's registration), and a leakage-registry entry.
- A winner is scored once on the test side.

**Model framings:**

1. **A survival model for market and advancement** (discrete-time hazard, or a boosted
   survival model). Today every trial whose window has not closed is thrown away: most
   readouts from 2019-21 for market. A time-to-event model keeps them as 'not yet, still
   watching' (censored at the AACT snapshot).
   - The gain: more data and more RECENT data, the era drift that has hurt market (D-112).
   - Compare on the same test definition as today (approval within 5 years, windows
     closed), plus a concordance index.
   - Not good if: its gain comes only from the censored trials' base rate, or it is worse
     on closed windows.
2. **TabPFN (v2),** a pretrained model for small tables (up to about 10,000 rows; Hollmann et
   al., Nature 2025), through the sweep harness.
   - It needs `pip install tabpfn` on my machine; your sandbox has no network.
   - Check its CPU run time on our sizes first; it may want a GPU.
   - Not good if: it wins on validation but not on the early slice (the D-115 pattern).
3. **A hierarchical model** that pools across therapeutic areas, sponsors and targets (partial
   pooling, or target encoding with shrinkage), mainly for calibration in small groups.

**New information, all as of the trial's registration date:**

4. **Genetic support for the drug's target in the trial's disease.** Drugs whose target has
   human genetic evidence succeed roughly twice as often (Nelson et al. 2015; Minikel et al.,
   Nature 2024).
   - Sources: DrugCentral's target tables (on disk); Open Targets Platform genetic
     associations (a free download); trial conditions mapped from MeSH to EFO/MONDO (MONDO
     cross-references exist in `audit/sample_mondo_xref.csv` as a start).
   - **As-of trap:** Open Targets is TODAY's science. Count only associations published
     before the registration date (e.g. GWAS Catalog publication dates). Never all of
     today's evidence: that leaks discoveries made after the trial, some because the drug
     worked.
5. **The drug's own earlier trial results.** For each tested drug: its earlier trials whose
   results were SUBMITTED before the focal trial registered (`results_first_submitted_date`
   is in the fields file), as met / not met counts and advancement.
   - Check first what D-69's track-record bundle already holds, and extend it.
   - Not good if: the feature is mostly blank on the training side (results posting
     starts around 2008).
6. **Sponsor track record and resources.**
   - Track record: the sponsor's earlier trials and their outcomes as of registration
     (check what exists).
   - Resources: for public companies, financials as of registration (cash, market value)
     from SEC EDGAR filings, dated by filing date. This needs a sponsor-to-company
     (CIK/ticker) map, which the trading goal needs anyway.
   - Not good if: the map covers too few sponsors to matter, or the gain sits in big
     pharma only.

### Part 4 (after 1 to 3): the live mode and the forward-test freeze, by D-118 A

Built on the strongest models Part 3 produces, so the frozen predictions use them.

## 5. How we work

- **Deliveries.** One cumulative zip at repo paths every time, installed with
  `Expand-Archive -Force` from the repo root. State the expected gate count. Install-test it
  over a clean copy of the original and over my current state before sending.
- **Commands.** ONE combined PowerShell line per run. It starts with
  `Set-Location C:\Users\camer\Documents\Coding\novartis\ClinTrialPredictor`, because a run
  from the parent folder failed once. Long runs go through `scripts\*.ps1` runners, which stop
  at the first failure and print the failing step's output.
- **The gate:** `python scripts\run_checks.py`. It runs pytest on my machine and the stdlib
  runner in yours. Check the gate count of EVERY run I send, not only installs: one run
  silently used an older zip.
- **Figures.** Every figure in the handoff comes from a run on my machine. Sandbox runs are
  smoke tests and give no figures. Verify each figure against my output before writing it,
  and cite the attempt it belongs to (e.g. attempt 3, the served one).
- **Decisions.** Log them the day they are made, dated by your `date`. Ask only when a
  decision has more than one defensible answer and is not in the log; otherwise proceed.
- **Code standards.**
  - Fail closed; tri-state where unknown.
  - Deterministic ordering, checked across hash seeds.
  - No hard-coded reference values in tests; no magic numbers (named constants with
    reasons).
  - Pure logic in services with tests; scripts thin.
  - Python 3.11 compatible.
  - Repo files CRLF (`.gitattributes` text=auto).
- **Measurement.** Iterate freely on the training side. A final model is measured once on
  trials it never saw; the forward test is the definitive measure (D-113). No feature may
  use post-readout information (D-118).
- **Never use a large language model as the PREDICTOR.** It has read which past drugs
  succeeded, so any backtest on past trials is contaminated. It may turn trial text into
  features, but nothing else.
- **Explaining.** Plainly. Say what would make a result not good before reading it. Own
  mistakes in the reply and in the handoff's lessons.

## 6. Environment facts and known traps

- **My machine:** Windows, PowerShell 5.1 or 7, `.venv` active inside conda base, repo at the
  path above.
- **Your sandbox:** Linux, Python 3.12, no network, no pytest, no PowerShell. It can reset
  mid-session; keep the original zip and the latest zip, and rebuild from them.
- **pytest collects every `test*` callable in a test module, imported ones included.** Never
  give a helper a name starting with 'test' (it broke the gate once).
- **Excel rewrites ISO dates on save, and reviewers can edit any cell.** Scorers read only the
  answer columns and the row order.
- **The AACT snapshot is pinned at 2026-10-01; the live database moves.** Never re-pull the
  whole extract silently. The fields file already holds dates such as
  `studies__results_first_submitted_date`.
- **Data folders:**
  - frozen `data\labels`, `data\features`, `data\models` (endpoint met and advancement,
    served);
  - the UNII run `data\labels_unii`, `data\features_unii`, `data\models_unii` (market);
  - `data\UNII_Data_20260804\`, `data\orphan_designations.csv`, `data\purplebook\`.
- **Runners:**
  - `scripts\run_market_diagnostics.ps1 [-Probes] [-SeedCheck]`;
  - `scripts\run_market_attempt2.ps1`;
  - `scripts\run_edge_sweep.ps1`.

## 7. Your first reply

1. The sandbox gate count after rebuilding (expected 1259) and the date you will log under.
2. A short restatement of the goals and the plan, so I can see you have them right.
3. Part 1's prioritized list, with what needs my decision. Do not edit anything until I
   have seen it.
4. A one-paragraph plan for Part 3's order (which framing and which data source first, and
   why), to be confirmed after Parts 1 and 2.
