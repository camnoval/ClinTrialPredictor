# Handoff archive 25: the full entry of D-204 RESULT (the run)

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-23 (D-205), when the current file reached its 1,000-line cap;
never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's one-line summary.

**D-204 RESULT, the run (2026-12-23, run `20261223_1523_population_mismatch`, v36, gate 1721 GREEN in the `.venv`) NOT SCORED: the
frozen model goes on.** Frozen fit REPRODUCED, refit IDENTICAL. Training side (290 pre-2017 release outcomes, out of fold): frozen recipe
+29.9 / AUROC 0.682; reweighted +23.0 / 0.652 (effective trials 2,226 of 7,303); release labels added +29.7 / 0.683; none beats it on
both; labels agree on 140 of 148. TRADED 2017-25 OUTCOMES (410): +19.4 / 0.616, not 30.4 / 0.700; sandbox company resample 95% [+9.5,
+29.5]. D-199's ceiling at +19.4 about +8.9 (not +13.9); S11's best case about 1,450 correct events, realistic 2,300. 2009-16 trades +28.0.
