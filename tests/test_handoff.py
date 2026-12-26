"""D-121 (h), 2026-12-07: the handoff is split into a short current file and a frozen archive."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
CURRENT, ARCHIVE = DOCS / "Handoff.md", DOCS / "Handoff_archive.md"
ARCHIVE_2 = DOCS / "Handoff_archive_2.md"            # D-133: the 2026-12-06/09 session's log
ARCHIVE_3 = DOCS / "Handoff_archive_3.md"            # D-139: the 2026-12-10 session's log
ARCHIVE_4 = DOCS / "Handoff_archive_4.md"            # D-147: the 2026-12-10/11/14 session's log
ARCHIVE_5 = DOCS / "Handoff_archive_5.md"            # D-153: the 2026-12-15 session's log
ARCHIVE_6 = DOCS / "Handoff_archive_6.md"            # D-157: D-153 to D-155 RESULT, full entries
ARCHIVE_7 = DOCS / "Handoff_archive_7.md"            # D-159: D-156 to D-158 RESULT, full entries
ARCHIVE_8 = DOCS / "Handoff_archive_8.md"            # D-163 RESULT: D-159 to D-163, full entries
ARCHIVE_9 = DOCS / "Handoff_archive_9.md"            # D-167: D-163 RESULT to D-166 RESULT, full entries
ARCHIVE_10 = DOCS / "Handoff_archive_10.md"          # D-169: D-167 to D-168 RESULT 2, full entries
ARCHIVE_11 = DOCS / "Handoff_archive_11.md"          # D-174: D-169 to D-173 RESULT, full entries
ARCHIVE_12 = DOCS / "Handoff_archive_12.md"          # D-179: D-174 to D-178 RESULT, full entries
ARCHIVE_13 = DOCS / "Handoff_archive_13.md"          # D-181: D-179 to D-180 RESULT, full entries
ARCHIVE_14 = DOCS / "Handoff_archive_14.md"          # D-184: D-181 to D-183, full entries
ARCHIVE_15 = DOCS / "Handoff_archive_15.md"          # D-186: D-183 RESULT to D-185, D-182 RESULT
ARCHIVE_16 = DOCS / "Handoff_archive_16.md"          # D-188: D-186 to D-187 RESULT
ARCHIVE_17 = DOCS / "Handoff_archive_17.md"          # D-192: D-188 to D-191, D-188 RESULT
ARCHIVE_18 = DOCS / "Handoff_archive_18.md"          # D-197: D-192 to D-195
ARCHIVE_19 = DOCS / "Handoff_archive_19.md"          # D-199: D-192 RESULT to D-198
ARCHIVE_20 = DOCS / "Handoff_archive_20.md"          # D-201: D-199, D-197 RESULT, D-200
ARCHIVE_21 = DOCS / "Handoff_archive_21.md"          # D-202: D-200 RESULT, D-201
ARCHIVE_22 = DOCS / "Handoff_archive_22.md"          # D-203: D-199 RESULT to D-202 RESULT
ARCHIVE_23 = DOCS / "Handoff_archive_23.md"          # D-204: D-203
ARCHIVE_24 = DOCS / "Handoff_archive_24.md"          # D-204 RESULT: D-204 in full
ARCHIVE_25 = DOCS / "Handoff_archive_25.md"          # D-205: D-204 RESULT (the run)
ARCHIVE_26 = DOCS / "Handoff_archive_26.md"          # D-205 RESULT: D-205
ARCHIVE_27 = DOCS / "Handoff_archive_27.md"          # D-208: D-205 RESULT to D-207 in full, D-208, the look ledger, lessons
ARCHIVE_28 = DOCS / "Handoff_archive_28.md"          # D-208 RESULT and D-209
ARCHIVE_29 = DOCS / "Handoff_archive_29.md"          # D-210
ARCHIVE_30 = DOCS / "Handoff_archive_30.md"          # D-210 RESULT and D-211
ARCHIVE_31 = DOCS / "Handoff_archive_31.md"          # D-211 RESULT and D-212
ARCHIVE_32 = DOCS / "Handoff_archive_32.md"          # D-212 RESULT and D-213
ARCHIVE_33 = DOCS / "Handoff_archive_33.md"          # D-213 RESULT
ARCHIVE_34 = DOCS / "Handoff_archive_34.md"          # the D-181 plan and D-214
ARCHIVE_35 = DOCS / "Handoff_archive_35.md"          # D-214 RESULT
ARCHIVE_36 = DOCS / "Handoff_archive_36.md"          # D-215
ARCHIVE_37 = DOCS / "Handoff_archive_37.md"          # D-215 RESULT
ARCHIVE_38 = DOCS / "Handoff_archive_38.md"          # D-216
_SHA_2 = re.compile(r"Archive 2 SHA-256: ([0-9a-f]{64})")
_SHA_3 = re.compile(r"Archive 3 SHA-256: ([0-9a-f]{64})")
_SHA_4 = re.compile(r"Archive 4 SHA-256: ([0-9a-f]{64})")
_SHA_5 = re.compile(r"Archive 5 SHA-256: ([0-9a-f]{64})")
_SHA_6 = re.compile(r"Archive 6 SHA-256: ([0-9a-f]{64})")
_SHA_7 = re.compile(r"Archive 7 SHA-256: ([0-9a-f]{64})")
_SHA_8 = re.compile(r"Archive 8 SHA-256: ([0-9a-f]{64})")
_SHA_9 = re.compile(r"Archive 9 SHA-256: ([0-9a-f]{64})")
_SHA_10 = re.compile(r"Archive 10 SHA-256: ([0-9a-f]{64})")
_SHA_11 = re.compile(r"Archive 11 SHA-256: ([0-9a-f]{64})")
_SHA_12 = re.compile(r"Archive 12 SHA-256: ([0-9a-f]{64})")
_SHA_13 = re.compile(r"Archive 13 SHA-256: ([0-9a-f]{64})")
_SHA_14 = re.compile(r"Archive 14 SHA-256: ([0-9a-f]{64})")
_SHA_15 = re.compile(r"Archive 15 SHA-256: ([0-9a-f]{64})")
_SHA_16 = re.compile(r"Archive 16 SHA-256: ([0-9a-f]{64})")
_SHA_17 = re.compile(r"Archive 17 SHA-256: ([0-9a-f]{64})")
_SHA_18 = re.compile(r"Archive 18 SHA-256: ([0-9a-f]{64})")
_SHA_19 = re.compile(r"Archive 19 SHA-256: ([0-9a-f]{64})")
_SHA_20 = re.compile(r"Archive 20 SHA-256: ([0-9a-f]{64})")
_SHA_21 = re.compile(r"Archive 21\s+SHA-256: ([0-9a-f]{64})")
_SHA_22 = re.compile(r"Archive 22\s+SHA-256: ([0-9a-f]{64})")
_SHA_23 = re.compile(r"Archive 23\s+SHA-256: ([0-9a-f]{64})")
_SHA_24 = re.compile(r"Archive 24\s+SHA-256: ([0-9a-f]{64})")
_SHA_25 = re.compile(r"Archive 25\s+SHA-256: ([0-9a-f]{64})")
_SHA_26 = re.compile(r"archive 26 SHA-256: [0-9a-f]{16}\.\.\.; full: ([0-9a-f]{64})")
_SHA_27 = re.compile(r"Archive 27 SHA-256:\s+([0-9a-f]{64})")
_SHA_28 = re.compile(r"Archive 28 SHA-256:\s+([0-9a-f]{64})")
_SHA_29 = re.compile(r"Archive 29 SHA-256:\s+([0-9a-f]{64})")
_SHA_30 = re.compile(r"Archive 30 SHA-256:\s+([0-9a-f]{64})")
_SHA_31 = re.compile(r"Archive 31 SHA-256:\s+([0-9a-f]{64})")
_SHA_32 = re.compile(r"Archive 32 SHA-256:\s+([0-9a-f]{64})")
_SHA_33 = re.compile(r"Archive 33 SHA-256:\s+([0-9a-f]{64})")
_SHA_34 = re.compile(r"Archive 34 SHA-256:\s+([0-9a-f]{64})")
_SHA_35 = re.compile(r"Archive 35 SHA-256:\s+([0-9a-f]{64})")
_SHA_36 = re.compile(r"Archive 36 SHA-256:\s+([0-9a-f]{64})")
_SHA_37 = re.compile(r"Archive 37 SHA-256:\s+([0-9a-f]{64})")
_SHA_38 = re.compile(r"Archive 38 SHA-256:\s+([0-9a-f]{64})")
_HEADING = re.compile(r"^\*\*(D-\d+) ", re.MULTILINE)
_SUMMARY_ID = re.compile(r"^- \*\*(D-\d+)\*\*", re.MULTILINE)
# The current file must stay readable whole by a new session; the old one reached 7,600 lines
# and could not be (the opener told each session to read it selectively).
# D-143 (2026-12-14, owner): raised from 600 so this session's context stays in the current file
# ("i dont card if it goes above the 600 line rule this is very important context"). Still a
# cap: the file must stay readable whole.
MAX_CURRENT_LINES = 1000
_SHA = re.compile(r"Archive SHA-256: ([0-9a-f]{64})")


def test_the_archive_is_unchanged_since_the_split():
    m = _SHA.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record the archive's SHA-256"
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive.md changed; it is frozen: log new things in Handoff.md")


def test_the_current_handoff_stays_short_and_keeps_its_decision_log():
    text = CURRENT.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= MAX_CURRENT_LINES, len(text.splitlines())
    assert "## 9. Decision log, from D-123" in text


def test_archive_2_is_unchanged_since_it_was_made():
    m = _SHA_2.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 2's SHA-256"
    assert hashlib.sha256(ARCHIVE_2.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_2.md changed; it is frozen")


def test_every_decision_the_summary_names_has_its_heading_in_an_archive():
    # 2026-12-09: an edit had eaten D-124's heading for four deliveries without notice
    headed = set(_HEADING.findall(ARCHIVE.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_2.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_3.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_4.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_5.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_6.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_7.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_8.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_9.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_10.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_11.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_12.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_13.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_14.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_15.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_16.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_17.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_18.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_19.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_20.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_21.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_22.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_23.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_24.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_25.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_26.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_27.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_28.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_29.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_30.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_31.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_32.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_33.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_34.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_35.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_36.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_37.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(ARCHIVE_38.read_text(encoding="utf-8")))
    headed |= set(_HEADING.findall(CURRENT.read_text(encoding="utf-8")))
    named = set(_SUMMARY_ID.findall(CURRENT.read_text(encoding="utf-8")))
    assert named, "the summary names no decision"
    assert named <= headed, sorted(named - headed)


def test_archive_3_is_unchanged_since_it_was_made():
    m = _SHA_3.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 3's SHA-256"
    assert hashlib.sha256(ARCHIVE_3.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_3.md changed; it is frozen")


def test_archive_4_is_unchanged_since_it_was_made():
    m = _SHA_4.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 4's SHA-256"
    assert hashlib.sha256(ARCHIVE_4.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_4.md changed; it is frozen")


def test_archive_5_is_unchanged_since_it_was_made():
    m = _SHA_5.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 5's SHA-256"
    assert hashlib.sha256(ARCHIVE_5.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_5.md changed; it is frozen")


def test_archive_6_is_unchanged_since_it_was_made():
    m = _SHA_6.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 6's SHA-256"
    assert hashlib.sha256(ARCHIVE_6.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_6.md changed; it is frozen")


def test_archive_7_is_unchanged_since_it_was_made():
    m = _SHA_7.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 7's SHA-256"
    assert hashlib.sha256(ARCHIVE_7.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_7.md changed; it is frozen")


def test_archive_8_is_unchanged_since_it_was_made():
    m = _SHA_8.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 8's SHA-256"
    assert hashlib.sha256(ARCHIVE_8.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_8.md changed; it is frozen")


def test_archive_9_is_unchanged_since_it_was_made():
    m = _SHA_9.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 9's SHA-256"
    assert hashlib.sha256(ARCHIVE_9.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_9.md changed; it is frozen")


def test_archive_10_is_unchanged_since_it_was_made():
    m = _SHA_10.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 10's SHA-256"
    assert hashlib.sha256(ARCHIVE_10.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_10.md changed; it is frozen")


def test_archive_11_is_unchanged_since_it_was_made():
    m = _SHA_11.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 11's SHA-256"
    assert hashlib.sha256(ARCHIVE_11.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_11.md changed; it is frozen")


def test_archive_12_is_unchanged_since_it_was_made():
    m = _SHA_12.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 12's SHA-256"
    assert hashlib.sha256(ARCHIVE_12.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_12.md changed; it is frozen")


def test_archive_13_is_unchanged_since_it_was_made():
    m = _SHA_13.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 13's SHA-256"
    assert hashlib.sha256(ARCHIVE_13.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_13.md changed; it is frozen")


def test_archive_14_is_unchanged_since_it_was_made():
    m = _SHA_14.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 14's SHA-256"
    assert hashlib.sha256(ARCHIVE_14.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_14.md changed; it is frozen")


def test_archive_15_is_unchanged_since_it_was_made():
    m = _SHA_15.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 15's SHA-256"
    assert hashlib.sha256(ARCHIVE_15.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_15.md changed; it is frozen")


def test_archive_16_is_unchanged_since_it_was_made():
    m = _SHA_16.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 16's SHA-256"
    assert hashlib.sha256(ARCHIVE_16.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_16.md changed; it is frozen")


def test_archive_17_is_unchanged_since_it_was_made():
    m = _SHA_17.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 17's SHA-256"
    assert hashlib.sha256(ARCHIVE_17.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_17.md changed; it is frozen")


def test_archive_18_is_unchanged_since_it_was_made():
    m = _SHA_18.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 18's SHA-256"
    assert hashlib.sha256(ARCHIVE_18.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_18.md changed; it is frozen")


def test_archive_19_is_unchanged_since_it_was_made():
    m = _SHA_19.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 19's SHA-256"
    assert hashlib.sha256(ARCHIVE_19.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_19.md changed; it is frozen")


def test_archive_20_is_unchanged_since_it_was_made():
    m = _SHA_20.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 20's SHA-256"
    assert hashlib.sha256(ARCHIVE_20.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_20.md changed; it is frozen")


def test_archive_21_is_unchanged_since_it_was_made():
    m = _SHA_21.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 21's SHA-256"
    assert hashlib.sha256(ARCHIVE_21.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_21.md changed; it is frozen")


def test_archive_22_is_unchanged_since_it_was_made():
    m = _SHA_22.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 22's SHA-256"
    assert hashlib.sha256(ARCHIVE_22.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_22.md changed; it is frozen")


def test_archive_23_is_unchanged_since_it_was_made():
    m = _SHA_23.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 23's SHA-256"
    assert hashlib.sha256(ARCHIVE_23.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_23.md changed; it is frozen")


def test_archive_24_is_unchanged_since_it_was_made():
    m = _SHA_24.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 24's SHA-256"
    assert hashlib.sha256(ARCHIVE_24.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_24.md changed; it is frozen")


def test_archive_25_is_unchanged_since_it_was_made():
    m = _SHA_25.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 25's SHA-256"
    assert hashlib.sha256(ARCHIVE_25.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_25.md changed; it is frozen")


def test_archive_26_is_unchanged_since_it_was_made():
    m = _SHA_26.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 26's SHA-266"
    assert hashlib.sha256(ARCHIVE_26.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_26.md changed; it is frozen")


def test_archive_27_is_unchanged_since_it_was_made():
    m = _SHA_27.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 27's SHA-256"
    assert hashlib.sha256(ARCHIVE_27.read_bytes()).hexdigest() == m.group(1), (
        "docs/Handoff_archive_27.md changed; it is frozen")


def test_archive_27_holds_the_decisions_it_names():
    headed = set(_HEADING.findall(ARCHIVE_27.read_text(encoding="utf-8")))
    assert {"D-205", "D-206", "D-207", "D-208"} <= headed, sorted(headed)


def test_archive_28_is_unchanged_since_it_was_made():
    m = _SHA_28.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 28's SHA-256"
    assert hashlib.sha256(ARCHIVE_28.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_28.md changed; it is frozen"
    assert {"D-208", "D-209"} <= set(_HEADING.findall(ARCHIVE_28.read_text(encoding="utf-8")))


def test_archive_29_is_unchanged_since_it_was_made():
    m = _SHA_29.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 29's SHA-256"
    assert hashlib.sha256(ARCHIVE_29.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_29.md changed; it is frozen"
    assert "D-210" in set(_HEADING.findall(ARCHIVE_29.read_text(encoding="utf-8")))


def test_archive_30_is_unchanged_since_it_was_made():
    m = _SHA_30.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 30's SHA-256"
    assert hashlib.sha256(ARCHIVE_30.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_30.md changed; it is frozen"
    assert {"D-210", "D-211"} <= set(_HEADING.findall(ARCHIVE_30.read_text(encoding="utf-8")))


def test_archive_31_is_unchanged_since_it_was_made():
    m = _SHA_31.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 31's SHA-256"
    assert hashlib.sha256(ARCHIVE_31.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_31.md changed; it is frozen"
    assert {"D-211", "D-212"} <= set(_HEADING.findall(ARCHIVE_31.read_text(encoding="utf-8")))


def test_archive_32_is_unchanged_since_it_was_made():
    m = _SHA_32.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 32's SHA-256"
    assert hashlib.sha256(ARCHIVE_32.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_32.md changed; it is frozen"
    assert {"D-212", "D-213"} <= set(_HEADING.findall(ARCHIVE_32.read_text(encoding="utf-8")))


def test_archive_33_is_unchanged_since_it_was_made():
    m = _SHA_33.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 33's SHA-256"
    assert hashlib.sha256(ARCHIVE_33.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_33.md changed; it is frozen"
    assert "D-213" in set(_HEADING.findall(ARCHIVE_33.read_text(encoding="utf-8")))


def test_archive_34_is_unchanged_since_it_was_made():
    m = _SHA_34.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 34's SHA-256"
    assert hashlib.sha256(ARCHIVE_34.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_34.md changed; it is frozen"
    assert "D-214" in set(_HEADING.findall(ARCHIVE_34.read_text(encoding="utf-8")))


def test_the_handoff_opens_its_state_with_the_market_answer():
    text = CURRENT.read_text(encoding="utf-8")
    assert "### The market edge, settled" in text and "**What works: R5**" in text and "**On real fees**" in text


def test_archive_35_is_unchanged_since_it_was_made():
    m = _SHA_35.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 35's SHA-256"
    assert hashlib.sha256(ARCHIVE_35.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_35.md changed; it is frozen"
    assert "D-214" in set(_HEADING.findall(ARCHIVE_35.read_text(encoding="utf-8")))


def test_archive_36_is_unchanged_since_it_was_made():
    m = _SHA_36.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 36's SHA-256"
    assert hashlib.sha256(ARCHIVE_36.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_36.md changed; it is frozen"
    assert "D-215" in set(_HEADING.findall(ARCHIVE_36.read_text(encoding="utf-8")))


def test_archive_37_is_unchanged_since_it_was_made():
    m = _SHA_37.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 37's SHA-256"
    assert hashlib.sha256(ARCHIVE_37.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_37.md changed; it is frozen"
    assert "D-215" in set(_HEADING.findall(ARCHIVE_37.read_text(encoding="utf-8")))


def test_archive_38_is_unchanged_since_it_was_made():
    m = _SHA_38.search(CURRENT.read_text(encoding="utf-8"))
    assert m, "Handoff.md must record archive 38's SHA-256"
    assert hashlib.sha256(ARCHIVE_38.read_bytes()).hexdigest() == m.group(1), "docs/Handoff_archive_38.md changed; it is frozen"
    assert "D-216" in set(_HEADING.findall(ARCHIVE_38.read_text(encoding="utf-8")))
