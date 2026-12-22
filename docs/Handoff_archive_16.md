# Handoff archive 16: the full entries of D-186 to D-187 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-21 (D-188), to give the next conversation room in the
current file; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds the sizing formula explained and step 2 (D-186, D-186 RESULT with its correction)
and step 3a, the history funnel (D-187, D-187 RESULT). Search by decision number.

**D-186 (2026-12-20, owner) Step 2, rolling-origin predictions; the sizing formula explained.** The owner: "is that
equation like a statistically known calculation or did you come up with it arbitrarily; if its like an
established thing explain thaat then go ahead with the plan. if best case is within reach and we get it what
does that actually me, we can make a determination of the % edge against the market outside of noise?"
- **The formula (the assistant):** the events needed are the textbook sample-size formula for detecting a mean,
  n = (z_alpha + z_beta)^2 x sigma^2 / delta^2: z_alpha 1.645 (one-sided 95%), z_beta 0.842 (80% power, the usual
  convention), sigma the per-event scatter (59.2 points), delta the expected per-event return of the books (the
  ceiling). Two project-specific inputs sit inside it: the variance factor (5.3, how unevenly the S11 books
  weight their trades: n times the sum of squared weights over the squared sum, a design-effect correction)
  and the ceiling (the clean jump times the books' separation, assuming a market that ignores the model: the
  best case is that assumption). The worth per event of a weaker origin, (separation ratio)^2, is the same
  formula read backwards (effective sample size), an approximation that holds the scatter fixed.
- **What reaching the best case would mean (the assistant):** at about 591 correct events the test has an 80%
  chance to pass IF the market ignores the model. A pass says the edge is above zero at one-sided 95% and gives
  a point estimate, but at the designed size the interval is wide (its lower end near zero; the edge measured
  to within roughly two thirds of itself); a precise percentage needs several times the events or forward
  years. A fail does not separate "the market prices it" from "half prices it" or bad luck (20%). Costs,
  borrow on small-cap shorts and liquidity come on top.
- **The rule, fixed before any origin is fitted:** the 2017 origin must give the frozen fit's test predictions
  IDENTICALLY or nothing is written; each origin Y (2008 to 2017) refits the frozen family and 86 features (no
  reselection, no recalibration) on the outcomes known before 1 January Y (fewer than 500, not fitted), scores
  the outcomes known during Y, and predicts every trial whose primary completion falls in Y. The reading is
  the 2008 to 2016 outcomes POOLED (each scored by its own origin) against the frozen fit's separation on its
  test side (D-182 RESULT's basis): ratio 0.8 or more counts nearly in full, 0.5 or less a quarter or less; each
  year alone printed beside (one year is noisy). Predictions written with their SHA-256 before any price.
- **Known limits:** labels need posted results (about 2008 on), so the earliest origins are weak or unfitted by
  design. (Corrected in D-186 RESULT: this entry first also named editable fields and track records, wrongly.)
- **Built (v21):** `services/rolling_origin.py` (7 tests; eight planted breakages caught, restored in a
  `finally`), `audit/rolling_origin.py`, `scripts\run_rolling_origin.ps1`. Smoke on fabricated, real-shaped
  files with a three-feature stand-in: early origins refused, the pooled reading, identical across three hash
  seeds; a planted 1e-9 difference at 2017 stops it (exit 3). No figures. Gate 1655.

**D-186 RESULT (2026-12-21, run `20261221_0000_rolling_origin`, v21, gate 1655 GREEN in the `.venv`) History counts
nearly in full: pooled ratio 0.94 [0.87, 1.02], worth 0.88 per event; 2008 not fitted.** The frozen fit REPRODUCED
(Brier 0.2152, AUROC 0.700) and the 2017 origin IDENTICAL (largest difference 0). Origins (train / outcomes of the
year / AUROC / separation): 2008 378, not fitted; 2009 1,107 / 775 / 0.662 / +25.1; 2010 1,882 / 732 / 0.650 / +21.8;
2011 2,614 / 738 / 0.677 / +28.2; 2012 3,352 / 748 / 0.684 / +32.9; 2013 4,100 / 765 / 0.702 / +31.3; 2014 4,865 / 802
/ 0.713 / +31.8; 2015 5,667 / 809 / 0.657 / +26.6; 2016 6,476 / 827 / 0.697 / +31.1; 2017 7,303 / 859 / 0.683 / +29.4.
Reference (the frozen fit on its 3,950 test trials) +30.4 points; POOLED 2009 to 2016, 6,196 outcomes, +28.6 [+26.5,
+30.9]. Predictions 70,685 (trials completing 2009 to 2017), digest `3b61867141955fcc...`; in the sandbox the
uploaded file matches its digest and its SHA-256.
- **Correction (the assistant):** D-186's limits named editable fields from today's snapshot and thin track records
  as risks for the early origins. Neither applies: the trading model is the registration-only one, whose features
  all have registration provenance (`trial_features.is_registration_only`), so the editable fields (D-56, D-68) and
  the as-of drug histories are not in it.
- **Read (the assistant):** 2008 completions have no model, so the history is 2009 to 2016, eight years. With 350
  correct events in hand and about 100 more from the unknown sizes, the best case (591) needs about (591 - 450) /
  0.88 = 160 correct events from those eight years, 20 a year against today's 41; the realistic case (936) about
  550, 69 a year, more than today's pace: not from history alone.
- **Next, step 3 (sized first):** the 2017 to 2025 pipeline mapped 12,931 trials and kept 350 correct events under
  $10 billion (2.7%). For 2009 to 2016 three things decide the yield: how many trials map to SEC filers (older names,
  since-merged companies), how many releases the corpus and BioSpace find, and how many of those companies have
  prices at all. Yahoo drops delisted symbols, and the small biotechs of 2009 to 2016 that failed or were bought
  are the ones most likely gone: a SURVIVORSHIP risk, since survivors' trials skew toward success.

**D-187 (2026-12-21, owner) Step 3a: the history funnel first, the ticker of the company AT THE TIME next.** The owner:
"well we should make sure that the ticker is of the company at that time, wheres the *0.88 coming from, the 12/13?
these are good results so far right? discuss then continue".
- **The 0.88 (the assistant):** D-186 RESULT's pooled ratio squared, 0.94 x 0.94; not D-166's Tiingo coverage (12
  of 13 delisted symbols priced), which is a different figure.
- **Good so far? (the assistant):** good for FEASIBILITY: the market moves on readouts (+46.0 clean), wrong links
  carry nothing, and the model's history counts nearly in full. It says nothing yet about the edge: whether the
  market already knows what the model knows is still open. Weak points stated: the labels are the assistant's
  (39 of 50 blind), the positive control is weak (30 events), survivorship is unmeasured for 2009 to 2016, and
  the realistic case (936) is not reachable from history alone.
- **The ticker at the time (agreed; the design for step 3b, built after 3a sizes it):** the release itself names
  the company's symbol on the day ("(NASDAQ: XXXX)"); the SEC index line gives the filer's name on the filing
  date; the price source's own record (Tiingo's name, first and last trading day) must agree with that name and
  cover the readout, else the event is not priced (D-166's reuse guard, extended to the date). A sample of
  companies by outcome measures how many such tickers are found, met against not met.
- **Step 3a (built, v22):** D-154's reach funnel run on a new population, `history`: drug trials registered
  before an ACTUAL primary completion in 2009 to 2016, with a features row (`market_reaction.
  population_reason_history`; `probe_market_reaction.py --population history`; `scripts\run_history_funnel.ps1`).
  Counts only, offline, every stage by label; its "current ticker" stage is the lower bound the dated ticker
  must lift, and "who leaves: no current ticker, by year of the last filing" measures the companies gone since.
- **What each outcome changes:** the trials reaching an 8-K window size the most step 3 can yield (against the
  2017 to 2025 run's 350 correct events from its own funnel); the met-against-not-met gap at the current-ticker
  stage says how much survivorship step 3b must undo (D-154's rule, 0.10); if even the window stage is too few
  for about 160 correct events, history cannot close the best case and the readout-time model comes first.
- **Built:** 3 tests (four planted breakages caught, restored in a `finally`); the probe's change is the population
  branch and a completion-year line; no end-to-end smoke here (the probe reads pinned SEC files not in the
  sandbox). Gate 1658.

**D-187 RESULT (2026-12-21, run `20261221_0029_history_funnel`, v22, gate 1658 GREEN) History reaches as many trials as
2017 to 2025, survivorship by outcome passes, and the best case looks reachable.** Population 49,542 (completion
years 5,467 to 6,903 a year; labels met 3,875, not met 2,319). Direct funnel, combined: industry 23,885; SEC filer
11,131; periodic report 7,252; 8-K or 6-K in the window 7,177; current ticker 5,919. D-154's rule passes: combined
gap 0.018, small 0.081, big 0.003. With the parent table (D-158): reachable 13,056 (small 862, big 9,443, OTC ADR
2,751; gap 0.035, passes), against 12,931 for 2017 to 2025 (small 2,434, big 8,412, OTC ADR 2,085). Lost at the
ticker stage (direct): 1,258, met 171 and not met 81, mostly companies bought later (Shire, Celgene, Forest).
- **Read (the assistant):** 268 of 2017 to 2025's 350 clean events under $10 billion came from small-group
  trials (11.0% of 2,434), 82 from big-group ones (1.0% of 8,412). At those yields history gives about 862 x 0.110
  + 9,443 x 0.0097 = about 187 correct events, about 165 at worth 0.88, against about 160 needed for the best case:
  at the line. The small group loses 616 of its 1,320 window-stage trials (direct) for want of a current ticker;
  a ticker dated to the readout would recover most (Tiingo holds delisted symbols, D-166), about 60 more events:
  about 250 correct, about 220 at worth. Survivorship by OUTCOME does not need the dated ticker (the rule passes);
  the VOLUME does. Risks: older releases may be found less often than 2017 to 2025's; small companies' share
  counts in XBRL begin mid-2011, so 2009 to 2011 events need step 3's other size measure (dollar volume).
