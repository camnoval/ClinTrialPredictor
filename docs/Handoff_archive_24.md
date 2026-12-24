# Handoff archive 24: the full entries of D-204, D-204 RESULT (the labels) and D-204 (built)

Moved from `docs/Handoff.md` §9 on 2026-12-23, when the current file reached its 1,000-line cap; never edited again;
`docs/Handoff.md` records this file's SHA-256 and keeps each decision's one-line summary. It holds part (1)'s rules and sizing,
the 333 history trials' labels and the run built on them.

**D-204 (2026-12-23, the assistant; before any refit, new label or score against these outcomes; no return read) Part (1)'s
rules and sizing.** Tallied in the sandbox from the committed sheets and the owner's run files (the owner's run counts). Outside
the 621, labelled: 62 (2017-25: met 50, missed 6, unclear 4, over the size cut; 2009-16: 2 met): too few misses to measure. The
621: 2017-25 met 314, missed 96, unclear 86; 2009-16 62 / 27 / 36. Unlabelled on a sheet: history 333 trials (543 rows: unpriced
125, size unknown 120, over $10 billion 88), extension 60 (74). On no sheet: 250 of the 848 (163 phase 2+); BioSpace's ~10,400
readout slugs naming no single listed sponsor, never linked. RULES: forward only (D-59): learn from outcomes known before 2017
(the 7,303 posted labels, release labels dated before 2017); score once on the 2017-25 traded events decided met or missed (410).
Two candidates, chosen on the training side by company-grouped 5-fold separation against the frozen recipe refitted the same way
(D-113): reweighting toward event-like trials (no release outcome used), and adding the release labels; recalibration alone is
not one (S11 trades the order). Measure: S11 separation and AUROC, the frozen model's ALWAYS printed. Bar: ADOPTED for (2), (3)
if the paired gain's one-sided 95% lower bound (by company) is above 0, AUROC not lower. First build: the 333 history trials labelled.

**D-204 RESULT, the labels (2026-12-23, the assistant; committed before any refit; no price, size or return read) The 333 history
trials outside D-200's scope labelled: 265 with a first main-result release (met 168, missed 48, unclear 49), 68 without.** D-184's
rules unchanged, the sheet's text only, each queue in filing order to its first yes, the sheet's trial order fixed (543 rows, 398
answered). Commitment `docs/market_reaction/commit_d204.json`, answers digest 8af74e4b1ada03bd... (`market_verify.answers_digest`
over every row of `verify_sheet_history_d204_assistant.csv`, blanks included). Calls applied throughout: an 8-K cover without the
result is no when its exhibit follows the same day, yes and unclear when it is the trial's only row; a release dated after the
real readout (a monthly 6-K roll-up, a vendor's release, a filing a month after the release it carries) is a wrong day 0 (rule 3);
"final" and "after the interim" point to an earlier readout (rule 2). A scan of every yes row for a stated verdict contradicting
its label (D-184's check) corrected six of the assistant's first-pass calls, each a verdict past the part first read (26 and 220
to met; 33, 88, 185, 293 to missed). The training side now holds 290 decided release outcomes dated before 2017 (219 met), from
about 85. Sandbox smoke (no figure): the digests match; the stand-in null reads NOT ADOPTED, a planted signal ADOPTED.

**D-204, built (v36; rules unchanged) Part (1)'s run.** `modeling.fit` takes optional sample weights (None is the unweighted fit,
tested identical); `services/population_mismatch.py` (the rules; 10 tests, one of which caught the weight clip letting a single
outlier through, fixed by clipping at an observed quantile); `audit/population_mismatch.py` (labels by digest, the frozen fit
reproduced and refitted IDENTICAL, the training-side choice, the one test-side score, the beside rows; it opens no file with a
return column); `scripts/run_population_mismatch.ps1`. Smoke: the labels section on the real sheets; the model sections on
stand-ins with the loaders patched.
- **The assistant's mistake, owned:** the first smoke stubbed the model but not `rolling_predictions.csv`, so one real beside-row
  printed in the sandbox: on the 89 decided 2009 to 2016 traded events, the rolling-origin scores separate +28.0 points, AUROC
  0.658 (the reference +28.6). Outcome-only, under rules already fixed, no verdict; not a figure of record (the owner's run is).
- **Where 0.60 to 0.67 comes from (the owner asked):** D-166's 0.670 on 145 events (102 met, 43 not) and D-170's 0.597 on 154
  (113, 41), both on the POSTED label among matched events (links 72% and 85% right); about +/-0.10 by chance at 40-odd misses.
  0.700 is the frozen registration-only model on its 3,950 test trials; 0.713 and 0.714 are this project's SERVED endpoint met
  model (attempts 3 and 2), not other studies; published models (Lo et al. 2019) use the trial's own outcome and status. The
  event figures are consistent with 0.70: no evidence yet that the model ranks events worse, and no power to say it does not.
  The assistant withdraws its estimate of 11 to 19 separation points among events, which rested on them.
