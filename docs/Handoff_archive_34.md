# Handoff archive 34: the D-181 plan (moved verbatim from section 6) and D-214

Written on 2026-12-24 when the handoff was consolidated (the owner: "then i think its time to update the handoff with everything we
learned"); never edited again; `docs/Handoff.md` records this file's SHA-256. The plan below was finished by D-199 to D-207.

**D-214 (2026-12-24, the owner: "how would this ~16% compare to like the s&p and other etfs? is it better historically to just keep it
in there or is this useful"; then "yes do it, then i think its time to update the handoff with everything we learned"; v63,
`scripts\run_r5_vs_index.ps1`)** A description, not a test: R5 as it would have been traded in 2024-26 (the 2022-25 and 2026 R5
trades with an IBKR fee on the entry day of at most 100%; each day charged that stock's own IBKR fee from D-213's cache;
equity / 10 a position, at most 10% of the 20-day median dollar volume, none under $2,000; an XBI hedge; 1% a round trip;
cash earning nothing), beside SPY (the S&P 500, dividends in) and XBI on the same days: each one's yearly return, volatility,
Sharpe, worst drawdown, each year; the correlation of daily returns; 90/10 and 80/20 SPY/R5 mixes rebalanced daily; at $100,000
and $250,000. The book now takes each trade's own daily fee (fee / 100 x calendar days / 360) and keeps its equity curve.
The same day the handoff was consolidated: section 2 opens with "The market edge, settled", section 3 lists what failed,
section 6 the current plan; this archive holds the plan it replaced.

**The plan moved from section 6 (verbatim):**
**The plan of D-181 (steps 1 to 5 done; 5 NOT SHOWN).** The goal: a fair backtest that can show an edge over the
market if the model has one, then the forward test that confirms it. In order, each step with its
rule fixed and its sizing worked out before it is built:
1. **The jump on clean links:** met minus missed for companies under $10 billion on the scorer's
   pairs at 0.80 or more (81% right) and the 102 hand-checked pairs; it firms up the dilution
   correction (the needed events fall with the square of the jump). D-182 (v18): every link verified
   instead (598 events; the assistant labels, the owner spot-checks 50); the sheet is built and labelled;
   relabelled under D-184 and accepted on the fresh 50 (D-185); DONE: D-182 RESULT, +46.0 (lower +36.5).
2. **Rolling-origin predictions for 2008 to 2016:** the frozen model's features and family, each
   year's trials scored by a model trained only on outcomes known before them (D-167's "thinking
   larger"); reproduce the frozen model exactly at the 2017 origin first, as D-121 did. DONE (D-186
   RESULT): pooled worth 0.88 per event, 2009 to 2016 (2008 not fitted).
3. **The event pipeline for 2009 to 2016:** DONE. (a) the history corpus (D-188 RESULT); (b) the assignment at 0.30
   with queues and the 2017 to 2025 extension (D-192 RESULT); (c) the queue sheets, labelled (D-200 RESULT); (d) dated
   tickers and prices from 2008 (D-197 RESULT: 78.3% priced); (e) sizes (2017 to 2025's cut used, 2009 to 2016's not).
4. **The sizing in events:** correct events in hand against the events S11 needs, best case and at
   half priced; then the backtest only if it can decide.
5. **The backtest:** S11, one-sided 95%, the luck line beside. RAN (D-199 RESULT, run `20261223_0008_backtest`): NOT SHOWN.
6. **In parallel, training side:** the readout-time model (information dated before the readout: the
   company's own pre-readout news, FDA designations, the strength of earlier results; §2's ceiling
   rises with the square of the model's separation), and the training-side importance report
   (BUILT, D-194: `run_importance.ps1`). The readout-time model is sized (D-195): separation about 35 to 37.5 points.
7. **Real world, kept running:** the forward freeze's grading once the trade rule is fixed (drop the
   21,735 stale records first: an anticipated date already past, 16,449 of them status UNKNOWN), the
   stock mapping of the live frozen trials, and an expected-readout calendar from companies' guidance;
   the December check monthly from mid-January (`run_december_check.ps1`). Market stays held.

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

