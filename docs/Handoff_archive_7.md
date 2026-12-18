# Handoff archive 7: the full entries of D-156 to D-158 RESULT

Moved verbatim from `docs/Handoff.md` §9 on 2026-12-16 (D-159), when the current file reached
901 of its 1,000 lines; never edited again; `docs/Handoff.md` records this file's SHA-256 and
keeps each decision's one-line summary. It holds D-156, D-157, D-157 RESULT, D-158 and D-158
RESULT (the 2026-12-16 session) with every figure, quote and correction as logged. Search by
decision number.

**D-156 (2026-12-16, owner) Fix all three mapping failures; research the assumptions first.** The
owner (gate 1506 GREEN on v5): "fix all three its worth it, otherwise itll skew the percents, but
you only probably have to do it in a handful of countries. im thinking japan and china, i have a
feeling that the EU would have all or be based on nasdaq/london stock exchange. also, if they have
any stock in the us wouldnt that change the us ticker as well not just their home market? research
your assumptions for beginning and let me know what you find then we'll reevaluate".
- **Countries (from D-155 RESULT's top-25 lists only; a full count needs a probe):** sponsors
  listed only outside the US, by trials: Switzerland 457 (Roche with Genentech 361, Idorsia 58,
  Basilea 22, Sandoz 16), Germany 273 (Bayer 232, Merck KGaA's EMD Serono 41), Belgium 78 (UCB),
  Denmark 78 (Lundbeck): Europe 886; China and Hong Kong 501 (HengRui, Innovent, Akeso, Chia Tai
  Tianqing, Sunshine Lake, Shanghai Pharmaceuticals); Korea 371 (Chong Kun Dang, Daewoong, Hanmi,
  Dong-A, Yuhan, Boryung, LG Chem, Handok); Japan 341 (Otsuka, Astellas, Eisai, Daiichi Sankyo,
  Shionogi, Taisho, Kissei). Private, no stock: 462 (Boehringer Ingelheim, LEO, Chiesi). The
  European companies on US exchanges (Novartis, AstraZeneca, GSK, Sanofi, Novo Nordisk) and Takeda
  are fix 1 already. So: Europe is the largest block and is NOT on US exchanges or London
  (Lundbeck's "Nasdaq" is Nasdaq Copenhagen, part of Nasdaq Nordic); Korea is as large as Japan.
- **US ADRs (the owner's question): yes, the readout moves the ADR with the home share**, so an ADR
  gives a usable price (Roche RHHBY and Bayer BAYRY trade on OTCQX). But a Level 1 ADR carries no
  SEC filings: Bayer left the NYSE in 2007, its ADR has traded OTC since, and it publishes material
  documents in English on its own website under Rule 12g3-2(b) instead (bayer.com, roche.com,
  2026-12-16). So the ADR answers the price, not the announcement day. Two cautions: an Asian
  announcement moves the home market that day and the ADR at the next US open, so day 0 is set per
  market; and OTC ADRs trade thinly, so a close can be stale.
- **The announcement day, per market (web, 2026-12-16):** Japan: TDnet shows each disclosure for 31
  days; JPX's free "Listed Company Search" lets one browse ten years per company (no API); the paid
  TDnet API and database cover five years (JPY 70,000 a month plus a volume fee). Korea: OpenDART is
  free with a key for the FSS's filings; readout disclosures sit on KRX's KIND, free to browse,
  without a documented API, mostly in Korean. Hong Kong: HKEXnews title search is free from 1999
  per stock code, by headline category from 2007-06-25, in English and Chinese. Mainland China and
  each European market: not yet checked (Europe has no central archive: each company's site and
  each country's officially appointed mechanism).
- **Yahoo:** most free sources, Yahoo among them, stop showing prices once a company is acquired
  and delisted; Yahoo's own help says it does not fully cover pink sheets and ADRs. Delisted prices
  need a paid source (LSEG, Capital IQ, Bloomberg). Fix 3 finds the right ticker; whether a price
  exists is counted, not assumed.
- **Assumptions of the assistant's, not yet checked:** that large US companies file an 8-K for a
  readout (many issue a press release only; step 2 counts the found share by size and label); that
  Yahoo covers the Tokyo, Korea, Hong Kong, mainland, Swiss and German exchanges for these names
  (step 3 counts).
- **The assistant's proposal for the order (for the owner to confirm):** (1) a probe listing every
  sponsor name and CIK with at least 10 trials at a failing stage, counts only, to size the table;
  (2) the sourced, dated table (name or CIK, parent, listings with exchange, ticker and dates, a
  source per row), built in trial-count order under D-155's rules; (3) step 1 rerun with it, by
  country; (4) the announcement sources by what (3) shows, Hong Kong first (free and searchable).

**D-157 (2026-12-16, owner; rules fixed before the files are read) Who the unreached industry
trials belong to: a census and a sample, then the fixes.** The owner asked what percentage of
trials US exchanges alone would reach; the assistant's estimate from D-155 RESULT's top-25 lists
(upper bounds, all labels, not measured): about 40% of industry-led trials on NYSE and Nasdaq
(5,060 now, plus about 2,070 from US-listed parents, at most 287 from subsidiaries and bought
companies, at most 808 from the ticker at the readout), about 45% with OTC ADRs. Then: "what
percent of companies are private/university led anyway" (measured: 21,077 of the 41,731 trials,
50.5%, are not industry-led; within industry the run cannot tell private from listed abroad or a
missed name), and on the assistant's offer of a sample: "yes do those and then based on those
results and the other cheap diagnostics/fixes you wanted to run we can do those too and continue
with testing".
- **The frame:** every industry-led trial in the population that reaches no stock (the failures at
  the match, reporting, window and ticker stages), keyed by sponsor: the AACT lead names when no
  CIK matched, else the CIK. **Census:** every key with at least 10 trials (D-155 rule 2: each gets
  a sourced fix or a stated reason). **Tail:** 100 draws with probability proportional to trials,
  with replacement, seed 20261216, so a class's share of draws estimates its share of the tail's
  TRIALS (Wilson 95% interval). Both files carry trial counts, stages, names, CIK, SEC name and
  the median primary completion: no label.
- **The classes, as of the median primary completion of the sponsor's trials in the frame, one
  public source per sponsor:** private (no listed stock); on NYSE or Nasdaq, itself or its parent;
  listed outside the US with a US OTC ADR; listed outside the US only; not identifiable. The
  assistant does the lookups and shows the sources; the owner may check any row.
- **What it can decide:** the share of unreached industry trials the US-exchange scope could ever
  recover (census exactly, tail by interval), so whether the parent table is worth its work and
  how far the US-only scope reaches before any table is built.
- **Cheap fix built with it:** one ticker per company by a stated rule (a plain symbol before a
  suffixed one: rights, warrants, units, preferred; a US exchange before OTC; then alphabetical),
  replacing the alphabetically first in section 5 and in the reachable file (D-154 RESULT's flaw).
- **Archive 6 made (2026-12-16):** the full entries of D-153 to D-155 RESULT moved verbatim to
  `docs/Handoff_archive_6.md` (SHA-256 in §9), the one-line summaries kept here, when this file
  reached 926 of its 1,000 lines; `tests/test_handoff.py` checks it like archives 1 to 5.
- **Built:** `market_reaction.chosen_ticker`, `sponsor_key`, `split_census`, `pps_sample`, `wilson`
  (5 tests); the probe's section 7 writing `market_reaction_sponsor_census.csv` and
  `market_reaction_sponsor_sample.csv` into the run folder. Smoke on fabricated files: the frame,
  census and draws as built; identical files across hash seeds.

**D-157 RESULT (2026-12-16, owner's run `20261216_2125_market_reaction`, v7; gate 1512 GREEN in the
`.venv`): who the unreached industry trials belong to.** Sections 0 to 4 identical to the runs
before; section 5's exchange line by the ticker rule: Nasdaq 2,670, NYSE 2,334, OTC 56 (784 OTC
before the rule). The frame: 15,594 industry-led trials reaching no stock, 3,461 sponsor keys;
census 240 keys holding 8,174 trials (52.4%); tail 3,221 keys holding 7,420 trials; the 100 draws
fell on 100 distinct sponsors.
- **How classified (the assistant, 2026-12-16):** each of the 340 sponsors by the assistant's
  knowledge (cutoff mid-2026) as of the median primary completion of its trials, one line of basis
  each (the listing, or the parent and its listing, or why private), with a confidence: high for
  well-known listings and parents, medium where believed, low where not identified. One web search
  (Taejoon: no listing found). NOT fetched per row, so D-157's "one public source per sponsor" is
  met only as a stated basis, open to checking: `docs/market_reaction/sponsor_census_classified.csv`
  and `sponsor_sample_classified.csv` (no labels). The assistant first misaligned the census list
  by one row (a row skipped at 211), caught by the length check, fixed, and every row checked
  against its sponsor name before the figures.
- **Census (8,174 trials, exact up to the classification):** NYSE or Nasdaq 3,489 (42.7%; 83
  sponsors; 3,429 of those trials high confidence); abroad with a US OTC ADR 1,427 (17.5%; 29;
  790 medium); abroad only 2,097 (25.7%; 76); private 1,139 (13.9%; 51); not identified 22.
- **Tail (100 draws over 7,420 trials, Wilson 95%):** NYSE or Nasdaq 21% [14%, 30%]; OTC ADR 2% [1%,
  7%]; abroad only 19% [13%, 28%]; private 52% [42%, 62%]; not identified 6% [3%, 12%] (68 high,
  26 medium, 6 low confidence). The tail's US-listed draws are mostly small US biotechs the match
  missed or that were bought later (Kadmon, miRagen, 89bio, Revance, Marinus, Corbus, PhaseBio).
- **Of all 20,654 industry-led trials:** reached now 5,060 (24.5%); unreached but on NYSE or Nasdaq
  5,047 (24.4% [22.0%, 27.7%]); abroad with OTC ADR 1,575 (7.6%); abroad only 3,507 (17.0%); private
  4,997 (24.2% [20.7%, 27.6%]); not identified 467 (2.3%). **US exchanges at most 10,107 = 48.9%
  [46.5%, 52.2%]; with OTC ADRs 56.6%.** Of the 41,731 trials: not industry-led 50.5%, private
  companies about 12%, listed abroad about 12%, US exchanges at most about 24%. "At most": the
  added trials must still pass the window and price stages (28 are Sinovac's, halted since 2019).
- **This corrects the assistant's estimate of D-157 (about 40% on US exchanges, from the top-25
  lists): the tail adds about 1,550 US-listed trials.**
- **Next (the assistant's proposal):** the dated parent table for the 83 US-listed census
  sponsors (sponsor key, the parent's SEC name resolved to one CIK in the pinned list on the
  owner's machine, valid from and to), then step 1 rerun under D-154's rule unchanged; the tail's
  missed names stay unreached (their share is known); OTC ADRs and markets abroad after the rerun.

**D-158 (2026-12-16, owner; the table fixed before its run) OTC ADRs in as their own measurement;
listed abroad only out for now; the dated parent table.** The owner (gate 1512 GREEN on v8):
"include OTC ADRS, the listed abroad only can be omitted for now, the US OTC ADR would have
markets. since theyre subject to more risk do a separate measurement for them as well similar to
how we're splitting between big and small pharma. dont show me zips that require running between
sessions if they dont add any info, that run i just ran was unnecessary". The last is now a rule
in §7; v8 carried only a log and should have waited.
- **The table (`services/market_parents.py`):** every census sponsor classified on NYSE or Nasdaq
  or as listed abroad with a US OTC ADR (112) has rows or a stated reason: 110 sponsors, 131 rows
  (99 US, 32 OTC); left: Sinovac's two keys (Nasdaq SVA halted since 2019, no prices). A row is a
  fact about a sponsor, dated half-open [start, end): Celgene its own CIK and CELG until
  2019-11-20, Bristol Myers Squibb from that day; Takeda's ADR OTC (TKPYY) until its 2018-12-28
  NYSE listing, TAK after; Sandoz under Novartis until its 2023-10-04 spin-off, its OTC ADR after;
  and so on for every change of owner or listing. Dates marked approximate where not checked to
  the day. Facts are the assistant's knowledge (cutoff mid-2026); tests tie the table to the census
  file (every key a census key of a matching class; every US or OTC census key covered).
- **Resolution, on the owner's machine:** a US row names its company by the parent's current
  ticker in the pinned ticker file (one CIK only), by an SEC name through the tier-A match (for
  companies since gone), or by the census key's own CIK; a row that does not resolve leaves its
  trials unreached and is listed. A US row's trials must pass the SEC stages on that company's
  filings, and the stock is the row's ticker AT THE READOUT (fix 3), not the current file's. An
  OTC row's trials reach their ADR with no SEC stage (none exists for a Level I ADR); their
  announcement day must come from elsewhere in step 2.
- **The measurements:** small, big (by the routed company's CIK, size dated at registration) and
  OTC ADR, each from its own base; combined over all three decides, under D-154's rule unchanged
  (10 points, from the population). OTC ADR reaches by construction, so its line is a count, not
  a selection test. The D-154 funnel (sections 1 to 7) prints unchanged beside it.
- **What the run adds:** the reach and the rule with the table, by group; the unresolved rows;
  the routed trials (`market_reaction_reachable_mapped.csv`, no labels).
- **Built:** `market_parents.py` (8 tests); `market_reaction.reach_mapped` (1 test); the probe's
  table resolution and section 8. Smoke on fabricated files: AstraZeneca (a name the match
  misses) resolved by ticker and passing its own SEC stages; Celgene before and after Bristol
  Myers Squibb; Bayer to its OTC ADR; a fabricated index edit that overwrote a pinned quarter
  was refused by the pin check; identical output across hash seeds.

**D-158 RESULT (2026-12-16, owner's run `20261216_2218_market_reaction`, v9; gate 1521 GREEN in the
`.venv`): with the parent table, reaching a stock barely follows the outcome inside industry-led
trials, but D-154's rule as fixed fails, and it cannot be passed by any full mapping.** Sections
1 to 7 identical to the runs before. Table: 99 US rows, 92 resolved; 32 OTC rows.
- **Reach:** newly reaching a stock through the table: US 3,262 trials, OTC ADR 1,459. Combined
  reachable 9,781 (5,060 before): met 1,250 (53.8% of 2,323), not met 678 (42.3% of 1,602), no label
  7,853. By group, each from its own base: small 1,902 of 4,097 (met 56.6%, not met 51.7%, gap
  0.048, passes); big 6,420 of 6,829 (97.6%, 98.1%, gap 0.005, passes); OTC ADR 1,459 (all reach
  by construction: met 137, not met 113, no label 1,209).
- **The rule as fixed (D-154: combined, from the population, 10 points): NOT GOOD, 0.115.** From
  industry-led trials: 0.026. US exchanges without OTC: 0.126 from the population, 0.061 from
  industry-led (met 1,113, not met 565). OTC ADR takes 7.6% of industry-led met trials and 11.2% of
  not met.
- **Why the rule cannot pass (the assistant's, computed from D-154 RESULT's own counts):** half
  the population is not industry-led and can never reach a stock, and industry leads 77.3% of met
  trials against 63.2% of not met. So with NO selection inside industry-led trials, the
  population-based gap equals reach of industry x 14.1 points: 3.5 at D-154's 24.5% reach, 6.7 at
  today's 47.4%, past 10 above 71%, 14.1 at full reach. The better the mapping, the worse the rule
  scores: it measures who leads trials (known at registration) more than who reaches a stock. The
  base was the assistant's design (D-154); the flaw was visible from D-154 RESULT's first funnel
  line and was not seen then. Re-basing to industry-led trials after seeing it pass is a choice made
  after a result, so it is the owner's logged decision or nothing; both bases stay printed.
- **Unresolved, 7 rows:** five names give several CIKs (Allergan plc, Intra-Cellular, Galera,
  Sorrento, Ocuphire: a company and an older registrant of the same name); Genfit (SEC writes
  "GENFIT S.A.", which tier A keys as "genfit s a": the dotted legal form is not stripped, a quirk
  that also touches other European names in the tail, left as is since changing tier A would move
  every earlier match figure); Kenvue (KVUE ceased trading 2026-11-02 when Kimberly-Clark bought
  it, web 2026-12-16, so it is not in the ticker file pinned 2026-12-16).
- **Fixed in the sandbox, delivered with the next run (D-158's rule on zips):** a name that gives
  several CIKs takes the one candidate filing periodic reports at each trial's date, else none
  (`market_reaction.pick_reporting`, outcome-blind); name rows may list alternates (Genfit:
  "GENFIT S.A. ; Genfit"); the Kenvue row by name until 2026-11-02 (2 tests). Smoke: a twin-named
  Allergan picks the reporting registrant.
