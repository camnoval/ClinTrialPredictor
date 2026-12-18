# Handoff archive 8: the full entries of D-159 to D-163

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-18 (D-163 RESULT), when the current file reached
972 of its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps
each decision's one-line summary. It holds D-159, D-159 RESULT, D-159 RESULT 2, D-159 RESULT 3, D-160,
D-160 RESULT, D-161, D-161 RESULT, D-162, D-162 RESULT and D-163 (the 2026-12-16 session and its
2026-12-17 part) with every figure, quote and correction as logged, in the order logged (D-160 follows
D-159 RESULT 3). Search by decision number.

**D-159 (2026-12-16, owner; step 2's rules fixed before its run) Step 1's rule re-based to
industry-led trials; step 2 built.** The owner: "i think this is a reasonable re-basing even though
its after seeing results, this is syntax and logic. the 10 point limit was arbitrary anyway. i
think lets keep going".
- **The re-based rule:** step 1 is NOT GOOD if, among industry-led trials, the reachable share
  differs by more than 10 points between met and not met (combined over small, big and OTC ADR
  decides). The 10 points are kept as fixed in D-154 (the owner called them arbitrary and did not
  change them). The population-based gap stays printed as information. Chosen after D-158 RESULT
  showed 0.026 against 0.115; the reason is D-158 RESULT's arithmetic (no full mapping could pass
  the population base), logged as the owner's decision.
- **Step 2, the announcement day, by SEC's full-text search** (efts.sec.gov, the endpoint behind
  EDGAR's search page; filings from 2001; one GET per query, restricted by CIK and dates), for
  every reachable trial on a US route. Per trial, at most two queries, in order: (1) its NCT
  number in the company's filings inside the search window; (2) if none, its drug names AND a
  direction-blind readout phrase ("topline", "top-line", "primary endpoint", "results from the
  Phase"; never "met" or "failed"). A hit counts only if its filing's root form is 8-K or 6-K
  (or their amendments). The event is the earliest hit's filing date; how it was found (NCT or
  drug) is kept.
- **Drug names:** the trial's interventions typed drug, biological, genetic or combination
  product in its experimental arms (all arms when it has none typed experimental), with their
  other names; excluded: placebo, vehicle, saline, sham, standard or usual care, best supportive
  care, and names under 4 characters; at most 10, in AACT's order. Registration data, used only to
  find the day, never as an input.
- **Changed from D-154 (fixed now):** day 0 is the filing date. The search returns no time of day,
  so D-154's "after 16:00 Eastern moves day 0" cannot be applied; the -1 to +1 return window
  already covers an after-hours filing.
- **The rules (D-154's, unchanged):** NOT GOOD if the found share differs by more than 10 points
  between met and not met among the reachable US-route trials (combined decides; small and big
  printed); NOT GOOD if over 10% of the owner's 50-row hand-check are not this trial's readout.
  The hand-check sheet: 50 found events drawn with a fixed seed, each with the trial's
  ClinicalTrials.gov link, the company, the filing date and form, a link to the matching document
  and how it was found, and one question; no label in it.
- **OTC ADR trials:** no SEC filings, so no search here; their announcement days need company
  sources (Rule 12g3-2(b) English releases), not built in this step. They stay measured in step 1.
- **Pinning and pace:** every response cached in `data\market\efts\` under its request's hash,
  with a manifest of SHA-256s; a rerun reads the cache and asks again only for what is missing;
  at most 5 requests a second, with backoff; the contact email in the User-Agent (D-142).
- **Built (v10):** `services/market_events.py` (drug names, with a bracketed name searched as its
  parts, "Zanubrutinib (BGB-3111)" as "Zanubrutinib" and "BGB-3111"; the two queries; the
  response parser, refusing an error page; the 8-K or 6-K filter; the hand-check draw; 10 tests);
  `audit/find_announcements.py`, run by `run_market_reaction.ps1` after step 1; section 8's rule on
  the industry-led base (D-154's base printed as information); D-158 RESULT's seven resolution
  fixes (2 tests); archive 7 (D-156 to D-158 RESULT, verbatim). Smoke against a stand-in for the
  search: a trial found by its NCT number, one by drug name with a 10-Q hit ignored, an OTC trial
  skipped, a rerun served wholly from the cache with identical events, an error page retried then
  stopped with nothing cached, a placeholder contact refused.

**D-159 RESULT (2026-12-16, owner's run `20261216_2253_market_reaction`, v10; gate 1534 GREEN in the
`.venv`): step 1 PASSES on the industry-led base; step 2 stopped on HTTP 403.**
- **Table:** 99 of 99 US rows resolved, 5 by the tie-break (Allergan plc, Intra-Cellular, Galera,
  Sorrento, Ocuphire: two CIKs each, the one reporting at each trial's date). Newly reaching a
  stock through the table: US 3,331, OTC ADR 1,459.
- **Step 1, mapped:** reachable 9,850 (met 1,262, not met 679, no label 7,909). THE RULE (D-159):
  among industry-led trials met 70.3% (of 1,796), not met 67.1% (of 1,012), gap 0.032: PASSES. By
  group, each from its own base: small 1,948 of 4,148, met 57.4%, not met 52.0%, gap 0.054; big
  6,443 of 6,852, 97.6% and 98.1%, gap 0.005; OTC ADR 1,459 (met 137, not met 113, by construction).
  The population-based gap (information): 0.119.
- **Step 2:** 9,850 routed trials, 8,391 on a US route with a CIK, 1,459 OTC ADR (not searched).
  Stopped at a drug-name query ("Fexofenadine tablet dosing" OR "Osimertininb tablet dosing" ...)
  with HTTP 403 after six waits totalling about two minutes; fewer than 500 responses had been
  fetched (no progress line printed). SEC's block after a rate-limit breach lasts about ten
  minutes, so the waits were too short; a refused contact is unlikely since earlier requests
  passed. Nothing about the found share was read.
- **Fixed in v11 (before any step-2 result):** at most 3 requests a second; a 403 is waited out
  (60, 300, 600 and 600 seconds) and SEC's own wording printed each time, telling a rate limit from
  a refused tool; progress every 200 responses with elapsed minutes; the cache count at the
  start. And a recall fix found from the failing query: doses and dose-form words are dropped
  from the searched names ("Fexofenadine tablet dosing" searches as "Fexofenadine"; "80mg" and
  "200 mg" go, a code name's digits stay: "MK 3475"), 1 test. Smoke: two 403s waited out with
  identical events after; a persistent 403 stopped cleanly, printing SEC's message.
- **The rerun reuses the run folder** (step 1 is not repeated): `audit\find_announcements.py
  --run-dir probe_results\20261216_2253_market_reaction`.
- **v11's run (2026-12-16, owner's console, 23:17):** 120 responses cached from v10's run; 8
  more fetched, then HTTP 403 with the page "Access Denied ... Reference #18..." (the network
  edge's generic block, not SEC's documented "Request Rate Threshold Exceeded"), unchanged through
  the 60 and 300 second waits. Both runs stopped at the same point in the trial order, 16 minutes
  apart: a block on the query's text would do that, a time-based block would not, but the run
  cannot tell. SEC does not list the endpoint among its documented APIs (web, 2026-12-16), so it
  may also refuse bulk use outright. **v12:** `find_announcements.py --diagnose` finds the first
  request not cached, prints its trial, names and full query, then sends a minimal query for the
  same company and window and, 30 seconds later, that request, and prints both answers; it
  caches nothing. A and B both 200: time-based, lifted; A 200 and B 403: the query's text is
  refused (then the query is changed, before any step-2 result is read); both 403: the address
  is still blocked. If the endpoint refuses bulk use, the fallback is SEC's documented archive
  (the 8-K and 6-K documents themselves, matched locally): heavier, costed before any build.
- **v12's diagnosis (2026-12-16, owner's console):** 128 responses cached. The first request not
  cached: NCT02908750, CIK 901832 (AstraZeneca), drug names "Fexofenadine | Osimertininb |
  Mucinex Allegra Select Rugby | TAGRISSO", 162-character query. A (a plain "topline" query, same
  company and window): HTTP 200. B (that query): HTTP 403 "Access Denied". **SEC's edge refuses
  that query's text, not the address.** The likely trigger: "Select" beside OR and quotes reads
  like a database command to a web firewall. **v13 (before any step-2 result was read):** words a
  firewall reads as commands (select, union, insert, update, delete, drop, exec, execute, declare,
  cast, alter, create, truncate, script, having, where) are dropped from searched names, and runs
  of hyphens collapsed (1 test). And a 403 is now checked: after 30 seconds a plain query for the
  same company and window is sent; if it passes, the query is recorded as refused and the run
  goes on (the trial counts as not found, every refused query printed with its trial, the count in
  the summary); if it fails, the address is blocked and the waits apply as in v11.
- **v13's run (2026-12-16, owner's console):** no query refused; 1,800 fetched in 15 minutes (about
  2 a second) beside 122 from the cache, then the owner's connection failed to resolve
  efts.sec.gov (DNS) and the run crashed with a traceback. **v14:** a dropped connection (DNS,
  reset, timeout) is waited out (10, 30, 60, 120, 300, 600 seconds, each printed), then the run
  stops cleanly; the rerun resumes from the cache. Smoke: two drops waited out, a lasting one
  stopped cleanly.

**D-159 RESULT 2 (2026-12-17, owner's run of v14 in `20261216_2253_market_reaction`; gate 1536 GREEN):
step 2 ran to the end; every found day came from the NCT search; the drug-name half found
nothing, because its query form was wrong.** 14,153 fetched and 2,080 from the cache in 174
minutes; no 403, no refused query, no dropped connection; 0 malformed hits of 2,013 in all; 37
trials with no searchable drug name; no query needed a second page.
- **Found 512 of 8,391 (6.1%), all by NCT number, none by drug name.** Combined: met 116 of 1,125
  (10.3%), not met 57 of 566 (10.1%), no label 339 of 6,700 (5.1%), gap 0.002, passes. Small 272
  of 1,948 (met 20.8%, not met 24.8%, gap 0.040); big 240 of 6,443 (8.3%, 6.7%, gap 0.016). By
  phase: phase 3 222 of 2,038 (10.9%), phase 2 154 of 1,946 (7.9%), phase 1 74 of 3,373 (2.2%),
  phase 4 1 of 368. Counted hits per found trial: 1 for 219, 10 or more for 24.
- **The bug (the assistant's):** about 7,900 drug queries of the form ("a" OR "b") AND ("topline"
  OR ...) returned nothing, and the whole run returned only 2,013 hits. SEC's FAQ (fetched
  2026-12-17): every term is required by default, "the AND command is neither required nor
  recognized", OR goes between alternatives, and brackets are not documented. The form was
  built without a test against the live search. The NCT half stands; the drug half was not run
  in any meaningful sense, so the 512 and the rule's pass describe the NCT search only.
- **v15 (before any drug-found event exists):** step 2 runs in three passes: (1) every trial's NCT
  number (cached); (2) the query form chosen by recall on 20 positive controls (trials whose
  announcement filing the NCT search found, seed 20261217, each queried by its drug names on that
  filing's day; found = the same filing returned), across four variants: the FAQ's flat form
  ("a" OR "b" "topline" OR ...) and a grouped form (brackets without AND), each with and without
  SEC's forms filter (8-K, 8-K/A, 6-K, 6-K/A); the rule, fixed now: the most controls found wins,
  ties to the forms filter first (it cuts pages) and the flat form first (documented); none found
  by any variant stops the run; the choice is saved in the run folder and reused; (3) drug names
  for the trials still unfound, in the chosen form. Progress by trial count (owner's question:
  the requests ran past the assistant's under-10,000 estimate; pages were not counted in it). 3
  tests. Smoke against a stand-in that ignores AND and brackets as SEC's FAQ says: the flat form
  with the filter chosen, its drug pass finding its trials, a 10-Q left out by the filter, a
  rerun reusing the choice and the cache.
- **The hand-check waits:** the 50 rows are drawn from all found events, which v15 will change.

**D-159 RESULT 3 (2026-12-17, owner's run of v15; gate 1539 GREEN): step 2 found 6,549 of 8,391, and
the hand-check FAILS.** Pass 2's controls: the flat form found 17 of 19 without the forms filter,
0 with it (SEC's forms parameter does not filter as assumed), the grouped form 0; flat without the
filter chosen. Pass 3: 7,898 fetched, 105,225 hits, 0 malformed, none refused. Found 6,549 (512 by
NCT, 6,037 by drug): met 87.4%, not met 82.2%, gap 0.052 (small 0.019, big 0.070); phase 1 found
71.6%; 2,053 found trials had 10 or more counted hits.
- **The hand-check (50 rows, the owner asked the assistant to look first):** opened and read:
  row 1 Sanofi Q1 2017 results (no); row 5 Aerie, this trial's topline, cites NCT03233308 (yes);
  row 8 Minerva, roluperidone phase 3 topline, 2020-05-29 (yes); row 10 ViiV, TANGO phase 3
  topline, cites NCT03446573 (yes); row 17 AstraZeneca, Fasenra's EGPA approval, our trial
  (ORCHID) only in its references (no); row 25 Sanofi, nirsevimab's BLA acceptance, no dupilumab
  in it (no). By file name, not opened: 17 rows named as quarterly or annual results releases
  (no). So at least 19 of 50 wrong (the rule allows 5): NOT GOOD. The assistant's estimate: 3 to 5
  of 50 right, mostly the NCT-found (3 of 4 right).
- **The second bug (the assistant's), from row 25:** the flat form ("a" OR "b" "topline" OR ...)
  did not require a drug name: a filing with only a readout phrase matched. Pass 2 measured recall
  only (a known filing returned), which this looseness passes; it never measured whether a
  filing WITHOUT the drug stays out. A negative control was missing.
- **The fetch tool:** it opens only links written in a message or returned by a search, not links
  in an uploaded file; the owner pasted the columns. The returned pages ignore the length limit,
  so opening 50 would have exhausted the assistant's context: the clearly named rows were marked
  from their names, and that is stated.

**D-160 (2026-12-17, owner: "fix them all in the most complete fashion ... think creatively about
these hiccups because longterm testing and recording successes will likely require this on an
ongoing basis") Step 2 rebuilt: a corpus of readout press releases, then a local matcher.**
- **Why:** asking the search, trial by trial, rests on query rules SEC documents loosely; both
  forms tried were wrong. Collecting per COMPANY needs only the readout phrases OR'd (no operator
  in doubt), about 450 companies instead of 8,391 trials, and the texts come from SEC's documented
  archive (fair access, 10 a second). Matching then runs locally, in seconds, with rules that are
  ours and tested, and the corpus extended monthly is the forward test's event source (Part 4).
- **Part 1, the corpus (built, v16):** `audit/build_readout_corpus.py`: for each US-route company,
  its trials' search windows merged and cut into years; a query for the readout phrases per
  range, a range past its 10 pages halved down to two weeks (none silently cut); 8-K and 6-K
  documents kept; positive controls = the earlier run's NCT-found events, each must be in its
  company's sweep; each document's text from the archive (5 a second, gzipped, a manifest of
  SHA-256s); its opening kept; results releases recognised from the opening's first 600
  characters (quarter, full year, half year, financial results, annual report, earnings, months
  ended). Writes `data\market\readout_corpus.csv`. `services/market_corpus.py`, 4 tests. Smoke:
  a 10-Q left out, a third-quarter release recognised, the control found, a rerun from the cache.
- **Part 2, the matcher (next, rules fixed before it runs):** a trial pairs with a document of its
  company inside its window that is not a results release, by NCT number, or by a drug name in the
  opening together with the trial's condition or phase; earliest such document; a negative control
  (a made-up drug matches nothing) and the positive controls checked first. Phase 1 trials kept as
  a measurement of their own (like OTC ADR): almost none get a readout release. The hand-check
  sheet will show each trial's title, condition and phase beside the document's opening, so the
  owner reads two columns instead of opening links.

**D-160 RESULT (2026-12-17, owner's run of v16; gate 1543 GREEN): the corpus.** 432 US-route companies,
2,071 ranges swept (2,071 queries, none truncated, 0 malformed) in 22 minutes; 9,595 documents on an
8-K or 6-K, 9,573 fetched from the archive: other release 5,848, results release 3,725, not text 22;
388 companies have at least one. Positive controls: 436 of the earlier run's 512 NCT-found events
are in the corpus (the rest cite an NCT number without a readout phrase, as row 17's approval did).
The owner sent `readout_corpus.csv`; the assistant read it (documents only, no trial, no label):
results releases recognised well (one enrolment release mislabelled from a quarter named in its
opening); "other release" holds approvals, rejection letters, filing acceptances, first-patient and
grant notices and slide decks beside the readouts; the openings start at the headline.

**D-161 (2026-12-17; rules fixed before the run) The matcher (`services/market_match.py`, run by
`audit/match_announcements.py`, local, no network).** A trial takes the EARLIEST document of its
company inside its window that (1) is not a results release or a slide deck; (2) has a readout
word in its headline (first 400 characters: topline, results, data, primary endpoint, readout,
met, did not meet) and no other-news word (approval, complete response letter, accepted,
enrolment, initiation, first patient, dosed, submission, designation, priority review, fast track,
breakthrough therapy, PDUFA, offering, financing, grants); and (3) names the trial: its NCT number
anywhere in the opening, or a drug name in the headline with one of its conditions or its phase
in the opening; (4) a document matched by drug name to more than 3 trials is a portfolio release
and dropped for those (an NCT match stands). Controls first: a made-up drug name must match
nothing (else the run stops); the earlier NCT-found events matched again, and to the same
document, counted. Step 2's rule (D-154, 10 points) is read on phase 2 or later trials (phase 1/2
included); phase 1 and no-phase trials are measured apart (D-160). The new hand-check sheet
(`market_reaction_handcheck_2.csv`, 50 rows, seed 20261218, phase 2 or later) shows the trial's
title, conditions, phase and drug names beside the release's headline. Checked on the real corpus
before delivery (documents only): of 5,848 other releases, 1,688 pass the headline rules; a sample
of 25 that pass was about 20 real readouts (the rest an exhibit index, an investor update, and
conference-data releases). 6 tests. Smoke on fabricated files: the negative control 0, an NCT and a
drug-with-phase match, the sheet written.

**D-161 RESULT (2026-12-17, owner's run of v17; gate 1549 GREEN): matched; the hand-check FAILS at
64%.** Negative control 0. Positive controls: of the 512 earlier NCT-found events, 208 matched again,
55 to the same document. Phase 2 or later: found 455 of 4,948 (met 132 of 1,096, 12.0%; not met 54 of
556, 9.7%; gap 0.023, passes); small 273 of 1,180 (gap 0.016), big 182 of 3,768 (gap 0.035). Phase 1
or none: 66 of 3,443. Matched by NCT 36, by drug 485. **The hand-check (sheet 2, 50 rows):** the
assistant pre-filled it at the owner's request (29 yes, 18 no, 3 unsure, each with a reason); the
owner checked it and resolved the 3 unsure as yes (rows 7, 24, 42: conference releases that were
the first readout). Final: 32 yes, 18 no, 36% wrong (the rule allows 10%): NOT GOOD. The no's: the
same company's same drug in another trial (12: rows 1, 2, 8, 10, 15, 20, 27, 29, 33, 34, 37, 48, e.g.
RATIONALE 303's release matched to RATIONALE 302, 307 and 309); a later or restating filing (3: an
8-K/A a month late, an ASCO portfolio release, an SID poster); not a result (3: dosing completed, an
EU patent, stability data). Kept as `docs/market_reaction/handcheck_2_owner.csv`.

**D-162 (2026-12-17; rules fixed before the run) The matcher tightened; the owner's 50 rows are the
development sample, and the next draw (seed 20261219, excluding them) is the test.** Rule 4 for a
drug match: the trial's ACRONYM in the opening when it has one (4 or more letters and digits), else
one of its CONDITIONS by its words (possessive or plural s dropped; for three or more words, all but
one; or the condition with punctuation removed, so "Covid19" finds "COVID-19"); a phase alone no
longer names the trial; a headline naming a phase the trial is not in rejects (PHASE CONFLICT).
Skipped: 8-K/A and 6-K/A, and openings saying "amending" or "amendment to". Non-result words added:
patents, expected, to present, will present, posters. "Presentations" (plural) counts as a slide-deck
word, read in the first 200 characters only. NOT adopted: excluding conference wording (it would
have lost rows 7, 24 and 42, all yes). Rehearsed in the sandbox on the 50 rows without acronyms
(they are on the owner's machine): all 32 yes kept, 12 of 18 no dropped; the six left (rows 2, 10,
29, 30, 33, 48) include three the acronym rule should drop (RATIONALE 307 against 303, TRANQUILITY,
TANDEM). Two over-broad words found in the rehearsal and fixed before delivery: "completion" (a
real readout says "successful completion") and "amend" (the Exchange Act boilerplate "as amended").
The run prints the development check with acronyms (each of the 50: same document, another, or
none) and writes `market_reaction_handcheck_3.csv` (adds the acronym column). 3 tests.

**D-162 RESULT (2026-12-17, owner's run of v18; gate 1552 GREEN).** Negative control 0; positive
controls 166 matched again, 46 to the same document. Development check (sheet 2, with acronyms): yes
-> same document 29, another 2, none 1; no -> same 3, another 8, none 7. Phase 2 or later: found 364
of 4,948 (met 106 of 1,096, 9.7%; not met 48 of 556, 8.6%; gap 0.010; small 0.024, big 0.025); phase 1
or none 38 of 3,443; by NCT 31, by drug 371. **Sheet 3 (50 rows, seed 20261219):** the owner asked
the assistant to judge it and accepted its calls ("we're going to assume you are correct"): 39 yes,
11 no, 22% wrong: NOT GOOD (precision 64% to 78%). Five calls rest on the assistant's recall, the
links in pasted text not being fetchable (rows 2, 11, 13, 37, 43). The no's: the same drug in another
trial with no acronym (4, 5, 9, 21, 47); a later release after an earlier topline (11, 13, 32, 43);
not a result (2, 46). Precision with an acronym 85% (17 of 20), without 73% (22 of 30). Kept as
`docs/market_reaction/handcheck_3_assistant.csv`.

**D-163 (2026-12-17, owner: "do the one last cycle here"; rules fixed before the run) The last matcher
cycle.** Without an acronym, the condition must be in the headline (first 400 characters), not only in
the opening; a condition of two or more words may miss one ("Osteoarthritis, Knee" finds
"osteoarthritis pain relief"); "program update", "business update" and "corporate update" are not
results ("Provides Update on Phase 3 PRESERVE 2 Trial" still passes). Rehearsed on sheet 2 treating
every trial as acronym-less (the worst case): 30 of 32 yes kept (lost: row 9, "PKU" for phenylketonuria;
row 24, a 6-K whose headline is cover-page text, which its acronym may rescue), 13 of 18 no dropped.
Sheets 2 and 3 are both the development sample (sheet 3's documents read from the previous run's
matches); sheet 4 (`market_reaction_handcheck_4.csv`, seed 20261220) excludes both. Known limits
left: abbreviations for conditions; a later release where the earlier topline is not in the corpus;
a company's other trial of the same drug in the same condition with no acronym. 1 test.
