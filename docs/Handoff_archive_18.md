# Handoff archive 18: the full entries of D-192 to D-195

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-22 (D-197), when the current file reached 998 of its
1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds the history assignment and its queue sheets (D-192), the rules fixed for steps
3(d), 3(e) and 4 (D-193), the importance report (D-194) and the readout-time model's sizing (D-195).

**The 2026-12-22 conversation** (D-192 on; base snapshot `trial_pos_full_20261222.zip`; gate 1667 GREEN in the sandbox
at the start; `date` gave 2026-12-22 13:43 UTC). First, D-188 to D-191 moved verbatim to archive 17 (989 of 1,000 lines).

**D-192 (2026-12-22, owner: "Continue", after the assistant proposed the two choices below; read as the go for both,
each revertible by one flag) Step 3(b) and 3(c): the history assignment, its queue sheet, and a 2017 to 2025
extension; rules fixed before the run.**
- **Sized first (files on disk, counts only):** 53 of D-184's 109 rejected events had another assigned release never
  labelled; about 57 hit documents (103 trials, filed 2017 to 2018) sat only in the 2017 to 2025 corpus, which the
  history search skipped; the 2,751 OTC ADR rows carry no CIK and drop out, as in 2017 to 2025.
- **Rules (`services/market_history.py`):** (1) D-173's fit on D-173's code path and labels must reproduce D-173 RESULT
  (10,846 trials, 21,898 documents, 63,329 pairs, 2,415 labels with 210 right, 0.50: accepted 210, precision and
  recall 0.82, 848 events, 761 phase 2 or later) or nothing is written; history is scored by it, never refitted.
  (2) Threshold 0.30 (the assistant's proposal; D-173's 0.50 by `-Threshold 0.50`) if its lean gap is within D-159's
  0.10, else the lowest grid threshold above that is; none, nothing written. (3) QUEUE: every phase 2 or later trial's
  assigned releases on the sheet in filing order; the labeller answers in order up to the first yes; the event is
  the earliest yes; a blank before it leaves the trial open; an answer after it is refused. (4) The hit documents held
  only in the 2017 to 2025 corpus are read (a coverage repair, no rule change). (5) EXTENSION (`-NoExtension` to
  drop): 2017 to 2025 phase 2 or later trials with a release at the threshold and no D-184 yes; trials whose 0.50 event
  was off D-182's sheet stay out (no returns file is read); D-184's labels stand, its rejected pairs leave the queue.
  (6) D-184's labelling rules unchanged; every size on the history sheet (sizing comes after, D-193); blind as D-182.
- **Built (v28):** `link_assign.py` split into functions (`load_trials`, `load_documents`, `read_labels`, `build_pairs`,
  `fit_on_labels`, `readout_keys`, `assign_events`), its `main()` byte-identical to the old one on a fabricated,
  real-shaped fixture across three hash seeds (candidates now iterate sorted); `services/market_history.py` (9 tests;
  13 planted breakages caught after the order test was strengthened, restored in a `finally`; one equivalent mutant,
  the explicit NaN guard); `audit/link_assign_history.py`; `scripts/run_history_assign.ps1` (folders pinned: D-173's
  inputs and `20261222_0804`). Smoke on the fixture: a wrong reference stops (exit 3), a lean gap over 0.10 stops
  (exit 3), the accepted path writes both sheets identically across three hash seeds. No figures.
- **What each outcome changes:** the queue rows are the labelling load; events and lean say whether history meets
  D-187's projection; if under about 70% of first releases state their ticker, a two-way 3(d) rule is decided first.

**D-193 (2026-12-22, the assistant; rules fixed before any history price is read; built in the next delivery) Steps
3(d), 3(e) and 4.**
- **3(d), the ticker dated to the readout:** priced only when three agree: the release's own "(EXCHANGE: SYMBOL)"; the
  CIK's SEC name on day 0 (the filing's index line for an SEC document; SEC's dated former names for a BioSpace
  release); the price source's record (Tiingo's name, first and last day; Yahoo for listed survivors) covering days
  -30 to +1. The priced share printed met against not met (D-159's 0.10); prices from 2008 (`HISTORY_FROM` per era).
- **3(e), size without share counts:** median daily dollar volume (close times volume), trading days -60 to -11; the
  cut for "under $10 billion" fitted on events of the SAME era that have SEC share counts (D-180's sized 2017 to 2025
  events; history events from mid-2011), the cut with the fewest misclassified events (ties to the lower); used only
  if out of fold (5 folds by company) it misclassifies 10% or fewer, else unknown-size events stay out. It sizes the
  139 correct unknown-size 2017 to 2025 events too.
- **Step 4:** correct events under $10 billion: 2017 to 2025 (350, the sized unknowns, the extension) at worth 1.0,
  history at 0.88 (D-186 RESULT), against 591 best case and 936 realistic (2,362 and 3,746 at half priced); the backtest
  (step 5) is built only if the best case is met; otherwise the shortfall and the lever that closes it are named.

**D-194 (2026-12-22, the assistant; §6 step 6) The training-side importance report, built (v28).** The frozen
registration-only endpoint met model refitted on the inner trials and scored on the validation slice, then on
inner_before_early and the early slice (D-113); each code group and feature permuted 10 times (a group's features
together); drops in AUROC, Brier skill against the phase rate and S11 separation, groups with a 95% interval.
Report-only: the test side refused, nothing changed (D-176). `services/importance.py` (5 tests),
`audit/importance_report.py`, `scripts/run_importance.ps1`; a stand-in with a planted signal reads it, seed-stable.

**D-195 (2026-12-22, the assistant; PROPOSED, not built) The readout-time model: sized in the unit that decides.** The
needed events fall with the square of the separation: 936 x (30.4 / s)^2. To bring the realistic case to what history
and the extension can plausibly give (about 615 to 700 correct events), s must rise from 30.4 to about 35 to 37.5
points (+16% to +23%). Candidates, dated before the readout and free: the company's earlier releases (enrolment, interims,
FDA designations; in the corpora), FDA's dated orphan list, the drug's earlier posted results. Coverage by era is
measured first (§8), D-144's split if newer-skewed; rules fixed with the owner before any build.
