# Handoff archive 29: D-210 in full

Written on 2026-12-24, BEFORE the confirmation ran; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-210 (2026-12-24, the owner, on the six rules proposed: "yes do them all as long as its realistic to use"; v57) The
S-1/F-1 short's rules, logged before any return of 2022-25 is read.** D-209's run (`20261224_1952_financing_paths`): no
split artefacts, Yahoo and Tiingo agree; with membership decided by day 0, the 20-day short nets +8.8% after 1% and 50%
borrow [+0.5%, +16.0%], family p 0.000 against a luck line of 2.71, +4.8% at 100% borrow, its book +18.1% a year (Sharpe
1.05, max drawdown -18.5%); nothing was recommended because half the names trade under $250k a day (the tradable half: +4.6%,
inside luck). The owner accepted a capacity-capped book instead of a liquidity filter ("i think its a good strategy, they
dont need to be at most three rules").
- The rules, in `services/financing_rules.py`, digest a0bcc0619e68d083a37efff99e2c0a8aa36e39c7cb59a1ff8432ae5dc45d953a: R1 hold 20 days, entry at the close the day after the filing
  date; R2 hold 20, cover the day after the next pricing; R3 hold 60, cover at pricing; R4 hold 20, only if the prior 20-day
  return less XBI is above -12.68% (D-209's lower third, frozen); R5 hold 60, the same floor; R6 hold 20, entry at the open.
  Common: original S-1/F-1, the universe as it stood that day, a short hedged by XBI, a vanished name counts 0, 1% a round
  trip, borrow 50% (stress 100%); the book: equity / 10 a position, never above 10% of the 20-day median dollar volume,
  skipped under $2,000.
- The test (`audit/confirm_financing.py`, ONCE; a marker refuses a second run without a recorded reason): filings
  2022-01-01 to 2025-12-31, prices to 2026-04-30; each rule against 500 placebo draws (the same stocks on random days of
  2022-25, 20 or more trading days from any financing); CONFIRMED when Holm over the six at one-sided 2.5% rejects and the
  mean trade after 1% and 50% borrow is above 0; the family test (the largest t of the six) beside it; books at $100,000 and
  $1,000,000 with the volume cap, showing the dollars actually at work. Then, for confirmed rules only, the 2026 look
  (filings to 2026-09-30, prices to 2026-12-15), one-sided 5% each.
- Beside it, discovery only (`audit/mechanics_probe.py`, from disk): reverse splits, lockup expiries, the first S-1/A, repeat
  issuers; a pass there lists an idea for its own logged rules (D-211), never for trading.
- The live monitor (D-209) fixed: a daily index not yet published (SEC answers 403) is skipped, dates are New York dates;
  its printout carries the six rules' exits, filters and sizing.
