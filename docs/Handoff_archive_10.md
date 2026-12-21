# Handoff archive 10: the full entries of D-167 to D-168 RESULT 2

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-169), when the current file reached 945 of
its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each
decision's one-line summary. It holds D-167 (with its resume note), D-167 RESULT, D-168, D-168 RESULT and
D-168 RESULT 2 with every figure, quote and correction as logged. Search by decision number.

**D-167 (2026-12-18, owner; fixed before the run) The linking rethink: the widened population, a
document-first diagnostic, hand labels for a local scorer.** After D-166 RESULT the owner: "i think
we really need to relook into how we're getting these announcement/readout dates ... thats a
pitiful share of trials matched right now. think harder, use what we have first but truly think
much larger"; then, on the three decisions: "i agree with those decisions the ai model can use for
training but not in the day to day and it must be free i cant use api calls its disabled by
administrator, think intelligently about all of this".
- **What the files on hand showed (sandbox, documents and IDs only, no labels):** 1,676 corpus
  documents pass v19's readout-headline rules and v19 used 322; at small companies 974 and 200; 98
  small companies hold 278 such releases and matched nothing. In a random 22 of the unused
  small-company ones, about 11 are first readouts of nameable trials (PULSAR, ONWARD, PRESERVE 1,
  Liberatus, VERONA, KARISMA, AM-125). Only 254 openings cite an NCT number, while full-text search
  found 512 trials' numbers and v19 re-finds 154. Matched releases fall a median 60 days after
  primary completion (p90 176). The loss is mostly in linking, not in the absence of announcements.
- **Decision 1, the widened population:** every trial whose outcome the model never saw: an ACTUAL
  primary completion on or after 2017-01-01 (to 2025-09-30), any start before the boundary, an
  ACTUAL start after it; never a trial on endpoint met's training side. Same model, no refit.
  `market_reaction.population_reason_widened`; step 1's `--population widened`; the base figures
  stay printed beside.
- **Decision 2, AI only for training labels:** an AI (the assistant, in conversation, free) labels
  the training sheets; what assigns releases to trials day to day is rules and a local fit only,
  with no API call and nothing paid. The labels' precision is measured on fresh sheets, as before.
- **Decision 3, the diagnostic first (built, v3):** every readout-looking release against every
  trial of its company whose window holds it, the evidence measured strongest first: the NCT number
  anywhere in the full text; the trial's own study code (the sponsor's study ID or a secondary ID,
  already on disk in `rows__id_information.csv`) anywhere in the full text, matched whole ignoring
  separators; the acronym in the headline; a drug with its condition in the headline, the condition
  by its words, its MeSH term, or an abbreviation the document or the trial's title defines ("(PAH)");
  a drug in the headline; a drug further down the text. A placebo (each release against the next
  company's trials) gives each level's chance rate. Flags beside: phase conflict, another NCT
  cited, an extension or age mismatch, days from primary completion. v19's rules run on the same
  trials, and each release they leave unused gets the rule that refused it. Nothing is assigned;
  no label is read by the diagnostic.
- **The sheets it writes (for the assistant's labels):** a training sheet (up to 20 releases per
  evidence level, seed 20261221, each with up to three candidate trials: which one, if any, does
  it announce?) and a recall sheet (50 trials, phase 2 or later, 35 small and 15 big, seed 20261222,
  with every readout-looking release of their company in their window: which, if any, is the
  readout; "none found" checked on the web). The recall sheet gives what no run has measured: the
  share of trials with an announcement at all, and how many a rule catches.
- **Next, after the labels:** the scorer (the evidence above as inputs, fitted locally on the labels
  of the training sheet and sheets 2 to 4), sibling trials competing for a release with a margin
  rule, then a fresh precision sheet and a fresh recall sheet as the test, then steps 3 and 4 again.
- **Thinking larger, logged for later:** readouts from about 2008 to 2016 scored by rolling-origin
  models (each trial by a model trained only on outcomes known before its primary completion); every
  8-K and 6-K exhibit of these companies, not only phrase hits; the 10-K and 10-Q narrative ("in March
  2021 we announced topline results"); outside SEC later. Never: events found from price spikes
  (selection on the measured return), except as a recall check.
- **Built:** `services/market_linking.py` (8 tests; seven planted breakages caught, one left
  equivalent), `market_reaction.population_reason_widened`, step 1's flag and its training-side
  exclusion, `audit/link_diagnostic.py`, `scripts/run_market_linking.ps1` (gate, step 1 widened,
  the corpus rebuilt for the widened windows with the old corpus copied to the run folder, the
  diagnostic). Smoke on fabricated, real-shaped files; identical across hash seeds. The hygiene
  name checker flags every name inside a function called `top`: renamed `strongest`.

**D-167, the run resumed (2026-12-18, owner):** the owner stopped v3's run at the corpus step
(13:28:47) and asked for a script from that point on, without the gate ("the run checks always pass
and take awhile its worth skipping usually anyway"). `run_market_linking.ps1` (v4) takes
`-ResumeFrom latest` (a new run folder copies step 1's files from the newest *_market_linking
folder holding them, and steps.txt says so) and `-SkipGate` (the gate left out, recorded in
steps.txt). The stopped corpus step loses nothing: its queries and documents are cached, and the
corpus file is written only at the end. The assistant's view, logged: skipping is safe when a zip
changes only a runner; when it changes Python code, the install gate is what catches a broken install.

**D-167 RESULT (2026-12-18, owner's run `20261218_1710_market_linking`, v4, resumed from
`20261218_1326`; gate skipped by the owner): the widened population, the corpus, the diagnostic,
and the assistant's labels of both sheets.**
- **Step 1, widened:** 58,531 trials (41,731 in D-154's base; 16,800 added; none on the training side).
  Reachable 6,407. D-159's rule (industry-led base): gap 0.080, passes. The script still prints the
  population-based gap (0.104) under the heading "the rule": a stale label since D-159, to fix.
- **The corpus:** 454 companies, 2,343 ranges (158 queries new); 10,722 documents (1,123 fetched).
- **The diagnostic:** 10,846 US-route trials (phase 2 or later: base 4,948, added 1,806); 1,870
  readout-looking releases, all with a candidate. Strongest evidence: NCT number 284 (unique 208),
  study code 72 (65), acronym 211 (202), drug and condition 332 (252), drug in the headline 160 (105),
  drug further down 418 (202), nothing 393. Placebo (another company's trials): 0.1% or less at every
  level down to drug in the headline, 0.9% for drug further down: chance across companies is not the
  risk. Unique earliest releases: 420 trials at drug and condition or stronger, 474 with drug in the
  headline; v19's rules match 433 here (369 in the base, as before). v19's misses among releases
  with a single strong candidate: an earlier release already taken 183, no drug in the headline 137,
  an acronym not named 68, condition not in the headline 32. NCT cited anywhere: 266 trials, v19 142.
- **The training sheet (140 releases, the assistant's labels):** the top candidate was this trial's
  first readout for NCT 11 of 20, study code 16 of 20, acronym 12 of 19, drug and condition 9 of 18
  (12 with any candidate), drug in the headline 1 of 18, drug further down 0 of 19, nothing 0 of 18;
  unsure 8. The errors: later releases (21: an NCT or acronym is also cited by follow-ups and
  congress releases), releases about a trial outside the population (40: a sibling with the same drug,
  or a trial not registered here), not a result (14). A junk acronym ("COVID-19") was counted as a name.
- **The recall sheet (50 random phase 2 or later trials, 35 small, 15 big):** a readout-looking
  release in the list 9 (8 of 35 small, 1 of 15 big); a public readout outside the list 13; none
  found 18; unsure 10. The 13: not on an SEC filing 4 (APOLLO, checked on the web: Alnylam's own site,
  while Arbutus, its licensor, filed an 8-K about it; PANTHER; two AbbVie toplines), channel unknown 3,
  outside the window 2 (an early stop before it opened; a final topline 5 days after it closed), the
  sponsor at the readout differs from today's 2 (GALLOP: AnaptysBio, now Vanda; LARIAT: Reata, now
  Biogen), the headline rules refused an 8-K cover or deck 2 (AMPLIFY, ATLAS). Most of the 13 are from
  the assistant's knowledge, not checked; marked so in the file.
- **Reading:** recall, not linking, is the larger loss. Of trials with a known public readout, the
  list held 9 of at least 22. In the corpus, 31 of 50 trials had no readout-looking release at all.
  The linking loss is real but second: later releases and outside trials, both fixable by a scorer
  that takes each trial's earliest release and refuses a headline that names another trial.
- **Rough size (from 50 rows, wide intervals):** small companies about 23% in the list now (8 of 35),
  about 37% with the SEC-side fixes, about 51% with company releases; on 1,525 small phase 2 or later
  trials, roughly 350, 550 and 800 events. Big companies add events with little signal per event.
- Kept: `docs/market_reaction/linking_training_assistant.csv`, `linking_recall_assistant.csv`.

**D-168 (2026-12-18, owner; fixed before the run) The overnight run: the any-filer search and the
web archive probe.** The owner asked how much data company press releases take and whether they can
be had reliably; the assistant: not reliably (newswire listing pages are scripted or bot-protected,
their terms forbid automated collection, acquired companies' sites are gone), while two SEC-side
steps are; then: "give me something to run that would take awhile ... make sure it works so it doesnt
break down within the first 5 minutes im gone".
- **Any filer (`audit/search_all_filers.py`):** for each of the widened population's reachable trials,
  SEC's full-text search across every filer's 8-Ks and 6-Ks, primary completion minus 120 days to plus
  540, for the trial's NCT number, study codes and drug codes (letters with digits), at most four
  queries a trial; then the documents those hits name (at most 25 a trial, other filers first).
  Why: Arbutus's 8-K dated Alnylam's APOLLO, Zai Lab's release Karuna's EMERGENT-2. A hit from any
  filer may date a readout; the stock stays the sponsor's at the time. Order: phase 2 or later small
  sponsors first. Hits are written as they come. Nothing is matched; no label is read.
- **The web archive probe (`audit/probe_web_archive.py`):** for D-167's 50 recall trials (the 13
  outside the list first), whether the Internet Archive's CDX index holds a Business Wire,
  GlobeNewswire or PR Newswire address naming the sponsor in the window, with a readout-like slug.
  A measurement of the route, not a build: at most 150 minutes, one request a second, failures
  recorded and never fatal.
- **The runner (`run_overnight.ps1`):** keeps the computer awake while it runs; the search is rerun
  up to 6 times, 15 minutes apart, after a stop (it resumes from the cache); the probe runs once.
- **Built (v5):** `services/market_anyfiler.py` (6 tests), the two scripts, the runner. Smoke on
  stand-ins: SEC refusing a query's text (recorded, the run goes on), a rerun served from the cache,
  the probe through timeouts, 503s and error pages. `market_prices.NAME_STOP` gains "therapies" and
  "therapy" (generic, like "therapeutics").

**D-168 RESULT (2026-12-19, owner's run `20261218_2018_overnight`, v5; gate 1592 GREEN): the run
ran to its end, and the search's recall was broken by the assistant's query.** Steps: the gate (exit
0), the search (20:19 to 02:20, exit 0), the probe (to its 150-minute limit, exit 0); VS Code closing
hid only the console.
- **The search:** 12,931 trials (OTC ADR 2,085, big 8,412, small 2,434), 40,003 queries (NCT 12,931,
  study code 19,387, drug code 7,685), 39,942 requests, none refused: 334 hits on 200 trials (NCT 25,
  study code 56, drug code 253); 86 trials with another filer's hit; 131 new documents. None of the 13
  recall trials found. **The fault:** of 266 trials whose NCT number the corpus proves stands in a
  release inside the window, the NCT search found 6. The query sent SEC's forms filter, which D-159
  RESULT 3 had logged as dropping what it should keep (17 of 19 controls found without it, 0 with it).
  The assistant reused the constant without rereading that result, and built no positive control into
  the run, so nothing stopped it in its first minutes.
- **The probe (Internet Archive):** 286 of about 500 requests answered 503 (with 504s and 502s); 18
  trials probed before the limit. Real finds among them: Wave's SELECT-HD release on GlobeNewswire
  (2024-06-25), a later APOLLO results release on Business Wire (2018-03-14); the address-word filter
  is loose (Wave matched "SecondWave", UroGen "Neurogene"). Reading: the route exists but is throttled
  at one request a second; a build would need far slower pacing and a stricter name match.
- **v6, the correction:** the forms filter is not sent (forms filtered on each hit, as the corpus
  sweep always did); 20 positive controls (NCT-in-text pairs from the linking run's `link_pairs.csv`)
  run first, and the search stops at once (exit 2, not retried) unless it finds 75%; the probe runs
  only with `-Probe`. Smoke: controls pass on a working stand-in, stop at once on a broken one; 10-K
  hits filtered out locally.

**D-168 RESULT 2 (2026-12-20, owner's run `20261219_1638_overnight`, v6; gate 1593 GREEN): the
any-filer search works.** Controls 20 of 20, then 40,064 requests (16:43 to 23:46), none refused, 7
queries truncated: 34,232 hits on 3,797 of 12,931 trials (29.4%; small 1,333 of 2,434, big 2,264 of
8,412, OTC ADR 200 of 2,085); by kind NCT number 3,083 hits on 842 trials, study code 1,969 on 468,
drug code 29,180 on 3,107; another filer's hit for 1,743 trials. 8,479 new documents (other release
5,945, results release 2,524). Of D-167's 13 missing readouts, 5 now have hits: Wave's SELECT-HD
(2024-06-25), Annamycin's (the wider window), ATLAS (UroGen's own filings), GALLOP (AnaptysBio, the
sponsor at the readout) and LARIAT (Reata, likewise); APOLLO, PANTHER, the two AbbVie readouts,
AMPLIFY, CASCADE, ASSENT and NasoVAX still none. Sandbox count on the two files: trials with an NCT
number or study code in a readout-looking 8-K or 6-K, 474 (small 236, big 228); with the linking
run's corpus evidence, 482 in all, 161 of them new.
