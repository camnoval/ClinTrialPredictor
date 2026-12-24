# Handoff archive 21: the full entries of D-200 RESULT and D-201

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-23 (D-202), when the current file reached its 1,000-line
cap; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's one-line summary.
It holds step 3(c)'s labels (D-200 RESULT) and the backtest's reading of D-200's scope (D-201).

**The 2026-12-23 conversation** (D-200 RESULT on; base snapshot `trial_pos_full_20261222.zip`; gate 1699 GREEN at the start;
`date` gave 2026-12-23 04:26 UTC, the evening of 22 December on the owner's clock).

**D-200 RESULT (2026-12-23, the assistant; committed before any price, size or return was read) Step 3(c) labelled: history
127 of 168 trials with a first main-result release, extension 67 of 166.** D-184's rules unchanged, the sheet's text only, each
queue in filing order to its first yes; 8 batches of 41 to 42 trials, each saved as done; while labelling only the two sheets and
the scope file were open. History 195 rows (yes: met 64, missed 27, unclear 36; no 68); extension 214 rows (yes: met 38, missed 12,
unclear 17; no 147). Commitment `docs/market_reaction/commit_d200.json`: answers digests history afda40c1a6f0ccf3...,
extension 5006f4c5ce9cdc7d... (`market_verify.answers_digest`, every sheet row, unlabelled ones blank). Calls to know: rule 3's
wrong day 0 taken for 8-K copies dated after the press release they carry (6 history rows; APEX ends with no event); "full" or
"complete results" first unless the text shows an earlier readout (as D-184); sibling trials settled from the releases' own text
(FIT 047 and 048; COPERNICUS and GALILEO). Earlier sheets' answers on 5 answered rows: 3 agree, 2 now no on stated text (RALLY's
interim of July 2021; POWER's "final results"). The extension's share (40%) sits under D-200's assumed 55% to 75%: most of its
no rows are another trial of the same company (rule 1, 92 of 147). Sandbox smoke (no figure): the gate counts 496 + 0.88 x 125 =
606.0 against 591. The owner's run is the count of record.

**D-201 (2026-12-23, the assistant; built before any return of these events is read; v33) The backtest reads D-200's scope.**
D-199's driver, built before D-200, needed every sheet row answered up to its first yes: the 333 history and 60 extension trials
D-200 leaves blank would have stopped it (exit 3) before the count. Built: `market_history.labelling_scope` (D-200's rule on
`priced_queue.csv`) and `scope_queues` (the scoped queues; fail closed on a scoped trial without a queue or any answer outside the
scope); the driver stops unless the scope file equals the rule and each scoped queue its listed length. 2 tests, 5 planted
breakages caught (restored in a `finally`); smoke on the real sheets, labels and priced queue (D-184's sized events stubbed, the
run held at the gate): the accepted path counts as above, five planted file breakages each stop it. No rule changed. Gate 1702.
