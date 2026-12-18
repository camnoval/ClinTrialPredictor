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
_SHA_2 = re.compile(r"Archive 2 SHA-256: ([0-9a-f]{64})")
_SHA_3 = re.compile(r"Archive 3 SHA-256: ([0-9a-f]{64})")
_SHA_4 = re.compile(r"Archive 4 SHA-256: ([0-9a-f]{64})")
_SHA_5 = re.compile(r"Archive 5 SHA-256: ([0-9a-f]{64})")
_SHA_6 = re.compile(r"Archive 6 SHA-256: ([0-9a-f]{64})")
_SHA_7 = re.compile(r"Archive 7 SHA-256: ([0-9a-f]{64})")
_SHA_8 = re.compile(r"Archive 8 SHA-256: ([0-9a-f]{64})")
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
