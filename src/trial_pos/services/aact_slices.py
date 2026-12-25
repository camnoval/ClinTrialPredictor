"""D-206 (2026-12-23): AACT's monthly archives, sliced to what the breadth design needs. Pure; the caller
owns the network (any session with .head / .get(url, headers=...) returning .status_code, .headers, .content).

Each archive is a ~2 GB zip of pipe-delimited tables. We need two tables (studies, sponsors), a handful
of columns, for ~20,000 trials, once a quarter. A zip's directory sits at its end, so with HTTP range
requests one table can be read without the rest of the archive (RangeFile); without them the caller
falls back to a full download. Both AACT layouts (before and after 15 November 2021) name the tables
the same way; the columns are read by header, whichever exist.
"""
from __future__ import annotations

import io
import re
from datetime import date
from typing import Iterable, Mapping, Optional, Sequence

STUDY_COLUMNS = ("nct_id", "overall_status", "study_first_submitted_date", "start_date", "start_date_type",
                 "primary_completion_date", "primary_completion_date_type", "primary_completion_month_year",
                 "completion_date", "completion_date_type", "last_update_posted_date", "last_update_submitted_date",
                 "phase",
                 # D-208 (2026-12-24): the registry-change events. The enrolment target, why a trial stopped, the results
                 # posting, the title (an edit's size), and the names the archives used before ClinicalTrials.gov's 2017
                 # renaming (first_received_date, last_changed_date): the first slices lacked every update date.
                 "enrollment", "enrollment_type", "why_stopped", "results_first_posted_date", "results_first_submitted_date",
                 "first_received_results_date", "brief_title", "first_received_date", "last_changed_date")
SPONSOR_COLUMNS = ("nct_id", "agency_class", "lead_or_collaborator", "name")
TABLES = ("studies.txt", "sponsors.txt")
CHUNK = 8 * 1024 * 1024
HREF = re.compile(r"""href=["']([^"']+?\.zip)["']""", re.I)
STAMP = re.compile(r"(20\d{2})(\d{2})(\d{2})")
QUARTER_MONTHS = (1, 4, 7, 10)
MAX_LAG_DAYS = 45
MAX_LAG_DAYS_MONTHLY = 20           # D-208: a monthly archive is made in the month's first days


def archive_links(html: str, base: str = "") -> list:
    """Every flat-file zip linked on a page -> [(date, url)], sorted; database dumps are left out."""
    out = set()
    for href in HREF.findall(html or ""):
        name = href.rsplit("/", 1)[-1].lower()
        if "clinical_trials" in name or "postgres" in name or "covid" in name:
            continue
        m = STAMP.search(name)
        if not m:
            continue
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
        url = href if href.startswith("http") else base.rstrip("/") + "/" + href.lstrip("/")
        out.add((d, url))
    return sorted(out)


def quarterly(links: Sequence, first: int, last: int, max_lag: int = MAX_LAG_DAYS) -> dict:
    """{quarter start: (date, url)}: for each quarter the first archive on or after its first day, within max_lag."""
    out = {}
    for y in range(first, last + 1):
        for m in QUARTER_MONTHS:
            q = date(y, m, 1)
            cand = [(d, u) for d, u in links if d >= q and (d - q).days <= max_lag]
            if cand:
                out[q] = min(cand)
    return out


def monthly(links: Sequence, first: int, last: int, max_lag: int = MAX_LAG_DAYS_MONTHLY) -> dict:
    """D-208: {month start: (date, url)}: for each month the first archive on or after its first day, within max_lag."""
    out = {}
    for y in range(first, last + 1):
        for m in range(1, 13):
            q = date(y, m, 1)
            cand = [(d, u) for d, u in links if d >= q and (d - q).days <= max_lag]
            if cand:
                out[q] = min(cand)
    return out


REUSE_NEEDS = ("last_update_posted_date", "primary_completion_date_type", "overall_status")


def reusable(header: Sequence[str]) -> bool:
    """D-208 (the owner: "omit the quarterly readings we already have"): a slice already on disk stands in for the same
    archive's monthly slice when it dates updates and marks completion types; it lacks the D-208 columns, which the
    probe then compares against the last slice that has them."""
    return all(c in header for c in REUSE_NEEDS)


class RangeFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests, fetching CHUNK bytes at a time."""

    def __init__(self, session, url: str, size: int, chunk: int = CHUNK, resign=None):
        """resign: D-206, for AACT's API: a callable returning a fresh signed link when the current one expires
        (its links last 5 minutes); asked at most twice in a row."""
        self.s, self.url, self.size, self.chunk, self.resign = session, url, size, chunk, resign
        self.resigned = 0
        self.pos, self.buf_start, self.buf = 0, -1, b""
        self.requests = 0
        self.bytes = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _fill(self, start):
        end = min(start + self.chunk, self.size) - 1
        r = self.s.get(self.url, headers={"Range": f"bytes={start}-{end}"})
        tries = 0
        while r.status_code in (401, 403) and self.resign is not None and tries < 2:
            self.url = self.resign()
            self.resigned += 1
            tries += 1
            r = self.s.get(self.url, headers={"Range": f"bytes={start}-{end}"})
        if r.status_code != 206:
            raise IOError(f"range request answered {r.status_code}")
        self.buf_start, self.buf = start, r.content
        self.requests += 1
        self.bytes += len(r.content)

    def read(self, n=-1):
        if self.pos >= self.size:
            return b""
        if n is None or n < 0:
            n = self.size - self.pos
        out = bytearray()
        while n > 0 and self.pos < self.size:
            if not (self.buf_start <= self.pos < self.buf_start + len(self.buf)):
                self._fill(self.pos)
            k = self.pos - self.buf_start
            piece = self.buf[k:k + n]
            out += piece
            self.pos += len(piece)
            n -= len(piece)
        return bytes(out)

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


def supports_ranges(session, url: str) -> tuple:
    """-> (size or None, True when a one-byte range request answers 206)."""
    h = session.head(url)
    size = int(h.headers.get("Content-Length", 0) or 0) or None
    r = session.get(url, headers={"Range": "bytes=0-0"})
    return size, r.status_code == 206


def member(names: Iterable[str], table: str) -> Optional[str]:
    """The archive member holding a table, at any depth (both layouts)."""
    for n in names:
        if n == table or n.endswith("/" + table):
            return n
    return None


def slice_table(lines: Iterable[str], ids: set, keep: Sequence[str], lead_only: bool = False) -> tuple:
    """Pipe-delimited lines -> ([row dicts] for the ids, the columns found). A malformed row (wrong field
    count) is skipped and counted in the second element's 'skipped'."""
    it = iter(lines)
    header = next(it).rstrip("\r\n").split("|")
    pos = {c: header.index(c) for c in keep if c in header}
    if "nct_id" not in pos:
        raise ValueError("no nct_id column")
    rows, skipped = [], 0
    for line in it:
        f = line.rstrip("\r\n").split("|")
        if len(f) != len(header):
            skipped += 1
            continue
        n = f[pos["nct_id"]]
        if n not in ids:
            continue
        if lead_only and "lead_or_collaborator" in pos and f[pos["lead_or_collaborator"]].lower() != "lead":
            continue
        rows.append({c: f[i] for c, i in pos.items()})
    return rows, {"found": sorted(pos), "skipped": skipped, "header": header}


def join(studies: Sequence[Mapping], sponsors: Sequence[Mapping]) -> list:
    """One row per trial: its studies columns plus the lead sponsor's name and class."""
    lead = {s["nct_id"]: s for s in sponsors}
    out = []
    for s in studies:
        sp = lead.get(s["nct_id"], {})
        out.append({**s, "lead_sponsor_name": sp.get("name", ""), "lead_sponsor_class": sp.get("agency_class", "")})
    return out


FORM = re.compile(r"<form\b[^>]*>.*?</form>", re.I | re.S)
ATTR = re.compile(r"""([a-zA-Z_:-]+)\s*=\s*["']([^"']*)["']""")
INPUT = re.compile(r"<input\b[^>]*>", re.I)
USER_HINTS = ("email", "user", "login")


def login_form(html: str) -> Optional[tuple]:
    """The page's sign-in form -> (action, {field: value} with every hidden input, user field, password field);
    None when no form has a password input."""
    for f in FORM.findall(html or ""):
        head = dict((k.lower(), v) for k, v in ATTR.findall(f[:f.find(">") + 1]))
        fields, user, pw = {}, None, None
        for inp in INPUT.findall(f):
            a = dict((k.lower(), v) for k, v in ATTR.findall(inp))
            name, kind = a.get("name"), (a.get("type") or "text").lower()
            if not name:
                continue
            if kind == "password":
                pw = name
            elif kind in ("text", "email") and user is None and any(h in name.lower() for h in USER_HINTS):
                user = name
            elif kind in ("hidden", "checkbox") and kind == "hidden":
                fields[name] = a.get("value", "")
        if pw and user:
            return head.get("action", ""), fields, user, pw
    return None


def api_archive(items: Sequence[Mapping]) -> list:
    """AACT API /snapshots/flat/monthly data -> [(date, 'api:<id>', size_bytes)], sorted."""
    out = []
    for it in items or []:
        try:
            d = date.fromisoformat(str(it["created_at"])[:10])
            out.append((d, f"api:{int(it['id'])}", int(it.get("size_bytes") or 0)))
        except (KeyError, ValueError, TypeError):
            continue
    return sorted(out)
