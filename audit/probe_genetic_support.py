#!/usr/bin/env python3
"""D-140: genetic support, step 2, for endpoint met: the as-of feature and its rules.

Reads the Open Targets release pinned by scripts\\download_open_targets.py (every file
verified against its manifest first), each dataset ONLY through an allow-list (anything else
is printed as refused). Manual mechanisms only (D-138). GWAS credible sets are a diagnostic,
never the headline (D-140). Test-side labels are never read. Downloads nothing; writes
nothing.
  0. inputs: the manifest verified; refused fields; the indexes' sizes;
  1. step 2a, the dating audit: each genetic source's evidence dates; rule (a);
  2. step 2b, the disease bridge: MONDO match -> Open Targets ids -> descendants (broad
     nodes excepted); its rule;
  3. step 2c, the support: headline, without ClinVar, GWAS (diagnostic), and today's
     knowledge beside each; rules (b) and (c). Not computed when 2a leaves no headline source
     or 2b fails.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_genetic_support.py [--release 26.12]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import genetic_inputs as GI  # noqa: E402
from trial_pos.services import genetic_support as G  # noqa: E402
from trial_pos.services import open_targets as O  # noqa: E402
from trial_pos.services import ot_coverage as C  # noqa: E402
from trial_pos.services import ot_inputs as OI  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import target_coverage as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

TARGET = F.TARGET_ENDPOINT_MET
CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
# Matched Open Targets ids by how many descendants they bring in (printed in 2b).
DESCENDANT_BUCKETS = ((0, 0, "0"), (1, 10, "1-10"), (11, 100, "11-100"), (101, 1000, "101-1000"),
                      (1001, None, "over 1000"))


def _bucket(n: int) -> str:
    for lo, hi, name in DESCENDANT_BUCKETS:
        if n >= lo and (hi is None or n <= hi):
            return name
    raise ValueError(n)


def _status_row(name, ids, status_of) -> str:
    c = Counter(status_of(n) for n in ids)
    return f"    {name:9s} {len(ids):7,}  " + "  ".join(
        f"{c.get(s, 0):7,} {pct(c.get(s, 0), len(ids)):>7}" for s in G.STATUSES)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=None, help="default: the one pinned (if only one)")
    args = ap.parse_args()
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        sys.exit(f"!! {e}: run with the project's .venv. Nothing concluded.")
    pinned = OI.pinned_releases(ROOT)
    release = args.release or (pinned[0] if len(pinned) == 1 else None)
    if release is None:
        sys.exit(f"!! pinned releases {pinned}: pass --release. Nothing concluded.")
    for p in GI.required_paths(CONDITIONS):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")

    # ---- 0. inputs ---------------------------------------------------------------------------
    rule("0. INPUTS")
    A = GI.assemble(ROOT, release, pq, TARGET, LABEL_COLUMN[TARGET], CONDITIONS, MESH_LIST_TYPE)
    (dis, data, ids, by_side, train, tier, targets, mondo, ot_ids, missing, dset, registered, ev,
     dating, labels_dir) = (A.dis, A.data, A.ids, A.by_side, A.train, A.tier, A.targets, A.mondo,
                            A.ot_ids, A.missing, A.dset, A.registered, A.ev, A.dating,
                            A.labels_dir)

    # ---- 1. step 2a -------------------------------------------------------------------------
    rule("1. STEP 2a: THE DATING AUDIT (evidenceDate per source; rule (a), fixed by D-140)")
    eras = E.bin_labels()
    print(f"  {'source':20s} {'rows':>10s} {'dated':>7s} {'earliest':>10s} {'latest':>10s} "
          f"{'floor':>10s} {'<floor':>8s} {'ev<pub':>14s}")
    failed = {}
    for s in O.GENETIC_SOURCES:
        d = dating[s]
        floor = G.SOURCE_FLOORS.get(s)
        print(f"  {s:20s} {d.rows:10,} {pct(d.dated, d.rows):>7} "
              f"{d.earliest.isoformat() if d.earliest else 'none':>10s} "
              f"{d.latest.isoformat() if d.latest else 'none':>10s} "
              f"{floor.isoformat() if floor else 'paper':>10s} {d.before_floor:8,} "
              f"{d.evidence_first:6,} {pct(d.evidence_first, d.both):>7}")
        yb = Counter(E.year_bin(y) for y in d.years.elements())
        print(f"      years: " + "; ".join(f"{e} {pct(yb.get(e, 0), d.dated)}" for e in eras)
              + f"   precision {dict(sorted(d.precision.items()))}; unparseable "
              f"{d.unparseable:,} {d.examples_unparseable}")
        why = G.verdict_2a(d)
        if why:
            failed[s] = why
    headline = G.headline_after_2a(failed)
    for s in O.GENETIC_SOURCES:
        role = "diagnostic" if s in G.DIAGNOSTIC_SOURCES else "headline"
        print(f"  {s:20s} {role:10s} {'DROPPED' if s in failed else T.VERDICT_PASS}")
        for w in failed.get(s, []):
            print(f"      - {w}")
    print(f"  headline sources after 2a: {list(headline)}")

    # ---- 2. step 2b -------------------------------------------------------------------------
    rule("2. STEP 2b: THE DISEASE BRIDGE (MONDO -> Open Targets -> descendants)")
    cand = [n for n in train if tier[n] == C.OT_MECH and mondo[n]]
    bridged = [n for n in cand if ot_ids[n]]
    print(f"  training candidates (a manual mechanism target and a MONDO match, as in 1b): "
          f"{len(cand):,}; reaching an Open Targets disease {len(bridged):,} "
          f"{pct(len(bridged), len(cand))}")
    for s in T.SIDES_SHOWN:
        k = [n for n in by_side[s] if mondo[n]]
        print(f"    {s:9s} MONDO-matched {len(k):7,}; bridged {sum(1 for n in k if ot_ids[n]):7,} "
              f"{pct(sum(1 for n in k if ot_ids[n]), len(k)):>7}")
    miss = sorted(set().union(*missing.values())) if missing else []
    print(f"  MONDO ids reaching no Open Targets id: {len(miss):,}; first {miss[:8]}")
    matched = sorted(set().union(*ot_ids.values())) if ot_ids else []
    bk = Counter("broad" if m in dis.broad else _bucket(len(dis.descendants.get(m, ())))
                 for m in matched)
    print(f"  matched Open Targets ids {len(matched):,} by descendants brought in: " + "; ".join(
        f"{b} {bk.get(b, 0):,}" for b in [x[2] for x in DESCENDANT_BUCKETS] + ["broad"]))
    touched = [n for n in ids if ot_ids[n] & dis.broad]
    only_broad = [n for n in ids if ot_ids[n] and ot_ids[n] <= dis.broad]
    print(f"  trials with a broad matched id: {len(touched):,}; only broad ids: {len(only_broad):,}")
    why_2b = G.verdict_2b(len(cand), len(bridged))
    print(f"  step 2b: {T.VERDICT_PASS if not why_2b else 'NOT GOOD'}")
    for w in why_2b:
        print(f"      - {w}")

    if not headline or why_2b:
        rule("3. STEP 2c: NOT COMPUTED")
        print("  2a left no headline source or 2b is not good; by D-140's order, 2c waits.")
        return 0

    # ---- 3. step 2c -------------------------------------------------------------------------
    rule("3. STEP 2c: THE AS-OF SUPPORT (evidenceDate strictly before registration)")
    without_clinvar = tuple(s for s in headline if s != G.CLINVAR_SOURCE)
    variants = (("headline", headline, True), ("headline, without ClinVar", without_clinvar, True),
                ("GWAS L2G: DIAGNOSTIC", G.DIAGNOSTIC_SOURCES, True),
                ("headline, TODAY: diagnostic", headline, False),
                ("GWAS L2G, TODAY: diagnostic", G.DIAGNOSTIC_SOURCES, False))
    res = {}
    for name, sources, as_of in variants:
        res[name] = {n: G.support(targets[n], dset[n], ot_ids[n], registered.get(n), ev, sources,
                                  as_of) for n in ids}
    print(f"  headline sources {list(headline)}")
    print(f"    {'side':9s} {'n':>7s}  " + "  ".join(f"{s:>15s}" for s in G.STATUSES))
    for name, _, _ in variants:
        r = res[name]
        print(f"  {name}:")
        for s in T.SIDES_SHOWN:
            print(_status_row(s, by_side[s], lambda n, r=r: r[n].status))
    h = res["headline"]
    print("  UNKNOWN by reason (headline, every side): " + "; ".join(
        f"{w} {sum(1 for n in ids if h[n].reason == w):,}" for w in G.UNKNOWN_REASONS))

    readout_era = {n: E.year_bin(data.readout[n].year) if data.readout.get(n) else None
                   for n in ids}
    reg_era = {n: E.year_bin(registered[n].year) if registered.get(n) else None for n in ids}
    swings = {}
    for name, _, _ in variants:
        r = res[name]
        per = {e: T.share([n for n in ids if readout_era[n] == e],
                          lambda n, r=r: r[n].status == G.SUPPORTED) for e in eras}
        per = {e: q for e, q in per.items() if q[0]}
        swings[name] = T.swing(per)
        sw = "undefined" if swings[name] is None else f"{swings[name]:.3f}"
        print(f"  supported share by readout era, {name}: " + "; ".join(
            f"{e} {pct(k, n_)}" for e, (n_, k) in per.items()) + f"   swing {sw}")
    per = {e: T.share([n for n in ids if reg_era[n] == e], lambda n: h[n].status == G.SUPPORTED)
           for e in eras}
    print("  supported share by REGISTRATION era, headline: " + "; ".join(
        f"{e} {pct(k, n_)}" for e, (n_, k) in per.items() if n_))

    sup_train = [n for n in train if h[n].status == G.SUPPORTED]
    today = res["headline, TODAY: diagnostic"]
    today_train = [n for n in train if today[n].status == G.SUPPORTED]
    print(f"  training side: supported as of registration {len(sup_train):,}; today "
          f"{len(today_train):,} (as-of / today {pct(len(sup_train), len(today_train))})")
    print(f"  of the supported (training), through a matched id itself: "
          f"{sum(1 for n in sup_train if h[n].direct):,}; only through descendants: "
          f"{sum(1 for n in sup_train if not h[n].direct):,}")
    for s in headline:
        any_s = sum(1 for n in sup_train if s in h[n].sources)
        only = sum(1 for n in sup_train if h[n].sources == frozenset({s}))
        print(f"    {s:20s} supports {any_s:6,} training trials; the only source for {only:6,}")
    lab = T.share_by_label(train, data.label, lambda n: h[n].status == G.SUPPORTED)
    cand_lab = T.share_by_label(train, data.label, lambda n: h[n].status != G.UNKNOWN)
    print("  training side by label (the measure is step 3; test-side labels not read):")
    for nm, x in (("supported", lab), ("candidate (not unknown)", cand_lab)):
        print(f"    {nm:24s} label 1: {x[1][1]:6,} of {x[1][0]:6,} {pct(x[1][1], x[1][0]):>7}   "
              f"label 0: {x[0][1]:6,} of {x[0][0]:6,} {pct(x[0][1], x[0][0]):>7}")

    rule("4. STEP 2's RULES, fixed before this run (D-138, D-140)")
    why = G.verdict_2c(len(sup_train), swings["headline"], E.ERA_SWING_MAX)
    print(f"  2a: {len(failed)} source(s) dropped {sorted(failed)}; headline {list(headline)}")
    print(f"  2b: {T.VERDICT_PASS}")
    print(f"  2c (headline): {T.VERDICT_PASS if not why else 'NOT GOOD'}")
    for w in why:
        print(f"      - {w}")
    print("  The GWAS and TODAY variants are diagnostics: no rule reads them.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
