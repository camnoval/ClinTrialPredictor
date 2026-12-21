# Handoff archive 9: the full entries of D-163 RESULT to D-166 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-18 (D-167), when the current file reached 970 of
its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each
decision's one-line summary. It holds D-163 RESULT, D-164, D-165, D-165 RESULT, D-166 and D-166 RESULT
(the 2026-12-18 session) with every figure, quote and correction as logged. Search by decision number.

**D-163 RESULT (2026-12-18, owner's run of v19 in `20261216_2253_market_reaction`; gate 1553 GREEN):
matched; sheet 4 FAILS at 72%.** Negative control 0; positive controls 154 matched again, 44 to the
same document. Development check: sheet 2 (the owner's) yes -> same document 28, another 1, none 3;
no -> same 2, another 7, none 9; sheet 3 (the assistant's) yes -> same 36, another 2, none 1; no ->
same 7, another 2, none 2. Phase 2 or later: found 345 of 4,948 (met 103 of 1,096, 9.4%; not met 44
of 556, 7.9%; gap 0.015, passes); small 209 of 1,180 (gap 0.018), big 136 of 3,768 (gap 0.022);
phase 1 or none 24 of 3,443; by NCT 31, by drug 338.
- **Sheet 4** (50 rows, seed 20261220, phase 2 or later, sheets 2 and 3 excluded; 36 small, 14 big,
  16 with an acronym): the owner asked the assistant to judge it and accepted its reading in advance.
  Read from each document's opening in the corpus beside the trial's title, acronym, conditions, phase
  and drugs, with same-company documents nearby; four registry facts checked by web search (rows 3,
  12, 26, 39). The trial links in the sheet could not be opened: the fetch tool refused them
  (PERMISSIONS_ERROR, links only from a message or a search result), against the owner's note.
- **36 right, 14 wrong: precision 72% [58%, 83%], NOT GOOD** (the rule allows 5). With an acronym 11
  of 16, without 25 of 34; small 26 of 36, big 10 of 14. Across the cycles: 64% (v17), 78% (v18), 72%
  (v19), each on a fresh 50; no gain since v18 beyond sampling noise.
- **The wrong 14:** (a) the same drug's other trial at the same company, 7: rows 1 (OSMO, not the
  safety-syringe study), 20 (AGAVE-201, not the phase 1/2), 24 (the phase 2, not its extension), 25
  (notalgia paresthetica, not cholestatic pruritus: one word of two sufficed, D-163's allowance), 33
  (GEMINI, not EVOLVE, named in the title), 36 (CAHtalyst adult, not pediatric, named in the title),
  39 (Study 501, not 502: the registrations share title, condition and drug; only the sponsor's study
  id differs); (b) not a result, 4: rows 11 (last patient visit), 19 (year-end update, results "on
  track"), 30 (an emergency use authorisation), 46 (data to be released in two days); (c) the right
  trial, the wrong document, 3: rows 27 (a deck six months after a topline not in the corpus), 32
  (updated data at a congress), 35 (blinded pooled data a month before the topline, which is in the
  corpus). All five acronym errors are (b) or (c).
- **Counted right, judgement calls:** row 21 (an interim week-8 topline; the week-16 primary came
  later), 17 (a congress release; the abstract may have been public days earlier), 26 (an early-stop
  notice came a month before the topline).
- **Day 0, beside the question:** 3 of the 36 right documents were filed 3 to 6 days after the release
  they carry (rows 3, 4, 37: a 6-K filed late, a release first filed with quarterly results, an 8-K on
  its fourth business day). D-159 fixed day 0 as the filing date, so D-154's -1 to +1 window would
  miss those reactions. Not sized on the population (a sandbox count gives no figure).
- Kept as `docs/market_reaction/handcheck_4_assistant.csv`. No further matcher cycle (D-163). The
  owner decides whether the precision is accepted as dilution; the assistant recommended accepting it
  as a logged override for a report-only reading, with the attenuation stated, a second look on the
  107 hand-verified pairs of sheets 2 to 4, and day 0 taken from the release's own date where the
  document gives an earlier one, all fixed before any price is read.

**D-164 (2026-12-18, owner; after D-163 RESULT) The precision is accepted as dilution; steps 3 and 4
go ahead under three conditions.** The owner: "i agree, this is all just to justify the historical value
of the model's market predictions, its better to have the investor news be accurate than any signal
exist (false positives are worse here than false negatives) ... these trial results are really only
being used for their dates so we can see buying before/after. remember the core mission here, the model
isnt using this data to predict whether its a success or not".
- **An override of D-154's 10% rule for step 2's hand-check, logged as made after the result** (the
  second, after D-159's re-basing). Report-only, as D-154. Read: a wrong pair mostly pulls the reading
  toward zero (a false negative); the one route to a false positive is a sibling trial's news, so the
  conditions below guard that side.
- **Conditions, fixed in step 3's build before any price is read:** (1) the reading states the
  attenuation (about 28% wrong pairs on sheet 4); (2) a second look on the 107 hand-verified pairs of
  sheets 2 to 4, and an edge is claimed only if both looks agree in sign; (3) day 0 is the release's
  own date where the document gives one earlier than the filing, else the filing date.
- **Unchanged (D-154 (d), D-118):** announcements give only the day; labels are read only for step 4's
  validity check; the prediction is the registration-only model's.

**D-165 (2026-12-18, owner; rules fixed before any price is read) Steps 3 and 4 built, with D-164's
conditions and three legs; guidance timing next.** The owner asked when readouts are known in real
life and whether a trade could be timed as one would be ("the purchasing pattern should be similar to
what the best move would be in real life"), chose "Go now with the three legs (fixed offsets); guidance
timing built next", then: "do what you proposed and step 3 and 4 with it built in. take your time, i can
give diagnostic runs as well especially of the data. i want progress and i want it truly measured. i
think those compilation sites would be very useful, but im sure theres a free version out there
somewhere of the catalyst calendars".
- **Day 0 (D-164 (3)):** the earliest date the document's opening states 1 to 14 days before the
  filing in a dateline-like context (a newswire dateline, "On <date>, the Company announced", "press
  release dated <date>", "Issued: <date>", an 8-K cover's period of report); else the filing date; a
  weekend or holiday moves to the next trading day. Rehearsed on documents only: sheet 4's rows 3, 4
  and 37 move to their release dates; row 14's balance-sheet date does not move anything.
- **The legs (D-165), in XBI trading days, close to close, abnormal return against XBI:** run-up (-60
  to -2), announcement (-2 to +1: D-154's days -1 to +1), after (+1 to +20); hold-through (-60 to +20)
  printed with no verdict; the S&P 500 beside on the announcement leg. Fixed offsets assume the date
  was roughly known (roughly true for small biotechs; slightly optimistic); guidance timing comes next.
- **Step 3, prices:** Yahoo's daily chart (adjusted closes), one request per symbol for 2015-01-01 to
  2026-12-15, at most one a second, each response cached in `data\market\prices\` and pinned by
  SHA-256 (`prices.manifest.jsonl`); XBI and the S&P 500 checked first. Excluded and printed: a symbol
  Yahoo holds no data for; a parent-table symbol whose Yahoo company shares no distinctive word with
  our row (a reused symbol); anything not a USD equity; D-154's split check. **The rule (D-154,
  unchanged):** NOT GOOD if over 10% of v19's phase 2 or later events lack days -1 to +1; step 4 then
  does not run. Expected beforehand: Yahoo drops many delisted and acquired companies (D-156), so the
  rule may fail; the run lists every symbol lost by events, to choose a second source on evidence.
- **Step 4, the reading:** the registration-only endpoint met model refitted on the training side with
  the served attempt's family and candidate (`metrics.json`); it must reproduce that file's
  registration-only Brier and AUROC within 0.001, else the run stops. (a) D-154's validity check on the
  announcement leg (met minus not met, company-clustered interval wholly above 0, else stop). (b) Per
  leg: Spearman and the top-minus-bottom quarter gap with company-clustered intervals; the verdict on
  the quarter gap at 98.3% (95% shared among three legs: the owner's false-positive preference): NOT
  PRICED if wholly above 0; PRICED if below the no-pricing benchmark (the quarters' predicted gap
  times the leg's met-minus-not-met); else INCONCLUSIVE. An edge is claimed for a leg only if it is
  NOT PRICED, the phase-rate control shows no slope, and the 107 hand-verified pairs
  (`docs/market_reaction/verified_pairs.csv`) agree in sign on both statistics. Combined, phase 2 or
  later decides; small and big apart; phase 3 beside; phase 1 apart; OTC ADR has no events (D-159).
- **Expected (the assistant's view):** (a) passes if the days are real; most legs INCONCLUSIVE at this
  size; if anything, the run-up leg is where information the market already holds would show.
- **Built:** `services/market_prices.py`, `services/market_reading.py` (19 tests; ten planted
  breakages caught, after two tests were strengthened), `audit/fetch_prices.py`,
  `audit/read_market_reaction.py`, `scripts/run_market_reading.ps1`. Smoke on fabricated, real-shaped
  files: step 3's rule failing (exit 3), (a) failing, the reproduction check failing, each stopping
  as written; a stand-in for Yahoo (a 429 waited out, a no-data answer cached, an error page refused
  and never cached, a dropped connection waited out); identical output across hash seeds.
- **Catalyst calendars (researched for the guidance step):** free ones exist (Benzinga's FDA calendar
  with estimated readout dates and a historical tab; RTTNews' 30-day list; Fintel's; community
  scrapers built from the registry and 8-Ks). Their history shows the final date, not what was
  expected then: a look-ahead in a backtest. The as-of sources are the companies' own dated guidance
  (in the corpus's cached full texts) and archived snapshots of a free calendar (the Internet
  Archive; coverage and terms to check); for the forward test, a free calendar saved daily is as-of
  by construction.

**D-165 RESULT (2026-12-18, owner's run `20261217_2332_market_reading`, v1; gate 1573 GREEN in the
`.venv`): step 3 NOT GOOD on coverage, 44 of 345 (12.8%); step 4 did not run.** XBI and the S&P 500:
3,006 days each, 2015-01-02 to 2026-12-15. 160 symbols, 146 with data, 14 without: every one delisted or
renamed after its readouts (events lost: ITCI 6, OCUP 6, ZEAL 5, ALLK 5, TBPH 3, GTHX 3, AERI 3, SGEN 2,
XLRN 2, BPMC 1, GRTX 1, CERE 1, NGM 1, KRTX 1; TBPH was bought by Zymeworks and delisted on 2026-09-23,
checked on the web, past the assistant's knowledge). Every parent-table symbol Yahoo held passed the
reuse guard. Day 0 moved to the release's date for 59 of 369 matched events (1 day 39; 2: 5; 3: 6; 4: 2;
5: 3; 6: 4) and 18 of 107 verified pairs. Phase 2 or later: priced 301; no data 39; lacking days -1 to
+1 4; split check 1 (IMNN, 2024-07-30). Priced by label: met 86 of 103 (83.5%), not met 38 of 44
(86.4%), no label 177 of 198 (89.4%); small 178 of 209, big 123 of 136; phase 1 or none 23 of 24;
verified 89 of 107. No return was read: the returns file holds them without labels or predictions,
and the assistant read only its status columns.
- **Reading:** the loss is acquisitions and delistings (Yahoo drops a history when the symbol leaves,
  as D-156 expected). It barely follows the trial's own outcome (83.5% against 86.4% priced), but an
  acquisition is selection on later news (Karuna, Cerevel, Intra-Cellular and Seagen were bought
  after good data), so those stocks matter most for the run-up and after legs.
- **The split check** excluded IMNN on 2024-07-30; a real one-day spike that reversed the next day
  looks the same. One event; the rule stands as fixed; noted.

**D-166 (2026-12-18, assistant, within D-154's step 3; the rule unchanged, fixed before the rerun, no
return read) Coverage fixes: a renamed symbol and two free second sources.**
- **Renamed:** OCUP is fetched as IRD (Nasdaq Equity Corporate Actions Alert #2024-513: Ocuphire became
  Opus Genetics, symbol IRD from 2024-10-24, same CUSIP); the reuse guard still applies (the parent
  row names Opus Genetics). `services/market_prices.RENAMED`, each row with its source.
- **Second sources, only for symbols Yahoo holds nothing for:** Tiingo (the owner's free token, passed
  through the environment only, never written) first, then Stooq (no key). A source is used only if,
  on the controls AXSM and VRTX, its daily returns correlate with Yahoo's at 0.99 or more over 2019 to
  2024 on each. A delisted symbol's series is used only if it ended before 2026-12-01 (a reused
  symbol trades on) and, for Tiingo, its company name passes the reuse guard (Stooq gives no names).
  The returns file records each event's source. Status "no data at Yahoo" now reads "no price data
  (Yahoo nor a second source)".
- **Arithmetic:** the rule allows at most 34 of 345; the rename alone gives 38 if Yahoo files Ocuphire's
  history under IRD; the second sources must find at least 4 of the other 32 lost events.
- **Built (v2):** the renames, Stooq's and Tiingo's parsers, the agreement and ended checks (4 tests);
  `audit/fetch_prices.py` asks them; `run_market_reading.ps1 -TiingoToken`. Smoke against stand-ins:
  both sources used; a refused token (HTTP 401: the source not used, nothing cached); Stooq asking for
  a key (not used); a still-trading Stooq series refused as a reused symbol; the token in no file.

**D-166 RESULT (2026-12-18, owner's run `20261217_2353_market_reading`, v2; gate 1577 GREEN in the
`.venv`): step 3 PASSES; step 4 reads INCONCLUSIVE on every leg.** Step 3: Tiingo passed its controls
(AXSM and VRTX, agreement 1.0000 over 1,509 days) and priced 12 of 13 delisted symbols (G1 refused
by the name check; Galera not found); Stooq answered an HTML page and was not used; IRD carried
Ocuphire's history. Lacking days -1 to +1: 9 of 345 (2.6%); priced met 102 of 103, not met 43 of 44.
Step 4: the registration-only model REPRODUCED (Brier 0.2152, AUROC 0.700 on 3,950 test trials;
86 features, trained on 7,303). (a) PASSES: met minus not met on the announcement +29.4 points
[+19.3, +38.1] (small +33.1, big +25.7); the model's AUROC among these events 0.670. (b), phase 2 or
later, combined, matched look (n 336, 146 companies): run-up Spearman -0.006 [-0.138, +0.120],
quarter gap +11.6 (98.3% [-16.3, +43.7]), benchmark +4.7; announcement +0.072 [-0.041, +0.180],
gap +1.2 ([-25.4, +38.9]), benchmark +10.6; after +0.104 [-0.019, +0.231], gap +4.1 ([-8.3, +17.1]),
benchmark +1.9; all INCONCLUSIVE; no phase-rate slope in the deciding rows; the verified look (102)
inconclusive too. One sub-slice read NOT PRICED (phase 3, after leg, gap +13.3, 98.3% [+0.1, +27.4]):
a printed beside-row among about thirty, not a decision, and not claimed.
- **What inconclusive means here:** the intervals are far wider than the gap a market ignoring the
  model would show (announcement: +10.6 against an interval 64 points wide), so neither "priced" nor
  "not priced" was reachable. Arithmetic from these figures (approximate): if prices ignored the model,
  the announcement Spearman would be about 0.04 to 0.08 (the model's AUROC 0.67 times how much the
  outcome moves the price; the announcement returns' spread is 68 points, median move 13); seeing it
  needs roughly 1,400 to 4,000 events, against 336. The test could not have decided at this size.
- **The assistant's mistake:** §8 says to work out the gain a comparison could show, from figures
  already printed, before building it. "Inconclusive is likelier" was written beforehand (D-154,
  D-165), but the event count needed was never computed. It would have shown before the build that
  this sample cannot answer the trading question.
- **What stands:** the event pipeline works end to end (corpus, matcher, day 0, prices), checked by
  (a): the days carry the outcome. The model's edge over base rates is untouched by this result.
