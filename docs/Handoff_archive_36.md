# Handoff archive 36: D-215 in full

Written on 2026-12-24, BEFORE D-215's filter test runs; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-215 (2026-12-24, the owner: "wow, a sharp of ~1 is great. how can i make sure the negatives dont cause financial ruin. we tested
for like really bad negative right and its hedged?"; then "yes stress test them and lets implement that squeeze risk filter thats a
good idea"; v65, `scripts\run_d215.ps1`)**
- The hedge answer: XBI cancels the SECTOR, not a single stock's squeeze (a buyout, good data, a crowded short); a short's
  loss has no ceiling; R5's risk is single-stock (D-212 RESULT). Tested before: the worst real R5 trade -133% (2.3 times),
  drawdowns -23% (2024-26) and -29% (2022-25) at a tenth a position, no ruin.
- The STRESS TEST (`services/stress.py`, `audit/stress_test.py`): a year draws a Poisson number of trades at R5's rate, each
  at a random time, its return resampled from the real trades after costs, replaced with probability p by a squeeze of 5 or
  10 times; positions a fixed fraction of the equity they open with, overlapping; ruin at 0. Run by the assistant on the
  owner's D-213 files (90 trades of 2022-26 after real fees, or 50% where IBKR had none, the over-100% fees skipped; mean
  +15.8%, worst -133%; 19 a year; 5 years, 3,000 paths). Ruin / drawdown over 50%: history only 0% / 0.1% at a tenth, 0% / 0%
  at a twentieth; one trade in 100 a 5x squeeze 0.2% / 22% at a tenth, 0% / 1.1% at a twentieth, 0% / 0% at a thirtieth; one
  in 100 a 10x squeeze 12% / 60% at a tenth, 0.2% / 28% at a twentieth, 0% / 11% at a thirtieth. (No 10x squeeze appears in
  R5's 2017-26 record; the simulation ignores the volume caps, so its returns run high.) The sizing rule that follows: a
  twentieth to a thirtieth of the R5 money a position, and R5 a slice of the owner's money, not all of it.
- The SQUEEZE-RISK FILTER, PRE-REGISTERED here (`services/squeeze.py`, `audit/squeeze_filter.py`): skip a signal when the
  company has a phase 2+ trial, not stopped, whose primary completion as the registry showed it on the filing date falls from
  90 days before to 60 days after the filing (a topline likely inside the hold). Explored on 2017-21; decided ONCE on 2022-26
  (R5's trades, 1% and 50% borrow): ADOPTED when the kept trades' mean is within 2 points of all trades', fewer lose more
  than 50%, and their worst 5% is better (a practical rule, not a significance test: a false adoption costs trades, not
  risk). Adopted, `data\live\squeeze_D-215.json` makes the monitor skip such signals (it checks the company's trials in
  `predictions_upcoming.csv`); not adopted, the monitor still prints the readout as a note.
- Sandbox smoke (stand-ins): planted readout squeezes were skipped and the filter adopted; the stress engine ruins a book
  sized a fifth with frequent 10x squeezes and never one sized a twentieth on mild returns.
