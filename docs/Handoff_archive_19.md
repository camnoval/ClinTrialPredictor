# Handoff archive 19: the full entries of D-192 RESULT to D-198

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-22 (D-199), when the current file reached 998 of its
1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds the history assignment's result (D-192 RESULT), the importance report's (D-194
RESULT), the trial-identity check and the audit that stands (D-196), steps 3(d) and 3(e) (D-197) and
Tiingo's pacing (D-198).

**D-192 RESULT (2026-12-22, run `20261222_0930_history_assign`, v28, gate 1682 GREEN) D-173 reproduced exactly; history
gives 501 phase 2 or later trials to verify.** History: 11,107 trials (big 9,706, small 1,401), 11,618 documents (corpus
4,975, any filer 5,031, held only in the 2017 to 2025 corpus 75, BioSpace 1,537), 56,813 pairs. At 0.30 (lean +0.031):
557 events (phase 2 or later 501: small 254, big 247; at 0.50, 409); evidence NCT 50, study code 86, acronym 101, drug
and condition 224; coverage met 10.8% against not met 7.7%. Releases stating their own ticker 63.7% (BioSpace 79.5%,
corpus 60.8%, any filer 43.9%; met 64.6%, not met 74.1%), under D-192's 70%: D-197 replaces the three-way rule.
Sheets: history 848 rows (501 trials), extension 329 rows (226 trials: 68 after a D-184 rejection, 158 new).

**D-194 RESULT (2026-12-22, run `20261222_1012_importance`, v28) The separation sits in the trial's design.** The frozen
fit reproduced (Brier 0.2152, AUROC 0.700). Looks (scored, base AUROC, separation): validation 1,636, 0.675, +27.9;
early 1,567, 0.703, +30.7. Separation lost when a group is scrambled: design +21.3 [+16.4, +26.6] and +27.2; disease
+4.9 and +6.5; eligibility text +0.7 and +0.4, drug history +1.2 and +1.7 (both intervals reach 0). Features: phase
+7.9 and +10.0 (partly the measure: scrambling phase also breaks the phase-rate comparison), then arms, allocation,
lead agency class, masking, digestive and neoplasm disease flags; 20 and 27 of 86 lower nothing. The owner asked
whether this retrained the frozen model: no; its looks are discarded refits of the frozen recipe (the report now says
so). Read: the readout-time model's information must add beyond the trial's design.

**D-196 (2026-12-22, owner) The trial-identity check, and the audit that stands.** Built at the owner's request: 25 rows
(20 assistant yes, 5 rejected as another trial, seed from D-184's digest, calls digest `3e759a86...`). Returned: the
control 1 of 5 (4 needed), so by its rule the check did not test identity; of the 20 yes, one marked no (SCORED, whose
release reports SCORED's own primary result: kept). The owner: "our independent check from before counts as the audit.
keep going with the rest": D-184/D-185's check (39 of 50 blind, 50 of 50 final) is the audit for every label under
D-184's rules, history included; no further check; decided before any history price is read.

**D-197 (2026-12-22, the assistant; fixed before any history price is read; built v29) Step 3(d) and 3(e).**
- **Ticker (replaces D-193's three-way rule):** the CIK's SEC name on day 0 from the form indexes on disk; candidates
  the release's own symbol, the same company's elsewhere within 365 days, the current ticker; used only when the price
  source's record names the company and covers day 0 -100 to +5 (Yahoo from 2008, own cache; Tiingo where Yahoo
  lacks or disagrees, 75 s apart). A source's refusal stops the run (never marks an event unpriced).
- **Size:** D-180's share count times the actual close at day -5; else D-193's dollar-volume cut per era (the 2017 to
  2025 cut from D-180's sized events). No return is computed. Only trials with a priced release under $10 billion or
  of unknown size are labelled (any other cannot enter the backtest).
- **Built:** `services/market_dated_ticker.py` (7 tests; 13 planted breakages caught after two tests were added),
  `audit/price_history_queue.py`, `scripts/run_price_history.ps1`; `fetch_prices.py`'s clients take a cache folder,
  start date and pace (defaults unchanged). Smoke on fabricated caches: priced and refused paths (a reused symbol, no
  SEC name), the cut used and refused, seed-stable. Seven superseded run folders and zips (about 380 MB, all inside
  `trial_pos_full_20261222.zip`) were listed for the owner as safe to remove.

**D-198 (2026-12-22, owner: "look at tiingo's real limit for free plans thats too long") Tiingo's pacing.** Checked: the
free plan allows 50 requests an hour, 1,000 a day and 500 unique symbols a month (secondary sources agree; Tiingo's
pricing page did not load), and its documentation limits by hour, day and month, never by minute or second. So the
75 s spacing matched the limit but wasted the hour: requests now go back to back, one a second, up to 48 in any
rolling hour, then wait for the oldest to age out; at most 950 a run (`market_prices.RequestWindow`, 2 tests; five
planted breakages caught; a stand-in session confirms). The runner takes `-TiingoToken` (set for its process only;
steps.txt records whether one was given). Throughput stays 50 an hour; a run needing 50 or fewer finishes in minutes.
