"""D-121 (h), 2026-12-07: the handoff is split into a short current file and a frozen archive."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
CURRENT, ARCHIVE = DOCS / "Handoff.md", DOCS / "Handoff_archive.md"
# The current file must stay readable whole by a new session; the old one reached 7,600 lines
# and could not be (the opener told each session to read it selectively).
MAX_CURRENT_LINES = 600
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
