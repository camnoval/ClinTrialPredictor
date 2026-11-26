#!/usr/bin/env python3
"""D-106 (2026-11-18, the owner's choice): write the assistant's pre-screen of the 400-row
review sheet into audit\\review_sample_20261116.csv, for the owner to confirm. Every row not
listed below is 'y'. Each listed row names its trial, and the script stops if the sheet holds a
different one there. It never replaces answers already in the sheet (pass --overwrite only on
purpose). Notes start with 'pre-screen:' so the assistant's judgements stay visible.

Usage (PowerShell), one per block:
  python audit\\fill_review_prescreen.py
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from draw_review_sample import SHEET_COLUMNS, SHEET_ENCODING, sheet_path  # noqa: E402
from trial_pos.services import review_sample as S  # noqa: E402

csv.field_size_limit(10 ** 9)
PREFIX = "pre-screen: "
X = "x"                                   # score_review_sample.LABEL_WRONG_MARK

# row: (trial, drug_right, label_looks_wrong, note)
PRESCREEN = {
    4: ("NCT00133861", "n", X, "generic 'botulinum toxin' reached an unspecified record, not "
                               "type A (Botox, approved long before); label should not be 0"),
    23: ("NCT02135692", "n", X, "'SOC' (standard of care) matched sodium chlorite through a "
                                "short UNII name; mepolizumab approved before readout"),
    37: ("NCT00447187", "n", "", "LX201 matched an alkaloid record carrying the same code; the "
                                 "trial's LX201 is a cyclosporine implant (label 0 right)"),
    68: ("NCT02757443", "n", "", "Neoton is phosphocreatine, not creatinolfosfate"),
    93: ("NCT00777023", "y", X, "Gralise (gabapentin ER, 2011) lacks 'extended' in its "
                                "Drugs@FDA form, so the ER check finds no product"),
    102: ("NCT00080301", "y", X, "Ixempra (2007-10) approved with capecitabine; the "
                                 "all-moieties combination rule gives 0 (open question)"),
    106: ("NCT00232622", "y", X, "streptokinase was licensed in the US (Streptase), now "
                                 "withdrawn; no product in our files (verify date)"),
    116: ("NCT01992549", "y", X, "simoctocog alfa = Nuwiq, FDA 2015; no approval linked"),
    121: ("NCT02172001", "n", X, "iron isomaltoside 1000 = ferric derisomaltose (Monoferric, "
                                 "2020-01) but a separate identity; should be 1"),
    139: ("NCT01814800", "n", X, "RI-002 is ADMA's Asceniv (2019-04), not the RespiGam record; "
                                 "should be 1"),
    162: ("NCT00037544", "y", X, "moroctocog alfa = ReFacto (2000) / Xyntha (2008); no approval "
                                 "linked"),
    164: ("NCT01027364", "y", X, "eftrenonacog alfa = Alprolix (2014-03); no approval linked; "
                                 "should be 1"),
    181: ("NCT01599702", "n", "", "iron isomaltoside 1000 = ferric derisomaltose, separate "
                                  "identity (label 0 right by date)"),
    199: ("NCT01895205", "n", X, "iron isomaltoside 1000 = ferric derisomaltose (2020-01); "
                                 "should be 1"),
    233: ("NCT01125813", "y", X, "simoctocog alfa = Nuwiq (2015-09), within 5 years; should "
                                 "be 1"),
    239: ("NCT01513850", "y", X, "hepatitis B immune globulin approved long before; no "
                                 "approval linked"),
    245: ("NCT00356109", "y", X, "Exubera (2006) missing from our files (D-105)"),
    259: ("NCT02744742", "n", X, "G-CSF reached the natural protein, not filgrastim (approved "
                                 "before); decitabine approved before too"),
    263: ("NCT00447213", "y", X, "Exubera (2006) missing from our files (D-105)"),
    280: ("NCT01895231", "n", X, "iron isomaltoside 1000 = ferric derisomaltose (2020-01); "
                                 "should be 1"),
    308: ("NCT01712438", "y", X, "simoctocog alfa = Nuwiq (2015), approved before readout"),
    311: ("NCT01845649", "y", "", "unsure: an estradiol vaginal cream existed long before; "
                                  "check the matcher's product list"),
    335: ("NCT00355849", "y", X, "Exubera (2006) missing from our files (D-105)"),
    365: ("NCT00463606", "y", X, "Trilipix (2008-12) approved for use with statins; the "
                                 "all-moieties combination rule gives 0 (open question)"),
}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sheet", type=Path, default=sheet_path(S.REVIEW_SEED))
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()
    if not args.sheet.exists():
        raise SystemExit(f"!! {args.sheet} not found")
    with args.sheet.open(newline="", encoding=SHEET_ENCODING) as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != SHEET_COLUMNS:
            raise SystemExit(f"!! {args.sheet}: columns changed from {SHEET_COLUMNS}")
        rows = list(reader)
    answers = {n: (t, a, {"label_looks_wrong": x, "note": PREFIX + note})
               for n, (t, a, x, note) in PRESCREEN.items()}
    try:
        n = S.apply_answers(rows, answers, "drug_right", ("label_looks_wrong", "note"),
                            S.ANSWER_RIGHT, overwrite=args.overwrite)
    except ValueError as exc:
        raise SystemExit(f"!! {exc}. Nothing written.")
    with args.sheet.open("w", newline="", encoding=SHEET_ENCODING) as f:
        w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    wrong = sum(1 for v in PRESCREEN.values() if v[1] == S.ANSWER_WRONG)
    marked = sum(1 for v in PRESCREEN.values() if v[2] == X)
    print(f"  wrote {n} rows to {args.sheet}: {wrong} 'n', {n - wrong} 'y', {marked} labels "
          "marked as looking wrong. Confirm or change the flagged rows (notes start "
          f"'{PREFIX.strip()}'), save as CSV UTF-8, then run score_review_sample.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
