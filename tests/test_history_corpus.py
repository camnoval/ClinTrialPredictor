"""D-188 (2026-12-21): the history corpus keeps gone companies and never replaces 2017 to 2025's files."""
from __future__ import annotations

import sys
from pathlib import Path

from trial_pos.services import market_reaction as MR

ROOT = Path(__file__).resolve().parent.parent


def test_only_a_trial_that_failed_the_ticker_alone_is_dated_at_pricing():
    assert MR.dated_at_pricing(MR.Reach(MR.STAGE_TICKER, 123, 4, ()))
    assert not MR.dated_at_pricing(MR.Reach(MR.STAGE_TICKER, None, 4, ()))
    for stage in (MR.STAGE_INDUSTRY, MR.STAGE_MATCHED, MR.STAGE_REPORTING, MR.STAGE_CURRENT):
        assert not MR.dated_at_pricing(MR.Reach(stage, 123, 0, ()))
    assert not MR.dated_at_pricing(MR.Reach(MR.REACHABLE, 123, 4, (("ABC", "Nasdaq"),)))


def test_the_history_corpus_gets_its_own_manifest_and_the_default_keeps_its_name():
    for p in (ROOT / "audit", ROOT / "scripts"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import build_readout_corpus as BC
    assert BC.manifest_for(BC.CORPUS) == BC.DOCS_MANIFEST
    h = BC.CORPUS.with_name("readout_corpus_history.csv")
    assert BC.manifest_for(h).name == "readout_corpus_history.manifest.jsonl"
    assert BC.manifest_for(h) != BC.DOCS_MANIFEST
    assert BC.HISTORY_GUARD == "2017-01-01"


def test_the_history_runner_writes_only_its_own_files():
    text = (ROOT / "scripts" / "run_history_corpus.ps1").read_text(encoding="ascii")
    assert "readout_corpus_history.csv" in text and "biospace_docs_history.csv" in text
    assert "'--corpus-out', $Corpus" in text and "'--corpus', $Corpus" in text and "'--out', $Bio" in text
    assert "'--population', 'history'" in text


class _Resp:
    def __init__(self, code, body=b"x"):
        self.status_code, self.content = code, body


class _Session:
    def __init__(self, codes):
        self.codes, self.headers, self.calls = list(codes), {}, 0

    def get(self, url, timeout=None, params=None):
        self.calls += 1
        return _Resp(self.codes.pop(0) if self.codes else 200)


def _bc():
    for p in (ROOT / "audit", ROOT / "scripts"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import build_readout_corpus as BC
    return BC


class _Patched:
    """The archive pointed at a temporary folder, its waits at zero; every change put back on exit."""

    def __init__(self, codes):
        import tempfile
        self.BC, self.codes, self.tmp = _bc(), codes, Path(tempfile.mkdtemp())

    def __enter__(self):
        BC = self.BC
        self.saved = (BC.DOCS, BC.time.sleep, BC.FA.BACKOFF)
        BC.DOCS, BC.time.sleep, BC.FA.BACKOFF = self.tmp, (lambda s: None), (0, 0)
        a = BC.Archive("owner@example.org")
        a.s = _Session(self.codes)
        return BC, a, self.tmp

    def __exit__(self, *exc):
        self.BC.DOCS, self.BC.time.sleep, self.BC.FA.BACKOFF = self.saved
        return False


def test_one_document_failing_on_the_server_is_skipped_uncached_and_an_outage_stops():
    import time as _time
    with _Patched([504, 504, 504]) as (BC, a, tmp):                # every backoff used: the document is skipped
        raw, kind = a.get_or_skip("https://www.sec.gov/a.htm")
        assert raw == b"" and kind == "not fetched (HTTP 504)" and a.failed[504] == 1
        assert not list(tmp.glob("*.gz"))                           # left out of the cache: a rerun tries again
        raw, kind = a.get_or_skip("https://www.sec.gov/b.htm")     # the next document answers
        assert raw == b"x" and kind == "" and a.run_of_failures == 0
        a.s = _Session([503] * 3 * BC.OUTAGE_RUN)
        try:
            for i in range(BC.OUTAGE_RUN):
                a.get_or_skip(f"https://www.sec.gov/c{i}.htm")
            raise AssertionError("an outage must stop the run")
        except SystemExit:
            pass
    assert _time.sleep is not None and _time.sleep.__name__ == "sleep"   # put back


def test_a_block_still_stops_the_run():
    with _Patched([429, 429, 429]) as (BC, a, _tmp):
        try:
            a.get_or_skip("https://www.sec.gov/d.htm")
            raise AssertionError("429 after every backoff must stop")
        except SystemExit:
            pass


class _FtsPatched:
    """The full-text fetcher pointed at a temporary cache, its waits at zero; every change put back."""

    def __init__(self, codes):
        import tempfile
        for p in (ROOT / "audit", ROOT / "scripts"):
            if str(p) not in sys.path:
                sys.path.insert(0, str(p))
        import find_announcements as FA
        self.FA, self.codes, self.tmp = FA, codes, Path(tempfile.mkdtemp())

    def __enter__(self):
        FA = self.FA
        self.saved = (FA.CACHE, FA.time.sleep, FA.BACKOFF)
        FA.CACHE, FA.time.sleep, FA.BACKOFF = self.tmp, (lambda s: None), (0, 0)
        f = object.__new__(FA.Fetcher)                 # no session, no banner: the attributes page() reads
        f.s, f.last, f.fetched, f.cached, f.blocked, f.failed = _Session(self.codes), 0.0, 0, 0, 0, 0
        f.started = 0.0
        return FA, f, self.tmp

    def __exit__(self, *exc):
        self.FA.CACHE, self.FA.time.sleep, self.FA.BACKOFF = self.saved
        return False


def test_a_query_failing_on_the_server_while_a_plain_one_passes_is_skipped_uncached():
    params = {"q": '"H3E-CR-JMIL"', "from": "0"}
    with _FtsPatched([500, 500, 500, 200]) as (FA, f, tmp):     # three 500s, then the plain query passes
        try:
            f.page(params)
            raise AssertionError("must be skipped as refused")
        except FA.QueryFailed as e:
            assert isinstance(e, FA.QueryRefused) and e.status == 500 and f.failed == 1
        assert not list(tmp.glob("*.json"))


def test_a_query_failing_while_the_plain_one_fails_too_stops_the_run():
    with _FtsPatched([503, 503, 503, 503]) as (FA, f, _tmp):     # SEC down: the plain query fails as well
        try:
            f.page({"q": '"x"', "from": "0"})
            raise AssertionError("an outage must stop the run")
        except SystemExit:
            pass


def test_a_resume_takes_a_finished_search_and_skips_step_4():
    text = (ROOT / "scripts" / "run_history_corpus.ps1").read_text(encoding="ascii")
    assert "Select-String -Pattern 'WHAT IT FOUND' -Quiet" in text           # finished means its summary was reached
    assert "-not (Test-Path (Join-Path $R 'anyfiler_docs.csv'))" in text      # the search loop checks for it
    assert "foreach ($f in @('anyfiler_docs.csv', 'anyfiler_hits.csv'))" in text
