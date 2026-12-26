# Handoff archive 37: D-215 RESULT in full

Written on 2026-12-24; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-215 RESULT (2026-12-24, run `20261224_2328_d215`, v65) The stress test stands as run in the sandbox; the squeeze filter is NOT
ADOPTED: the pattern seen in 2017-21 reversed on 2022-26.**
- Stress test (90 real-fee trades of 2022-26, 18.9 a year, 5 years, 3,000 paths), ruin / drawdown over 50%: history only 0.0% /
  0.1% at a tenth, 0.0% / 0.0% at a twentieth; one in 100 a 5x squeeze 0.2% / 21.7%, 0.0% / 1.1%, 0.0% / 0.1% at a thirtieth;
  one in 100 a 10x squeeze 11.4% / 60.2% at a tenth, 0.4% / 27.9% at a twentieth, 0.0% / 11.0% at a thirtieth; one in 50 a
  10x squeeze 25.9%, 1.7%, 0.2% ruin. The sizing rule stands: a twentieth to a thirtieth of the R5 money a position.
- The filter (after 1% and 50% borrow): discovery 2017-21, kept 39 +20.3% (none lost over 50%, worst -49%), skipped 33 +8.4%
  (worst -75%); test 2022-25, kept 86 +14.1% (worst -142%), skipped 12 +32.0% (worst -11%); 2026, none skipped. On 2022-26
  the kept trades' mean +15.8% against all +17.4%, losing over 50% 5.8% against 5.2%, worst 5% -54.0% against -47.8%: NOT
  ADOPTED (two of the three checks fail). The readout-adjacent trades were R5's best in the test (failed readouts adding to
  the fall, likely), and its tail losses came from elsewhere; readout timing does not predict R5's squeezes.
- A limit of the test: the trials come from the mapped universe (completions by 2025, as known in 2026), so later filings
  see fewer upcoming trials (12 flagged in 2022-25, none in 2026, against 33 of 72 in 2017-21).
- Live: no `squeeze_D-215.json` is written; the monitor prints a nearby readout as a note and does not skip. Ruin protection is
  sizing (a twentieth to a thirtieth a position), R5 a minority slice, spare cash against margin calls, and the 100% fee cap.
