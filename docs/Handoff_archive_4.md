# Handoff archive 4: the decision log of the 2026-12-10/11/14 session

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-15 (D-147), never edited again;
`docs/Handoff.md` records this file's SHA-256. It holds D-140 to D-146 with every figure,
quote and correction as logged those days (D-144 is the signed research split, refined by
D-147). Search by decision number.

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
