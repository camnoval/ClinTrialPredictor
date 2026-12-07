#!/usr/bin/env python3
"""D-106 (pre-registered 2026-11-16): draw the review sample of rebuilt market W=5 labels and
write it as a sheet to fill in (services/review_sample.py). Reads only the labels folder, the
AACT extract and the UNII files; writes the sheet and its sidecar under audit\\.

Fill in, in sheet order, without sorting or deleting rows:
  drug_right          y = every tested agent matched to the right drug, n = at least one wrong,
                      ? = cannot tell from the row
  label_looks_wrong   optional: x only when you already know the label is wrong
  note                optional
Stop only at row 200 or row 400, decided by time spent (D-106). Save as CSV UTF-8.

Usage (PowerShell), one per block:
  python audit\\draw_review_sample.py | Out-File -Encoding utf8 probe_results\\draw_review_sample_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_targets import OUT_TARGETS, market_columns  # noqa: E402
from match_form_approvals import OUT_APPROVALS, PURPLEBOOK_FILE  # noqa: E402
from pull_aact_fields import OUT_TEXT  # noqa: E402
from resolve_trial_drugs import DC_MANIFEST, OUT_AGENTS, OUT_UNII  # noqa: E402
from trial_pos.services import label_comparison as C  # noqa: E402
from trial_pos.services import review_sample as S  # noqa: E402
from trial_pos.services.aact_fields import output_name  # noqa: E402
from trial_pos.services.aact_rows import file_name  # noqa: E402
from trial_pos.services.drug_dictionary import SRC_UNII, UNII_KIND_CREATED  # noqa: E402
from trial_pos.services.drug_resolution import AGENT_RESOLVED, DRUG_SEP, STEP_SEP  # noqa: E402
from trial_pos.services.purplebook import (  # noqa: E402
    purple_book_id, purple_book_identity_key, read_purplebook,
)
from trial_pos.services.training_design import MARKET_HEADLINE_WINDOW_YEARS  # noqa: E402
from trial_pos.services.unii import (  # noqa: E402
    DEFAULT_UNII_DIR, NAME_BRAND, NAME_CODE, NAME_COMMON, NAME_OFFICIAL, UNII_LABELS_DIR,
    check_same_unii, load_unii_dir,
)

csv.field_size_limit(10 ** 9)
SHEET_ENCODING = "utf-8-sig"              # Excel opens it as UTF-8
NAMES_SHOWN = 6                           # registry names per drug, enough to see a code
SHOWN_TYPES = (NAME_OFFICIAL, NAME_CODE, NAME_COMMON, NAME_BRAND)   # never long sys names
CELL_SEP, AGENT_SEP = "; ", " || "
ANSWER_COLUMNS = ("drug_right", "label_looks_wrong", "note")
SHEET_COLUMNS = ("row", "stratum", "nct_id", "title", "readout_date", "label_w5",
                 "tested_agents", "registry_names", "first_strict_approval") + ANSWER_COLUMNS


def sheet_path(seed: int) -> Path:
    return Path("audit") / f"review_sample_{seed}.csv"


def sidecar_path(sheet: Path) -> Path:
    return sheet.with_suffix(".json")


# D-121: the shared fail-closed reader (services/run_inputs.py) under this script's old name.
from trial_pos.services.run_inputs import MissingInput, read_all as read_csv  # noqa: E402,F401


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels-dir", type=Path, default=UNII_LABELS_DIR)
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--unii-dir", type=Path, default=DEFAULT_UNII_DIR)
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    ap.add_argument("--rows", type=int, default=max(S.STOP_POINTS))
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    out = sheet_path(S.REVIEW_SEED)
    if (out.exists() or sidecar_path(out).exists()) and not args.overwrite:
        raise SystemExit(f"!! {out} exists: a drawn sample is never redrawn over a filled one. "
                         "Pass --overwrite only if it holds no answers.")
    try:
        if check_same_unii(args.labels_dir, args.unii_dir) is None:
            raise SystemExit(f"!! {args.labels_dir} was resolved without UNII data")
    except ValueError as exc:
        raise SystemExit(f"!! {exc}")

    targets_path = args.labels_dir / OUT_TARGETS
    targets = {r["nct_id"]: r for r in read_csv(targets_path)}
    agents = read_csv(args.labels_dir / OUT_AGENTS)
    identities = read_csv(args.labels_dir / OUT_UNII)
    approvals = {(r["nct_id"], r["intervention_id"]): r
                 for r in read_csv(args.labels_dir / OUT_APPROVALS)}
    _vc, rc, lc = market_columns(MARKET_HEADLINE_WINDOW_YEARS)
    labelled = {n for n, r in targets.items() if C.state(r, lc, rc) in C.LABELS}

    created = {int(x) for r in identities if r["kind"] == UNII_KIND_CREATED
               for x in r["drugs"].split(DRUG_SEP)}
    routes = C.trial_routes(agents, created, SRC_UNII, AGENT_RESOLVED, DRUG_SEP, STEP_SEP)
    missing = sorted(labelled - set(routes))
    if missing:
        raise SystemExit(f"!! {len(missing)} labelled trials have no resolved agent, e.g. "
                         f"{missing[:5]}: inputs disagree")
    by_stratum = defaultdict(list)
    for n in sorted(labelled):
        by_stratum[routes[n]].append(n)
    population = {s: len(by_stratum.get(s, ())) for s in C.ROUTES}
    order = S.draw_order(by_stratum, args.rows, C.ROUTES)

    # names: DrugCentral, Purple Book (D-46), UNII (D-98)
    m = json.loads((args.dc_dir / DC_MANIFEST).read_text(encoding="utf-8"))
    name_of = {int(r["id"]): r["name"]
               for r in read_csv(args.dc_dir / m["tables"]["structures"]["file"])}
    with args.purplebook.open(encoding="utf-8", newline="") as f:
        for r in read_purplebook(csv.DictReader(f))[0]:
            ik = purple_book_identity_key(r.proper)
            name_of.setdefault(purple_book_id(ik), ik)
    for r in identities:
        if r["kind"] == UNII_KIND_CREATED:
            for x in r["drugs"].split(DRUG_SEP):
                name_of.setdefault(int(x), r["display_name"].lower() + " [UNII]")
    unii = load_unii_dir(args.unii_dir, [])
    registry = defaultdict(list)
    for r in identities:
        names = [nm for t in SHOWN_TYPES for nm, ty in unii.names.get(r["unii"], ()) if ty == t]
        for x in r["drugs"].split(DRUG_SEP):
            registry[int(x)].extend(names)

    wanted = {n for _s, n in order}
    tested = defaultdict(list)
    for r in agents:
        if r["nct_id"] in wanted:
            tested[r["nct_id"]].append(r)
    iv_path = args.aact_dir / file_name("interventions")
    on_path = args.aact_dir / file_name("intervention_other_names")
    iv_name = {(r["nct_id"], r["id"]): r["name"] for r in read_csv(iv_path)
               if r["nct_id"] in wanted}
    other = defaultdict(list)
    for r in read_csv(on_path):
        if r["nct_id"] in wanted:
            other[(r["nct_id"], r["intervention_id"])].append(r["name"])
    title_col = output_name("studies", "brief_title")
    titles = {r["nct_id"]: r.get(title_col, "") for r in read_csv(args.aact_dir / OUT_TEXT)
              if r["nct_id"] in wanted}

    def names(drugs: str) -> str:
        return " + ".join(sorted(str(name_of.get(int(x), x)) for x in drugs.split(DRUG_SEP)
                                 if x.strip())) or "-"

    rows = []
    for i, (stratum, n) in enumerate(order, start=1):
        parts, reg, first = [], [], []
        for a in sorted(tested[n], key=lambda r: r["intervention_id"]):
            k = (n, a["intervention_id"])
            own = iv_name.get(k, a["name_used"])
            alt = CELL_SEP.join(other.get(k, ()))
            match = (f"{names(a['drugs'])} (matched '{a['matched_key']}' by {a['source']})"
                     if a["agent_status"] == AGENT_RESOLVED
                     else f"NOT RESOLVED ({a['agent_status']})")
            parts.append(f"{own}" + (f" [also: {alt}]" if alt else "") + f" -> {match}")
            for x in a["drugs"].split(DRUG_SEP):
                if x.strip():
                    shown = list(dict.fromkeys(registry.get(int(x), ())))[:NAMES_SHOWN]
                    if shown:
                        reg.append(f"{name_of.get(int(x), x)}: {CELL_SEP.join(shown)}")
            d = (approvals.get(k, {}).get("strict_dates") or "").split(DRUG_SEP)[0]
            if d:
                first.append(d)
        rows.append({"row": i, "stratum": stratum, "nct_id": n, "title": titles.get(n, ""),
                     "readout_date": targets[n].get("readout_date", ""), "label_w5": targets[n][lc],
                     "tested_agents": AGENT_SEP.join(parts),
                     "registry_names": AGENT_SEP.join(dict.fromkeys(reg)),
                     "first_strict_approval": min(first) if first else "",
                     **{c: "" for c in ANSWER_COLUMNS}})

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding=SHEET_ENCODING) as f:
        w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    side = {"decision": "D-106", "seed": S.REVIEW_SEED, "stop_points": list(S.STOP_POINTS),
            "window_years": MARKET_HEADLINE_WINDOW_YEARS, "population": population,
            "targets_sha256": hashlib.sha256(targets_path.read_bytes()).hexdigest(),
            "order": [[s, n] for s, n in order]}
    sidecar_path(out).write_text(json.dumps(side, indent=2), encoding="utf-8")
    print(f"  population (labelled W={MARKET_HEADLINE_WINDOW_YEARS} trials) by stratum:")
    for s in C.ROUTES:
        print(f"    {s:42s} {population[s]:6d}   drawn {sum(1 for x, _n in order if x == s)}")
    print(f"  wrote {out} ({len(rows)} rows) and {sidecar_path(out)}")
    print("  Fill drug_right with y / n / ? in sheet order; stop only at row "
          f"{' or '.join(str(x) for x in S.STOP_POINTS)}; save as CSV UTF-8.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
