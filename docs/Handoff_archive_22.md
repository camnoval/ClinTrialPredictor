# Handoff archive 22: the full entries of D-199 RESULT, the quick screen, D-202 and D-202 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-23 (D-203), when the current file reached its 1,000-line
cap; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's one-line summary.
It holds the backtest's verdict (D-199 RESULT), the exploratory screen, and the readout-time route's stage 1 (D-202).

**D-199 RESULT (2026-12-23, run `20261223_0008_backtest`, v33, gate 1702 GREEN in the `.venv`) NOT SHOWN.** The gate: 496 + 0.88 x
125 = 606.0 against 591 (as the sandbox smoke); the frozen model REPRODUCED; 621 trades (496 and 125), none left out. S11 +1.4 points,
one-sided 95% lower bound -8.4; luck line 95th percentile +10.0, the actual at the 39th share from the top; 2017 to 2025 +2.9 [-9.0],
2009 to 2016 -4.5 [-17.8]; after costs -0.6 to -1.0. Checked in the sandbox from `backtest_events.csv`: the spread, weights and balanced
books reproduce. Beside, exploratory (no verdict): scatter 67.3 points against the 59.2 sized; the spread stays +1.4 to +3.6 with the
largest 3 to 10 moves dropped; D-186's best-case ceiling (+13.9, a market ignoring the model) sits 2.1 standard errors above the estimate.

**The quick strategy screen (2026-12-23, exploratory).** Nine splits fixed first (menu 81478d53...), best-of-nine luck line: top
against bottom tenth +21.4 (p 0.042) rests on one trade (Kazia +515%; without the top 3 moves +8.9); the rest noise. No verdict.

**D-202 (2026-12-23, owner: "lets explore this and do the stages you suggested, i know something is here we just need to
properly account for all the variables to show the edge properly") The readout-time route, in stages; stage 1 built.** Rules
before any look, so what is accounted for is chosen blind: (1) coverage, files only: what the company filed a week or more before
the readout naming the trial; (2) a readout-time model scored on OUTCOMES only, rules fixed with the owner first; (3) a market
test only if (2) lifts separation from 30.4 to about 35, at one-sided 97.5%, confirmed on fresh events. The timing entry (enter
at the notice, hold through day +1) needs 591 events at worth with a notice, else CLOSED with no price read. Known: the run-up
leg read Spearman -0.006 twice (D-165, D-170). Built: `services/readout_time.py` (5 tests, 7 planted breakages caught),
`audit/coverage_readout_time.py` (reads of the events only era, nct_id, from, day0_trading), `scripts/run_readout_coverage.ps1`.

**D-202 RESULT (run `20261223_1134_readout_coverage`, v34, gate 1708) The timing entry is CLOSED: 470.0 at worth against 591; no
price read** (an upper bound, so the closure holds at any precision). Candidates 2009 to 2016 / 2017 to 2025: timing 83 / 397,
earlier data 55 / 330, enrolment 73 / 342. Leads mostly far (355 of 480 over a year; 40 within 90 days): drug names hit sibling
trials, so the corpus flags are drug-level, and they exist for listed companies only; stage 2 needs population-wide dated sources.
