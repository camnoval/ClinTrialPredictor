# Handoff archive 12: the full entries of D-174 to D-178 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-20 (D-179), when the current file reached 995 of
its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each
decision's one-line summary. It holds D-174, D-175, D-176, D-177, D-177 RESULT, D-178 and D-178 RESULT
(the review conversation of 2026-12-20) with every figure, quote and correction as logged. Search by number.

**D-174 (2026-12-20, assistant's recommendation on D-173 RESULT; fixed before any return is read)
The reading on the 0.80 events.** Steps 3 and 4 run on the events at 0.80 (475; 443 phase 2 or
later), the attenuation taken from the 27 sheet rows at 0.80 or more (5 wrong, 19%;
`link_test_precision_2_at080_assistant.csv`). Expected beforehand: a true Spearman near 0.08 would
read about 0.065 after dilution against a standard error near 0.05: most likely INCONCLUSIVE again,
with the interval narrower than D-170's.

**D-175 (2026-12-20, owner; closes this conversation) Stop building; review the market plan, its sources
and the probes first, in a new conversation.** The owner, after D-174 and the assistant's four proposed
sharpenings (volatility-scaled returns, a one-sided Spearman, a surprise test given the outcome, a
confirmation sample): "we need to first look over the market plan again and these data sources and
results of the data probes from this conversation. im not convinced that we need more data i dont
think we're using our sources properly right now and that these 4 changes are making a fix of a flawed
ideology". D-174's reading was not run (v12 installed only). Nothing is built until the review is agreed.
- **What was built and measured (the inventory for the review; full entries in archives 8 to 11):**
  - *Matching, trial first (D-159 to D-163, v14 to v19):* SEC full-text search, then a readout corpus
    (10,722 8-K and 6-K documents of 454 companies), then a rule matcher; precision on fresh sheets
    64%, 78%, 72%; 345 phase 2 or later events of 4,948 trials.
  - *Prices (D-165, D-166):* Yahoo, then Tiingo for delisted stocks (controls agreed 1.0000); 2.6% of
    events unpriced; day 0 from the release's own date when earlier than the filing.
  - *Readings (D-166 RESULT, D-170 RESULT):* validity +29 and +33 points (met over not met on the
    announcement); every leg INCONCLUSIVE; announcement Spearman +0.072 and +0.081, quarter gap +1.2
    and +10.7 against an unpriced benchmark near +11; the two readings share most events.
  - *Linking, document first (D-167 to D-169):* the widened population (16,800 straddlers); the
    recall sheet: a readout in the corpus for 9 of 50 random trials, a public one elsewhere for at
    least 13 more; a scorer fitted locally on the assistant's labels; 333 events at 85% precision.
  - *More sources (D-168, D-171, D-172):* the any-filer search (hits on 3,797 trials; partners'
    filings date some readouts); the Internet Archive (mostly HTTP 503); ten news and release sites
    (BioSpace open and complete, 484,236 addresses; PR Newswire partial; STAT, PMLive small; Fierce,
    GlobeNewswire, Business Wire, Endpoints refuse); 2,697 BioSpace readout releases fetched.
  - *The latest assignment (D-173 RESULT):* 848 events at 0.50 (65% measured), 475 at 0.80 (81%);
    events times precision squared about the same at both.
- **The owner's question for the review:** are the sources used properly, and is the test itself
  sound, before any change to its statistics or any new data?
- **Seeds the assistant offers (not decisions):** (1) only one release per trial is kept, and the
  release's own content is used only to link it: it also states the outcome (met or missed) for
  trials ClinicalTrials.gov has no label for (148 of D-170's 302 priced events had none), the timing
  guidance before it, and the interim news after it; (2) the trial-to-release link is where precision
  is lost, and a test needing no link at all (the company's stock around dates the registry itself
  records, or company-level rather than trial-level events) may fit the sources better; (3) big
  sponsors' stocks barely move on one trial, so their events dilute what small sponsors show; (4) the
  prediction tested is the registration-only model (AUROC 0.70; 0.60 to 0.67 within the events), the
  weakest form of the model, while the market sees much more; (5) BioSpace's addresses (484,236) were
  used only through readout slugs, PR Newswire's only partly, SEC's full text only for four identifiers.
- **The snapshot for the new conversation:** made after v13 is installed (`scripts\make_snapshot.py`);
  it holds every run folder of this conversation under `probe_results` (no `data`).

**D-176 (2026-12-20, owner; after the D-175 review) The market test becomes a trading rule on a frozen
model, in a retail and an institutional version; the trial-level event reading stops as a decision
instrument.** The review (a new conversation from `trial_pos_full_20261220.zip`, gate 1608 GREEN; no
run, nothing built) found that the event reading cannot decide at any free sample, for reasons in the
design, not the data: the outcome explains about 4% of the announcement return's variance (+33.4 points
against a 73-point spread, D-170 RESULT), so a market ignoring the model would show a correlation near
0.03; the Spearman is not zero under full pricing (a priced high-odds trial rises more often, by less);
the quarter gap rests on a few moves (the assistant's count on `20261220_1145_market_results`' returns:
+11.2 falls to +3.4 without the five largest of 302; Abivax's +587% counted twice, two trials in one
release; in the first reading 80 of 336 events share a stock-day); the benchmark uses the predicted gap
(0.347) while the model's AUROC among the labelled events is 0.597; at 0.50 the lean passes D-159's 10
points (17.5% against 10.4%) yet met trials are 1.7 times as likely to have an event; silent failures
are never events. The owner: "trading first is the goal, design advice should be unaffected by all of
these decisions since the model itself isnt really changing this is just testing its predictions on
the market. i would argue that the model itself is frozen feature wise this is for testing its actual
edge in the market"; then, on the plan: "i agree with this decision. i think make both versions for two
different type of investors (retail vs institutional, where retail buys holds and sells, while
institutional has more advanced options like shorting)".
- **Decided:** trading first; the registration-only endpoint met model is FROZEN feature-wise (step 4's
  refit: 86 features, trained on 7,303, Brier 0.2152, AUROC 0.700); design advice is unaffected. The
  test is a trading rule fixed before any price is read, entering on a registry date and holding
  through the readout (no release link needed), in two versions: retail (long only: buy, hold, sell)
  and institutional (long and short). Sized first from data on disk; backtested on past trials as
  indicative only (the model's design followed three attempts on this test side, D-77: a lean toward
  an edge); the verdict is Part 4's forward freeze of the same two rules.
- **Dropped:** further linking cycles, D-174's reading, and the four sharpenings of D-175 (the
  one-sided Spearman would read a priced market as an edge). The release pipeline stays, to report
  readout days beside trades that had one.
- **Next:** D-177, the two rules and the sizing step, proposed for the owner's signature before any build.

**D-177 (2026-12-20, owner; rules fixed before any price is read) The trading test: ten strategies for
two investors, sized, chosen on the earlier half, confirmed once on the later half.** The owner asked
what the best way to use this information would be, given the nature of these stocks; the assistant's
answer from the two readings' files (small sponsors' holds from day -60 to +20: mean +22.1%, median
-9.2%, 28% up over 30 points and 36% down over 30; a few win big, most lose; the readout days carry
the moves; big sponsors barely move): trade only where one readout moves the stock, only the model's
view beyond the phase rate, hold through the readout, many small positions. The owner: "come up with
several strategies and we'll try them all. im signing off, we'll see what works best". Read as the
signature of the rules below with every strategy run, and the guard against keeping the luckiest of
ten fixed before any price is read.
- **Universe:** step 1's widened population (`market_reaction_reachable_mapped.csv`), small sponsors on
  a US route with a ticker, phase 2 or later, an actual primary completion, and no other phase 2 or
  later trial of the company completing within 180 days. Predictions of the frozen model written to
  `trading_predictions.csv` and hashed before any price is read; the score is the prediction minus the
  training-side phase rate; fifths over the universe.
- **A trade:** entry at the close of the first trading day after the actual primary completion; exit
  5 trading days after the readout (the scorer's pairs at 0.80 or more, earliest, used only to time the
  exit) when inside 180 days, else at 180 days; a series that ends inside the hold exits at its last
  close. Return against XBI; 1% round trip; shorts' borrow 0%, 10% (deciding) and 30% a year
  (assumptions: no free source). Liquidity floors $1 million a day (retail) and $5 million
  (institutional) over the 60 trading days before entry. Early-stopped trials read beside.
- **Strategies:** retail R1 buy the top fifth, out after the readout; R2 the same held six months; R3
  skip the bottom fifth, buy the rest; R4 the top fifth by the raw prediction; R5 the top tenth.
  Institutional I1 long the top fifth, short the bottom; I2 the same risk-weighted (1 / volatility,
  capped at 3 times the book's mean); I3 short the bottom fifth only; I4 every trade, long above the
  median and short below, weighted by rank; I5 I1 held six months.
- **The rules:** a strategy may carry a verdict only if, on the confirmation half (entries from
  2022-01-01), the edge it could detect at 97.5% with 80% power is no larger than the edge a market
  ignoring the model would leave (the small sponsors' jump, +48.3 points, D-170 RESULT, times the
  strategy's gap in met rates on endpoint met's scored test side). Per version, of the strategies that
  pass, the one with the highest estimate on entries before 2022 is chosen and read once on the later
  half: EDGE only if every interval it needs lies wholly above 0 at 97.5% (retail: its edge over
  buying every trade AND its own mean after costs; institutional: its profit after costs and borrow).
  The luck line: the best of a version's strategies when the predictions are shuffled among its
  trades (1,000 times), printed beside the actual best. Changed from the proposal by the owner's "try
  them all": every strategy is printed; a version where none passes sizing reads NOT DECIDABLE AT THIS
  SIZE and carries no verdict.
- **Expected beforehand (the assistant's view):** sizing fails for every strategy (the second
  reading's 174 small-sponsor holds from day -60 to +20 spread 135 points, the assistant's count), so
  both versions read NOT DECIDABLE AT THIS SIZE and the forward freeze decides, with the years needed
  printed; a best strategy above the luck line would be the one result worth a second look.
- **Built (v14):** `services/market_trading.py` (12 tests; ten planted breakages caught after one test
  was strengthened), two dollar-volume parsers in `services/market_prices.py`,
  `read_market_reaction.registration_only_fit` (the refit with its scored test side),
  `audit/trade_backtest.py`, `scripts/run_trading.ps1`. Smoke on fabricated, real-shaped files: the run
  end to end, identical across three hash seeds; a missing input stops it; the choice and verdict path
  through a stand-in that forces sizing to pass. No figures.

**D-177 RESULT (2026-12-20, owner's run `20261220_1629_trading`, v14; gate 1620 GREEN in the `.venv`): every
strategy fails sizing; both versions NOT DECIDABLE AT THIS SIZE; nothing above the luck line.** The model
REPRODUCED (Brier 0.2152, AUROC 0.700). Universe 585 isolated trials of 304 companies (out: not small 10,497;
another phase 2+ trial within 180 days 940; phase 1 or none 909); priced 567; readout dates for 116, so 461
trades held six months; retail floor 387 trades (52 a year from 2022), institutional 227 (31 a year). Spread
of a six-month hold 81.9 points (retail), 56.1 (institutional). Detectable against ignoring-market edge, e.g.
R1 +44.7 against +7.9, I4 +40.9 against +14.3 (8 to 170 times the trades needed). On entries from 2022 the
estimates sit near or below 0 (R1 -0.3, R4 -1.1, I1 -6.4, I4 -4.3; R3 +0.8, I3 +2.9); R4's +13.5 before 2022
became -1.1 after; best retail whole period +4.5 against a luck line of +18.9, institutional +2.1 against +14.7.
- **The assistant's mistake (the owner: "why would you run that prediction if you knew it wouldnt yield
  anything"):** the failure was expected and its size could have been computed from figures on disk before the
  build (§8: a test every feasible outcome of which leaves the plan unchanged should not be built); the
  assistant built it on "try them all" without first showing that arithmetic. What the run adds: the trade
  universe's real size and spread, and the ceiling (a market ignoring the model entirely leaves about 8 points a
  retail trade, 14 to 16 an institutional book pair, against a 56 to 82 point spread).

**D-178 (2026-12-20, owner; rules fixed before the run) The order started: the forward freeze as of the
AACT snapshot, and the sizing of every way of dividing the trades and every holding length.** The owner,
after the assistant's summary of where the project stands (the model's edge over base rates is real; the
most a market ignoring it could leave a trade is small against these stocks' swings; time is the binding
constraint): "start the order, the model is using october 1 data pull so we have two months of data frozen
anyway for forward testing right now". Before that, on splits and entry: "what if we divided them
differently than these 5th split ups ... as opposed to binary fda pass", and "we can have them buy when the
trial itself is posted".
- **The freeze (`audit/freeze_forward.py`):** every drug trial of phase 2 or later in the 2026-10-01
  snapshot whose readout can still come after it: primary completion still to come, or ACTUAL in the 180
  days before (its readout not known then); not stopped, terminated or withdrawn as of the snapshot;
  registered before its completion; with a features row. All sponsors (the stock mapping comes later and
  is not a prediction). Scored by the frozen registration-only endpoint met model from the snapshot's own
  values; `forward_predictions.csv` and `forward_freeze.json` (the snapshot, the inputs' and the code's
  SHA-256, the time written) in the run folder. **The rule:** no price, release or posted result dated
  after 2026-10-01 is read before the trade rule is fixed; the trade rule is fixed from this run's sizing.
- **The sizing (`audit/size_trading.py`), no trade's return read, no price after the snapshot:** twelve
  splits (retail: top fifth, top tenth, predicted pass at 0.5, confident pass at 0.80, above the phase rate,
  above it by how far; institutional: top and bottom fifths, pass and fail at 0.5, confident at 0.80 and
  0.45, above and below the phase rate, by rank, by how far), each with the edge a market ignoring the model
  would leave (on endpoint met's scored test side) and its variance per trade (on D-177's trade universe);
  holds of a few days around the readout, six months, one, two and three years, each spread from placebo
  windows on the cached prices; the years a test at 97.5% with 80% power would need at D-177's pace. And
  the owner's posting entry: how many stocks were listed when their trial was posted, and how long the hold
  from posting to completion runs.
- **Expected beforehand (the assistant's view):** a split weighting every trade by how far the model sits
  from the phase rate needs the fewest years, the binary call at 0.5 among the most; posting entry needs
  several times the years of a six-month hold; only a few days around the readout comes within reach, and
  only with a dated calendar of guidance, which does not exist yet.
- **Built (v15):** the splits' and the freeze's rules in `services/market_trading.py` (4 more tests; nine
  planted breakages caught, each run restored in a `finally`), the two scripts, `scripts/run_forward.ps1`
  (local only, no network). Smoke on fabricated, real-shaped files: both scripts end to end, identical
  across three hash seeds. No figures.

**D-178 RESULT (2026-12-20, owner's run `20261220_1714_forward`, v15; gate 1624 GREEN): frozen; only a hold of
a few days around the readout comes within reach; posting entry is out.** The model REPRODUCED. Frozen 42,221
(SHA-256 94ba2d02...); but 21,735 of the "still to come" carry an anticipated date already past (16,449 of
them status UNKNOWN: abandoned records), which the rule let in (the assistant's miss); 20,486 are genuinely
forward, 5,735 of them completing by 2027-03-31. Spreads: a few days 26.9 (retail) and 25.8 (institutional)
points, six months 85.0 and 61.0, two years 191.3 and 171.0. Years needed at a few days: S11 by rank 5, S4 and
S9 at the 0.80 and 0.45 cut-offs 6, S7 fifths 8, S6 by how far 8, S3 the 0.5 call 24 (the worst); six months
30 to 237; posting entry (one to three years) hundreds. All best cases (a market ignoring the model).
- **The assistant's second miss:** the ceilings take every trial's met rate as the ignoring market's
  expectation, so splits on the raw prediction (S3, S4, S8, S9) gain from phase, which any market knows
  (R4 in D-177 likewise); they must be recomputed against the phase rate before a rule is chosen.
