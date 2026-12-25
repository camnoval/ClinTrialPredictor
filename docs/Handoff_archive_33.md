# Handoff archive 33: D-213 RESULT in full

Written on 2026-12-24; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-213 RESULT (2026-12-24, run `20261224_2219_borrow_history`, v61; corrected the same day, v62) R5 HOLDS ON REAL FEES, at
+15.9% a trade, on the 59 trades whose entry fee was 100% a year or less; the first figure (+29.6%) rested on a units bug.**
- The run: 115 R5 trades of 2022-26; covered 84 (IB's fee history, about 3 years back, begins late 2023: 27 earlier trades
  uncovered; 1 stock IB no longer knows; 3 refused because IB's company name was another's). Its printed verdict, HOLDS ON
  REAL FEES at +29.6% [+20.5%, +37.5%] with a median entry fee of 0.3%, was WRONG IN ITS UNITS.
- Caught by the owner's cross-check (the assistant's suggestion: IB's latest history value beside the same day's public
  short-stock file, 63 symbols): the history is a FRACTION (ACXP 0.301 against 27.35%; CRIS 4.71 against 483%; SCNI 4.04
  against 404%), about 100 apart throughout. Every fee had been read 100 times too small. The rule is unchanged (executable:
  entry fee at most 100%; net = gross - 1% - the fees accrued); cost is linear in the fee, so the corrected figures follow
  exactly from the run's own trades file (the assistant, from the owner's files):
- Corrected entry-day fees (84 covered): median 26.2%, 75th 118.5%, 90th 288.2%, highest 892%; over 50% 43%, over 100% 30%.
- EXECUTABLE (59): gross +28.7%; net of 1% and the fees charged +15.9% [+4.1%, +26.5%], median +24.7%; fees over the hold
  11.9% on average; 2024 +15.4% (22), 2025 +15.8% (23), 2026 +16.8% (14). The pre-registered test (30 or more, mean above 0,
  interval above 0): R5 HOLDS ON REAL FEES.
- NOT executable (25, fee over 100%): gross +35.9%, the larger falls in the dearest names; all 84 together, ignoring the
  cap, +8.6% [-1.3%, +17.5%]. The fee cap (services/borrow.FEE_CAP) is what makes R5 pay: it is part of trading R5, not an
  option. Shares to lend have no history at IB: the live archive alone tests availability.
- Uncovered (31, mostly 2022-23): gross +29.0% against +30.9% covered: the survivorship side is small.
- Fixed in v62: audit/borrow_history.py converts IB's history to percent on every read (the cache keeps IB's raw values) and
  connects to IB only for a fee not yet cached, so a rerun reproduces the corrected figures without TWS. The monitor's guard
  reads the public file, in percent: never affected.
