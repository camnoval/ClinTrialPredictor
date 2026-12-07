#!/usr/bin/env python3
"""Each drug's first FDA approval, any form, product or brand (D-77; D-69's definition of
prior_fda_approval). Builds the product index exactly as match_form_approvals.py does and
writes only its own two files into --out-dir:

  drug_first_approvals.csv                one row per drug with a dated FDA approval
  drug_first_approvals.manifest.json      inputs (with hashes) and counts

It writes NO label file: trial_drug_form_approvals.csv and trial_targets.csv are untouched,
so the frozen labels (D-53) cannot move. build_features.py reads this file.

Usage (PowerShell), one line:
  python scripts\\build_drug_first_approvals.py | Out-File -Encoding utf8 build_drug_first_approvals_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from match_form_approvals import (  # noqa: E402
    FDA_AGENCY, OB_NEED, PURPLEBOOK_FILE, SUBMISSIONS,
)
from resolve_trial_drugs import (  # noqa: E402
    DC_MANIFEST, DC_NEED, FDA_APPLICATIONS, FDA_PRODUCTS, load_fda, load_unii_inputs,
    read_rows, sha256_of, unii_run_checks,
)
from trial_pos.services import repo_files as RF  # noqa: E402  (D-121: file names)
from trial_pos.services.unii import FROZEN_LABELS_DIR, MANIFEST_UNII_KEY  # noqa: E402
from trial_pos.services.drug_dictionary import build_dictionary  # noqa: E402
from trial_pos.services.drugsatfda import decode, parse_tab, require_columns  # noqa: E402
from trial_pos.services.form_approval import (  # noqa: E402
    FIRST_APPROVAL_COLUMNS, ProductIndex, build_products, drug_first_approvals,
    fda_approval_dates, fda_approved_structures, first_approval_row,
)
from trial_pos.services.purplebook import read_purplebook  # noqa: E402

csv.field_size_limit(10 ** 9)

OUT_FIRST = RF.FIRST_APPROVALS
OUT_FIRST_MANIFEST = RF.FIRST_APPROVALS_MANIFEST


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--fda-dir", type=Path, default=Path("data") / "drugsatfda")
    ap.add_argument("--out-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    ap.add_argument("--unii-dir", type=Path, default=None,
                    help="D-98: the UNII folder --out-dir's agents were resolved with")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    outs = {k: args.out_dir / k for k in (OUT_FIRST, OUT_FIRST_MANIFEST)}
    # The output folder holds the resolution these approvals serve: same UNII files, or none.
    unii_block = unii_run_checks(args.unii_dir, args.out_dir, args.out_dir, FROZEN_LABELS_DIR,
                                 "build_drug_first_approvals.py")
    if any(p.exists() for p in outs.values()) and not args.overwrite:
        raise SystemExit("!! outputs exist; pass --overwrite: "
                         + ", ".join(str(p) for p in outs.values() if p.exists()))
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    m = json.loads((args.dc_dir / DC_MANIFEST).read_text(encoding="utf-8"))
    need = dict(DC_NEED, ob_product=OB_NEED, approval=("struct_id", "type", "approval"))
    for t in need:
        if t not in m["tables"]:
            raise SystemExit(f"!! DrugCentral manifest lacks {t}. Nothing written.")
    dc = {t: list(read_rows(args.dc_dir / m["tables"][t]["file"], n)) for t, n in need.items()}
    products_raw = load_fda(args.fda_dir, FDA_PRODUCTS)
    applications = load_fda(args.fda_dir, FDA_APPLICATIONS)
    sub_path = args.fda_dir / SUBMISSIONS
    for p in (sub_path, args.purplebook):
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing written.")
    text, _enc = decode(sub_path.read_bytes())
    table = parse_tab(text)
    require_columns(table, ("ApplNo", "SubmissionType", "SubmissionStatus",
                            "SubmissionStatusDate"), SUBMISSIONS)
    with args.purplebook.open(encoding="utf-8", newline="") as f:
        pb_rows, _pb = read_purplebook(csv.DictReader(f))
    unii = load_unii_inputs(args.unii_dir, args.dc_dir, m)
    d = build_dictionary(dc["synonyms"], dc["structures"], dc["struct2parent"],
                         dc["ob_product"], dc["struct2obprod"], products_raw, applications,
                         pb_rows, unii=unii)
    products, _audit = build_products(d, products_raw, applications, table["rows"],
                                      dc["ob_product"], dc["struct2obprod"], pb_rows)
    fda_first, fda_undated = fda_approval_dates(dc["approval"], FDA_AGENCY)
    index = ProductIndex(products, fda_approved_structures(dc["approval"], FDA_AGENCY),
                         fda_first, fda_undated)
    first = drug_first_approvals(index)
    by_source = Counter(a.source for a in first.values())
    print(f"  products {len(products)}; drugs carried by a product {len(index.by_moiety)}; "
          f"DrugCentral FDA-dated drugs {len(fda_first)}")
    print(f"  drugs with a first approval {len(first)}; earliest date from "
          + ", ".join(f"{k} {v}" for k, v in sorted(by_source.items())))
    print(f"  drugs carried only by undated products (no date, so never 'approved before'): "
          f"{sum(1 for x in index.by_moiety if x not in first)}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    partial = {k: Path(str(p) + ".partial") for k, p in outs.items()}
    try:
        with partial[OUT_FIRST].open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIRST_APPROVAL_COLUMNS)
            w.writeheader()
            for x in sorted(first):
                w.writerow(first_approval_row(x, first[x]))
        inputs = {str(p): sha256_of(p) for p in sorted(
            [args.dc_dir / DC_MANIFEST, args.fda_dir / FDA_PRODUCTS,
             args.fda_dir / FDA_APPLICATIONS, sub_path, args.purplebook], key=str)}
        manifest = {"started": started, "inputs_sha256": inputs, "rows": len(first),
                    "by_source": dict(sorted(by_source.items())),
                    "output_sha256": sha256_of(partial[OUT_FIRST])}
        if unii_block is not None:
            manifest[MANIFEST_UNII_KEY] = unii_block
        partial[OUT_FIRST_MANIFEST].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        for k, p in outs.items():
            os.replace(partial[k], p)
    except BaseException:
        for p in partial.values():
            p.unlink(missing_ok=True)
        raise
    print(f"  wrote {outs[OUT_FIRST]} ({len(first)} rows) and {outs[OUT_FIRST_MANIFEST]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
