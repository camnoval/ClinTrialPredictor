#!/usr/bin/env python3
"""Convert the saved FDA orphan-designation results page into a CSV table.

Save the results page from accessdata.fda.gov/scripts/opdlisting/oopd in your browser, then:

    python convert_orphan_html.py Search_Orphan_Drug_Designations_and_Approvals.html data\\orphan_designations.csv

Writes one row per designation, sorted by designation date, with the columns
row_number, generic_name, orphan_designation, designation_date (YYYY-MM-DD),
designation_status. Standard library only.

The status column is TODAY's status ("Designated/Approved", ...): keep it for reading, but
never use it as a feature, because it reveals approval.

It stops without writing anything if the page is not what it expects: no results table
with the expected header, a row with the wrong number of cells, an unreadable date, a
blank name, or repeated row numbers.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

EXPECTED_HEADER = ("#", "Generic Name", "Orphan Designation", "Designation Date",
                   "Designation Status")
DATE_FORMAT = "%m/%d/%Y"
COLUMNS = ("row_number", "generic_name", "orphan_designation", "designation_date",
           "designation_status")
DEFAULT_IN = "Search_Orphan_Drug_Designations_and_Approvals.html"
DEFAULT_OUT = "orphan_designations.csv"


class Tables(HTMLParser):
    """Collects every table as rows of cell texts, whitespace collapsed."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._stack = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._stack.append({"rows": [], "row": None, "cell": None})
        elif not self._stack:
            return
        elif tag == "tr":
            self._stack[-1]["row"] = []
        elif tag in ("td", "th") and self._stack[-1]["row"] is not None:
            self._stack[-1]["cell"] = []

    def handle_endtag(self, tag):
        if not self._stack:
            return
        t = self._stack[-1]
        if tag in ("td", "th") and t["cell"] is not None:
            t["row"].append(" ".join("".join(t["cell"]).split()))
            t["cell"] = None
        elif tag == "tr" and t["row"] is not None:
            if t["row"]:
                t["rows"].append(t["row"])
            t["row"] = None
        elif tag == "table":
            self.tables.append(self._stack.pop()["rows"])

    def handle_data(self, data):
        if self._stack and self._stack[-1]["cell"] is not None:
            self._stack[-1]["cell"].append(data)


def fail(msg: str) -> None:
    raise SystemExit(f"STOPPED, nothing written: {msg}")


def main() -> int:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_IN)
    out = Path(sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT)
    if not src.exists():
        fail(f"{src} not found")
    try:
        text = src.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail(f"{src} is not UTF-8 text; save the page again as 'Webpage, HTML only'")
    p = Tables()
    p.feed(text)
    p.close()
    found = [t for t in p.tables if t and tuple(t[0]) == EXPECTED_HEADER]
    if len(found) != 1:
        fail(f"expected one results table headed {EXPECTED_HEADER}, found {len(found)}")

    rows = []
    for i, cells in enumerate(found[0][1:], start=1):
        if len(cells) != len(EXPECTED_HEADER):
            fail(f"row {i} has {len(cells)} cells, not {len(EXPECTED_HEADER)}")
        num, name, what, when, status = cells
        if not num.isdigit():
            fail(f"row {i}: row number {num!r} is not a number")
        if not name:
            fail(f"row {i} has no generic name")
        try:
            d = datetime.strptime(when, DATE_FORMAT).date()
        except ValueError:
            fail(f"row {i}: date {when!r} is not month/day/year")
        rows.append((int(num), name, what, d, status))
    if not rows:
        fail("the results table has no rows")
    if len({r[0] for r in rows}) != len(rows):
        fail("row numbers repeat; the page may be damaged")

    rows.sort(key=lambda r: (r[3], r[1].casefold(), r[2].casefold(), r[0]))
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".partial")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for num, name, what, d, status in rows:
            w.writerow([num, name, what, d.isoformat(), status])
    tmp.replace(out)

    print(f"{len(rows)} designations, {rows[0][3]} to {rows[-1][3]}, written to {out}")
    for status, n in sorted(Counter(r[4] for r in rows).items()):
        print(f"  status '{status}': {n}  (today's status: never a feature)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
