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
  features, nothing else; an AI may label training data, never run day to day (D-167).
- **Trading first (D-176, the owner, 2026-12-20):** the next goal is a measured edge over the
  MARKET, not only over base rates; the registration-only endpoint met model is FROZEN feature-wise
  for that test, and design advice is unaffected by it. Later, a public website that tracks the
  frozen predictions, the running success rate and the strategy's gain against XBI (D-179, PARKED
  until the trading question is answered). Free sources only; false positives are worse than misses.
- **The trading answer (2026-12-24, D-199 to D-214):** the model forecasts trial outcomes well but its score is no trade; the edge
  found is R5, a financing-mechanics short (section 2), kept running but not the owner's chosen edge (D-216).
- **Next (D-216):** Goal A, signals that things are going awry (8-K items, going-concern language, insider sales, short volume),
  as trades and as forecast updates; Goal B, the website updated daily with each listed trial's chance of success (archive 38).

## 2. Where things stand (figures from runs on the owner's machine; archive §4)

### The market edge, settled (D-199 to D-214, 2026-12-23 and 2026-12-24; full entries in archives 25 to 34)
- **What failed** (the numbers in section 3 and the archives): the frozen model's score as a trade, four designs (D-199 +1.4
  points a readout, inside luck; D-205 -1.6; D-207 nine monthly looks, all negative): the market prices what is public at
  registration. Registry changes (D-208: 13 kinds, none beyond the headline luck line; the registry FOLLOWS the topline by a
  median 11 days). Filing events but one: offerings move overnight (a day late +0.2%), shelves, priced deals, pre-readout
  offerings, specialist stakes, late filings, and all of them combined (D-209: -1.7% a trade after costs). Lockups, repeat
  issuers (D-210 RESULT). Beta-scaled and micro-cap hedges (D-212 RESULT: R5's betas are below 1; its risk is single-stock).
- **What works: R5** (D-210): SHORT an original S-1 or F-1 filed by a company in the universe as it stood that day (a mapped
  phase 2+ trial completed between 2017 and the filing), at the close of the first trading day after the EDGAR filing date,
  only if its prior 20-day return less XBI is above -12.68%; hedge long XBI of equal value; cover after 60 trading days.
  Discovery 2017-21: +14.8% a trade (72). CONFIRMED once on 2022-25: 98 trades, +16.3% after 1% and 50% borrow [+6.8%,
  +25.0%], family p 0.012; and in 2026: 17 trades, +24.2%, p 0.012. 2009-16: not judgeable within the universe (18 trades;
  at most 41 possible, D-211 and D-212 RESULT). The mechanism: price pressure while a small company markets a dilutive
  offering. Information edges failed; a mechanics edge survived.
- **On real fees** (D-213 RESULT; IBKR's history is a FRACTION, x 100): median entry fee 26% a year, 30% of signals over 100%.
  With the 100% cap: +15.9% a trade (59; [+4.1%, +26.5%]), about the same each year; without it +8.6% [-1.3%, +17.5%]. The
  cap is part of trading R5. Shares to lend have no history: the live archive tests availability.
- **Risk and size:** single-stock squeezes (3 of 98 trades lost over 100%); size is the lever: equity / 10 a position, at
  most 10% of the 20-day median dollar volume, none under $2,000. A book near $100,000 made about +17% a year in 2022-25 at
  50% borrow (Sharpe 0.69, worst drawdown -29%); at $1,000,000 the caps bind (about +1%). Short-sale gains are generally
  taxed as short-term. **Beside the index** (D-214 RESULT, 2024-26 on real fees): R5 at $100,000 +24.7% a year (Sharpe 1.03,
  worst drawdown -23%) against SPY +14.8% (0.94, -19%); daily correlation -0.04; 80% SPY + 20% R5 +17.6% (1.26, -14%). A
  complement to an index fund, not a replacement; a description over years that overlap the confirmation, not a new test.
- **Ruin** (D-215): the XBI hedge covers the sector, not a single stock's squeeze. Stressed with squeezes worse than any seen,
  a tenth a position risks ruin (12% of paths with one 10x squeeze in 100 trades); a twentieth to a thirtieth makes it
  remote. Size a twentieth to a thirtieth of the R5 money a position, R5 a slice of the whole. The squeeze filter (skip a
  readout likely in the hold) was NOT ADOPTED (D-215 RESULT): its 2017-21 pattern reversed on 2022-26, where the skipped
  trades were R5's best; readout timing does not predict R5's squeezes, so sizing is the defence.
- **Live** (`scripts\run_monitor.ps1 -Contact <email>`, each trading day): EDGAR's feed and daily indexes into
  `data\live\signals_log.csv` (append-only, first-seen times; the backtest's 7-day rule over shelf filings; MISSED when seen
  late); R5's checks and size (`sizing_log.csv`); IBKR's public short-stock file kept daily (`data\live\borrow`,
  `borrow_log.csv`; executable: the shares there and a fee of at most 100%); the frozen trial forecasts reading out within
  six months (`predictions_upcoming.csv`); the page `site\index.html` (every signal as first seen, results from closes, the
  forecasts with the freeze's SHA-256, labelled outcome forecasts, not trading signals). Selling access: ask a securities lawyer.
- **Traps met** (section 8): placebo days inherit an endogenous event's run-up; a filing date's close can precede the move; a
  universe chosen by a later outcome empties its own future; an unadjusted split moves both price series; the live rule must
  repeat the backtest's dedupe; a test is sized before it runs; a new source's units are checked against a known reference.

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
  happens (2026-12-20: measured in part; see "Against the market" below). Published models with
  higher AUROCs mostly use the trial's own outcome, status and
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

**Against the market, as of 2026-12-21 (D-182 to D-188; archives 14 to 16).** On clean links (350 of 416 events
under $10 billion verified correct) the readout jump is +46.0, one-sided 95% lower bound +36.5 (D-182 RESULT):
S11 needs about 591 correct events at best, 936 realistic, four times either at half priced. Rolling-origin
models for 2009 to 2016 separate nearly as well as the frozen one (worth 0.88 per event, D-186 RESULT), and the
2009 to 2016 funnel reaches as many trials with no outcome bias (D-187 RESULT): in hand about 450 (350 plus about
100 unknown-size), history projected to add about 165 to 220 at worth, so the best case is within reach and the
realistic case needs a stronger model (the readout-time model). A pass would show an edge above zero; its size
would be known only to within about 80% (D-186). The backtest RAN (D-199 RESULT): S11 +1.4 points, one-sided lower bound -8.4,
621 trades: NOT SHOWN; the best case's ceiling (+13.9) lies about two standard errors above the estimate (exploratory).

**Against the market: what the 2026-12-20 conversation established (D-176 to D-181; archives 12, 13).**
- **Proven:** the model predicts outcomes on trials it never saw (above); readouts move the stocks of
  companies under $10 billion: met minus missed +38.9 points [+22.1, +58.6] in days -2 to +1 against
  XBI (D-180 RESULT, 416 events); companies over $10 billion do not move (+0.2 [-2.9, +3.9]).
- **Not yet shown:** whether the market already knows what the model knows. The ceiling (the edge a
  market ignoring the model would leave) is about 12 points per long-short pair for the rank split S11
  on companies under $10 billion; a readout window spreads about 55 points; so the test needs
  hundreds of correctly dated events. Counted in EVENTS, not years (D-181): about 310 correct events
  for the best case one-sided, against about 270 in hand (416 at 65% right) ONCE THE WRONG LINKS ARE
  REMOVED; while they stay in, the 416 are worth about 176 clean events (416 x 0.65 squared; D-182,
  which verifies every link to remove them). Within reach of a
  backtest with rolling-origin predictions before 2017 and better recall; out of reach of any free
  backtest if the market already prices half (about 1,200 needed): then only a stronger model shows it.
- **Built and on the owner's machine:** the forward freeze as of 2026-10-01 (`20261220_1714_forward`:
  42,221 predictions, 20,486 genuinely forward once stale records are dropped, hashed with every input);
  prices with volume for the small-sponsor universe and all 848 events; SEC company facts for 273
  companies (`data\market\companyfacts`); the trade engine (`services/market_trading.py`), the sizing
  (`audit/size_trading.py`) and the size bands (`services/market_size.py`).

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
- The trial-level announcement reading as a decision instrument (D-176): a Spearman of returns on the
  odds is positive even when the market prices them exactly; its quarter gap rested on a few moves.
- Holds of six months or more, and buying when the trial is posted (D-178 RESULT): the noise of a long
  hold swamps any edge (six months 30 to 237 years; posting entry hundreds).
- Companies over $10 billion as trades (D-180 RESULT): a readout does not move them.
- The binary 0.5 call as a split (D-178 RESULT): the worst of the twelve; it discards the model's confidence.
- The frozen model's registration-time score as a market trade (D-199, D-205, D-207: NOT SHOWN four ways).
- Registry-change events as trades (D-208 RESULT): none beyond the luck line; the registry lags the topline.
- Offerings entered after their filing day, shelves, priced deals, pre-readout offerings, specialist stakes, late-filing
  notices, and their combinations (D-208 RESULT, D-209); lockup expiries and repeat issuers (D-210 RESULT).
- Beta-scaled and micro-cap hedges for R5 (D-212 RESULT); a 2009-16 test of R5 within its universe (unpowerable, D-212 RESULT).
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
- **Trading test (D-176, D-177):** the registration-only endpoint met model FROZEN; ten strategies (five
  retail, five institutional) entering after primary completion and holding through the readout; a verdict
  only where sizing passes, chosen on entries before 2022, confirmed once at 97.5% on entries from 2022.
- **Trading test (D-181):** one rule fixed before any price is read: S11 (every trade, long above the
  median of the prediction minus the phase rate, short below, weighted by rank) on companies under $10
  billion at the readout, days -2 to +1 against XBI; one-sided at 95%; the luck line beside; ceilings
  against a market that knows the phase rate (D-178 RESULT); spreads measured on real readout windows,
  never assumed (D-179); no return ever grouped by a prediction before the rule is fixed.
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
sections and `config.yaml` describe the parked publishing setup and Gen-1, and are stale. The AACT slice folders (`data\aact_slices`,
`data\aact_slices_monthly`) are not yet declared in `data_sources.json` (D-206, D-208).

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

**Done from D-143 to D-180 (2026-12-14 to 2026-12-20; the next steps are below).** (0) DONE 2026-12-14: the first
re-test ran; the adjustment is NOT adopted, failing only part (a), narrowly (D-145 RESULT); (1) DONE 2026-12-14: genetic support's step 3 RAN, NOT adopted
(D-143 RESULT: inside noise on the served split, as expected); (2) D-144 SIGNED as written
(D-146); 2b and 2a RAN 2026-12-15 (D-147 RESULT): G7 and SP go on to 2d, GD and SF are not
good; 2d RAN (D-148 RESULT): NOTHING adopted, D-144 CLOSED with its late test unread; open: what
D-149 and D-150 RAN: D-144 CLOSED, no genetic or sponsor feature helps
newer trials; kept for later: the GWAS credible sets (a later boundary) and the SEC form
indexes; the financial data sets dropped (5.32 GB, confirmed); the December check RAN (D-151,
D-152: indicative, the edge holds on 154 new results; repeat monthly from mid-January);
the market reaction work from D-153 to D-180 is summarised in §2 ("Against the market") and §9,
in full in archives 6 to 13.

**NEXT CONVERSATION STARTS HERE: two goals (D-216, archive 38). R5 keeps running; it is not the edge the owner wants.**
1. GOAL B, the daily website: score trials registered or changed after the 2026-10-01 freeze with the same frozen model (digest
   checked), append each forecast once with its first-seen time, grade outcomes as they arrive (D-151's machinery), a scorecard
   and calibration chart, R5 as a separate section; a scheduled task runs monitor, scorer and page, then publishes (GitHub Pages
   or Netlify: ask). Build first: it uses what exists (the freeze, `audit\upcoming_predictions.py`, `audit\publish_signals.py`).
2. GOAL A, "things going awry": 8-K items 5.02 (officer departures, CMO/CSO), 3.01, 4.01, 2.05, 2.06; going-concern language;
   Form 4 insider sales before readouts; FINRA short volume. Size first; explore 2017-21; rules logged; confirm once on 2022-25;
   as trades (hedged, day after public, real fees) and as forecast updates (beyond the frozen score, on outcome labels).
3. Keep `scripts\run_monitor.ps1` running each trading day (R5's live record: fees, shares to lend). Open: the live universe is
   the 2026 mapping (Goal A needs an as-of universe); `data\live`, `data\sec\reg_heads` are not in data_sources.json.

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
- **Size before building, in the unit that decides (D-181):** before any test is built, work out from
  figures already printed what it could show: for a backtest, the events needed against the events in
  hand (not years); for a forward test, the years at the real pace. Use MEASURED noise (the real
  readout windows), never an idealised one. Say what each possible outcome would change; a test every
  outcome of which leaves the plan unchanged is not built (D-177 RESULT).
- **Realistic, not defeatist (the owner, 2026-12-20):** lead with what can be done and the strongest
  feasible design; give the best case and the realistic case side by side, and the one or two things
  that would move the answer; when a route fails, say what would make it work before closing it.
- **Planted breakages restore in a `finally`** (D-177): a check that edits a module must put it back
  however it ends.
- **Explaining:** plainly; own mistakes in the reply and in §8.

## 8. Lessons (the newest; older ones in the archive: §8 and the per-revision lists)

- A smoke must stub EVERY real input, not only the model: D-204's first smoke read the real rolling-origin predictions and printed
  a real beside-row in the sandbox. And read a verdict to its end before labelling: the scan corrected six of 265 (D-204 RESULT).
- Read a deliverable's consumer before producing it: D-200 scoped the labels after D-199 built the driver that reads them, and
  the blank out-of-scope queues would have stopped the run unread (D-201, found before labelling).
- A check whose positive control fails has tested nothing, whatever its other rows say: D-196's reader marked 1 of 5
  planted wrong-trial rows; plant the controls, and read them first.
- A source refusing a request is not an answer about the item: treat it as a stop, never as "missing" (D-197).
- A stage that skips what another file holds must be checked against what the NEXT stage reads: the history any-filer
  search skipped documents held in the 2017 to 2025 corpus, which the history assignment never reads (about 57 hit
  documents on 103 trials; D-192 reads them).
- A rule that keeps one candidate per trial (the earliest release) loses the trial when that one is wrong; verify the
  queue in order instead (53 of 109 rejected events had an unlabelled alternative, D-192).
- Compare like with like when counting events: D-181 set 310 needed in a CLEAN sample against 270
  correct ones inside a sample that also holds 146 wrong ones, which add scatter and no jump; in hand
  is about 176 clean-equivalent until the wrong ones are removed (D-182). Say which sample a count is.
- A snapshot named `*_start` is a conversation's BASE, not its end (D-139's naming): the gate's count
  against the opener's (1608 against 1631) caught it before anything was read (D-182).
- Count a backtest's need in events, not years: "20 years at today's pace" read as hopeless while the
  same arithmetic in events (about 310 correct ones against about 270 in hand) is within reach (D-181).
- Measure the noise, never assume its shape: a readout jump of fixed size gave a 27-point spread where
  the real readout windows spread 95 for small sponsors (D-179). Heavy tails decide these tests.
- A ceiling must be measured against what the market surely knows: splits on the raw prediction gain
  from the phase, which any market prices (D-178 RESULT); measure against the phase rate.
- A freeze's eligibility must refuse stale records: half the "still to come" carried an anticipated
  date already past, most of them status UNKNOWN (D-178 RESULT).
- Placebos that avoid EVERY event of a company are cleaner than random days, so any event near another looks like an edge:
  D-208's smoke flagged an unplanted kind at t 3.7 beside a planted one. Block only the same kind; test overlap with an
  isolated subset (D-208).
- Among some 170 overlapping cells a |t| of 3.7 is luck about 8% of the time, and pure noise raised 1 to 5 per-cell flags a run:
  choose rules on the family luck line, never on a cell's own interval (D-208).
- A column missing from early slices may exist under an older name: read the archive's header before calling the data absent
  (`last_changed_date`, D-208). And check an opener's "never tested" against the ledger: D-207's V1 had traded slips over the
  whole confirmation period.
- Placebo days near an endogenous event inherit its cause: financings follow run-ups, so placebos within weeks sit in the run-up.
  Judge the hedged trade, not the placebo-relative figure (D-208 RESULT).
- A filing date's close can come before the news's move (offerings priced overnight): enter the day after (D-208 RESULT).
- A universe chosen by a later outcome (completion by 2025, known in 2026) empties its own future and keeps only what resolved:
  define membership as of each day (D-208 RESULT).
- Planted-breakage runs must not write bytecode: a same-size edit restored in the same second ran stale (D-209).
- A liquidity FILTER can remove the effect it is meant to make tradable; size positions by volume instead (D-209, D-210).
- An unadjusted reverse split moves the adjusted and actual closes together, so a ratio check cannot see it: check one-day
  jumps and a second vendor (D-211).
- A live rule must repeat the backtest's event rule exactly, its dedupe included (D-208 kept one shelf-kind filing in 7 days)
  (D-211). A backfilled signal is a missed trade, never a late one (D-211).
- Size a test from its counts BEFORE it runs, and gate it in the code: D-211's history test ran on 18 trades (D-212).
- Check a new source's UNITS against a known reference before any verdict rests on it: IB's fee history is a fraction, its
  public file a percent, and the first borrow verdict read one as the other (D-213 RESULT).
- A pattern clear in discovery can reverse on new data: the squeeze filter's skipped trades went from R5's weakest (2017-21)
  to its best (2022-25). Decide once, on data the rule never saw (D-215 RESULT).
- Older lessons (from "A strong predictor of outcomes is a weak trade" on): archive 27, verbatim.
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

- **D-163 RESULT** v19 matched 345 of 4,948 phase 2 or later trials (gap 0.015); sheet 4, the
  assistant's calls: 36 of 50 right (72%): NOT GOOD; archive 8 made.
- **D-164** The owner accepts 72% as dilution (report-only), with three conditions: attenuation stated,
  the 107 hand-verified pairs must agree in sign, day 0 from the release's own date.
- **D-165** Steps 3 and 4 built: Yahoo prices, three legs (run-up, announcement, after) against XBI,
  verdicts at 98.3%, the registration-only model refitted and checked against its logged score.
- **D-165 RESULT** Step 3 NOT GOOD on coverage, 44 of 345 (12.8%): delisted and renamed stocks.
- **D-166** A rename (OCUP as IRD) and free second sources (Tiingo, Stooq), each checked on controls.
- **D-166 RESULT** Coverage 2.6% lacking (Tiingo priced 12 of 13); the model reproduced; (a) passes at
  +29.4 points; every leg INCONCLUSIVE on 336 events (roughly 1,400 to 4,000 needed).

Full entries of D-163 RESULT to D-166 RESULT verbatim in `docs/Handoff_archive_9.md`. Archive 9 SHA-256: 9a5a011064fea306a221e36b206445ec86c2755b45454aec7372214c26d0faa2

- **D-167** The linking rethink: the widened population (outcome unseen by the model), a document-first
  diagnostic, an AI only for training labels (free, no API); resumable runner, optional gate skip.
- **D-167 RESULT** 1,870 readout-looking releases; the recall sheet: 9 of 50 trials' readouts in the
  corpus, 13 more elsewhere; recall, not linking, is the larger loss; both sheets labelled.
- **D-168** The overnight any-filer search (NCT number, study codes, drug codes across every filer)
  and the web archive probe.
- **D-168 RESULT** The search's recall broken by SEC's forms filter (6 of 266); the archive mostly 503.
- **D-168 RESULT 2** v6 (no forms filter, controls first): 20 of 20 controls; hits on 3,797 trials.

Full entries of D-167 to D-168 RESULT 2 verbatim in `docs/Handoff_archive_10.md`. Archive 10 SHA-256: 537d9c90f547e6eed6c15a23144f314b46ba6a836ecaed9fa976968423c978a5

- **D-169** The scorer (logistic, fitted locally on hand labels) and the assignment; threshold by 90%
  out-of-fold precision; each trial's earliest release.
- **D-169 RESULT** 333 events at 0.80; measured precision 85% (51 of 60); recall low.
- **D-170** Steps 3 and 4 on those events; the owner: an NCT number is not needed if the readout is real.
- **D-170 RESULT** INCONCLUSIVE on every leg; the direction positive (announcement gap +10.7 against +11.6).
- **D-171** The news and release sites probe (ten sites, sitemaps, robots.txt honoured).
- **D-171 RESULT** BioSpace is the path (open, complete, dated); five sites refuse; the match was too loose.
- **D-172** BioSpace readout releases (strict slugs, one sponsor, in a trial window), then the scorer again.
- **D-172 RESULT** 2,697 BioSpace releases; the rule's threshold jumped to 0.90 (171 events): a cliff.
- **D-173** The trade printed at every threshold; the owner's threshold by `-Threshold`.
- **D-173 RESULT** 848 events at 0.50 at 65% measured precision; 0.80 gives 475 at 81%.

Full entries of D-169 to D-173 RESULT verbatim in `docs/Handoff_archive_11.md`. Archive 11 SHA-256: db8484a1a441e4bc691734dd6f51e5ef558278d8d50fdb7301511f5d6e2da758

**The 2026-12-20 review conversation** (D-174 to D-178 RESULT; base snapshot `trial_pos_full_20261220.zip`;
gate 1608 GREEN in the sandbox at the start).
- **D-174** The reading on the 0.80 events, fixed beforehand; never run (D-175).
- **D-175** Stop building; review the market plan, its sources and the probes in a new conversation.
- **D-176** The review agreed: the event reading cannot decide (outcome about 4% of the reaction's variance,
  a Spearman not zero under full pricing, a few moves carrying the gap); trading first; the registration-only
  endpoint met model FROZEN; a trading rule in a retail and an institutional version.
- **D-177** Ten strategies, sized, chosen before 2022, confirmed once after (v14).
- **D-177 RESULT** Every strategy fails sizing; nothing above the luck line; the assistant's mistake: built
  a test whose failure the figures on disk foretold.
- **D-178** The forward freeze as of 2026-10-01 and the sizing of twelve splits and five holds (v15).
- **D-178 RESULT** Frozen 42,221 (20,486 genuinely forward; 21,735 stale records let in); only a few days
  around the readout comes near reach; posting entry out; the raw-prediction splits flattered by phase.

Full entries of D-174 to D-178 RESULT verbatim in `docs/Handoff_archive_12.md`. Archive 12 SHA-256: 793ff1f5fcbee340b199d1f226190fcdff84e10146d7b762e18e32f4ee83a7df

**The same conversation, continued** (D-179 to D-181).
- **D-179** A 95% interval is the standard (two-sided then; one-sided from D-181); the goal a public tracking
  website, then PARKED by the owner ("stick to the hard stuff first"); the assistant's third miss (D-178's
  few-days spread assumed a fixed jump: the real readout window spreads 95 points for small sponsors).
- **D-180** Who moves, by company size at the readout (SEC share counts times the actual close; v16).
- **D-180 RESULT** Over $10 billion no move (+0.2 [-2.9, +3.9]); under $10 billion +38.9 [+22.1, +58.6], 46
  events a year found; best case about 20 years at that pace, before the dilution and recall corrections.

Full entries of D-179 to D-180 RESULT verbatim in `docs/Handoff_archive_13.md`. Archive 13 SHA-256: f8d5707ec0cd877e3932abd836f6adcc93ea7ffd3722a53a7c2296240a361553

- **D-181** The backtest counted in events, one-sided 95%: about 310 correct events for the best case
  against about 270 in hand (D-182: 270 only once the wrong links are removed; about 176 clean-equivalent before).
- **D-182** Step 1 by verifying every link: the assistant labels the 598 events under $10 billion or of unknown
  size blind (v18); the owner's blind spot check of 50 (labels stand at 47); the reading's rules fixed first.
- **D-182** (the labels) 446 yes, 152 no; outcomes met 246, missed 70, unclear 130; answers digest committed.
- **D-183** The reading built (v19, `scripts\run_clean_jump.ps1`); run with the spot check or a logged waiver.

Full entries of D-181 to D-183 verbatim in `docs/Handoff_archive_14.md`. Archive 14 SHA-256: 1ad5196f33ba113f4b5fd3cb25bad1ecc76942efa4f87e8123af7f9501f8fee7

- **D-183** (RESULT) The first spot check NOT ACCEPTED: 38 of 50 (47 needed); the assistant's yes held 34 of 35.
- **D-184** The 50 checked rows teach the rules (trial identity unchanged; "first" loosened; ongoing trials; the
  owner's outcome convention); all 598 relabelled (489 yes, 109 no); a fresh blind 50: 39 blind.
- **D-185** The owner defers on all 17 disagreements: 50 of 50 final; the labels stand (identity screens: no change).
- **D-182** (RESULT) Clean jump +46.0 [one-sided lower +36.5]; 350 of 416 links correct; S11 needs 591 correct
  events at best, 936 realistic (four times at half priced); in hand 350, about 450 with the unknown sizes.

Full entries of D-183 RESULT to D-185 and D-182 RESULT verbatim in `docs/Handoff_archive_15.md`. Archive 15 SHA-256: a74b689ea44715795d39aa39e50f50f6b39ec719812414c83d923b16e6235494

- **D-186** Step 2's rule and the sizing formula (n = (z_a + z_b)^2 sigma^2 / delta^2, textbook; the variance
  factor and the ceiling are this project's inputs); what a best-case pass would mean (edge above zero, the size
  to within about 80%); built v21.
- **D-186** (RESULT) The 2017 origin IDENTICAL; 2008 not fitted; pooled 2009 to 2016 ratio 0.94 [0.87, 1.02],
  worth 0.88 per event; 70,685 predictions frozen (digest 3b618671...). Corrected: editable fields and track
  records are not in the registration-only model.
- **D-187** Step 3a, the history funnel; the ticker must be the company's AT THE TIME (the owner); the 0.88 is
  0.94 squared, not D-166's 12 of 13.
- **D-187** (RESULT) 49,542 trials; reachable 13,056 (small 862); D-154's rule passes (gap 0.018); projected
  about 187 correct events (current tickers), about 250 dated, against about 160 needed.

Full entries of D-186 to D-187 RESULT verbatim in `docs/Handoff_archive_16.md`. Archive 16 SHA-256: 35366508f399e469f1fd7c01768425fede03d22a3b11c2e4d5a5ff4529c23f60

- **D-188** Step 3(a), the history corpus: the funnel keeps trials with no current ticker (dated at pricing); the
  corpus, the linking diagnostic, the any-filer search and BioSpace 2008 to 2018 write their own files (v23).
- **D-189** One document's server error no longer stops an hours-long run (v24).
- **D-190** One query's server error no longer stops the search (v25).
- **D-191** A resume skips a finished search (v26; the owner: the runner replayed step 4).
- **D-188** (RESULT) The history corpus complete: SEC 4,975 documents, the any-filer search 6,918 (controls 20 of
  20), BioSpace 1,537; 802 trials kept with no current ticker. Next: step 3(b).

Full entries of D-188 to D-191 and D-188 RESULT verbatim in `docs/Handoff_archive_17.md`. Archive 17 SHA-256: 4dbc8ce6e966b96a18d654803620b329ea2944bc894c8caa9764b7eac43cdd73

**The 2026-12-22 conversation** (D-192 on; base snapshot `trial_pos_full_20261222.zip`; gate 1667 GREEN at the start).
- **D-192** Step 3(b) and 3(c): D-173's fit reproduced, then history scored at 0.30 (lean rule), every assigned release
  queued in filing order (the event is the earliest yes), the hit documents held only in the 2017 to 2025 corpus read,
  and a 2017 to 2025 extension (no D-184 yes); built v28.
- **D-193** Rules for 3(d) (three-way ticker agreement; replaced by D-197), 3(e) (dollar volume, cut per era, 10% out of
  fold) and step 4 (correct events against 591 and 936; the backtest built only if the best case is met).
- **D-194** The training-side importance report (two looks, permutation by group and feature); built v28.
- **D-195** PROPOSED: the readout-time model must lift separation from 30.4 to about 35 to 37.5 points.

Full entries of D-192 to D-195 verbatim in `docs/Handoff_archive_18.md`. Archive 18 SHA-256: fd2b3232936b87927b021092c7ebe2571dc30a9612cabbbf5f91b60b032fa946

- **D-192** (RESULT) D-173 reproduced exactly; history at 0.30: 557 events, 501 of phase 2 or later (small 254,
  big 247), lean +0.031; sheets 848 rows (501 trials) and 329 (226 trials); 63.7% of releases state their ticker.
- **D-194** (RESULT) The separation sits in design (+21 to +27 of 28 to 31 points), disease +5 to +6; eligibility
  text and drug history about 0; the frozen model untouched (discarded refits of its recipe).
- **D-196** The identity check's control failed (1 of 5); the owner: D-184/D-185's check is the audit for every
  label under D-184's rules, history included; no further check.
- **D-197** 3(d) and 3(e): SEC's dated name, symbol candidates, the price record must agree; sizes by share count,
  else the dollar-volume cut per era; only trials with a priced release under $10 billion are labelled (v29).
- **D-198** Tiingo: 50 an hour, 1,000 a day, 500 symbols a month; back to back up to 48 in any hour (v30).

Full entries of D-192 RESULT to D-198 verbatim in `docs/Handoff_archive_19.md`. Archive 19 SHA-256: 0856e86bff8639e6d970784e0ad44da05ea5ce95e2db7ce8f58c1144f7a1b364

- **D-199** Step 5, the backtest: S11 on every verified, priced readout under $10 billion; the gate (2017 to 2025 plus 0.88 x
  2009 to 2016 against 591) before any return; scores ranked within era; EDGE if the one-sided 95% lower bound is above 0.
- **D-197** (RESULT) 922 of 1,177 releases priced (78.3%), no lean; 2017 to 2025's cut used (80 of 139 under), 2009 to 2016's not.
- **D-200** The labelling scope (a release priced and sized under $10 billion: 168 history, 166 extension trials) and the lever
  if the gate is short (cover-page share counts for the 121 history trials of unknown size).

Full entries of D-199, D-197 RESULT and D-200 verbatim in `docs/Handoff_archive_20.md`. Archive 20 SHA-256: 91477b0b9e0a3337f4405a85fa4c159cf5dcd273b9a8fa1636aa4458d17db21a

- **D-200** (RESULT) Step 3(c) labelled from the sheets' text: history 127 of 168 trials with a first main-result release,
  extension 67 of 166; committed (`commit_d200.json`) before any price or return was read.
- **D-201** The backtest reads only D-200's scope; it stops unless the scope file equals D-200's rule on `priced_queue.csv`.

Full entries of D-200 RESULT and D-201 (with their session's header) verbatim in `docs/Handoff_archive_21.md`. Archive 21
SHA-256: a3afdf9bde05ad351d227463942d50c6133dfe45ee6942303908bdd793e6b69d

- **D-199** (RESULT) NOT SHOWN: S11 +1.4 points, one-sided lower bound -8.4, 621 trades; after costs -0.6 to -1.0; the best case's
  ceiling (+13.9) about two standard errors above (exploratory). A nine-split screen after it: nothing survives a fair look.
- **D-202** The readout-time route in stages (coverage; a model on outcomes; a market test at 97.5% only past separation 35).
  RESULT: the timing entry CLOSED (470.0 at worth against 591, no price read); the corpus flags are drug-level, listed firms only.

Full entries of D-199 RESULT, the quick screen, D-202 and D-202 RESULT verbatim in `docs/Handoff_archive_22.md`. Archive 22
SHA-256: 4a20abea8656b9cd0ca178dc60eee4ec7bd68ecb2cf246a829a7bcb4e9658872

- **D-203** The route reframed (the owner): (1) the population mismatch, (2) against the run-up, (3) segments, (4) the freeze.

Full entry of D-203 verbatim in `docs/Handoff_archive_23.md`. Archive 23 SHA-256: 95df6cf3dba856cbc213ab68c23d8baa7e2a309c58559454b5ef9d89f4844b68

- **D-204** Part (1)'s rules: forward only (learn before 2017, score the 410 decided 2017-25 trades once); two candidates chosen on
  the training side; ADOPTED if the paired separation gain's one-sided 95% lower bound is above 0 and AUROC does not fall.
- **D-204 RESULT** The 333 history trials labelled (265 yes: met 168, missed 48, unclear 49); 290 training-side outcomes. Built v36.

Full entries of D-204, its labels and its build in `docs/Handoff_archive_24.md`. Archive 24 SHA-256: 55c7c4fd5d291a3282b409834aa478eca580ab532fdafbf8c112bc5f6bbb849c
- **D-204 RESULT (the run)** NOT SCORED; traded outcomes +19.4 / 0.616, not 30.4 / 0.700. Archive 25 SHA-256: 74b598593239349136c2d0522f2b7d5e136d9c8a4ea3ca24c67449273b85f339
- **D-205** Three levers in one probe (v37-v40; archive 26 SHA-256: d91d3d7bf14b6d0d...; full: d91d3d7bf14b6d0db14796555055b7ea48e0b08245cb84e39ab84da84450c2fb)
- **D-205 RESULT** Part A NOT ADOPTED; jump +47.7, give-back -0.8 (part (2) CLOSED); NOT SHOWN (-1.6); S11 +0.3 vs ceiling +10.8.
- **D-206 (v41-v51)** Breadth data: posted +25.3 / 0.686; AACT 35 slices via the API (2021 gaps carried); timing 74-79% within 6 months.
- **D-207 (2026-12-24, the owner: 'add variations'; v52) Breadth trade rules, fixed before any return.** Monthly as-of slice, -3/+6
  months, sponsor then = mapped, S11 x D-180 band jump/spread^2, worst case if vanished, 6-month blocks; PRIMARY 97.5%, V1-V8 99.69%:
  slippage, model+slips, concentration, -1/+3, -6/+12, under $2B, phase 1/2-2, long only. RESULT: all NOT SHOWN (primary -0.65%/mo,
  95% [-1.70, +0.51]); diagnosis: D1 +0.87 (panel sound), readout months -0.10%, other months -0.55% (drift), no size/momentum tilt.
- **D-208 (2026-12-24, v55)** Registry-change and filing events: 13 registry kinds from monthly slices 2017-26 and 5 filing kinds
  from the SEC indexes, several borrowed from other markets (lazy prices, earnings-date delays, late filings, specialist stakes,
  inattention); discovery to 2021 only, own-stock placebos, a family luck line, positive, negative and planted controls; at most 5
  rules to 2022-25 (Holm), then 2026. Built; sandbox smoke only. Full entries of D-205 RESULT to D-207, D-208, the look ledger and
  the older lessons in `docs/Handoff_archive_27.md`. Archive 27 SHA-256: 72aea2d94ef80fafd2c791572c0647f37569dab583eb367db6d95da609e2f491
- **D-208, amended (2026-12-24, the owner: "make the monthly readdout omit the quarterly readings we already have to minimize any
  time read outs. maximize the infrmation we already have")** The monthly fetch COPIES the 31 quarterly slices that date their
  updates (2018-04 on; `--reuse data\aact_slices`) instead of downloading them: about 89 archives fetched, not about 120. The 5
  before 2018-04 date nothing and are fetched. In the 31 months the D-208 columns are carried forward, marked not observed:
  status, completion and sponsor compare record to record; enrolment, results and titles against the last slice that observed
  them, dated by the later update (never early); an edit's size only between two observed slices. Smoke (stand-ins, no figure):
  the same 96 enrolment cuts with and without the reuse; a planted -8% back at +5.8% against +5.9%. Added: a HEADLINE family
  fixed before the run (every kind and window, subset all): its luck line is lower (3.27 against 4.09 in the smoke), the plant
  on 91 events passed it (p 0.012), five null seeds did not (smallest 0.66). Rules for 2022-25 come from the headline family;
  subsets stay exploratory under the full one.
- **D-208 RESULT (2026-12-24, run `20261224_1603_registry_events`)** Registry: nothing in discovery (no headline cell beyond
  3.43; the registry follows the topline by a median 11 days); its universe selects on completions known in 2026 (look-ahead).
  Filings: the strong cells are the placebo artefact and the day after; the S-1/F-1 short survives a day-late entry (+11.5% at
  20 days [+7.6%, +15.6%], 243 events, every year positive; post hoc).
- **D-209 (2026-12-24, v56)** The financing paths as trades under leak rules (day-0 universe, day-after entry, day-0 filters);
  46 variants, a luck line, daily books, a recommendation under criteria fixed in the code; a live EDGAR monitor with an
  append-only ledger. Built; sandbox smoke only. Full entries of D-208 RESULT and D-209 in `docs/Handoff_archive_28.md`.
  Archive 28 SHA-256: 4b2c0546b7cec710a1487825c4ecf944f1449fe10157f660d2b0f3d3ffea0028
- **D-210 (2026-12-24, v57)** The six S-1/F-1 rules logged before 2022-25 (the owner: "yes do them all as long as its
  realistic to use"): holds 20 and 60, cover at pricing, a prior-return floor, an open entry; a book capped at 10% of daily
  dollar volume. One confirmation (Holm over six, the family test beside), then 2026 for what passes. D-210 rules SHA-256:
  a0bcc0619e68d083a37efff99e2c0a8aa36e39c7cb59a1ff8432ae5dc45d953a. Full entry in `docs/Handoff_archive_29.md`. Archive 29 SHA-256: b548fd6a1a9672122cb7d72549be4fd7b750db3f1202b03ba82bdba11edabd57
- **D-210 RESULT (2026-12-24, run `20261224_2025_confirm_financing`)** R5 CONFIRMED on 2022-25 (98 trades, +16.3% after 1% and
  50% borrow [+6.8%, +25.0%], family p 0.012) and in 2026 (17 trades, +24.2%, p 0.012); R1, R2, R6 positive but short of
  Holm; R3 hit by a probable unadjusted split; R4 nothing. Book at $100,000: +17.3% a year at 50% borrow, +1.8% at 100%.
- **D-211 (2026-12-24, v58)** Bugs fixed (unadjusted splits, ruin, the live dedupe equal to the backtest's, missed signals);
  R5 made usable (live sizing, a name check, a sizing log); a page from the logs; the frozen rules pre-registered for 2009-16.
  Full entries of D-210 RESULT and D-211 in `docs/Handoff_archive_30.md`. Archive 30 SHA-256: bdf80245221fb0b8893db1c173b0c602400b0d2d1f9366cec8d44bbf0c1cbffd
- **D-211 RESULT (2026-12-24, run `20261224_2051_history_audit`)** 2009-16: R5 DOES NOT HOLD on 18 trades (-5.7% after costs,
  p 0.038; a test too small to judge, not sized first). The artefact audit leaves R5 standing (+27.4% gross without suspects).
- **D-212 (2026-12-24, v59)** Real borrow fees from IBKR's daily file and an execution guard; three hedges (XBI, beta-scaled,
  XBI plus micro caps) chosen on 2017-21 by a fixed rule, live only if they cut risk on 2022-26; a powered 2009-16 test, gated
  at 50 R5 trades before any return. Full entries of D-211 RESULT and D-212 in `docs/Handoff_archive_31.md`.
  Archive 31 SHA-256: 0a56e2b96f45fc60283276ab9768593d0fbc8ab899679a71aa4a073ce7ed38bd
- **D-212, amended (2026-12-24, v60; the owner: "havent we already acquired everything from tiingo that we would need from
  prior runs")** Largely yes: D-197's and D-206's runs cached series from 2008 (Yahoo and Tiingo, delisted names included),
  and the history test reads them first. Fixed: it took the first cached copy found, so a 2015-on copy could refuse a
  2012 filing; now the copy that covers the filing date wins. Added `-Offline`: prices from the caches only (SEC is still
  read for the prospectus symbols); the run tallies each price's source and says what is missing.
- **D-212 RESULT (2026-12-24, run `20261224_2131_d212`)** H0 (XBI 1:1) stays: no hedge lowered the spread; R5's betas are
  below 1 and its risk is single-stock (size positions). 2009-16 cannot be powered: 20 R5 trades (41 at most), gate held.
- **D-213 (2026-12-24, v61)** R5 on IBKR's historical borrow fees, pre-registered (30 executable trades, mean and interval
  above 0); the page gains the frozen trial forecasts of listed companies reading out within six months, fingerprinted.
  Full entries of D-212 RESULT and D-213 in `docs/Handoff_archive_32.md`. Archive 32 SHA-256: 5a98196c45d3c3acdba740091410826a5738be09deba7000519fbfc13f1314a2
- **D-213 RESULT (2026-12-24, run `20261224_2219_borrow_history`; corrected, v62)** On IBKR's real fees R5 HOLDS: +15.9%
  [+4.1%, +26.5%] on the 59 trades with an entry fee of 100% or less (median fee 26%; 30% of trades over 100%). The run's own
  +29.6% read IB's fractions as percent (fees 100 times too small); the owner's cross-check caught it. Without the fee cap
  R5 nets only +8.6% [-1.3%, +17.5%]: the cap is part of the rule in practice. Full entry in `docs/Handoff_archive_33.md`.
  Archive 33 SHA-256: 4d8558ddb1ad993f7824518e3ed3a1f9dbba58c38678a50d8f219a45d6694640
- **D-214 (2026-12-24, v63)** R5's 2024-26 book on IBKR's real fees beside the S&P 500 and XBI (a description); the handoff
  consolidated: section 2 "The market edge, settled", section 3's failures, section 6's plan; the finished D-181 plan moved
  verbatim. Full entry in `docs/Handoff_archive_34.md`. Archive 34 SHA-256: 514bd92ae099b937e44b9648209a51c11c6ec5835388f894b26e0253da5c1ca4
- **D-214 RESULT (2026-12-24, run `20261224_2304_r5_vs_index`)** 2024-26 on IBKR's fees: R5 at $100,000 +24.7% a year
  (Sharpe 1.03) against SPY +14.8% (0.94) and XBI +20.4% (0.80); correlation with SPY -0.04; 80/20 SPY/R5 +17.6% (1.26,
  worst drawdown -14% against SPY's -19%). A description, not a test. Full entry in `docs/Handoff_archive_35.md`.
  Archive 35 SHA-256: 0ebc3c71fe8d96bdd554dcc6ee2e28e0b8de824fb7c69e6fd5ad4414cdd50256
- **D-215 (2026-12-24, v65)** R5's risk: the hedge covers the sector, not a squeeze. Stress test on the real-fee trades: at a
  tenth a position one 10x squeeze in 100 trades ruins 12% of five-year paths, at a twentieth 0.2%, at a thirtieth none: size a
  twentieth to a thirtieth. A squeeze-risk filter (skip a readout likely in the hold) pre-registered, decided once on 2022-26.
  Full entry in `docs/Handoff_archive_36.md`. Archive 36 SHA-256: f1f3216418b7a3b12e494bc06d4b966951695c79fd8e6188fc9fc368c4a104b1
- **D-215 RESULT (2026-12-24, run `20261224_2328_d215`)** Stress test as in the sandbox: size a twentieth to a thirtieth. The
  squeeze filter NOT ADOPTED: in 2017-21 the skipped trades were weaker (+8.4% against +20.3%), in 2022-25 the best (+32.0%
  against +14.1%); the worst trade (-142%) was kept. Full entry in `docs/Handoff_archive_37.md`. Archive 37 SHA-256: 157f82e85b2b258ee5314c634d16533063275084c26d1499beb262e979a59297
- **D-216 (2026-12-24, v67)** R5 kept running, not the owner's chosen edge. Next: Goal A (things going awry: 8-K items, going
  concern, insider sales, short volume) and Goal B (the website, updated daily, each listed trial's chance of success). Full
  entry in `docs/Handoff_archive_38.md`. Archive 38 SHA-256: a5533aff4bdb9a8515389ff49ea56bfd7f57a62386b63d35c55c0f8c45f97f29
