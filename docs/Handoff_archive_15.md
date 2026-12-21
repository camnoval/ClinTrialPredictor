# Handoff archive 15: the full entries of D-183 RESULT to D-185 and D-182 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-186), to give the conversation room in the
current file; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds the first spot check (D-183 RESULT), the relabel rules and the fresh check
(D-184), the owner's final calls (D-185) and step 1's result (D-182 RESULT). Search by decision number.

**D-183 RESULT (2026-12-20; the owner's filled spot sheet, scored in the assistant's sandbox by the run's own
code; the run itself not made) NOT ACCEPTED: 38 of 50 on the link, 47 needed.** Outcomes agree 36 of 50. The
split: of the assistant's 35 yes, the owner agreed on 34; of its 15 no, the owner said yes on 11. Five of
those eleven have the release's own text naming another trial or an earlier readout (spot rows 18, 27, 38,
43, 44); the rest are judgment calls on "first", where the assistant's "doubt -> no" rejected congress,
detailed and long-term releases. The owner's notes: row 25 a last patient visit, row 30 no details given.

**D-184 (2026-12-20, owner: "fair") The 50 checked rows teach the rules; a fresh blind 50 tests them.** The
owner asked the assistant to tune its rules to his 50 answers until they scored; the assistant declined to grade
on the rows it tuned on (and copying them would copy his own slips, which he raised himself) and proposed this.
Fixed before any relabel or new answer:
- **Rule 1, the trial (unchanged):** the release must be this trial. A release about another trial of the
  same drug or company (another population, design, control or drug) is no, however positive.
- **Rule 2, "first" (loosened from the 50):** a congress, detailed, long-term or publication release counts
  as first unless its text points to an earlier readout ("previously announced" or "reported", "topline ...
  announced in", "updated", "additional", "final", "latest", "confirm(s) the previously").
- **Rule 3, ongoing trials:** the first efficacy data from an ongoing trial (interim included) count, unless
  the release calls them an update or a prior cohort was reported first. A filing with no result (last patient
  visit, database lock, a date for the topline, a meeting, quarterly results, a deck without the readout) is no;
  a wrong day 0 is no.
- **Outcome (the owner's convention):** met when the release says the primary was met or significant, or calls
  the trial's results positive or successful; missed when it says not met, not significant, failed or no
  effect; unclear otherwise (encouraging, promising or favorable alone; mixed co-primaries; no verdict).
- **The test:** all 598 relabelled under these rules and a new answers digest committed; a fresh blind draw of
  50 by that digest excluding the 50 already checked; the owner answers blind; for each disagreement the
  assistant shows the release's deciding sentence and the owner's final call counts; the labels stand at 45 of
  50 final agreements. Otherwise the owner relabels the assistant's no rows (D-183 RESULT's option (b)).
- **D-184, the relabel (2026-12-20, the assistant, rules above applied):** 43 rows turned yes under rules 2
  and 3; outcomes revised on 71 yes rows, 25 of them a correction of the assistant's own first pass, which had
  read a cut display and missed a verdict the sheet states in full (17 "did not meet" now missed, 8 met); the
  rest by the owner's "positive" convention. Totals: 489 yes (met 326, missed 90, unclear 73), 109 no. A text
  scan of every yes row for a verdict contradicting its label leaves six, each read (another trial named, or
  mixed co-primaries or doses). On the 50 already checked, now the learning sample: 44 of 50 agree (a
  development figure, not the test). New answers digest
  `e0693afd7d41aec6f8c56d7d971f6e23697bd613f95e7a33c44f24cf95ebb037` (`commit_d184.json`, with the 50
  excluded); the fresh blind draw of 50 sent as `verify_spotcheck_owner_2.csv`. The relabelled sheet stays
  out of the owner's hands until his answers return.
- **D-184, the fresh 50 blind (2026-12-20; the owner's `verify_spotcheck_owner_2.csv`, scored in the sandbox
  by `score_spot` against the committed digest; no run):** 39 of 50 on the link before adjudication; outcomes 34
  of 49 readable (one answer "no", unreadable). The 11 link differences: the owner yes where the assistant no on
  10, the assistant yes where the owner no on 1. Seven are rule 1 (the release itself names another trial,
  population or drug: spot rows 6, 14, 27, 32, 34, 38, and 44's other trial), three rules 2 and 3 ("updated",
  "earlier this month", no result yet: 13, 26, 35), one a judgment call (21). The owner's pattern again: a
  positive result for the same drug or company read as this trial's. Outcome differences with a stated verdict:
  31, 42, 46 (each "did not meet" or "did not reach" its primary) and 41 (unreadable). Sent for the owner's final
  calls: `verify_adjudication_2.csv`, 17 rows, each with the release's deciding text; the labels stand at 45 of
  50 final link agreements (D-184).

**D-185 (2026-12-20, owner) The final calls: the owner defers on all 17; the labels stand; the reading runs.** The
owner, on the adjudication sheet: "oh i wasnt particularly looking at the trial names, defer to what the
assistant said being right for all of these". Recorded as his final call on each of the 17 rows
(`verify_adjudication_2.csv`, final answer = the assistant's); final link agreement 50 of 50 against 45 needed;
the blind agreement, 39 of 50, stays the independent figure and is printed beside it.
- **What the check did not test (the assistant):** a reader not checking trial names cannot catch the assistant's
  own wrong-trial yeses, the costly error. Two screens of all 489 yes rows on the sheet's text instead: 12 name
  neither the NCT number nor any acronym, drug name or study code, and 21 carry a registry acronym absent from
  the release; each read, every one this trial under another name (a code against a brand or generic, a spacing
  of the acronym; condition and phase agree). No label changed. A weak screen: a sibling trial of the same drug
  and condition passes it.
- **Built (v20):** `apply_finals` in `services/market_verify.py` and the fresh draw's exclusion (2 more tests;
  four planted breakages caught, restored in a `finally`); `read_clean_jump.py` reads the D-184 labels and
  commitment, scores the blind answers and then the final calls (45 of 50); the runner defaults to the owner's
  two files in `docs\market_reaction\`. On the real files in the sandbox: pairs, digest and draw all match;
  blind 39, final 50. Smoke on fabricated files: a deferral accepted, kept flips refused (exit 3). Gate 1647.

**D-182 RESULT (2026-12-20, run `20261220_2322_clean_jump`, v20, gate 1647 GREEN in the `.venv`) The clean jump is
+46.0, one-sided lower bound +36.5; S11 needs 591 correct events at best, 936 realistic; 350 in hand.** In order:
integrity passed; labels ACCEPTED (50 of 50 final, 39 blind); D-180's +38.9 [+22.1, +58.6] on 108 and 53
REPRODUCED. Under $10 billion 350 of 416 links correct (84.1%), 66 wrong; of unknown size 139 of 182 correct
(they wait for step 3's size). The release's outcome agrees with the registry's on 182 of 195 (93.3%; 33
unclear): USABLE, so labels are the registry's and the release's where it has none. Controls: positive, the
hand-verified pairs under $10 billion +6.3 [-21.5, +30.9] on 21 and 9 (passes the sign rule; weak, 30 events);
placebo, days -30 to -27, +1.3 [-1.1, +3.9] on 226 and 89 (passes); rejected links +1.6 [-9.7, +17.8] on 9 and 3,
under half the clean jump: wrong links carry little, the backtest uses the clean events. PRIMARY: +46.0 on 226 met
and 89 missed, two-sided 95% [+35.1, +57.8], one-sided 95% lower bound +36.5. The sizing fit (registration-only,
Brier 0.2152, AUROC 0.700 on 3,950) REPRODUCED. S11 on the clean events: variance factor 5.3, readout-window spread
59.2 points, z 2.486: best case ceiling +14.0, 591 correct events needed (2,362 at half priced); realistic ceiling
+11.1, 936 needed (3,746 at half priced). Beside: the scorer's 0.80 pairs +45.4 [+29.5, +64.6] on 64 and 34; clean
events with registry labels only +41.5 [+22.9, +61.2] on 99 and 50. Clean events by band 130, 142, 78.
- **Read (the assistant):** D-182's table assumed the all-events spread (54.9); correct readouts move more (59.2),
  so at +46 the need is 591, not the table's roughly 520. The 2017 to 2025 run holds about 41 correct events a
  year under $10 billion. In hand 350, about 100 more if the unknown-size share under $10 billion matches the
  sized events' (416 of 563, 74%): about 450. Best case 591 is within reach of the 2008 to 2016 history at half of
  today's pace (about 185 more); realistic 936 is not without a second lever. Half priced (2,362 or more) is out of
  reach of any free history: the backtest can show the market ignores the model's edge, not measure partial pricing.
- **What moves it:** the needed events fall with the square of the ceiling, which is the jump times the model's
  met-rate gap between the long and short books. A readout-time model with 25% more separation cuts 936 to about
  600. The mapped population starts at 2017 completions (12,931 trials, none before), so step 3 maps 2008 to 2016
  trials to companies as well as pricing them.
