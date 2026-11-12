#!/usr/bin/env python3
"""After-result labels for advancement (D-90, D-91). Rebuilds the advancement links exactly as
build_targets.py does, checks that they reproduce the frozen headline label for every
trial (or stops), and writes data/labels/after_result_advancement.csv: for each
advancement-labelled trial with a public result, whether it is kept (services/after_result)
and its label as seen from the day the result was public. No other file is touched.

Usage (PowerShell), one line:
  python scripts\\build_after_result_labels.py | Out-File -Encoding utf8 build_after_result_labels_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import load_submitted_dates, read_csv  # noqa: E402
from build_features import LABEL_COLUMN, LABELS_FILE, RESULTS_PUBLIC  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_ANCESTOR_TYPE, MESH_LIST_TYPE, OUT_TARGETS  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from resolve_trial_drugs import OUT_AGENTS  # noqa: E402
from trial_pos.services import after_result as A  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.advancement_label import (  # noqa: E402
    DISEASE_EXACT, AdvancementIndex, TrialFacts, linked_trials, name_keys,
)
from trial_pos.services.eligibility import (  # noqa: E402
    REGISTRATION_SUBMITTED_FIELD, merge_registration_timing, normalize_phase, readout_date,
)
from trial_pos.services.population import parse_date, tribool  # noqa: E402
from trial_pos.services.trial_features import TARGET_ADVANCEMENT, TARGET_ENDPOINT_MET  # noqa: E402

csv.field_size_limit(10 ** 9)

OUT_AFTER = "after_result_advancement.csv"
ALL_MET_COLUMN = "all_primary_met"
COLUMNS = ("nct_id", "status", "label", "headline_label", "own_any_primary_met",
           "own_all_primaries_met", "readout", "result_public", "first_link_registered")


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--labels-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    a, lab = args.aact_dir, args.labels_dir
    out = lab / OUT_AFTER
    if out.exists() and not args.overwrite:
        raise SystemExit(f"!! {out} exists; pass --overwrite")
    paths = {"labels": a / LABELS_FILE, "fields": a / OUT_FIELDS, "conditions": a / CONDITIONS_FILE,
             "agents": lab / OUT_AGENTS, "targets": lab / OUT_TARGETS}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing written.")
    w, rule = D.ADVANCEMENT_HEADLINE_WINDOW_YEARS, DISEASE_EXACT
    adv_col, em_col = LABEL_COLUMN[TARGET_ADVANCEMENT], LABEL_COLUMN[TARGET_ENDPOINT_MET]
    print(f"  advancement label {adv_col} (W={w}, {rule}); result: {em_col} and {ALL_MET_COLUMN}; "
          f"public day: {RESULTS_PUBLIC}")

    # ---- the links, rebuilt as build_targets.py builds them ----------------------------------
    rows = merge_registration_timing(read_csv(paths["labels"]),
                                     load_submitted_dates(paths["fields"]))
    names = defaultdict(set)
    for r in read_csv(paths["agents"]):
        names[r["nct_id"]] |= name_keys(r["name_used"])
    mesh, anc = defaultdict(set), defaultdict(set)
    for r in read_csv(paths["conditions"]):
        if r.get("mesh_type") == MESH_LIST_TYPE:
            mesh[r["nct_id"]].add(r["downcase_mesh_term"])
        elif r.get("mesh_type") == MESH_ANCESTOR_TYPE:
            anc[r["nct_id"]].add(r["downcase_mesh_term"])
    facts, all_met = {}, {}
    for row in rows:
        n = row["nct_id"]
        v = (row.get(ALL_MET_COLUMN) or "").strip()
        if v in ("0", "1"):
            all_met[n] = int(v)
        if tribool(row.get("is_drug_trial")) is True:
            facts[n] = TrialFacts(n, normalize_phase(row.get("phase")),
                                  parse_date(row.get(REGISTRATION_SUBMITTED_FIELD)),
                                  readout_date(row), frozenset(names.get(n, ())),
                                  frozenset(mesh.get(n, ())), frozenset(anc.get(n, ())))
    index = AdvancementIndex(facts.values())
    public = {r["nct_id"]: parse_date(r.get(RESULTS_PUBLIC)) for r in read_csv(paths["fields"])}

    # ---- every advancement-labelled trial ----------------------------------------------------
    out_rows, status, mismatch = [], Counter(), 0
    for r in read_csv(paths["targets"]):
        if r[adv_col] == "":
            continue
        n, y = r["nct_id"], int(r[adv_col])
        if n not in facts:
            raise SystemExit(f"!! {n} has an advancement label but no drug-trial facts. "
                             "Nothing written.")
        links = linked_trials(facts[n], index, w, rule).within
        if (y == 1) != bool(links):
            mismatch += 1
            continue
        em = r[em_col]
        any_met = int(em) if em != "" else None
        has_result = any_met is not None and public.get(n) is not None
        res = A.after_result_label(y, facts[n].readout, public.get(n) if has_result else None,
                                   [t.submitted for t in links], w)
        status[res.status] += 1
        first = min((t.submitted for t in links), default=None)
        out_rows.append({"nct_id": n, "status": res.status,
                         "label": "" if res.label is None else res.label, "headline_label": y,
                         "own_any_primary_met": "" if any_met is None else any_met,
                         "own_all_primaries_met": all_met.get(n, ""),
                         "readout": facts[n].readout or "", "result_public": public.get(n) or "",
                         "first_link_registered": first or ""})
    if mismatch:
        raise SystemExit(f"!! {mismatch} trials' rebuilt links do not reproduce their frozen "
                         "label: the inputs are not the labels'. Nothing written.")
    kept = [x for x in out_rows if x["status"] == A.STATUS_KEPT]
    print(f"  advancement-labelled trials {len(out_rows)}; links reproduce every label")
    for s in A.STATUSES:
        print(f"    {s:80s} {status[s]:6d}")
    pos = sum(int(x["label"]) for x in kept)
    print(f"  kept {len(kept)}, advanced {pos} ({100.0 * pos / max(len(kept), 1):.1f}%); no "
          "result-by-label table is printed: the test side's labels are not looked at here")
    tmp = Path(str(out) + ".partial")
    try:
        with tmp.open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=COLUMNS)
            wr.writeheader()
            wr.writerows(sorted(out_rows, key=lambda x: x["nct_id"]))
        os.replace(tmp, out)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    print(f"  wrote {out} ({len(out_rows)} rows, {len(kept)} kept)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
