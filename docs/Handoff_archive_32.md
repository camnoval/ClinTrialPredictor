# Handoff archive 32: D-212 RESULT and D-213 in full

Written on 2026-12-24, BEFORE D-213's borrow test runs; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-212 RESULT (2026-12-24, run `20261224_2131_d212`, v60) H0 stays; the 2009-16 test cannot be powered.**
- The hedge study chose H0 (XBI 1:1) under its fixed rule; neither beta-scaling nor the micro-cap leg lowered the spread:
  2017-21 sd 34.0% (H0), 34.3% (H1), 35.8% (H2); 2022-25 43.6%, 44.1%, 44.4%; 2026 36.5%, 37.4%, 36.7%; means within two
  points. The measured betas are BELOW 1 (median H1 weight 0.88; H2 0.71 XBI and 0.30 IWC): R5's risk is the single stock's
  (squeezes, deal news), which no index hedge absorbs; position size is the lever (at equity / 10 a doubling costs about
  13% of the account, at / 20 about 6%).
- The powered 2009-16 test (offline: the caches only): 117 S-1/F-1 filings of companies in the universe on the day; 73 with
  no symbol (dated or stated; mostly registrations before a listing, never R5 trades), 21 without cached prices, 23 priced;
  the gate counted 20 R5 trades (needs 50) and stopped with no return read. Fetching the 21 could reach about 41 at most:
  the period cannot be judged within R5's universe. D-211's result (18 trades, does not hold) stays, labelled underpowered.

**D-213 (2026-12-24, the owner: "yes i think this was a good move, we should look at the borrowing costs testing. is there more things
we should show besides this shorting method on the screen prediction wise?"; then "interactive brokers is free so we're going with
that"; v61)**
- The borrow test (`audit/borrow_history.py`, `scripts/run_borrow_history.ps1`), PRE-REGISTERED here: R5's 2022-25 and 2026
  trades (D-210's confirmation_trades.csv); IBKR's historical FEE_RATE (about 3 years back) through TWS or IB Gateway,
  read-only, paced under IB's limit; a symbol's contract used only when IB's company name matches the filer's; COVERED when a
  fee is known on the entry day; EXECUTABLE when that fee is at most 100% a year (shares to lend have no history at IB: not
  tested); net = gross - 1% - each calendar day's fee / 360. R5 HOLDS ON REAL FEES when at least 30 executable trades are
  covered with a mean net above 0 and a 95% interval (companies resampled) above 0; fewer: DESCRIPTIVE ONLY. The uncovered
  trades (delisted, or before IB's history) are counted with their gross mean: the survivorship side shown. ib_async joins
  the .venv by the owner's install and scripts\lock_env.py --write (the gate's lock refuses any unlisted package).
- The page's second section (`audit/upcoming_predictions.py`, run by `scripts/run_monitor.ps1` before the page): D-178's
  frozen forecasts (2026-10-01, 42,221 trials, their SHA-256 printed on the page) for the trials of listed universe companies
  whose primary completion falls 90 days back to 183 days ahead, lead sponsors (data\aact\trial_entities.csv) matched to
  companies by name; labelled outcome forecasts, NOT trading signals (D-199, D-205, D-207: the market prices what they know).
  Unconfirmed strategies are not shown.
