"""D-206 (2026-12-23): the breadth design, step 1. Outcomes only: no price or return is read.

  1. the universe: every mapped listed-company trial, phase 1/2 or later, with an ACTUAL primary completion
     in its era (2017 to 2025; 2009 to 2016 beside), by group; the readouts already traded among them
  2. the frozen model's skill there on POSTED outcomes (2017 to 2025: out of sample by construction; it stops
     if any sits on the frozen training side), by group and by phase
  3. how readouts crowd per company and year; company size bands where an event sized them
  4. the sizing: readouts, jump x separation, and the noise of a held window, against the events needed
Writes breadth_universe.csv (scores, posted labels, dates; no returns).

  .venv\\Scripts\\python.exe audit\\probe_breadth.py --recent-dir ... --history-dir ... --backtest-dir ...
      --clean-dir ... --rolling-dir ... --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import read_market_reaction as RMR  # noqa: E402
from build_features import LABEL_COLUMN  # noqa: E402
from trial_pos.services import breadth as BR  # noqa: E402
from trial_pos.services import population_mismatch as P  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import training_side as TS  # noqa: E402
from trial_pos.services.advancement_label import PHASE_RANK  # noqa: E402
from trial_pos.services.eligibility import readout_date  # noqa: E402
from trial_pos.services.report_format import rule  # noqa: E402

MAPPED = "market_reaction_reachable_mapped.csv"
ERAS = {"2017 to 2025": (2017, 2025), "2009 to 2016": (2009, 2016)}
OUT = "breadth_universe.csv"


def read(path: Path) -> list:
    with path.open(encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h))


def pts(v):
    return "  n/a" if v != v else f"{100 * v:+.1f}"


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("--recent-dir", "--history-dir", "--backtest-dir", "--clean-dir", "--rolling-dir", "--out-dir"):
        ap.add_argument(a, type=Path, required=True)
    args = ap.parse_args()
    files = {"recent": args.recent_dir / MAPPED, "history": args.history_dir / MAPPED, "backtest": args.backtest_dir / "backtest_events.csv",
             "clean": args.clean_dir / "clean_events.csv", "rolling": args.rolling_dir / "rolling_predictions.csv",
             "fields": RMR.AACT / RF.REGISTRATION_FIELDS}
    miss = I.first_missing(files)
    if miss:
        raise I.MissingInput(f"{miss} not found")
    csv.field_size_limit(10 ** 8)
    rule("D-206, THE BREADTH DESIGN, STEP 1: OUTCOMES ONLY (no price or return read)")

    frozen = RMR.registration_only_fit()
    print(frozen.line)
    target = RMR.TARGET
    labels_dir, features_dir, _m = I.target_dirs(target)
    data, _x = I.load_labelled(labels_dir / RF.TARGETS, files["fields"], features_dir / RF.FEATURES, LABEL_COLUMN[target])
    feats = {r[I.NCT]: r for r in I.read_rows(features_dir / RF.FEATURES, (I.NCT,))}
    train = set(TS.split_sides(target, data.label, data.readout, data.start, data.rows).train)
    fields = {r["nct_id"]: r for r in read(files["fields"])}
    have_type = any("primary_completion_date_type" in r for r in list(fields.values())[:1])
    print(f"  fields: {len(fields):,} trials; completion date types {'present' if have_type else 'ABSENT (every date taken as actual)'}")
    traded = {r["nct_id"]: r["era"] for r in read(files["backtest"])}
    roll = {r["nct_id"]: (float(r["raw"]), float(r["phase_rate"])) for r in read(files["rolling"])}
    clean = read(files["clean"])
    band_of_trial = {r["nct_id"]: r["size"] for r in clean if r.get("size")}

    out_rows = []
    for era, (lo, hi) in ERAS.items():
        rule(f"1. THE UNIVERSE, {era}")
        mapped = read(files["recent" if lo == 2017 else "history"])
        band_of_cik = defaultdict(Counter)
        for r in mapped:
            if r["nct_id"] in band_of_trial:
                band_of_cik[r["cik"]][band_of_trial[r["nct_id"]]] += 1
        keep, why = [], Counter()
        for r in mapped:
            n = r["nct_id"]
            f = feats.get(n)
            if f is None:
                why["no features row"] += 1
                continue
            if (PHASE_RANK.get(f.get("phase", "")) or -1) < BR.MIN_PHASE_RANK:
                why["phase 1 or none"] += 1
                continue
            fr = fields.get(n, {})
            ro = readout_date(fr) if have_type else None
            if ro is None and not have_type and r.get("primary_completion"):
                from datetime import date as _d
                ro = _d.fromisoformat(r["primary_completion"][:10])
            if ro is None:
                why["no actual completion"] += 1
                continue
            if not lo <= ro.year <= hi:
                why["completed outside the era"] += 1
                continue
            keep.append((r, f, ro))
        print(f"  mapped {len(mapped):,}; kept {len(keep):,} readouts; left out: " + "; ".join(f"{k} {v:,}" for k, v in why.most_common()))
        by_g = Counter(r["group"] for r, _f, _ro in keep)
        tr_g = Counter(r["group"] for r, _f, _ro in keep if traded.get(r["nct_id"]) == era)
        n_tr = sum(tr_g.values())
        print("  readouts by group: " + "; ".join(f"{g} {by_g[g]:,} (traded {tr_g[g]:,})" for g in sorted(by_g))
              + f"; all {len(keep):,} against {n_tr:,} traded: {BR.multiplier(len(keep), n_tr):.1f} times")
        comp = Counter(r["cik"] for r, _f, _ro in keep)
        cy = Counter((r["cik"], ro.year) for r, _f, ro in keep)
        print(f"  companies {len(comp):,}; readouts per company: median {int(np.median(list(comp.values())))}, top 10 hold "
              f"{sum(v for _c, v in comp.most_common(10)) / len(keep):.0%}; per company-year: median {int(np.median(list(cy.values())))}, "
              f"share of readouts sharing their company-year {sum(v for v in cy.values() if v > 1) / len(keep):.0%}")
        bands = Counter()
        for r, _f, _ro in keep:
            b = band_of_cik.get(r["cik"])
            bands[b.most_common(1)[0][0] if b else "no sized event"] += 1
        print("  size band of the company (from its sized events): " + "; ".join(f"{k} {v:,}" for k, v in bands.most_common()))

        rule(f"2. THE MODEL'S SKILL ON POSTED OUTCOMES, {era}")
        lab = [(r, f, ro) for r, f, ro in keep if r["nct_id"] in data.label]
        if lo == 2017:
            leak = [r["nct_id"] for r, _f, _ro in lab if r["nct_id"] in train]
            if leak:
                print(f"!! {len(leak)} universe trials sit on the frozen training side ({leak[:5]}). Nothing concluded.")
                return 3
            raw = np.asarray(frozen.predict([f for _r, f, _ro in keep]), dtype=float)
            prs = np.asarray(frozen.phase_rate([f for _r, f, _ro in keep]), dtype=float)
            src = "frozen model, out of sample"
        else:
            raw = np.array([roll.get(r["nct_id"], (np.nan, np.nan))[0] for r, _f, _ro in keep])
            prs = np.array([roll.get(r["nct_id"], (np.nan, np.nan))[1] for r, _f, _ro in keep])
            src = "rolling-origin scores (completion-dated: slightly flattered, D-205)"
        idx = {r["nct_id"]: k for k, (r, _f, _ro) in enumerate(keep)}
        sep_g = {}
        for g in sorted(by_g) + ["all"]:
            sel = [idx[r["nct_id"]] for r, _f, _ro in lab if (g == "all" or r["group"] == g) and raw[idx[r["nct_id"]]] == raw[idx[r["nct_id"]]]]
            if len(sel) < 30:
                print(f"  {g:8s} posted {len(sel):,}: too few")
                continue
            y = np.array([int(data.label[keep[k][0]['nct_id']]) for k in sel], dtype=float)
            s, a = P.books(raw[sel], prs[sel], y, [keep[k][0]["nct_id"] for k in sel])
            sep_g[g] = (len(sel), s, a)
            print(f"  {g:8s} posted {len(sel):,} (met {int(y.sum())}): separation {pts(s)}, AUROC {a:.3f}   [{src}]")
        for lo_p, name in ((2, "phase 1/2 and 2"), (4, "phase 2/3 and later")):
            sel = [idx[r["nct_id"]] for r, f, _ro in lab if raw[idx[r["nct_id"]]] == raw[idx[r["nct_id"]]]
                   and ((PHASE_RANK[f["phase"]] < 4) if lo_p == 2 else (PHASE_RANK[f["phase"]] >= 4))]
            if len(sel) >= 30:
                y = np.array([int(data.label[keep[k][0]['nct_id']]) for k in sel], dtype=float)
                s, a = P.books(raw[sel], prs[sel], y, [keep[k][0]["nct_id"] for k in sel])
                print(f"  {name:20s} posted {len(sel):,}: separation {pts(s)}, AUROC {a:.3f}")

        rule(f"3. THE SIZING, {era} (best case: the market ignores the model; one-sided {100 * BR.LEVEL:.1f}%, 80% power)")
        grp = {g: (by_g[g], BR.JUMP.get(g, BR.JUMP["big"]), sep_g[g][1] if g in sep_g else sep_g.get("all", (0, 0.0))[1]) for g in by_g}
        for name, sub in (("all groups", grp), ("small only", {g: v for g, v in grp.items() if g == "small"})):
            n, ceil = BR.pooled(sub)
            if not n:
                continue
            ncy = len({(r["cik"], ro.year) for r, _f, ro in keep if r["group"] in sub})
            print(f"  {name}: {n:,} readouts in {ncy:,} company-years (overlapping positions: the honest count lies between), "
                  f"best-case ceiling {ceil:.1f} points per readout")
            for w in BR.WINDOW_MONTHS:
                for msd in BR.MONTH_SD:
                    sd = BR.window_sd(w, msd)
                    need = BR.events_needed(1.0, ceil, sd)
                    print(f"    window {w:2d} months, month SD {msd:.0f}: position SD {sd:.0f}; needs {need:,.0f}; power with {n:,} "
                          f"{BR.power_at(n, ceil, sd):.0%} (with {ncy:,}: {BR.power_at(ncy, ceil, sd):.0%}); finds an edge if at least {min(BR.priced_share_detectable(n, ceil, sd), 9.99):.0%} "
                          f"of the best case is unpriced")
        for k, (r, f, ro) in enumerate(keep):
            out_rows.append((era, r["nct_id"], r["group"], r["cik"], r["ticker"], f.get("phase", ""), ro.isoformat(),
                             data.label.get(r["nct_id"], ""), "" if raw[k] != raw[k] else f"{raw[k]:.6f}",
                             "" if prs[k] != prs[k] else f"{prs[k]:.6f}", int(traded.get(r["nct_id"]) == era)))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / OUT).open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(("era", "nct_id", "group", "cik", "ticker", "phase", "completion", "posted_label", "raw", "phase_rate", "traded"))
        w.writerows(out_rows)
    print(f"\n  written {OUT} ({len(out_rows):,} readouts; scores, posted labels and dates only)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
