# Handoff archive 14: the full entries of D-181 to D-183

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-184), to give the conversation room in the
current file; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds D-181 (the plan in events), D-182 (step 1 by verifying every link, its rules,
and the labels) and D-183 (the reading built; spot check or waiver). Search by decision number.

**D-181 (2026-12-20, owner; closes this conversation) The backtest is counted in events; one-sided 95%; the
plan for the next conversation, with an optimistic opener.** The owner, on D-180 RESULT's "about 20 years":
"i dont get how this can take 4-8 years as a best case to demonstrate edge with backtesting, surely theres
another wa". The assistant agreed the unit was wrong: a forward test waits for events, a backtest uses those
already past. In events (the assistant's arithmetic from D-180 RESULT, S11 on companies under $10 billion,
best case): about 920 needed at the measured jump; about 390 correct ones once wrong links (35%) are seen to
carry no signal; about 310 one-sided; about 270 correct in hand. The owner: "yes do it, make sure its an
optimistic opener, i like the realism of this conversation, but the last initial prompt was a
self-pessimistic model which got us in this situation. document our conversation extensively and set us up
for success both in the training and real world for the next converasiton with best practices".
- **Decided:** one-sided 95% for the trading test (we test only for a positive edge); the plan in §6
  ("NEXT CONVERSATION STARTS HERE"); the working practices added to §7 (size in the unit that decides,
  measured noise, realistic not defeatist, restores in a `finally`) and the lessons to §8.
- **This conversation, start to end (D-175 to D-181; archives 12 and 13 hold every entry in full):**
  - *The review (D-175, D-176):* the owner's doubt was right. The trial-level event reading could not decide
    at any free sample: the outcome explains about 4% of a readout's return variance; the Spearman is not
    zero under full pricing; the quarter gap rested on a few moves; met trials were 1.7 times as likely to
    have a found event. The owner: trading first; the model frozen; design advice unaffected.
  - *The trading test (D-177, v14):* ten strategies (five retail long only, five institutional long and
    short), chosen before 2022, confirmed after, with a luck line. Every one failed sizing; nothing above the
    luck line; the later half near zero. The assistant's mistake: building a test whose failure the figures
    on disk already showed (§8, D-177 RESULT).
  - *The forward freeze and the sizing (D-178, v15):* the owner's point that the October 1 data are already
    a forward freeze; 42,221 predictions hashed (20,486 genuinely forward). Twelve splits and five holds:
    only a few days around the readout comes near reach; posting entry and long holds are out; the rank
    split best, the binary 0.5 call worst. Two misses: stale records let into the freeze; raw-prediction
    splits flattered by phase.
  - *Why a strong predictor is a slow trade (D-179):* separation, not certainty (top fifth against bottom
    about 34 points); a stock's readout move scatters widely; few tradable readouts a year; a strict
    standard. 95% adopted; the website goal stated and parked. Third miss: the few-days spread was assumed,
    not measured (95 points real for small sponsors).
  - *Who moves (D-180, v16):* SEC share counts times actual closes. Over $10 billion no move; under $10
    billion the readout moves the stock (+38.9 [+22.1, +58.6]); $300 million to $2 billion the most (+65.4).
  - *Events, not years (D-181):* the backtest is within reach in the best case with more correctly dated
    events (rolling-origin history to 2008, better recall, foreign filers sized), out of reach if the market
    prices half of what the model knows; the readout-time model is the lever that raises the ceiling.
- **What the next conversation inherits, on the owner's machine:** every run folder of this conversation
  (`20261220_1629_trading`, `20261220_1714_forward`, `20261220_1748_company_size`); the frozen forward
  predictions and their manifest; prices with volume for about 300 symbols; company facts for 273 companies;
  gate 1631 with this delivery (v17: the handoff, archive 13 and its test; nothing else changed).
- **The opener for the next conversation** (given to the owner with this delivery): optimistic and realistic,
  starting at §6's step 1, with §7's practices.

**The 2026-12-20 conversation, continued in a new one** (D-182 on; base snapshot `trial_pos_full_20261220.zip`,
gate 1631 GREEN in the sandbox at the start; `date` gave 2026-12-20 23:21 UTC). The `_start` snapshot was
attached first (gate 1608, log ending at D-175) and caught by the count before anything was read.

**D-182 (2026-12-20, owner; rules fixed before any label exists) Step 1: the jump on clean links, by verifying
every event's link; the assistant labels, the owner spot-checks.** The owner, on the assistant's proposal:
"youll label the sheets, carry on. if we need more events we can also dig further worst case scenario".
- **Why (the assistant's correction of D-181's arithmetic, from D-180 RESULT's figures):** the 310 needed
  are correct events in a CLEAN sample; the 270 in hand are correct events inside a sample whose 146
  wrong ones add a readout window's scatter and no jump. While they stay in, the 416 are worth about
  416 x 0.65 squared = 176 clean events (equivalently about 730 events at 65% right would be needed). The
  65% is one 60-row sheet (39 right, about [52%, 76%]), never measured on these events. Removing the
  wrong links is worth about 94 clean events with no new data; the planned reading on the 0.80 pairs
  alone could not tell +48 from +39 (about plus or minus 26 on about 200 events) and is folded in as a check.
- **The sheet (built, v18; `scripts\run_verify_sheet.ps1`, local, no network):** every priced phase 2 or
  later event of D-180's run at a company under $10 billion (416) or of unknown size (182), sized by
  D-180's own code (`size_by_company.size_events`, moved out of `main` unchanged); the run stops unless
  the band counts reproduce D-180 RESULT's. BLIND: no return, price, prediction, ticker, size or label
  on it; rows ordered by a hash of the pair. Each row: the trial's registration beside the release's
  opening and endpoint sentences; two questions (first main-result announcement? yes/no; the primary
  endpoint met/missed/unclear); earlier sheets' answers on the same pair shown, never taken.
- **Labelling:** the assistant, once, from the release text only (the snapshot in the sandbox holds
  D-180's returns file; the assistant does not open it while labelling: blinding by commitment, the spot
  check the guard). The owner's spot check: 50 rows drawn by a seed from the SHA-256 of the finished
  answers; the assistant's labels stand at 47 of 50 or better, else the owner labels the rest.
- **The reading (next delivery; rules fixed now), in order:** (0) the labelled sheet's pairs are the
  built sheet's (hash); (1) the spot check; (2) the release's outcome used beside the registry's only at
  90% agreement where both exist; (3) controls: positive, the 102 hand-verified pairs' jump above zero
  (D-164); negative, the rejected links' jump (the dilution assumption: if its point is half the clean
  jump or more, wrong links carry signal and are kept, the backtest sized as a mixed sample) and the clean
  events' placebo window, days -30 to -27 (if its 95% interval excludes zero, the jump is not read as
  the readout's); (4) PRIMARY: the clean jump, met minus missed, days -2 to +1 against XBI, verified-correct
  events under $10 billion, company-clustered bootstrap; best case its point, realistic case its one-sided
  95% lower bound; step 4 takes both, and the clean events are the backtest's events (unknown-size events
  join after step 3 sizes them); (5) beside: the 0.80 look, D-180's +38.9 reproduced, clean events by band.
- **Sizing (D-180 RESULT's figures; one-sided 95%, 80% power, S11, best case):** correct events needed
  about 310 at a clean jump of +60 (wrong links carry nothing: 38.9 / 0.65), 480 at +48, 730 at +39, 2,250
  at +22; four times as many at half priced. Expected width: about plus or minus 22 with registry labels
  (about 105 clean labelled events), about 14 with the release's outcomes (about 270).
- **What each outcome changes:** near +60, about 270 correct in hand against 310 and steps 2 and 3 need
  tens more; near +40, the 2008 to 2016 history must roughly double the clean events; below about +30,
  no free backtest decides at the best case and the readout-time model comes first. The owner: more
  events can be dug for if needed.
- **Built (v18):** `services/market_verify.py` (9 tests; ten planted breakages caught, restored in a
  `finally`), `audit/build_verify_sheet.py`, the runner. Smoke on fabricated, real-shaped files (a
  foreign filer, a company without facts, a phase 1 event, an unpriced one, a hand-verified row, a
  BioSpace release, a pair an earlier sheet judged): the DIFFERS stop, then the sheet, identical across
  three hash seeds. No figures. Gate 1640.

- **D-182, the labels (2026-12-20; the owner's run `20261220_1841_verify_sheet`, v18, gate 1640 GREEN in the
  `.venv`):** the sheet REPRODUCED D-180's population (745 priced; bands 155, 162, 99, 147, 182) and holds 598
  rows (full text cached for all; 36 releases shared by two or more trials; earlier answers on 95 pairs). The
  assistant labelled every row from the sheet's text only, never opening the returns file (in the first
  turn, before the sheet existed, it had printed eight rows of the previous snapshot's returns file while
  checking its shape). Labels: first main-result announcement 446 yes, 152 no; of the yes, the release states
  met 246, missed 70, unclear 130. Agreement with the earlier sheets on the same pairs 93 of 95 (both
  differences from the stricter "first" wording: a congress release and an interim analysis). The no rows
  are mostly another trial of the same company, a congress or follow-up release after the topline, an
  interim or pre-completion update, or a filing that is no readout (quarterly results, a meeting, a database
  lock); one yes-looking pair has the wrong day 0 (row 336) and is a no. Commitment before the draw: SHA-256
  of the answers `99a966b51f3f46bed1480477e453f13c47937f8d27657147e9619b2e5c1ee2ab`; the labelled sheet is held
  back from the owner until the spot check returns. The owner's blind spot check: 50 rows
  (`verify_spotcheck_owner.csv`), drawn by that digest. Not a figure yet: the share of yes rows under $10
  billion and the jump wait for the reading (next delivery, after the check).

**D-183 (2026-12-20, owner: "lets say i agree") The reading built; the spot check or a logged waiver.** Read as
the go to build the reading now, with the spot check's outcome still the owner's: the run takes exactly one of
`-Spot <filled sheet>` (D-182's rule: 47 of 50) or `-WaiveSpotCheck` (every printed line then carries
"UNVERIFIED LABELS", and steps.txt records the choice). D-182's "beside" is built as: the registry's label
first, the release's stated outcome filling gaps only at 90% agreement; the registry-only jump printed beside.
- **Built (v19):** `audit/read_clean_jump.py` (integrity: sheet hash, same pairs, the committed answers
  digest, the draw re-derived; then the spot check by row order; D-180's +38.9 reproduced or stop; controls
  before the primary: positive (hand-verified pairs above zero) and the placebo window stop the run, the
  rejected links' jump decides the sizing; the primary with S11's correct events needed at the point and the
  one-sided lower bound, and at half priced), `scripts\run_clean_jump.ps1`, the labelled sheet and the
  commitment in `docs\market_reaction\`. 4 more tests in `test_market_verify.py`; nine planted breakages
  caught, restored in a `finally`. Smoke on fabricated, real-shaped files with a stand-in fit: the D-180 stop,
  a failing spot check (exit 3), the accepted path and the waiver, identical across three hash seeds. No
  figures. Gate 1644.
