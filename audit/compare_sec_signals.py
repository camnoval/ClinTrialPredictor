#!/usr/bin/env python3
"""D-149 (2026-12-15): sponsor signals derived from the pinned SEC data, screened and then
selected on the late split's TRAINING SIDE ONLY, for endpoint met and advancement. The late
test is never fitted, scored or read (late_split.load_presence). Writes nothing.

The signals (sec_filings.SIGNALS; every one from filings strictly before registration, for a
lead sponsor matched by name to an SEC filer; unknown otherwise):
  sponsor_state (category: private, newly_public, established_public, gone_quiet),
  recent_financing (an IPO or shelf registration, or an offering prospectus, in the prior year),
  newly_public (first periodic report under 3 years before), distress_notice (a late-filing
  notice in the prior 2 years), gone_quiet (no periodic report in the prior 15 months after
  having filed), years_public (number), current_reports_12m (8-K and 6-K count, number);
  and from the financial data sets, on trials registered from 2011-07-01 only (every filer in
  XBRL, so the data's start is no era signal): runway_quarters and liquid_log10_usd (numbers).
Fixed before the run (D-149):
  1. a descriptive screen, information only: success by the signal's value, late training;
  2. D-144's coverage rule (100 covered late-training trials; no era swing of 0.30, no ratio
     over 2, eras of 50+); "covered" is "1" for a flag, non-missing for a number or category;
  3. for each that passes, D-143's rule as D-148 ran it (V1 beats V0 and its coverage-only
     control on both looks in both families; the mean may move 0.01 per 5% covered);
  4. with this many signals, anything adopted is a CANDIDATE only: the sponsor hand-check, then
     a late test whose interval is Bonferroni-corrected for every candidate.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\compare_sec_signals.py
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import aact_rows as AR  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import late_split as LS  # noqa: E402
from trial_pos.services import modeling as M  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import sec_filings as SEC  # noqa: E402
from trial_pos.services import sponsor_coverage as S  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

SPONSORS = Path("data") / "aact" / AR.file_name("sponsors")
FIN_SIGNALS = ("runway_quarters", "liquid_log10_usd")
KIND = {"sponsor_state": F.KIND_CATEGORY, "years_public": F.KIND_NUMERIC,
        "current_reports_12m": F.KIND_NUMERIC, "runway_quarters": F.KIND_NUMERIC,
        "liquid_log10_usd": F.KIND_NUMERIC}
ALL = SEC.SIGNALS + FIN_SIGNALS
_T0 = time.monotonic()


def elapsed() -> str:
    s = int(time.monotonic() - _T0)
    return f"[{s // 60}m{s % 60:02d}s]"


def kind(sig):
    return KIND.get(sig, F.KIND_TRISTATE)


def covered(sig, v) -> bool:
    return v == "1" if kind(sig) == F.KIND_TRISTATE else v != ""


def specs(sig) -> tuple:
    src = F.AS_OF_SEC_FINANCIALS if sig in FIN_SIGNALS else F.AS_OF_SEC
    return (F.FeatureSpec(sig, F.GROUP_SPONSOR_PUBLIC, kind(sig), (src,), "D-149"),
            F.FeatureSpec(sig + "__control", F.GROUP_SPONSOR_PUBLIC, F.KIND_TRISTATE, (src,),
                          "D-149 coverage-only control"))


def screen(sig, ids, rows, label) -> str:
    vals = [(rows[n][sig], label[n]) for n in ids if rows[n][sig] != ""]
    if not vals:
        return "no non-missing trials"
    if kind(sig) == F.KIND_NUMERIC:
        xs = sorted(float(v) for v, _ in vals)
        cuts = [xs[len(xs) // 3], xs[2 * len(xs) // 3]]
        band = lambda x: 0 if x < cuts[0] else 1 if x < cuts[1] else 2  # noqa: E731
        groups = Counter(), Counter()
        for v, y in vals:
            b = band(float(v))
            groups[0][b] += 1
            groups[1][b] += y
        names = (f"<{cuts[0]:.3g}", f"{cuts[0]:.3g}-{cuts[1]:.3g}", f">={cuts[1]:.3g}")
        return "; ".join(f"{names[b]} {groups[1][b] / groups[0][b]:.3f} (n {groups[0][b]:,})"
                         for b in range(3) if groups[0][b])
    n_, k_ = Counter(v for v, _ in vals), Counter()
    for v, y in vals:
        k_[v] += y
    return "; ".join(f"{v} {k_[v] / n_[v]:.3f} (n {n_[v]:,})" for v in sorted(n_))


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    if not SPONSORS.exists():
        raise I.MissingInput(f"{SPONSORS} not found")
    rule("0. INPUTS (every pinned file verified first)")
    sec_files = LS.verified_manifest(ROOT, ROOT / SEC.LOCAL_DIR / SEC.LATE_MANIFEST)
    idx, _ = LS.cik_index(ROOT)
    registered = {r["nct_id"]: parse_date(r[GI.SUBMITTED])
                  for r in I.read_rows(GI.FIELDS, ("nct_id", GI.SUBMITTED))}
    leads = S.lead_sponsors(I.read_rows(SPONSORS, ("nct_id", "agency_class",
                                                   "lead_or_collaborator", "name")))
    per = {}
    for t in LS.LATE_TARGETS:
        labels_dir, features_dir, models_dir = I.target_dirs(t)
        data = LS.load_presence(labels_dir / RF.TARGETS, GI.FIELDS, features_dir / RF.FEATURES,
                                LABEL_COLUMN[t], t)
        matches = {n: S.match_trial(leads.get(n, ()), idx, S.TIER_A) for n in data.label}
        per[t] = dict(data=data, cik={n: int(m.cik) for n, m in matches.items()
                                      if m.status == S.MATCHED}, dirs=(features_dir, models_dir))
    cik_of = {n: c for v in per.values() for n, c in v["cik"].items()}
    filings, counts, audit = LS.filings_from_indexes(ROOT, sec_files, set(cik_of.values()))
    print(f"  {len(sec_files)} SEC files verified; matched CIKs {len(set(cik_of.values())):,}; "
          f"index lines kept {audit['lines']:,} {elapsed()}")
    years = sorted({y for y, _ in counts})
    for y0 in range(years[0], years[-1] + 1, 4) if years else ():
        c = Counter()
        for (y, g), k in counts.items():
            if y0 <= y < y0 + 4:
                c[g] += k
        print(f"    filed {y0}-{y0 + 3} by matched sponsors: " + "; ".join(
            f"{g} {c[g]:,}" for g in SEC.FORM_GROUPS))
    fin, faudit = LS.financials_for(ROOT, sec_files, cik_of, registered)
    print(f"  financial data sets: {faudit['periodic_filings']:,} periodic filings of matched "
          f"sponsors; chosen for a trial {faudit['chosen']:,} {elapsed()}")

    results = {}
    for t in LS.LATE_TARGETS:
        st = per[t]
        data = st["data"]
        v0, _ = GI.served_specs(*st["dirs"], t)
        rows = {}
        for n, r in data.rows.items():
            c = st["cik"].get(n)
            sig = SEC.sponsor_signals(filings.get(c) if c is not None else None, registered.get(n))
            f_ = fin.get(n)
            reg = registered.get(n)
            late_enough = reg is not None and reg >= SEC.XBRL_ALL_FILERS
            sig["runway_quarters"] = (f"{f_.runway_quarters:.3f}" if late_enough and f_ is not None
                                      and f_.runway_quarters is not None else "")
            lg = SEC.log10_usd(f_) if late_enough else None
            sig["liquid_log10_usd"] = f"{lg:.4f}" if lg is not None else ""
            sig.update({k + "__control": LS.control_of(v) for k, v in list(sig.items())})
            rows[n] = {**r, **sig}
        late = TS.split_sides(t, data.label, data.readout, data.start, rows, LS.LATE_BOUNDARY)
        recent = [n for n in late.train if (registered.get(n) or SEC.XBRL_ALL_FILERS.replace(year=1))
                  >= SEC.XBRL_ALL_FILERS]
        rule(f"1. {t.upper()}: THE SCREEN (late training {len(late.train):,}; registered from "
             f"{SEC.XBRL_ALL_FILERS} {len(recent):,}; information only) {elapsed()}")
        print(f"  success on late training {sum(data.label[n] for n in late.train) / len(late.train):.3f}")
        passing = []
        for sig in ALL:
            pop = recent if sig in FIN_SIGNALS else list(late.train)
            k = sum(1 for n in pop if covered(sig, rows[n][sig]))
            sw, ratio = LS.era_rules(LS.era_shares(pop, data.readout,
                                                   lambda n, s=sig: covered(s, rows[n][s])))
            why = LS.coverage_verdict(k, sw, ratio)
            print(f"  {sig}: covered {k:,} of {len(pop):,} {pct(k, len(pop))}; swing "
                  f"{'-' if sw is None else f'{sw:.3f}'}; ratio {'-' if ratio is None else f'{ratio:.2f}'}"
                  f": {LS.VERDICT_PASS if not why else 'NOT GOOD ' + '; '.join(why)}")
            print(f"      success by value: {screen(sig, pop, rows, data.label)}")
            if why:
                results[(t, sig)] = (False, ["coverage: " + "; ".join(why)])
            else:
                passing.append(sig)
        looks = {False: LS.slices_and_looks(t, late.train, data.readout)[1],
                 True: LS.slices_and_looks(t, recent, data.readout)[1]}
        brier, means, cov = {}, {}, {}
        for family in M.FAMILIES:
            rule(f"2. {t.upper()}: FAMILY {family} {elapsed()}")
            for fin_pop in (False, True):
                sigs = [s for s in passing if (s in FIN_SIGNALS) == fin_pop]
                if not sigs:
                    continue
                for look, pool, scored in looks[fin_pop]:
                    y = np.array([data.label[n] for n in scored])
                    fit = lambda sp: M.predict(M.fit(family, sp, [rows[n] for n in pool],  # noqa: E731
                                                     [data.label[n] for n in pool]),
                                               [rows[n] for n in scored])
                    p0 = fit(v0)
                    print(f"  {look}{' (registered from 2011-07-01)' if fin_pop else ''}: fit "
                          f"{len(pool):,}, scored {len(scored):,}, observed {y.mean():.3f}; V0 "
                          f"Brier {M.brier(p0, y):.4f}")
                    for sig in sigs:
                        fs, cs = specs(sig)
                        var = {LS.V0: v0, LS.V1: v0 + (fs,), LS.VC: v0 + (cs,)}
                        for name, sp in var.items():
                            bad = F.leakage_violations(sp, t)
                            if bad:
                                raise I.MissingInput(f"leakage registry refuses {sig} {name}: {bad[:3]}")
                        pr = {LS.V0: p0, LS.V1: fit(var[LS.V1]), LS.VC: fit(var[LS.VC])}
                        b, mn = brier.setdefault(sig, {}), means.setdefault(sig, {})
                        for name, x in pr.items():
                            b.setdefault((family, name), {})[look] = M.brier(x, y)
                            mn[(family, name, look)] = float(x.mean())
                        cov.setdefault(sig, {})[look] = (
                            sum(1 for n in scored if covered(sig, rows[n][sig])) / len(scored))
                        parts = []
                        for a, c in ((LS.V1, LS.V0), (LS.V1, LS.VC), (LS.VC, LS.V0)):
                            lo, hi = M.paired_bootstrap(lambda p, q, tt: M.brier(p, tt) - M.brier(q, tt),
                                                        (pr[a], pr[c], y))
                            parts.append(f"{a.split()[0]}-{c.split()[0]} "
                                         f"{b[(family, a)][look] - b[(family, c)][look]:+.5f} "
                                         f"[{lo:+.5f}, {hi:+.5f}]")
                        print(f"    {sig}: " + "; ".join(parts))
        for sig in passing:
            results[(t, sig)] = LS.selection_verdict(brier[sig], means[sig], cov[sig], M.FAMILIES)

    rule(f"3. THE RULE (D-149, fixed before the run) {elapsed()}")
    adopted = [k for k, (ok, _) in results.items() if ok]
    for (t, sig), (ok, why) in results.items():
        print(f"  {t:13s} {sig}: {'CANDIDATE for the late test' if ok else 'not adopted'}")
        for w in why[:4]:
            print(f"      - {w}")
        if len(why) > 4:
            print(f"      - ... and {len(why) - 4} more")
    print(f"\n  {len(results)} signal-target pairs tested; {len(adopted)} candidate(s). A candidate "
          f"goes on only after the sponsor hand-check, to a late test whose interval is "
          f"Bonferroni-corrected for {max(len(adopted), 1)} candidate(s).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
