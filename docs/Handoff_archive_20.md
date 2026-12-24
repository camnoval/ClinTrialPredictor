# Handoff archive 20: the full entries of D-199, D-197 RESULT and D-200

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-23 (D-201), when the current file reached 994 of its
1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds the backtest's rules (D-199), the dated tickers' and sizes' result (D-197 RESULT)
and the labelling scope with its lever (D-200).

**D-199 (2026-12-22, owner: "build the backtest now"; rules fixed before any return of these events is read) Step 5:
the backtest (`services/market_backtest.py`).**
- **Events:** correct (D-184's 350, reproduced or stop; the unknown-size ones under $10 billion by 3(e); the
  extension's and history's earliest yes, an open queue stops it), priced and under $10 billion by D-197.
- **Gate, before any return:** 2017 to 2025 events plus 0.88 x 2009 to 2016 events must reach 591, else exit 3.
- **Books:** S11; each event's score (prediction minus phase rate: the frozen model, or the rolling-origin model for
  2009 to 2016) ranked WITHIN ITS ERA (the two models' scores are not on one scale), long the upper half, short the
  lower, rank-weighted, the eras pooled. **Primary:** long minus short, days -2 to +1 against XBI, gross; EDGE if
  the one-sided 95% lower bound from 10,000 resamples within era is above 0, else NOT SHOWN.
- **Beside:** the luck line (1,000 within-era shuffles), each era alone, after costs and borrow, the label mix.
- **Built (v31):** the service (6 tests; 8 planted breakages caught after a stratification test was added),
  `audit/backtest_s11.py`, `scripts/run_backtest.ps1`. Smoke on the fixture: the 350 check stops, the gate stops
  before any return, the accepted path is seed-stable, and a positive control (scores built from the returns)
  reads EDGE with the luck line far below.

**D-197 RESULT (2026-12-22, run `20261222_1723_price_history`, v30, one attempt, about 5 hours of Tiingo's hourly
waits) 922 of 1,177 queued releases priced (78.3%), no lean.** 276 companies, all with dated SEC names; symbols from
the release 574, the company nearby 291, the current ticker 57; Yahoo 687, Tiingo 235; unpriced 244 (no agreeing
record) and 11 (no candidate). Priced share by label within 0.10 (history +0.021, extension -0.051). 3(e): 2017 to
2025 cut $84.0 million a day, 6.9% wrong out of fold, USED (the 139 unknown-size events: 80 under, 59 over); 2009 to
2016 cut $165.2 million a day, 12.2% wrong, NOT USED (history releases of unknown size stay out: 121 first releases).

**D-200 (2026-12-22, the assistant; before any label or return) The labelling scope, and the lever if the gate is short.**
Label a trial only if a release of it is priced and SIZED under $10 billion (share count, or 2017 to 2025's cut):
history 168 trials (305 rows), extension 166 (255 rows), listed in `docs/market_reaction/labelling_scope_d200.csv`
(D-197's rule also kept unknown sizes; D-197 RESULT's failed history cut makes those unusable). Projection, sizes
only: 430 fixed (350 + 80) + the extension's correct + 0.88 x history's correct: about 600 to 670 against 591 at
correct shares of 55% to 75% (extension) and 70% to 80% (history): likely, thin. If the gate (which reads no return)
comes up short: share counts from the 10-Q and 10-K cover pages for 2009 to 2011 (before small filers' XBRL), D-180's
own measure, for the 121 history trials of unknown size; then the 244 releases without an agreeing record.
