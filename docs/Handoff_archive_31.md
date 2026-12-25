# Handoff archive 31: D-211 RESULT and D-212 in full

Written on 2026-12-24, BEFORE D-212's runs; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-211 RESULT (2026-12-24, run `20261224_2051_history_audit`, v58) The 2009-16 test: R5 DOES NOT HOLD, on 18 trades (too
few to judge). The artefact audit leaves R5 standing.**
- History: of 516 S-1/F-1 events of 2009-16, 44 had a dated symbol, 20 were in the universe on the day and priced. R5: 18
  trades, gross +7.2%, after 1% and 50% borrow -5.7% [-33.1%, +17.7%], placebo p 0.038: the pre-registered test asked p
  under 0.05 AND a positive mean, so R5 DOES NOT HOLD. Its power was small: R5's trade sd is about 46%, so 18 trades give a
  standard error near 11 points; a true +16% would show less than half the time (about 50 trades are needed). The test was
  not sized before it ran (the lesson below). Each year holds one to three trades (2009 -35.1%, 2016 -54.0%).
- Artefacts in the 2022-25 and 2026 trades: 3 of R5's 98 suspect (without them +27.4% gross against +29.2%); 1 of the 17 in
  2026 (+42.1% against +37.1%); R3's 25-fold move (CIK 109657, 2026-01-02) confirmed as the suspect; most others are one-day
  moves of 3 to 4 times, some reversed the next day (bad prints), some likely real.
- The owner on the hedge: "wouldnt comparing it to the xbi hedge for any of the biotech fiascos (i.e. the post crisis biotech
  rally and such)". The XBI hedge removes the sector's average move but not a micro cap's higher beta nor the "junk"
  co-movement of distressed small companies across sectors (2009); the placebo test already holds both fixed.

**D-212 (2026-12-24, the owner: "where are we getting the borrowing prices and do i even need to borrow? what is the best long
term for the two tests to absorb the junk factor or a beta scaled hedge, maybe both?"; then "yes do it"; v59,
`scripts\run_d212.ps1`)**
- Borrow: every figure so far ASSUMED 50% (100% stress). Real fees from today: Interactive Brokers' public short-stock file
  (ftp2.interactivebrokers.com, user shortstock, no password; usa.txt: fee and shares to lend for every US stock it lends);
  the monitor keeps each day's file (data\live\borrow) and logs every signal's fee and availability
  (data\live\borrow_log.csv). The EXECUTION GUARD (`services/borrow.py`; not a rule change, R5's record stays every signal):
  executable when the shares are there and the fee is at most 100% a year; open shorts' fees rechecked daily (a warning over
  200%). Borrowing is needed only to short; the page (no trading) needs none; puts need none but are thin on micro caps.
- The hedges (`services/hedges.py`, weights from prices to day 0 only): H0 XBI 1:1; H1 XBI scaled by the stock's beta from 52
  weekly returns to day 0, shrunk half way to 1, kept within 0.5 to 2.5; H2 XBI and IWC (iShares Micro-Cap) from a two-factor
  regression on the same weeks, each weight shrunk half way to (1, 0), kept within 0 to 2.5; under 26 weeks of prices: H0.
  The CHOICE (`audit/hedge_study.py`), fixed before the run: on 2017-21, the lowest sd of R5's hedged trades whose mean is
  within 2 points of H0's (ties to the simpler). The CHECK on 2022-26 (a look at risk; those returns were read for R5's mean):
  goes live (data\live\hedge_D-212.json, read by the monitor) only when the sd ratio to H0's has its 95% interval (companies
  resampled) below 1 and the mean stays within 2 points; else H0.
- The powered 2009-16 test (`audit/history_powered.py`): symbols dated by D-197's chain or STATED in the filer's own
  registration statement (the company's listed common stock; plans to list are not read; `services/stated_symbol.py`), priced
  from the caches, Yahoo, then Tiingo, each vendor series used only when the vendor's company name matches the filer's and it
  trades by the filing date. THE GATE: R5's trades counted from dates and prices to day 0 only; under 50 the test stops with
  no return read and D-211 stands alone. At 50 or more, pre-registered as D-211's: R5 HOLDS when placebo p < 0.05 and the mean
  after 1% and 50% borrow > 0; Holm over the six beside; then H0, H1, H2 on the same trades (2009 the stress test). Prices to
  2017-04-30. Whatever it shows, D-211's result stays on the record beside it.
- Fixes found while building: two new docstrings held invalid escapes; the monitor's tests would have reached IBKR's server
  from the gate (now a seam; no test touches the network or writes into the repository).
- Sandbox smoke (stand-ins; no figure a result): a planted junk factor made the study choose H2 and pass its check (sd ratio
  0.79 [0.71, 0.86]); the gate stopped at 27 trades and ran at 132; the guard marked a 310% fee not executable.
