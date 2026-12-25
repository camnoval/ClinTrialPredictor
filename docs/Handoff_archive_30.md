# Handoff archive 30: D-210 RESULT and D-211 in full

Written on 2026-12-24; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-210 RESULT (2026-12-24, run `20261224_2025_confirm_financing`, v57) R5 CONFIRMED, then CONFIRMED in 2026; the other five not.**
The digest printed matched the logged one. 188 S-1/F-1 events of 2022-25 in the universe on the day, priced.
- R5 (hold 60; only if the prior 20-day return less XBI is above -12.68%): 98 trades, 58 companies; after 1% and 50% borrow
  +16.3% [+6.8%, +25.0%], without the top 3 +19.6%, at 100% borrow +4.4%; t 6.63, placebo p 0.000, family p 0.012; each year
  2022 -5.6%, 2023 +25.8%, 2024 +8.2%, 2025 +22.5%. Book at $100,000: +17.3% a year at 50% borrow (Sharpe 0.69, max drawdown
  -29.2%), +1.8% at 100%; at $1,000,000 +0.7% and -7.1% (the volume caps bind: $177k at work). Three trades lost over 100%.
- 2026 (filings to 2026-09-30, prices to 2026-12-15), R5 only: 17 trades, 15 companies, +24.2% [+7.0%, +39.4%], at 100% borrow
  +12.3%, p 0.012 (one-sided 5%): CONFIRMED; 15 of 17 trades won.
- Not confirmed: R1 +6.5% (p 0.020), R2 +6.7% (0.010), R6 +7.9% (0.010): positive with intervals above 0, but Holm's second
  step asks 0.025 / 5 = 0.005. R3 +2.0% (one trade at -2,450%: CIK 109657 filed 2025-10-24, a 25-fold move, a probable
  unadjusted reverse split that split_flag cannot see; not in R5); R4 +1.4%.
- The mechanics probe (discovery): the first S-1/A +14.2% net over 10 days (63 events, 35 companies; it shares the S-1's
  marketing window, not an independent edge); lockups nothing (19 events), reverse splits too few (13), repeat issuers lose.
- The monitor's first live pass logged Biodexa's F-1 (filed 2026-12-14) twice under two accessions, from a backfill whose
  entry day had passed.
- Checked after (the assistant, from the owner's files, dates only): R5's universe test leans on a completion within the 90
  days before the filing in 4 of 115 trades; without them the gross mean is the same (+29.3% against +29.2%).

**D-211 (2026-12-24, the owner: "make the fixes and yeah check for more bugs in this situation. im not the biggest fan of shorts in
general so i could mak ea page and sell access to it after the fact as opposed to me shorting it unless theres other strategies just
because of risk but it could be good. build and fix all bugs im trying to minimize risk as much as possible, we can paper trade even
further back as well if needed"; v58)**
- Bugs fixed: an unadjusted reverse split moves the adjusted and actual closes together (financing_paths.jumps flags a one-day
  move of 3x either way; `audit/artefact_audit.py` checks every confirmation trade for it and against the other vendor, a
  diagnostic: verdicts stand); the book stops at ruin (a short can lose more than the account); the LIVE rule now equals the
  backtest's (D-208 kept one shelf-kind filing a company within 7 days of the last kept, S-3s included, so the monitor watches
  the shelves and marks DUPLICATE); a signal first seen after its entry day is MISSED; live tests run on a fixed clock.
- R5 made usable: the monitor fetches the day's prices (Yahoo, cached a day), checks Yahoo's name against the filer's, and
  prints ENTER (shares, dollars, the XBI hedge, the cover date) or SKIP (why); `data\live\sizing_log.csv` records each check,
  append-only beside the ledger. The other five rules are no longer actions.
- The page (`audit/publish_signals.py`, run after the monitor): `site\index.html` and `site\signals.csv` from the two logs alone,
  every signal as first seen, the skipped and missed ones too, results from closes, a risk notice. Selling access raises
  questions for a securities lawyer (the publisher's exclusion covers impersonal, regular publications; personal advice and
  trading ahead of subscribers do not fit it).
- The history test, pre-registered here before it runs (`audit/history_financing.py`): the six frozen rules on S-1/F-1 filings
  of 2009-01-01 to 2016-12-31 (SEC's form indexes on disk, the same 7-day rule), the universe as it stood that day from both
  mapped files (a trial completed between 2009 and the filing), DATED symbols only (no current-ticker fallback), prices to
  2017-04-30. R5 HOLDS when its placebo p is under 0.05 and its mean trade after 1% and 50% borrow is above 0.
- Sandbox smoke (stand-ins; no figure a result): a planted effect held and noise did not; undated symbols refused; a 50-fold
  jump after April 2017 changed nothing; the audit flagged a planted 25-fold jump; the live dedupe matched the backtest's.
