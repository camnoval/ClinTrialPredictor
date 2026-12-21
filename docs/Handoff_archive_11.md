# Handoff archive 11: the full entries of D-169 to D-173 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-174), when the current file reached 945 of
its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each
decision's one-line summary. It holds D-169, D-169 RESULT, D-170, D-170 RESULT, D-171, D-171 RESULT, D-172,
D-172 RESULT, D-173 and D-173 RESULT with every figure, quote and correction as logged. Search by number.

**D-169 (2026-12-20, assistant, within D-167's plan; rules fixed before any test sheet) The scorer and
the assignment (v7).** `services/market_scorer.py`: a logistic regression fitted locally
(scikit-learn) on the assistant's 140 training releases (D-167) and the 150 pairs of sheets 2 to 4
(`docs/market_reaction/handcheck_pairs_all.csv`, built from their files); 21 inputs named in full
(the evidence of D-167, the readout headline, a results release, a filer other than the sponsor, the
candidate count, rivals at the same level, an earlier strong release, five day bins). Rules: the
threshold is the lowest whose out-of-fold precision (5 folds grouped by release) reaches 90%, else
nothing is assigned; a release goes to its best candidate if it clears the threshold by a margin of
0.20 over the runner-up, or to each candidate named by an identifier (NCT number, study code,
acronym) above the threshold; never at evidence 'nothing'; each trial takes its earliest assigned
release. Also: an 8-K or 6-K whose opening is the form's cover is read from its first Item 7.01,
8.01 or 2.02 (D-167 RESULT: AMPLIFY, ATLAS); an acronym that names one of the trial's conditions is
dropped ('COVID-19'); candidates are the company's trials in the wide window plus every trial whose
search hit the document. `audit/link_assign.py` writes the events in the shape steps 3 and 4 read
and two fresh test sheets drawn after the fit (60 events, seed 20261223; 50 trials, 35 small and 15
big, seed 20261224), from releases and trials no label touched. Steps 3 and 4 still read day 0's
text from the corpus file only: the any-filer documents must reach them before the reading (next).
`run_market_assign.ps1`: local only, a few minutes. 6 tests; six planted breakages caught after one
test was strengthened.

**D-169 RESULT (2026-12-20, owner's run `20261220_1106_market_assign`, v7; gate 1600 GREEN): 333
events at a measured precision of 85%; recall low.** 10,846 trials; 19,201 documents (corpus 10,722,
any filer 8,479); 2,983 releases scored (2,975 readout-looking), 39,469 pairs. The fit: 2,355
labelled pairs (159 right); out of fold, threshold 0.80 the lowest reaching 90% (precision 0.93,
recall 0.48; at 0.50: 0.83 and 0.77). Strongest inputs: another NCT cited (-1.97), a phase conflict
(-1.70), released 0 to 60 days after completion (+1.69), rivals at the same level (-1.66), released
over 365 days after (-1.58), condition in the headline (+1.50), study code (+1.27), NCT number
(+1.03). Events: 333 (phase 2 or later 310: base small 157, base big 107, widened small 25, widened
big 21); by evidence NCT 113, acronym 94, drug and condition 88, study code 36; from any-filer
documents 29 (another filer's 8).
- **The precision sheet (60 events, the assistant's labels):** 51 right, **85% [74%, 92%]**, below
  the 90% the fit promised: by evidence study code 4 of 4, NCT 15 of 17, acronym 17 of 21, drug and
  condition 15 of 18. The 9 wrong: a later release whose first is not in the documents 6 (HONOR, DAPA-HF,
  ALPHA, SOPHIA's final OS, DAPA-CKD after its early stop, PROTECT's two-year results), another trial
  of a big sponsor 2, a regulatory opinion 1. The earliest-release rule cannot see a first release that
  was never collected.
- **The recall sheet (50 trials):** 1 assigned (right). Of the 21 trials with releases listed, the
  readout was in the list for 5, and the scorer assigned 1 of them (missed: KRYPTOS in a two-trial
  release, Kamada's T1D top-line 246 days after completion, EFZO-FIT, an interim stop); 15 had none
  in the list; 1 unsure. The 29 with nothing listed were not checked.
- **Reading:** at the owner's precision the free SEC sources give about 300 to 350 events, a quarter
  of the roughly 1,400 the market test needs; loosening the threshold to 0.50 adds perhaps 200 at
  lower precision. Steps 3 and 4 on these events would repeat D-166 RESULT's inconclusive reading.
- Kept: `docs/market_reaction/link_test_precision_assistant.csv`, `link_test_recall_assistant.csv`.

**D-170 (2026-12-20, owner; fixed before the run) Steps 3 and 4 on the scorer's 333 events.** The
owner: "it doesnt necssarily need the nct trial number in it thats okay if is actual. lets see the
results with what we have". The events already need no NCT number (220 of 333 have none: acronym 94,
drug and condition 88, study code 36, others 2); the 0.80 cutoff is the scorer's confidence, fixed by
D-169's rule. The reading runs on D-169's events unchanged, with D-154's, D-164's and D-165's rules;
the attenuation is now taken from D-169 RESULT's precision sheet (9 of 60 wrong) instead of sheet 4.
Step 3 reads day 0's text from the any-filer documents as well (`fetch_prices.py --extra-docs`); its
"matched" look is labelled "matched" (no longer "v19"). **Expected beforehand (D-166 RESULT's sum):**
about 300 priced phase 2 or later events against roughly 1,400 to 4,000 needed: most likely
INCONCLUSIVE on every leg; only a gap far larger than the no-pricing benchmark could read NOT PRICED.
`scripts/run_market_results.ps1`. One test.

**D-170 RESULT (2026-12-20, owner's run `20261220_1145_market_results`, v8; gate 1601 GREEN): every leg
INCONCLUSIVE, as expected; the direction positive throughout.** Step 3: 168 symbols, 165 priced
(Tiingo 16 used); phase 2 or later 302 of 310 priced (8 lacking, 2.6%); day 0 moved for 46 of 333.
Step 4: the model REPRODUCED; (a) PASSES: met minus not met +33.4 points [+20.3, +48.9] (small +48.3,
big +18.1); the model's AUROC among these events 0.597. Phase 2 or later, combined (n 302, 137
companies): run-up Spearman -0.006, quarter gap +5.8 (benchmark +5.6); announcement Spearman +0.081
[-0.031, +0.200], quarter gap +10.7 (98.3% [-31.9, +57.1]) against a benchmark of +11.6; after
+0.025, gap +1.3 (benchmark 0.0); hold-through +0.084, gap +26.3 (benchmark +18.4). Big companies on
the announcement: Spearman +0.141 [+0.006, +0.274], but the phase-rate control shows a slope there.
The hand-verified look (102) agrees in sign on the announcement (+0.032, +7.4).
- **The owner: "these results may be good already though i feel like youre being too dismissive".**
  The fair reading: the verdict stays INCONCLUSIVE by the rules, yet the point estimates sit where an
  unpriced edge would put them (the announcement gap +10.7 against +11.6; the Spearman near the
  0.04 to 0.08 the assistant's sum gave for prices ignoring the model), in both readings (D-166 RESULT
  +0.072, here +0.081; the two share most events). One-sided, a Spearman this large without any
  relation would come about 1 time in 12; three legs and two overlapping runs weaken that further.
- **What would settle it:** if the true Spearman is near 0.08, about 1,000 to 1,600 priced events
  (80% power at 95% to 98.3%): three to five times today's.

**D-171 (2026-12-20, owner; a measurement before any build) The news and release sites probe.** The
owner: "try it across all of those sites, map it out, and determine the best path". What the
assistant found by hand: BioSpace publishes monthly sitemaps (`sitemap-YYYYMM.xml`, every press
release's address with its headline as the slug and a timestamp) and a day-by-day archive back to
2005, and hosts newswire releases verbatim; its news story on APOLLO is dated 2017-09-20, the day
SEC filings missed. The probe (`audit/probe_news_sites.py`, `services/market_newsites.py`) asks ten
sites (BioSpace, Fierce Biotech, Fierce Pharma, GlobeNewswire, PR Newswire, Business Wire, Endpoints
News, STAT, PMLive, Clinical Leader) for robots.txt, follows only the sitemaps it lists or allows,
one request a second, at most 30 minutes and 600 sitemaps a site, and measures each on what is
known: the scorer's events (an address naming the company with readout words within 5 days),
D-167's 13 readouts SEC missed, and coverage by label (met against not met: a news site covers
what is newsworthy). Left out on purpose: sources that list only approved drugs (drugs.com's
timelines), a selection of winners. The best path is chosen from the map the run prints. 3 tests;
smoke on stand-ins (a site answering, one forbidding, one unreachable; robots.txt honoured; years
outside 2016 to 2026 skipped). `scripts/run_news_probe.ps1`, up to about five hours, kept awake.

**D-171 RESULT (2026-12-20, owner's run `20261220_1203_news_probe`, v9; gate 1604 GREEN): BioSpace is
the path; the probe's match was too loose.** Open: BioSpace (robots.txt and 137 sitemaps in 2
minutes; 484,236 addresses 2016 to 2026), PR Newswire (600 of 4,511 sitemaps in 11 minutes, 731,495
addresses, unfinished), STAT (40,141), PMLive (25,386). Refused with HTTP 403: Fierce Biotech, Fierce
Pharma, GlobeNewswire, Business Wire, Endpoints News; Clinical Leader lists no sitemap. Events found
(company word, readout words, within 5 days): BioSpace 217 of 317 (68.5%; met 77 of 112, not met 20
of 38), STAT 39, PR Newswire 17, PMLive 10; SEC-missed readouts "found": BioSpace 11 of 13.
- **The assistant's correction (sandbox, on the hits file):** the readout words included "results",
  "data", "trial" and "study", so quarterly results and conference notices counted. With a strict
  test (topline, primary endpoint, met or missed, results or data from, and no "financial results",
  "quarter", "to present", "conference"), the first hits that survive: BioSpace 137 of 317 events
  (a floor: only each event's first hit was kept), SEC-missed readouts 2 of 13 at BioSpace, 1 at PR
  Newswire, 1 at STAT. The lean toward met trials (68.8% against 52.6%) is measured on the loose
  match and must be measured again on the strict one.
- **Reading:** BioSpace is the one open, complete, dated archive (it carries the newswires' releases);
  the others are closed or partial. Its value is the trials SEC holds nothing for, which this probe
  did not measure (it measured overlap with known events).

**D-172 (2026-12-20, owner: "do it, i think it would be good and we can probably get over the 1000
threshold, especially with more recent trials"; rules fixed before the run) BioSpace readout releases,
then the scorer again.** `audit/fetch_biospace.py` (`services/market_biospace.py`): from BioSpace's
sitemaps (cached by D-171's probe), a page is selected when its slug reads as a readout by the strict
test (topline, primary endpoint, met or missed, results or data from; never quarterly results, an
upcoming presentation, a conference, an inducement grant, an appointment, an offering), names one of
our sponsors by a name word no other sponsor has within its first six words, and falls in a wide
window of one of that sponsor's trials. Each page is fetched once (one a second, cached, robots.txt
honoured); its headline and the article after it (not the page's menus) and its own publication date
go to `data/market/biospace_docs.csv` in the corpus's columns and to `data/market/docs`. The scorer
(`link_assign.py --extra-docs`) then runs on the corpus, the any-filer documents and BioSpace; its
fit adds D-169 RESULT's 60 precision labels to the training labels; fresh test sheets (seeds 20261225
and 20261226) exclude every trial and release labelled before. New: the lean check (phase 2 or later,
share with an event, met against not met; D-159's 0.10). Prices wait for the new precision sheet.
The population's primary completion still ends at 2025-09-30 (D-154: outcomes must be labelled), so
"more recent trials" means those up to then. 3 tests; smoke on stand-ins. `scripts/run_biospace.ps1`.

**D-172 RESULT (2026-12-20, owner's run `20261220_1236_biospace`, v10; gate 1607 GREEN): BioSpace
fetched; the threshold rule halved the events.** 454 sponsors, 478 unique name words; 484,237
addresses; selected 2,698 (left out: not a readout slug 469,975; no single sponsor 10,448; outside
the windows 1,115); 2,697 pages in 45 minutes, all HTTP 200 (2016 32, 2017 142, ..., 2024 375, 2025
322, 2026 182). The scorer: 21,898 documents, 5,035 releases scored, 63,329 pairs; 2,415 labelled
pairs (210 right). Out of fold, 0.80 gave precision 0.90 (rounded; below 0.90 unrounded), so the rule
took 0.90 (0.91, recall 0.19): **171 events** (phase 2 or later 160; BioSpace 112, corpus 55, any
filer 4); lean check met 4.3% against not met 2.3%, gap +0.020. **Reading:** a rounding-width change
in the labels moved the threshold from 0.80 to 0.90 and halved the events; the rule has a cliff. The
test sheets drawn at 0.90 are not labelled (they test a set nobody will use).

**D-173 (2026-12-20, assistant; before any new test sheet) The trade printed, the threshold the
owner's.** `link_assign.py` prints, at every threshold of the grid, the events (all, phase 2 or
later), the fit's out-of-fold precision and recall, and the lean gap; `--threshold` (runner
`-Threshold`) uses the owner's in place of D-169's rule, logged as an override; BioSpace's releases
are read when present. Test sheets are drawn at the threshold used. No price is read.

**D-173 RESULT (2026-12-20, owner's run `20261220_1435_market_assign` at the owner's 0.50; gate 1607
GREEN): 848 events, measured precision 65%.** The trade (events, phase 2 or later; out-of-fold
precision; lean gap): 0.30 1,051 (919; 0.78; +0.073) ... 0.50 848 (761; 0.82; +0.070) ... 0.80 475
(443; 0.90; +0.043) ... 0.90 171 (160; 0.91; +0.020). At 0.50 by source BioSpace 452, corpus 295, any
filer 101; lean check met 17.5% against not met 10.4%, gap +0.070. **The precision sheet (60, the
assistant's labels, `link_test_precision_2_assistant.csv`): 39 right, 65%**, far below the fit's
0.82 (no BioSpace release was among the training labels). Wrong: another trial of the same drug or
company 12, a later release 5, not a result 4 (a cash disclosure, voting results, half-year results,
an announcement of results to come). By the scorer's probability: 0.80 or more 22 of 27 (81%), below
17 of 33 (52%); by evidence: acronym 8 of 8, drug and condition 14 of 20, NCT number 12 of 19, drug
further down 3 of 8. **Reading:** what the test can detect grows with events times precision squared
(a wrong pair dilutes the gap): 0.50 gives 761 x 0.65^2 = about 320, 0.80 gives 443 x 0.81^2 = about
290: the same power, with fewer sibling-trial errors (the one route to a false edge, D-164).
