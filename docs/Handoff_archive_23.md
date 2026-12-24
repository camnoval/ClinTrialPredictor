# Handoff archive 23: the full entry of D-203

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-23 (D-204), when the current file reached its 1,000-line
cap; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's one-line summary.
It holds the trading route's reframing in four parts (D-203).

**D-203 (2026-12-23, owner: "i like these a lot this is so much better yes") The trading route reframed: four parts, (1) first,
rules fixed before each.** After a step back (the owner: the project's pros and cons in plain language) and a first round of
ideas the owner set aside as not his vision (trading the mechanics: post-readout dilution, read-across, options, a registry
watch), the owner chose four parts that keep the original plan (predict the readout, trade it):
- **(1) The population mismatch (first):** 362 of the 621 trades (58%) had no posted endpoint analysis, the population the model
  learned from; its AUROC among events was 0.60 to 0.67 (D-170) against 0.70. Recalibrate or retrain on trials like the traded
  ones (release-labelled outcomes), scored on OUTCOMES only. The 621's own labels cannot train what is then traded on them:
  outcomes outside the 621, or cross-fitting by era.
- **(2) Disagreement:** the model against the market's pre-readout run-up (known before entry): one fixed rule, one-sided 97.5%
  (a second look at the 621's announcement returns), confirmed on fresh events.
- **(3) Where the market knows least:** segments known before trading (size, foreign listing, coverage), chosen first, a
  family-wise luck line, confirmed forward.
- **(4) The forward freeze:** cleaned of D-178's 21,735 stale records, graded under rules fixed before the readouts.
- Stage 2's readout-time model (D-202's proposal) sits beside (1). The assistant's odds (judgment, not measured): (1) improves
  the events' ranking 40% to 50%; a demonstrable edge across (1) to (3) 10% to 20%; (4) decides.
