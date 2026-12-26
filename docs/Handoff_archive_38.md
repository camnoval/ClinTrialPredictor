# Handoff archive 38: D-216 in full, the plan for the next conversations

Written on 2026-12-24, closing the session that ran D-208 to D-215; never edited again; `docs/Handoff.md` records this file's SHA-256.

**D-216 (2026-12-24, the owner: "we'll keep the R5 because it does work but its not the mechanic i would like to make money on. lets
close up this conversation and the next conversations will have two goals, #2 and building the website so that it updates every day.
it should predict the actual trials themselves and whether theyll succeed or fail (or their % chance based on the model)")**
- R5 stays as built: the monitor runs each trading day, the ledgers keep the live record (fees, shares to lend, results). It is
  NOT the owner's chosen way to make money (a financing-mechanics edge, as D-203 had set such trades aside); no further R5 work
  unless the live record calls for it. The S-1/A variant and a broader-than-biotech S-1 universe are parked.
- GOAL A, "things going awry" (the assistant's option 2): signals that a company's trial or business is going wrong, read from
  what precedes or reveals bad news, not from the registry (D-208: it follows the news) nor from financing (R5):
  - 8-K items by number (SEC's submissions JSON lists items for 8-Ks; older years by the filing index's header): 5.02 officer
    departures (a chief medical or scientific officer leaving before a readout: the 8-K text names the role), 3.01 a listing-rule
    notice (delisting), 4.01 an auditor change, 2.05 a restructuring or layoffs, 2.06 an impairment;
  - going-concern language in 10-K and 10-Q ("substantial doubt about ... ability to continue as a going concern"), first
    appearance against the prior filing;
  - insider trades from Form 4 XML (open-market sales and purchases, code S and P, outside 10b5-1 plans where marked), in the
    months before an anticipated readout;
  - FINRA's free daily short-sale volume (Reg SHO files) before readouts and disclosures (Berkman and Eugster 2017).
  Two uses, both tested the project's way: as TRADES (judged on the hedged return entered the day after the signal is public, own
  -stock placebos with D-208's endogeneity caution, a family luck line, real IBKR fees for shorts, sized before it runs, rules
  logged, one confirmation on 2022-25, the 2026 look) and as FORECAST UPDATES (does a signal lower a trial's chance of meeting
  its endpoint beyond the frozen model's score? on outcome labels, which is Goal B's question too). The universe must be
  defined as of each day (D-208 RESULT's look-ahead lesson).
- GOAL B, the website updated every day, predicting the trials themselves: for each listed company's trial reading out soon,
  its chance of meeting its primary endpoint from the registration-only model (AUROC 0.70, calibrated):
  - trials in D-178's freeze keep their frozen forecast (2026-10-01, SHA-256 on the page);
  - trials registered or changed after the freeze are scored each day by the SAME frozen model (reproduced and digest-checked,
    D-178's freeze machinery), each forecast appended once to a forecasts log with its first-seen time, so every forecast
    provably predates its outcome;
  - outcomes graded as they arrive (results posted, toplines; D-151's December-check machinery), a running scorecard and a
    calibration chart beside the forecasts; R5's signals a separate section; labelled forecasts of clinical results, NOT
    investment advice (a securities lawyer before selling access);
  - the daily run: a scheduled task (6:30 pm New York) runs the monitor, the new-trial scorer and the page, then publishes the
    static site (GitHub Pages or Netlify: the owner's choice next session). Needed: a daily pull of new and changed studies
    (ClinicalTrials.gov API v2), their registration fields through the frozen model's pipeline, the forecasts log, grading.
