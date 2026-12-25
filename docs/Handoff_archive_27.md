# Handoff archive 27: the full record of D-205 RESULT to D-207, D-208 in full, the look ledger, and older lessons

Written on 2026-12-24 (D-208), when `docs/Handoff.md` was at its 1,000-line cap; never edited again; `docs/Handoff.md`
records this file's SHA-256 and keeps each decision's one-line summary. D-205 RESULT, D-206 and D-207 had only their
section 9 lines; their full record below is assembled from the run files named (the owner's runs), not new figures.
The lessons at the end are moved verbatim from section 8.

**D-205 RESULT (2026-12-23, run `20261223_1720_d205`, v40) Part A NOT ADOPTED; the one trade look NOT SHOWN.** The labels'
digests matched their commitments; the frozen model REPRODUCED (Brier 0.2152, AUROC 0.700). Part A: on the 410 decided traded
readouts the frozen model separates +19.4 (AUROC 0.616); yearly refits +17.4 (gain -2.0, one-sided 97.5% lower -6.4) and the
small-sponsor recipe +20.8 (gain +1.4, lower -6.6) are NOT ADOPTED (on independent posted 2018-25 outcomes the refits gain
there, +33.1 against +30.4, the recipe does not, +20.7 against +24.6). Part C (returns by outcome or by nothing): jump met minus
missed +47.7 [+38.1, +60.4] (427 met, 138 missed); pre-entry volatility median +6.3 a window, log-SD 0.50, the jump +6.61 in
volatility units; scatter SD +64.0; the run-up's outcome content (days -60 to -2) +11.9; give-back -0.8 per run-up SD [-4.8,
+2.7] (part (2) needs about -6: CLOSED); the model against the run-up Spearman +0.021; unclear readouts -4.2 (n 135). Power at
700 events: S11 54% (ceiling +10.8), the primary (S11 x inverse variance, give-back removed) 57% (ceiling +6.1). Part B, the
one look at one-sided 97.5%: spread -1.6, lower -7.6, without the 3 largest -1.4: NOT SHOWN; luck line 97.5th percentile +6.6.

**D-206 (2026-12-23, v41 to v51) The breadth design's data, all free.** Runs `20261223_2011_breadth`, `20261223_2105_breadth_data`,
`20261223_2139_breadth_prices`, the AACT logs in `probe_results\`. The frozen model on posted outcomes 2017-25: +25.3, AUROC
0.686 (2,813; small +18.7 / 0.641 on 376); 2009-16 rolling-origin +28.8 / 0.707. Universe 2017-25: 12,931 mapped (764 more gone
since), 7,974 phase 1/2 or later readouts of 394 companies. AACT through its API (AACT_API_KEY; the website's pages gave no
links): 35 quarterly slices 2017-01-05 to 2025-10-01 (2021-07 has no archive within 45 days), studies and sponsors only, by
range requests. Audit (`aact_slice_audit.py`): the slices of 2017-01 to 2018-01 lack last_update_posted_date (and 2017-01
the completion dates); 10 slices have gaps, 2021's about 1,500 trials each (carried forward); the as-of anticipated completion
lands within 6 months of the actual one 74% (small) to 79% (big); 55-57% slip at least once; 13-17% change lead sponsor. SEC
share counts for 736 of 759 companies. Tickers at the time for 581 uncovered companies (2,611 company-years, 1,800 priced;
Tiingo at 48 an hour); the cache census after it: 402 companies covered, 105 partly, 145 with no symbol, 9 not cached.

**D-207 RESULT (2026-12-24, run `20261224_1359_breadth_trade`, v52) All nine looks NOT SHOWN.** Panel: 118,491 active priced
trial-months (sponsor then not the mapped company 8,436; no price at entry 7,398), 104 months, median 1,189 active trials and
209 companies a month; 43 company-months took the worst case. Primary (model, -3/+6 months) -0.65% a month, lower -1.66%,
without the top 3 -0.59%, luck share 0.835. V1 slippage alone -0.66% (lower -2.59%); V2 model + slippage -0.85%; V3
concentration-weighted -0.47%; V4 -1/+3 -0.48%; V5 -6/+12 -0.28%; V6 under $2 billion -1.63%; V7 phase 1/2 and 2 -0.91%; V8
long only -0.11%: each NOT SHOWN at 99.69%. Diagnosis (no new verdict): D1 the panel month of 488 of D-199's 496 readouts
correlates +0.87 with D-199's announcement return (sign agreement 76%); D2 -0.65% = readout company-months -0.10% + all others
-0.55%; D3 6% of book weight over $10 billion, the ten heaviest companies 23%; D4 108 company-months beyond +150% or -85%; D5
long against short book: median value $0.71 billion against $0.69 billion, past-year abnormal return -15.2% against -12.3%.

**D-208 (2026-12-24, the owner: "do it, stay creative, look up other strategies tried across other industries/disciplines in
similar situations and add those strategies as well"; v55, `scripts\run_registry_events.ps1`) Registry-change and filing events,
discovery first; rules fixed before any return is read.**
- The opener's premises checked first (the assistant, from the owner's run files; dates only, no return): the slices of 2017-01
  to 2018-01 carry no update date under its new name (the older `last_changed_date` was not kept) and 2021-07 has none; a
  quarterly slice shows only the quarter's last update; enrolment, why_stopped and the results dates were not kept; D-207's V1
  already traded slip counts on 2017-25 (-0.66% a month, long the few-slip trials: the "wrong" way, NOT SHOWN), so a slip
  rule's 2022-25 confirmation is not untouched and the 2026 look weighs more for it; the opener's idea 6 is largely D-207's V3,
  V8 and D2; the score as a direction under events is weak (T6: unrelated to the run-up; D-199: nothing at the readout); the
  silent readout needs release recall the corpora lack (D-167). The 496 verified 2017-25 toplines came a median 56 days after
  the ACTUAL primary completion (p25 33, p75 90, p90 135; 96% after it). Prices reach 2026-12-15 for 618 of 783 cached series.
- Data: AACT's MONTHLY archives 2017-01 to 2026-12 (`--monthly`, `data\aact_slices_monthly`), studies and sponsors, with
  enrolment and its type, why_stopped, the results dates, the title and the older update columns; every archive's header in
  the manifest. Day 0 is the update's last_update_posted_date; the older column only if, on the pairs that must describe one
  update, it matches the new within 3 days at least 90% of the time.
- Registry events (`services/registry_events.py`): SLIP (anticipated primary completion later by 28 days or more), LATE_SLIP
  (that date due within 183 days or past), SLIP_6M, PULLED_EARLIER, STOPPED (terminated, suspended, withdrawn), ANR, COMPLETION_
  ACTUAL, ENROLL_CUT and ENROLL_RAISE (anticipated target by 10%), RESULTS_POSTED (dated by the posting), SPONSOR_CHANGE (an
  arrival at the mapped company only), BIG_EDIT (3 or more material fields in one update), STALE (no update for 183 days with
  the anticipated completion 0 to 91 days ahead). A change without a newer update date is not an event. The sponsor then must be
  the mapped company (D-207's check).
- Filing events (`services/sec_events.py`, the form indexes on disk): LATE_FILING (NT 10-K, NT 10-Q, NT 20-F), SHELF, FINANCING_PRE
  (424B1/4/5 while an active phase 2 or later trial is due within 180 days) and FINANCING_OTHER, SPECIALIST_STAKE (an original 13D or
  13G by one of 33 biotech specialist funds, a list fixed beforehand; used only if most accessions name both parties).
- Borrowed from other fields (the assistant's research, 2026-12-24): changes to mandated filings predict returns slowly with no
  announcement effect (Cohen, Malloy and Nguyen, "Lazy Prices", Journal of Finance 2020): BIG_EDIT, STALE and the +120 window;
  a report later than its own schedule carries bad news, an earlier one good (Bagnoli, Kross and Watts 2002; Livnat and Zhang on
  rescheduled earnings dates): SLIP short, PULLED_EARLIER long; late-filing notices; specialist-fund ownership leads biotech returns
  (13F studies, practitioner backtests): SPECIALIST_STAKE; investor inattention (Friday and busy-day announcements): two subsets;
  short selling ahead of drug-development news predicts the announcement return (Berkman and Eugster, Journal of Financial Markets
  2017): the NEXT batch, FINRA's free daily short-volume files; a vendor's claim that the registry leads the press by 48 to 72 hours
  (AppliedXL, unverified marketing): the +5 window and the quiet/announced split.
- The study (`services/event_study.py`): entry at day 0's close (a delayed entry beside); +5, +20, +60, +120 trading days against
  XBI; each event against 100 placebo days of the SAME stock within 60 days, never within 5 trading days of another event of the same
  kind; the worst case for vanished names; costs 1% a round trip plus 20% a year of borrow on shorts; 95% intervals resampling
  companies; the 3 largest companies out; the pre-window (days -20..0: a registry that lags the news shows there). Subsets: all
  (under $10 billion or of unknown size), isolated (no other event of the company within 4 weeks), under $2 billion, quiet and
  announced (an 8-K or 6-K within 3 days), single asset, the model's low and high thirds, Friday, busy days. A family luck line over
  every cell (500 placebo swaps).
- Controls: POSITIVE, D-199's readouts to 2021 must move at least 1.5 times placebo days (else the run stops, exit 3); NEGATIVE, 20
  placebo-as-event draws (about 1 in 20 may beat the luck line); PLANTED, +3 standard errors on the largest cell must be found;
  the WALL, no price after 2021-12-31 is read.
- Sandbox smoke (every input a stand-in; no figure is a result): a planted -8% over 20 days on slips found at +7.4% net (family p
  0.000); with nothing planted the slips read +0.4% and no cell beat the luck line on three fresh seeds; the negative control 0 to
  2 of 20; a 50-fold jump in every 2022 price changed no discovery figure. Two fixes from it: placebos first avoided EVERY event,
  which made them cleaner than random days and flattered an unplanted kind near the planted one (now the same kind only, with the
  isolated subset); and per-cell flags appear under pure noise (1 to 5 a run), so rules are chosen on the family p.
- Discovery to confirmation: at most 5 rules, chosen on the family p with costs, the top-3 removal, the late entry and the
  isolated events holding, LOGGED with their parameters and the date before any confirmation code exists; run once on 2022-25
  at one-sided 97.5% with Holm; a pass goes to the 2026 look (one-sided 95% each, fixed beforehand), then the live forward test.

**The look ledger (D-208): every look at returns grouped by a signal, so a later family count is honest.** D-165/D-166 (three legs,
336 events; INCONCLUSIVE); D-170 (the 0.80 events, three legs; INCONCLUSIVE); D-177 (ten strategies; every one failed sizing,
nothing above the luck line); D-178 (twelve splits and five holds: sizing); D-199 (S11 on 621 trades, 2009-25: NOT SHOWN) and its
nine-split screen (exploratory); D-205 part B (the primary on 700 events, 2009-25: NOT SHOWN) with three designs beside; D-207 (the
primary and V1 to V8 on 2017-25 months: NOT SHOWN). Grouped by OUTCOME, not a signal (sizes, not trades): D-166, D-180, D-182,
D-205 part C. D-208 adds the discovery cells, 2017-21 only. Returns of 2022-25 already read under a signal: D-199, D-205 and D-207
(monthly, slip counts in V1 and V2); none by a registry or filing event.

**Lessons moved from `docs/Handoff.md` section 8 (verbatim).**
- A strong predictor of outcomes is a weak trade unless its separation is large against the stock's
  noise; separate the proven pieces (accuracy, the readout jump) from the unproven one (what the
  market already knows) and test only the last (D-181).
- A planted-breakage run must restore the file in a `finally`: one piped to `head` died on the closed
  pipe and left a breakage in the module; the gate caught it (1 failed), not the assistant (D-177).
- A statistic must read zero under the null it is meant to reject: the Spearman of an announcement
  return on the model's odds is positive even when the market prices those odds exactly (a high-odds
  trial rises more often, by less), so D-170's "direction positive" was no evidence (D-176). And a
  test every feasible outcome of which leaves the plan unchanged should not be built.
- A probe's match must be as strict as the use it measures: D-171's readout words counted quarterly
  results and conference notices, so "11 of 13 found" was 2 of 13. Check a sample of hits by eye
  before reading a probe's totals.
- A long run starts with positive controls that can stop it: v5's search ran six hours with a
  query the log had already shown broken (D-159 RESULT 3), because nothing in its first minutes
  checked that it finds what is known to exist. Reread the RESULT of any constant being reused.
- Size the sample a test needs before building it, not only its likely verdict: the market test
  was built, matched, priced and read before anyone computed that 336 events could not separate
  "priced" from "ignored" (D-166 RESULT). Every figure for that sum was printed by D-161.
- A loss that is balanced by label can still be selective: D-165 RESULT priced 83.5% of met and
  86.4% of not-met events, yet the missing stocks are the acquired ones, bought on later news. Name
  what a loss follows, not only whether it follows the label; and check a company's status on the
  web when it may have changed past the knowledge cutoff (TBPH was delisted in September 2026).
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
