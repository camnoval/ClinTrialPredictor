# Handoff archive 28: D-208 RESULT and D-209 in full

Written on 2026-12-24; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps one-line summaries.

**D-208 RESULT (2026-12-24, run `20261224_1603_registry_events`, v55) The registry route: NOTHING in discovery. The filing
cells' strength: mostly artefacts, one exception.** Gate 1774. 116 monthly slices 2017-01-05 to 2026-12-01 (30 copied from the
quarterly set; no archive within 20 days for 2021-07, 2021-08, 2022-08, 2022-09).
- The old update column is the SUBMITTED date (equal on 97.6% of 3,126 one-update pairs; the posted date 0%, within 3 days
  68%): not used; 6,717 events counted, not priced; discovery effectively starts 2018-02.
- The universe flaw: D-206's mapped trials are those whose primary completion, AS KNOWN IN 2026, falls in 2017-25. Registry
  events fade from 2024 and none are left in 2026 (no slips, no enrolment changes), and a slip counts only if its trial finished
  by 2025: a look-ahead selection that drops the trials that kept slipping. Filing events (company level) are not affected.
- Timing: of 621 verified readouts, 448 have a dated "completion actual" update, a median 11 days AFTER the topline (p25 -72,
  p75 +27); 61% on or after it, 24% 30 days or more before. The registry mostly follows the news.
- Controls: positive 4.98 (208 readouts to 2021; needs 1.5), negative 1 of 20, planted found. Studied 11,547 company events
  (size unknown 4,851: likely foreign large companies, whose share counts are refused).
- Registry cells: no headline cell beyond the headline line (3.43); the largest STOPPED +5 days t 2.64 (head p 0.48); SLIP +20
  days +0.63% (t 1.31). NOT SHOWN.
- Filing cells beyond the line (SHELF, FINANCING_OTHER) are mostly artefacts, tallied from the run's own CSV by the assistant:
  financings follow run-ups, so placebo days within 60 days sit in the run-up (the 424B5 placebo -3.9% at +20 days in the
  short's direction), and the move comes the day AFTER the filing date (the 424B5 short +3.6% over 5 days from the filing
  date's close, +0.2% entering a day later: an overnight pricing).
- The exception, the S-1/F-1 short (found by splitting SHELF by form: a post-hoc look), entering the day after, hedged, before
  costs: +11.5% at 20 days [+7.6%, +15.6%], median +11.4%, without the top 3 +11.4%; +18.7% at 60; 243 events, 113 companies;
  positive at 20 days in every year 2017-21; membership decided by day 0 +13.8% [+5.6%, +21.4%]; under $300 million +13.4%,
  $300 million to $2 billion about 0 (25 events); break-even borrow about 130% a year at 20 days; the worst 5% lose 41% or more.
- No other path holds entering a day late: S-3 shelves, long after a priced deal (424B4), long after a pre-readout 424B5 (+28%
  at 120 days on a median of -8.8%: a few winners), short after other 424B5s, specialist stakes, late-filing notices.

**D-209 (2026-12-24, the owner: "sure, as long as this data can be tracked and monitored in real time and not leaky. you can
make plenty of diagnostics and probing but just make it all at first, try to answer questions with information we already have
first and then gather what else is needed, and have it recommend the actual strategies. those numbers looked very positive in
my reading of the console logs so maybe consider all of the possible paths too"; v56, `scripts\run_financing_paths.ps1`)**
- The console's large "net" figures for financings were the placebo artefact and the day-after timing (D-208 RESULT); every
  path is now judged on its TRADABLE return: hedged with XBI, entered the day after the filing date, costs and borrow priced.
- Leak rules: day 0 = the EDGAR filing date (public by 10 pm that day); entry the first trading day after; every eligible rule
  trades only the universe as it stood on day 0 (a mapped phase 2+ trial completed between 2017 and day 0); day-0 filters read
  prices to day 0 only (the raw prior return: D-208's `pre` used placebo days after day 0 and serves only as a diagnostic); the
  split-artefact filter and the any-time membership are DIAGNOSTICS, never recommended.
- `audit/financing_paths.py` (`services/financing_paths.py`), from disk only (D-208's event dates, the caches), discovery only:
  every filing path exactly; 46 variants of the S-1/F-1 short (holds 5 to 120 days by three entries; stops at 25% and 40%;
  cover the day after the next pricing; day-0 filters: size, price $1 or more, dollar volume $250k or more, the prior third,
  S-1 only); a luck line over the family (the same stocks on random days 20 or more trading days from any financing, 200 draws,
  the largest t); daily books (10 slots, fixed shares, an XBI hedge, borrow daily) at 50% and 100%; Yahoo against Tiingo; split
  artefacts; liquidity. The RECOMMENDATION's criteria fixed in the code: 60 events; the 95% lower bound above 0 at 50% borrow;
  family p under 0.05; positive without the top 3; positive at 100% borrow; 4 of 5 years positive; positive without artefact
  windows; 75% tradable or a tradable filter; not a diagnostic; ranked by the book's Sharpe at 50% borrow; at most 3.
- Live: `audit/edgar_monitor.py` (`services/edgar_live.py`): SEC's current-filings feed and EDGAR's daily indexes (backfilled
  rows marked), the NYSE calendar, SHORT signals on S-1/F-1 and COVER on a pricing when the rule covers, an append-only ledger
  `data\live\signals_log.csv` with first-seen times (the forward test's record); the probe writes `data\live\live_universe.csv`.
- Sandbox smoke (stand-ins; no figure a result): a planted -18% over 20 days recommended (book Sharpe 2.9 at 50% borrow); a
  planted -10% not (thin after 1% and 50% borrow); noise on two seeds recommends nothing; a 50-fold jump in 2022 prices changed
  nothing; 9 planted breakages caught. Fixed from it: a post-day-0 filter had been recommendable; membership on day 0 is now in
  every rule; the ranking used one scale.
- Then: the owner logs at most 3 rules (D-210) from the recommendation, BEFORE any 2022-25 confirmation code exists; one run,
  Holm; the 2026 forward from the ledger and 2026's filings. Data not yet gathered: borrow fees (no free history), a broader
  universe free of the trial selection (SIC 2834/2836 filers with prices), EDGAR acceptance times (the after-hours question).
