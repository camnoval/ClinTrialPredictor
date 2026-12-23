# Handoff archive 17: the full entries of D-188 to D-191 and D-188 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-22 (D-192), when the current file reached 989 of its
1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and keeps each decision's
one-line summary. It holds step 3(a), the history corpus (D-188), the two server-error rules (D-189, D-190),
the resume rule (D-191) and the corpus's result (D-188 RESULT). Search by decision number.

**D-188 (2026-12-21, owner) Step 3(a), the history corpus, built here; the next conversation starts from its
run.** The owner: "yes should we start a new conversation? if not, build it all out here". The assistant built
part (a) here and advised a new conversation after its run: the rest of step 3 needs this run's output (hours
of SEC and BioSpace), and this conversation is long.
- **Built (v23):** the history funnel now keeps the trials that failed ONLY the current-ticker stage, with their
  CIK, a blank ticker and the basis "no current ticker: dated at pricing (D-188)" (`market_reaction.
  dated_at_pricing`); the corpus builder takes `--corpus-out` and REFUSES to write the 2017 to 2025 corpus from
  trials completing before 2017; BioSpace takes `--out`, `--first-year` and `--last-year`, with the same refusal,
  and names a company without a current ticker by every name SEC's CIK list holds for it (never by the basis
  text); the linking diagnostic takes `--corpus`; `scripts\run_history_corpus.ps1` runs funnel, corpus,
  diagnostic, any-filer search (retried; exit 2, its controls failed, ends that step only) and BioSpace 2008 to
  2018, resumable with `-ResumeFrom latest -SkipGate`. 3 tests; both refusals smoke-tested (each stops before
  any request or write). Gate 1662.
- **Known risk:** the any-filer search's positive controls come from the history corpus's NCT pairs; releases
  of 2009 to 2016 carry NCT numbers less often, so too few controls stop that step (exit 2), not the run.
- **To close:** install v23, run the history corpus, then `scripts\make_snapshot.py` (it writes
  `trial_pos_full_<date>.zip`) and open the next conversation with that snapshot and the run folder.

**D-189 (2026-12-21, the assistant) One document's server error no longer stops an hours-long run.** The history
corpus run (`20261221_0100_history_corpus`, v23, gate 1662 GREEN) passed step 1 (802 trials kept with no current
ticker: small 539, big 263; met 98, not met 39) and swept SEC (354 companies, 1,592 queries, 4,975 documents),
then stopped in the archive at about 1,000 documents: one exhibit answered HTTP 504 through every backoff
(about two minutes). Rule now: a document that keeps answering 500, 502, 503 or 504 after every backoff is
written as "not fetched (HTTP n)", left out of the cache (a rerun tries it again) and counted in the summary;
5 such documents in a row stop the run (the archive is down, not one file); 403 and 429 still stop it (SEC is
blocking). The same in the any-filer search. Step 2 is now retried by the runner as the search is (six attempts,
15 minutes apart). Built (v24): `Archive.get_or_skip` in `audit/build_readout_corpus.py`; 2 tests (a stand-in
session; every patched global put back); four planted breakages caught, restored in a `finally`. Gate 1664.
The rerun resumes from the cache: `run_history_corpus.ps1 -ResumeFrom latest`.

**D-190 (2026-12-21, the assistant) One query's server error no longer stops the search.** The resumed history corpus
(`20261221_1741_history_corpus`, v24) replayed the cache to trial about 3,450 in four minutes, searched on at 13 to 26
trials a minute (SEC slow that evening), and stopped at about trial 4,100: EDGAR's full-text search answered HTTP
500 for one study code ('"H3E-CR-JMIL"') through every wait. Rule now, as the 403 rule already was (D-159): after
every wait on 500 to 504 a plain query for the same window is tried; if it passes, the failing query is this
query's text, so it is skipped as refused (`find_announcements.QueryFailed`, a `QueryRefused`; not cached, a rerun
asks again; counted in the search's summary); if the plain query fails too, SEC is down and the run stops (a rerun
resumes). Built (v25): 2 tests (a stand-in session; every patched global put back); three planted breakages
caught, restored in a `finally`. Gate 1666.

**D-191 (2026-12-22, owner: "its resuming from step 4 which doesnt make sense") A resume skips a finished search.** The
run `20261221_1946_history_corpus` (v25) FINISHED the any-filer search: hits on 2,667 of 13,858 trials (small 606 of
1,401, big 1,932 of 9,706, OTC ADR 129 of 2,751; 1,143 with a hit from a filer other than the sponsor); documents
6,892 (fetched 4,799, cached 2,093). BioSpace began at 03:11; the laptop's lid closed at about 04:00 (sleep: the
keep-awake setting stops idle sleep only), and BioSpace counts a failed request as no page without stopping, so
that attempt was rerun. The owner was right: the runner replayed step 4 from its cache on every resume. Now a
resume also takes a FINISHED search (its `anyfiler_docs.csv` and an output that reached "WHAT IT FOUND") from the
newest `*_history_corpus` folder holding one, and the search loop runs only when none is there. Built (v26): 1
test. Gate 1667. Known small risk: BioSpace's page cache is written in place (not via a temporary file), so a
stop in the middle of a write could leave one truncated page; its `requests:` line counts errors.

**D-188 RESULT (2026-12-22, the history corpus complete; runs `20261221_0100` to `20261222_0804_history_corpus`, v23 to
v25)** Step 1 kept 802 trials with no current ticker (small 539, big 263; met 98, not met 39). SEC's corpus: 354
companies, 1,592 queries, 4,975 documents (results release 1,996; other release 2,961; pdf or image 17; one left
unfetched after HTTP 504, D-189). The linking diagnostic (`20261221_0959`): at "drug and condition in the headline"
or stronger 219 trials (small phase 2 or later 136); NCT-cited releases 35; pairs 19,633 (`link_pairs.csv`). The
any-filer search (`20261222_0804`, the last of its attempts; every answer cached): 13,858 trials (small 1,401, big
9,706, OTC ADR 2,751), 38,121 queries (NCT number 13,858, study code 17,319, drug code 6,944), controls 20 of 20,
PASSES; hits 21,554 on 2,667 trials (small 606, big 1,932, OTC ADR 129), 1,143 with another filer's hit; queries
refused 0 (the study code that answered HTTP 500 on 2026-12-21 answered on the rerun); 6,918 documents (results
release 2,443; other 4,449; pdf or image 26), by filing year 2008 34 to 2016 1,236. BioSpace 2008 to 2018: 137
sitemaps, 1,537 releases selected and written (by year 15 in 2008 to 242 in 2015; requests: no errors).
- **Lessons:** the laptop's lid sleeps the computer whatever the runner asks (set "When plugged in: Do nothing"); the
  `_0804` resume ran on v25 and so still replayed the cached search (about 15 minutes); v26 skips a finished one (D-191).
- **Next (§6 step 3(b)):** the scorer and assignment over the three sources, as D-173 did for 2017 to 2025.
