# archive/retired/ - code from closed experiments (D-121, 2026-12-06)

Moved here, at their original repo paths, during the sanitization session. Nothing here is on
the live path or run by the gate. Kept, not deleted, so the reasoning that closed each can be
checked rather than re-derived. Reviving any of it needs a NEW reason, logged as a decision
first (the "ruled out" list in docs/Handoff.md).

Imports inside these files point at their old locations and will not resolve from here.

| File | What it did | Closed by |
|---|---|---|
| `audit/edge_sweep.py` | the 57-setting grid and calibration sweep, training side | D-115: no gain survived a proper-order test |
| `audit/score_tuned.py` | tuned market scored in proper order; sections 2 to 4 the trial's own result, as of readout, within trials with a result, the chained forecast | D-115 (tuning), D-116 to D-118 (own result), D-117 RESULT (chain fails) |
| `scripts/run_edge_sweep.ps1` | runner for the sweep | D-115 |
| `audit/screen_orphan_market.py` | D-102's orphan-designation screen | D-112: the feature changed no prediction |
| `scripts/run_market_attempt2.ps1` | market attempt 2 runner | D-112: attempt 2 ran and fails; Part 2 builds attempt 3's runner |
| `scripts/build_after_result_labels.py`, `scripts/train_after_result.py`, `src/trial_pos/services/after_result.py`, `tests/test_after_result.py` | the after-result advancement mode | D-91 (not viable: 14 test events), D-118 (no use of the trial's own result) |
| `audit/fill_review_prescreen.py` | wrote the assistant's pre-screen of the 400-row review sheet (hard-coded rows) | D-107/D-110: the review is complete; its rows are the record of the pre-screen and feed D-118 B |

| `src/trial_pos/services/training_side_legacy.py`, `audit/compare_splits.py`, `scripts/run_reproduction.ps1` | D-121's one-off proof that `train_target.py` on `services/training_side.py` keeps the served split: the frozen old derivation, the ID-by-ID comparison and its runner | D-121: IDENTICAL on the owner's real files, 2026-12-07 (all three targets, headline and sensitivity labels) |

`src/trial_pos/services/edge_sweep.py` was NOT moved: its comparison pieces serve Part 3's
harness (D-120); its docstring marks the grid and calibrators research-only.
