# Handoff archive 13: the full entries of D-179 to D-180 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-181), to give the next conversation room in the
current file; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds D-179 (with the owner's later note parking the website), D-180 and D-180 RESULT
with every figure, quote and correction as logged. Search by decision number.

**D-179 (2026-12-20, owner) A 95% interval is the standard; the goal is a website that tracks the predictions;
what is still missing.** The owner, on D-178 RESULT and the assistant's account of why a strong predictor still
needs years: "a 95% confidence interval is okay thats starndard. what if the stocks are moving for big companies,
or medium companies. what if we only measure on small biotech? the goal is a website that tracks and shows the
predictions and the overall success rate and the % gain compared to XBI with the strategy. we really dont have
enough data over the 20 yeras to test that? what else are we really missing".
- **Decided:** verdicts at 95% two-sided per version (replaces D-177's 97.5%); the goal is a public tracking
  website (predictions frozen before readouts, the running success rate, the strategy's gain against XBI).
- **The assistant's third miss (sandbox count on `20261220_1145_market_results`' priced events):** D-178's
  few-days spread assumed a jump of fixed size; the actual readout-window returns spread 95 points for small
  sponsors (71 in log returns), not 27, so the small-sponsor years are several times D-178's. The "big" group
  (pipeline count, not size: AstraZeneca and Sanofi beside Axsome and BeiGene) spreads 16.5 points against a
  met-minus-not-met of +18.1 (D-170 RESULT): per trade, about twice small sponsors' signal to noise.
- **Archive 12 made** (D-174 to D-178 RESULT verbatim; this file was at 995 of 1,000 lines).
- **Then the owner:** "just wait on the sites foundation, stick to the hard stuff first forget i even
  mentioned building the site for now". The website is PARKED; the trading question comes first.

**D-180 (2026-12-20, owner: "yes do these"; rules fixed before the run) Who moves, and by how much, by company
size at the readout.** The owner asked whether big or medium companies' stocks move and whether to measure
small biotechs only; company size first (it decides where the trading question can be answered), the
rolling-origin history after it for whichever band earns it, the readout-time model in parallel.
- **Step 3 on D-173's 848 events** (the scorer's at 0.50; `fetch_prices.py`, unchanged; the any-filer and
  BioSpace documents read for day 0).
- **Size at day -5** (`audit/fetch_company_facts.py`, `services/market_size.py`): SEC's company facts, free,
  pinned by SHA-256 in `data\market\companyfacts.manifest.jsonl`, Vertex's facts the positive control
  (the run stops without them); the share count with the latest period end among those filed by then,
  refused when over 400 days old or a foreign filer's (ordinary shares against an ADS price); times the
  ACTUAL close (Yahoo's quote close with every later split undone; Tiingo's raw close). Control beside: the
  value against the public float on the latest annual cover, within a factor of 3. Bands fixed now: under
  $300 million, $300 million to $2 billion, $2 to $10 billion, over $10 billion.
- **Per band** (`audit/size_by_company.py`): the readout window's REAL spread (days -2 to +1, simple and log;
  D-179's correction), the met-minus-missed jump on labelled events with its interval, events a year
  (2017 to 2025), and per split the years a 95% two-sided test with 80% power would need, each ceiling
  against a market that knows the phase rate (D-178 RESULT's correction), with the years also at the jump's
  lower bound. Returns are read by band and label only, never grouped by a prediction.
- **Expected beforehand (the assistant's view):** $2 to $10 billion has the best signal to noise per event;
  under $300 million the largest moves and the worst noise; over $10 billion barely moves; whether any band
  comes under about five years depends on its events a year, which the assistant cannot predict.
- **Built (v16):** `services/market_size.py` (5 tests; nine planted breakages caught, restored in a
  `finally`), the two scripts, `scripts/run_company_size.ps1` (SEC needs `-Contact`). Smoke on fabricated,
  real-shaped files (a stand-in SEC, a reverse split, a foreign filer, a company without facts): both scripts
  end to end, identical across three hash seeds. No figures.

**D-180 RESULT (2026-12-20, owner's run `20261220_1748_company_size`, v16; gate 1630 GREEN): companies over $10
billion do not move on a readout; under $10 billion the best case needs about 20 years at the pace this pipeline
finds events.** Step 3 priced 745 of 761 phase 2 or later events (lacking 2.1%: passes). Company facts for 264 of
273 companies (Vertex's control passed). Sized 563 of 745 (unknown: foreign filers 109, nothing filed 56, stale 17);
control within a factor of 3 of the public float 79.0%, median value over float 1.30.
- **By band** (readout window, days -2 to +1): under $300 million 155 events (17 a year), spread 48.5 points, met
  minus missed +19.9 [-17.5, +55.0]; $300 million to $2 billion 162 (18 a year), spread 70.8, +65.4 [+36.9, +105.0];
  $2 to $10 billion 99 (11 a year), spread 28.0, +14.9 [+0.2, +25.6]; over $10 billion 147 (16 a year), spread 9.2,
  +0.2 [-2.9, +3.9]; every band under $10 billion 416 (46 a year), spread 54.9, +38.9 [+22.1, +58.6].
- **Years at 95% (ceiling against the phase rate):** under $10 billion S11 by rank 20 (61 at the jump's lower
  bound), S12 21, S7 fifths 26, S10 28; $300 million to $2 billion S11 29; every other band over 140. All best
  cases (a market ignoring the model). The assistant's expectation ($2 to $10 billion best) was wrong.
- **Two corrections, both toward fewer years, neither measured:** the jump is diluted by wrong pairs (65% right at
  0.50), and years fall with its square; and 46 events a year is what the pipeline found, not every readout of a
  listed company under $10 billion.
