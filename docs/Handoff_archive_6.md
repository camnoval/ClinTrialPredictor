# Handoff archive 6: the full entries of D-153 to D-155 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-16 (D-157), when the current file neared
its 1,000-line cap; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps
each decision's one-line summary. It holds D-153 (the 2026-12-15 session) and D-154, D-154
RESULT, D-155 and D-155 RESULT (the 2026-12-16 session) with every figure, quote and correction
as logged. Search by decision number.

**D-153 (2026-12-15, owner) The next phase: the model against the stock market's reaction to
readout announcements, on past trials, with Yahoo's historical prices; in a NEW conversation.**
The owner: "i think the next phase is testing it against the press releases because these would
be predicting them and they would be purchasing them before the press releases regardless of
the announcements to clintrials (its the initial listing that matters more than the results
posted yknow? thats why we account for that in the data and only use things that are known
before results are posted)"; then "use the historical data from yahoo, this should all be a new
conversation though. glad the model is looking good so far".
- **Agreed reading:** every feature is known from the trial's listing before any result, so a
  prediction is effectively made before the press release. The one nuance: editable fields
  (actual enrollment and the like) show CURRENT values, which can move after a result is known;
  the registration-only model (D-118 A1) is the clean "first listing" model for this test.
- **The plan to size and fix in the next session (rules before any result):** on the test side
  (trials the model never trained on; endpoint met 3,950 started 2017 on), for trials whose lead
  sponsor is a public company: trial -> CIK (D-142's tier-A match) -> ticker (SEC's ticker
  file); the announcement day from the company's 8-K filings after primary completion (the
  pinned form indexes); the day's return against the market from Yahoo's historical daily
  prices; then the trading question: do highly rated trials see positive announcement moves on
  average and low-rated ones negative (a slope across prediction bands), where a market that
  had already priced the model's information would show none. Single-asset small biotechs are
  the clean cases.
- **Price source: Yahoo's historical daily data (the owner).** Its terms and reliability are
  the caveats to state; pin every download by hash as with every other source.
- **Open for the next session:** the registration-only endpoint met model's calibration (the
  assistant's proposal: its own shift by D-80's method on the training side, fixed before any
  outcome; the owner asked why, answered: without it its predictions run a few points high,
  as the served model's did); then Part 4's forward freeze; the December check repeats monthly
  from mid-January (`run_december_check.ps1`).

**D-154 (2026-12-16, owner; rules fixed before any result) The market reaction test, D-153's plan
signed with four changes.** The assistant proposed four steps, each with what would make it not
good and whether it can change a decision (sizing; the announcement day from SEC filings; Yahoo's
prices; the reading). The owner: "i agree, just make sure that all data that we are using would
be available upon prediction and theres no forward leaks that would discredit its share. it can
be the 154 trials for december readout the 250 trial minimum isnt necessary. if the model is
greater than that then it would be even better. the 5 other industry concentrated rule shouldnt
be a factor, do those as three separate measurements though (small, big, and combined). the
50-event hand-check does not make sense to me right now but i can check".
- **Found in the code before the plan (corrections to D-153's text):** the pinned form indexes
  hold form, company, CIK and filing date only (no 8-K items, no time, no text), so they cannot
  say which filing is a readout: step 2 fetches the filings. The registration-only variant's test
  predictions were never written (`train_target.py` writes the headline and served columns only;
  its score, attempt 3: skill +0.0747 [+0.0579, +0.0910], AUROC 0.700, calibration error 0.0367,
  uncalibrated), so step 4 refits it on the training side (deterministic, D-121).
- **Available at prediction (the owner's condition).** The prediction is made after primary
  completion and before the announcement. (a) The POPULATION is endpoint met's test side by facts
  known then: a drug trial, registered on or before its primary completion, an ACTUAL start from
  2017-01-01, an ACTUAL primary completion by 2025-09-30 (so the 365-day search window ends inside
  the pinned indexes, 2026Q3), in the features file. Endpoint met's posting rules (a posted
  analysis, a headline tier) and its gate (current primary outcome titles, editable after a
  readout) are NOT applied: posting comes after the readout and follows the outcome. So the
  December check's trials are inside the population whenever their dates fit; the owner's "154"
  is read as the size he accepts, not as a set to add. (b) The PREDICTION is the registration-only
  model fitted on outcomes known before 2017; the served model's predictions are left out of the
  reading (its editable fields are current values, which can move after a readout). (c) SIZE is
  dated as of registration. (d) Labels are read only for selection (step 1) and step 4's validity
  check; tickers, filings and the announcement text only to find the stock and the day.
- **Residuals, stated (not removable with the data on disk):** AACT's values are October 2026's
  (registration fields, dates, and the CURRENT lead sponsor: a biotech bought after a good readout
  carries its buyer's name, D-142); the ticker file keeps survivors only (delisted and acquired
  companies leave at its stage: step 1 counts them by label); the model's design followed three
  attempts on this test side (D-77).
- **Small and big (the owner: the size rule splits, it never filters).** A matched sponsor is
  small when it led at most 5 other phase 2-or-later trials registered in the 3 years before this
  trial's registration (same CIK), big otherwise. Every step reports small, big and combined;
  combined decides step 1's rule.
- **No floor (the owner):** the 250 is dropped; each interval is read as it comes, as D-152 read
  154 trials.
- **Step 1, sizing (counts only):** the population; the reach funnel (industry lead sponsor; a
  tier-A match; a periodic report in the 456 days before primary completion; an 8-K or 6-K from 30
  days before to 365 after it; a current ticker), each stage by label (met, not met, no label).
  NOT GOOD if the reachable share differs by more than 10 points between met and not met
  (D-134's rule). Step 2's budget printed (8-Ks and 6-Ks in the windows). It can change a
  decision: a failed rule closes the retrospective route and the question moves to Part 4.
- **Step 2, the announcement day:** the filings in each window and their press-release exhibits;
  the event is the earliest whose exhibit names one of the trial's drug names and a
  direction-blind readout phrase ("topline", "top-line", "primary endpoint", "results from the
  Phase"), never "met" or "failed"; filed after 16:00 Eastern moves day 0 to the next trading day.
  NOT GOOD if over 10% of a 50-event hand-check are not this trial's readout, or the found share
  differs by more than 10 points between met and not met. The hand-check (the owner: "i can
  check"): 50 rows, each the trial's title and drug, the filing's date and its headline sentence,
  one question, "is this the announcement of this trial's main result?"; it is the one check that
  can see a wrong trial, and a wrong day makes every return meaningless.
- **Step 3, prices (Yahoo's daily data, through `requests`: the `.venv` is unchanged):** adjusted
  closes from 260 trading days before to 5 after; XBI the benchmark, the S&P 500 beside it; every
  response pinned by hash. NOT GOOD if over 10% of events lack days -1 to +1; a one-day move over
  80% reversed the next day is printed and excluded (a split error). Caveats printed: unofficial,
  personal use, Yahoo's API terms bar earning income without written permission (a trading use
  needs a licensed source, as D-131's record history does), delisted tickers absent, adjusted
  prices revised.
- **Step 4, the reading (one look, report-only):** (a) validity first, labelled trials only: the
  mean abnormal return over days -1 to +1 of met minus not met, NOT GOOD unless its interval lies
  wholly above 0 (the run stops there); the model's AUROC within the set printed. (b) Spearman
  between the registration-only prediction and the abnormal return, and the top-minus-bottom
  quarter difference in points, bootstrap intervals clustered by company. "Not priced" if the
  interval lies wholly above 0; "priced" if its upper end lies below the no-pricing benchmark
  (the quarters' predicted gap times (a)'s difference); else "inconclusive". The phase rate as a
  control (NOT GOOD if it shows a slope); phase 3 alone beside. It can change a decision: "not
  priced" puts Part 4's trading arm first and needs a licensed price source; "priced" moves the
  emphasis to accuracy and design advice; "inconclusive" changes nothing (Part 4 records prices).
- **Expected beforehand (the assistant's view):** without the floor step 1 ends on its rule or
  not at all; reaching a stock may follow the outcome through the ticker stage (failed small
  companies delist, successful ones are bought); if step 4 is reached, "inconclusive" is likelier
  than either verdict.
- **Built (step 1):** `services/market_reaction.py` (16 tests; ten planted breakages each caught),
  `scripts/download_sec_tickers.py` (SEC's current ticker file into `data\market\`, pinned by
  `tickers.manifest.json`), `audit/probe_market_reaction.py`, `scripts/run_market_reaction.ps1`;
  `data/market/` excluded in the registry with its reason (report-only). Smoke-run in the sandbox
  on fabricated, real-shaped files (no figures): the downloader through a stand-in `requests` (an
  error page and a 403 refused, a placeholder contact refused, the pin, a verify-only rerun); the
  probe end to end, its counts checked by hand against the files; a missing and a tampered ticker
  pin refused; identical output across three hash seeds. The smoke caught one bug before delivery
  (the funnel's stage comparison), fixed with its own test.

**D-154 RESULT (2026-12-16, owner's run `20261215_2259_market_reaction`, v1; gate 1504 GREEN in the
`.venv`): step 1's rule is NOT GOOD, narrowly: reaching a stock follows the outcome on the combined
measurement (gap 0.1006 over 0.10) and on big sponsors (0.109); small sponsors pass (0.033).**
Four minutes in all. SEC's ticker file pinned: 519,124 bytes, 10,348 rows, 7,944 CIKs, 0 malformed.
- **Population:** 41,731 of 461,824 AACT trials (met 2,323, not met 1,602, no endpoint met label
  37,806; the labelled 3,925 sit close to the served test side's 3,950). Out by first reason: not a
  drug trial 239,495; registered after primary completion 19,487; timing unknown 10,830; start
  absent or not actual 86,251; started before 2017 23,794; primary completion absent or not
  actual 36,069; after 2025-09-30 4,167. Phase 1 11,254, phase 2 10,738, phase 3 6,286, phase 4
  5,110, others 8,343.
- **Funnel, combined (met / not met reachable shares):** industry lead sponsor 20,654 (77.3% /
  63.2%); matched 8,971 (42.0% / 32.7%); reporting 5,955 (32.8% / 22.8%); an 8-K or 6-K in the
  window 5,868 (32.4% / 22.6%); a current ticker 5,060 (29.1% / 19.0%). Small, from the matched
  stage: 3,840; reporting 2,151 (64.4% / 63.7%); window 2,098; ticker 1,470 (43.2% / 39.9%). Big:
  5,131; reporting 3,804 (83.6% / 73.1%); window 3,770; ticker 3,590 (79.8% / 68.9%). Matched
  trials' median count of other phase 2-or-later trials: 10.
- **Where the gap opens (the assistant's reading, figures from the run):** most of the combined
  gap is already at the industry stage (14.1 points: industry-led trials meet more often, a fact
  known at registration); but read from the matched stage, as small and big are, combined still
  fails (0.111), so the verdict does not rest on the rule's base. CORRECTED (2026-12-16, the
  assistant, after the owner asked what the shares mean): read from the INDUSTRY stage (the
  trials that could have a stock) combined PASSES, 0.075 (37.6% against 30.1%); so the verdict
  does rest on the base. The rule stands as fixed (the whole population); choosing another base
  after seeing it pass is the owner's logged decision or nothing. The probe now prints all three
  bases as information. In big sponsors the gap opens at
  the reporting stage (10.5 points) and the ticker stage adds nothing; in small sponsors the ticker
  stage adds 3.4 points (survivorship, as expected) and nothing else moves. A likely cause for big
  is D-142's known limit (a biotech bought after a good readout carries its buyer's name), with
  name matches to subsidiaries that stopped reporting: a hypothesis; the run cannot tell.
- **Step 2's budget:** combined 5,060 trials, 369 companies, 19,258 company-days of 8-K/6-K
  filings in the windows (median 14 per trial); small 1,470 trials, 353 companies, 14,537; big
  3,590 trials, 67 companies, 6,237. 51 companies are small for some trials and big for others
  (size is dated per registration). Big is mostly the large pharmaceutical companies (Pfizer 563
  trials, Lilly 492, GSK 320, Bristol Myers Squibb 320, AbbVie 260, Novo Nordisk 258); small is
  pipeline concentration, not market value (Alnylam, Agios and Corcept fall in it).
- **Two flaws in the output (the assistant's):** "exchange of the first listed ticker" took the
  alphabetically first ticker, so GSK's and Novo Nordisk's OTC lines (GLAXF, NONOF) stood in for
  their NYSE listings: the OTC count of 784 is mostly that (719 of them big); and tickers include
  rights (Bristol Myers Squibb's CELG-RI) and bankrupt lines (KPTIQ, BTAIQ). Step 3, if built,
  needs a ticker rule fixed before any price is read. No verdict depends on either.
- **By the rule (D-154: combined decides):** the retrospective route closes; the question moves to
  Part 4, whose freeze records prices beside each prediction. Small sponsors' pass is information.
  Reading small sponsors on would be the owner's logged override (as D-152 was): no return or
  prediction has been read, so it narrows the claim to small sponsors without choosing on a result.

**D-155 (2026-12-16, owner; rules fixed before the diagnostic is read) A better mapping from
trials to stocks, starting with who leaves each stage and why.** The owner, on D-154 RESULT: "we
need a better way to map them to tickers then is what im hearing".
- **The assistant's answer:** partly. There are three links: trial to company (AACT's CURRENT lead
  sponsor name), company to SEC filer (a CIK by name), filer to ticker (SEC's current file). For
  big sponsors the gap opens at the second (the matched CIK not reporting at primary completion:
  16% of met trials leave there, 27% of not met) and the ticker stage adds nothing; for small
  sponsors only the ticker stage moves (3.4 points), which is delisting, and no ticker map can
  recover it: Yahoo holds no prices for delisted stocks.
- **The diagnostic (section 6 of `audit/probe_market_reaction.py`, data on disk, no price or
  prediction read):** (a) industry-led trials not matched, by match status, and the commonest
  lead names; (b) matched trials not reporting at primary completion, by kind: the CIK stopped
  periodic reports before the 456 days (a subsidiary's or an acquired company's old CIK), its first
  report came after primary completion (a spin-off's or newly listed company's new CIK), it never
  filed one, or it paused; (c) reporting trials without a current ticker, by whether the company's
  filings ended inside the search window (gone around the readout) or after it. Each kind has label
  counts for combined, small and big; the per-sponsor lines (25 per stage: CIK, AACT name, SEC name,
  filing span, kind) carry TRIAL COUNTS ONLY.
- **Rules for any fix, fixed now:** (1) a fix is a sourced fact about a sponsor, never about a
  trial: a subsidiary to the listed parent that owned it, a renamed or re-registered company to
  its CIK of the time; dated, so it applies only to trials whose primary completion falls while
  that relation held; and applied to every trial of that sponsor whatever its label. (2) Fixes are
  taken in trial-count order: every CIK or name with at least 10 population trials at a failing
  stage gets a sourced fix or is listed as left, with the reason; none is picked or skipped by its
  outcomes. (3) An acquisition AFTER primary completion is not a mapping error: the buyer's name on
  an acquired trial is fixed only by the sponsor at the time, from AACT's monthly archive (D-132:
  a whole-database copy each month, 1.5 to 2 GB each), costed separately before any download.
  (4) A delisting is not fixable by mapping. (5) The rerun uses D-154's rule unchanged (0.10,
  combined decides), and no price or prediction is read before it.
- **What it can decide:** if kind (b) in big sponsors is mostly old or subsidiary CIKs, the fixes
  are made and step 1 reruns; if it is mostly acquisitions and spin-offs, only the dated sponsor
  can help (rule 3) or the retrospective route closes as D-154 RESULT reads.
- **Expected beforehand (the assistant's view):** kind (b) in big sponsors mostly "stopped" (old
  subsidiary and acquired-company CIKs, such as an acquired company's trials after its purchase);
  kind (c) in small sponsors mostly "filings ended inside the window".
- **Built:** `market_reaction.not_reporting_kind` and `no_ticker_kind` (2 tests); the probe's
  section 6. Smoke on fabricated files with an old CIK, a never-reporting CIK, a spin-off and a
  delisted company: each classified as built; identical output across three hash seeds.

**D-155 RESULT (2026-12-16, owner's run `20261216_1307_market_reaction`, v4; gate 1506 GREEN in
the `.venv`): three different mapping failures.** Sections 0 to 5 identical to D-154 RESULT's run
(deterministic); the combined gap from the industry stage is 0.075 on the owner's machine.
- **(a) Industry-led, not matched: 11,683** (no SEC filer by that name 10,026: met 606, not met
  360; refused as ambiguous 1,657: met 215, not met 128). The commonest names: AstraZeneca 499,
  Novartis Pharmaceuticals 421, Boehringer Ingelheim 362, Merck Sharp & Dohme LLC 325, Janssen
  Research & Development 324, Jiangsu HengRui Medicine 213, Takeda 181, Innovent Biologics 108,
  Vertex Pharmaceuticals Incorporated 93, Biogen 88, Sanofi Pasteur 80, UCB Biopharma 78, H.
  Lundbeck 78, Otsuka 69, Astellas 63, Akeso 61, ViiV Healthcare 59, LEO Pharma 58, Idorsia 58.
  Three kinds: subsidiaries or name forms of US-listed parents (AstraZeneca, Novartis, Merck,
  Johnson & Johnson, Takeda, Vertex, Biogen, Sanofi, GSK for ViiV); companies listed only outside
  the US (HengRui, Innovent, Akeso, UCB, Lundbeck, Otsuka, Astellas, Idorsia); private companies
  with no stock (Boehringer Ingelheim, LEO Pharma, Chiesi): correct to drop.
- **(b) Matched, not reporting at primary completion: 3,016.** No periodic report ever 2,432
  (met 152, not met 116); stopped before the 456 days 362 (met 41, not met 32); first report after
  primary completion 218; paused 4. The CIKs: US subsidiaries of foreign parents that never file
  (Hoffmann-La Roche 295 trials, Bayer Corp 232, MedImmune 37), subsidiaries of US-listed parents
  (ModernaTX 50, Tonix's operating company 16), companies listed only in Korea, Japan or China
  (Chong Kun Dang 101, Daewoong 52, Hanmi 51, Dong-A 44, Yuhan 38, Shionogi 37, Otsuka 36), and
  acquired companies' old CIKs (Celgene 83, stopped 2019-10-31; Genentech 66, stopped 2009;
  Alexion 43, stopped 2021; Millennium 33, stopped 2008; Shire 25, stopped 2018). BIG's gap sits
  here: "never" takes 11.9% of big's met trials against 19.9% of its not met (8 of its 10.9
  points), "stopped" 3.7% against 6.9%.
- **(c) Reporting, no current ticker: 808.** Still filing after the search window 602 (met 60, not
  met 48); last filing inside the window 206 (met 17, not met 9). By the last filing's year, most
  in 2023 to 2026. The companies were bought or merged after the readout (Seagen, Mirati,
  Blueprint Medicines, Arena, Alexion, Celgene), two of them after the October snapshot: Supernus
  merged with Indivior on 2026-11-02 (the combined company trades as SUPN under Indivior's CIK)
  and Viatris bought Pacira on 2026-11-17 (web search, 2026-12-16). Their stock existed at the
  readout; the CURRENT ticker file cannot see it, and can hand a ticker to a different company.
- **The fixes, one per failure (the assistant's proposal, for the owner):** (1) a sourced,
  dated table from sponsor names and subsidiary CIKs to their US-listed parents (D-155 rules 1
  and 2), the non-US and private ones listed as left with the reason; (2) the ticker AS OF THE
  READOUT, read from the announcement itself (a readout press release states its exchange and
  ticker, "(Nasdaq: XXXX)"), replacing the current ticker file, so the ticker stage moves after
  step 2; whether Yahoo still prices a delisted ticker is counted in step 3 (rule 4). (3)
  Companies listed only outside the US would need a non-SEC source for both the listing and the
  announcement day (each market's own disclosure system): a much larger build, not proposed now.
