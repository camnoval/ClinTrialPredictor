#!/usr/bin/env python3
"""D-134: genetic support, step 0, the coverage probe (services/target_coverage.py). Read-only.

How many labelled trials COULD carry a genetic-support value, from what is already on disk:
a tested drug with a known human mechanism target (DrugCentral's act_table_full, streamed
out of the pinned release with pg_restore; nothing is written under data\\) and a condition
that maps to MONDO by name (data\\ontology\\mondo_xref.csv; a lower bound). Downloads nothing.

For each target (market: the UNII labels, D-99; endpoint met and advancement: the frozen
ones, D-53), on its own decided split:
  0. inputs: the release verified against data_sources.json, pg_restore's version, the
     target table's size;
  1. coverage by side (train, test, straddler, other): both halves and the candidates;
  2. the training side by label (the outcome-following check); test-side labels are NEVER
     read, straddlers' are not needed;
  3. the candidate share by readout era (coverage only, every side);
  4. mechanism targets per candidate (training side);
  5. each target against D-134's rules, fixed before this run.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe audit\\probe_target_coverage.py
  ... --pg-restore "C:\\Program Files\\PostgreSQL\\17\\bin\\pg_restore.exe"   (when not on PATH)
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_features import LABEL_COLUMN  # noqa: E402
from build_targets import CONDITIONS_FILE, MESH_LIST_TYPE  # noqa: E402
from trial_pos.services import data_registry as R  # noqa: E402
from trial_pos.services import era_probe as E  # noqa: E402
from trial_pos.services import repo_files as RF  # noqa: E402
from trial_pos.services import run_inputs as I  # noqa: E402
from trial_pos.services import target_coverage as T  # noqa: E402
from trial_pos.services import trial_features as F  # noqa: E402
from trial_pos.services.pgdump import iter_copy_blocks  # noqa: E402
from trial_pos.services.report_format import pct, rule  # noqa: E402

ARCHIVE = Path("data") / "drugcentral" / "Drugcentral_2026-09-25.pgdump"   # D-122 pinned
MONDO_XREF = Path("data") / "ontology" / "mondo_xref.csv"
MONDO_ENCODING = "utf-8-sig"       # reads the file with or without a byte-order mark
FIELDS = Path("data") / "aact" / RF.REGISTRATION_FIELDS
CONDITIONS = Path("data") / "aact" / CONDITIONS_FILE
SCHEMA = "public"
SIDES_SHOWN, side_of, SIDE_TRAIN = T.SIDES_SHOWN, T.side_of, T.SIDE_TRAIN   # shared (D-135)
TARGETS_ORDER = (F.TARGET_MARKET, F.TARGET_ENDPOINT_MET, F.TARGET_ADVANCEMENT)


def verify_archive(archive: Path) -> None:
    reg = json.loads((ROOT / "data_sources.json").read_text(encoding="utf-8"))
    entry = [f for f in reg["files"] if f["path"] == archive.as_posix()]
    if len(entry) != 1:
        raise I.MissingInput(f"{archive.as_posix()} is not declared in data_sources.json")
    e = entry[0]
    status = R.verify_file(archive, e["bytes"], e["sha256"])
    print(f"  {archive}: {status} ({e['bytes']:,} bytes, sha256 {e['sha256'][:16]}...)")
    if status != R.STATUS_VERIFIED:
        raise I.MissingInput(f"{archive} is not the pinned release ({status})")


def act_rows(pg_restore: str, archive: Path) -> list:
    """act_table_full's rows, streamed from pg_restore's plain-SQL output (no file written)."""
    cmd = [pg_restore, "--data-only", f"--schema={SCHEMA}", "-t", T.ACT_TABLE, "-f", "-",
           str(archive)]
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True,
                                encoding="utf-8", errors="strict")
        blocks = list(iter_copy_blocks(proc.stdout, {T.ACT_TABLE: None}, SCHEMA))
        code = proc.wait()
        err.seek(0)
        msg = err.read().decode("utf-8", "backslashreplace").strip()
    if code != 0:
        raise SystemExit(f"!! pg_restore exit {code}: {msg}. Nothing concluded.")
    if not blocks:
        raise SystemExit(f"!! {T.ACT_TABLE} not in {archive}. Nothing concluded.")
    _, columns, rows = blocks[0]
    missing = [c for c in T.ACT_COLUMNS_NEEDED if c not in columns]
    print(f"  {T.ACT_TABLE}: {len(rows):,} rows; columns {list(columns)}")
    if missing:
        raise SystemExit(f"!! {T.ACT_TABLE} lacks {missing}. Nothing concluded.")
    return [dict(zip(columns, r)) for r in rows]


def _row(name, ids, tier_of, tiers) -> str:
    c = Counter(tier_of(n) for n in ids)
    return f"    {name:9s} {len(ids):7,}  " + "  ".join(f"{pct(c.get(t, 0), len(ids)):>7}"
                                                     for t in tiers)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pg-restore", default=None, help="pg_restore, when not on PATH")
    args = ap.parse_args()
    for p in (ARCHIVE, MONDO_XREF, FIELDS, CONDITIONS):
        if not p.exists():
            raise I.MissingInput(f"{p} not found")
    pg = shutil.which(args.pg_restore or "pg_restore")   # None for a path that is not there
    if not pg:
        raise SystemExit(f"!! pg_restore not found ({args.pg_restore or 'not on PATH'}): pass "
                         "--pg-restore with its full "
                         "path (PostgreSQL's bin folder; the one that converted this release "
                         "for extract_drugcentral.py). Nothing concluded.")

    rule("0. INPUTS")
    verify_archive(ARCHIVE)
    ver = subprocess.run([pg, "--version"], capture_output=True, text=True)
    print(f"  pg_restore: {pg} ({(ver.stdout or ver.stderr).strip()})")
    index, audit = T.target_index(act_rows(pg, ARCHIVE))
    for k in sorted(audit):
        print(f"    {k}: {audit[k]:,}")
    # Written by the archived Gen-1 fetch, with a byte-order mark (audit/sample_mondo_xref.csv).
    exact, reordered = T.mondo_index(I.read_rows(
        MONDO_XREF, ("mondo_id", "name", "exact_synonyms"), encoding=MONDO_ENCODING))
    print(f"  {MONDO_XREF}: {len(exact):,} name keys; {len(reordered):,} with un-inverted")

    loaded = {}
    for t in TARGETS_ORDER:
        labels_dir, features_dir, _ = I.target_dirs(t)
        data, _ = I.load_labelled(labels_dir / RF.TARGETS, FIELDS, features_dir / RF.FEATURES,
                                  LABEL_COLUMN[t])
        drugs = {r["nct_id"]: T.drug_ids(r["drugs"])
                 for r in I.read_rows(labels_dir / RF.DRUG_RESOLUTION, ("nct_id", "drugs"))
                 if r["nct_id"] in data.label}
        loaded[t] = (labels_dir, data, drugs)
        print(f"  {t}: {labels_dir}, label {LABEL_COLUMN[t]}, labelled {len(data.label):,}")
    wanted = set().union(*(d.label for _, d, _ in loaded.values()))
    terms = defaultdict(list)
    for r in I.read_rows(CONDITIONS, ("nct_id", "mesh_type", "downcase_mesh_term")):
        if r["mesh_type"] == MESH_LIST_TYPE and r["nct_id"] in wanted:
            terms[r["nct_id"]].append(r["downcase_mesh_term"])

    results = {}
    for t in TARGETS_ORDER:
        labels_dir, data, drugs = loaded[t]
        ids = sorted(data.label)
        dt = {n: T.drug_tier(drugs.get(n, ()), index) for n in ids}
        ds = {n: T.disease_tier(terms.get(n, ()), exact, reordered) for n in ids}
        cand = lambda n: T.is_candidate(dt[n][0], ds[n])  # noqa: E731
        side = {n: side_of(t, data, n) for n in ids}
        by_side = {s: [n for n in ids if side[n] == s] for s in SIDES_SHOWN}
        train = by_side[SIDE_TRAIN]

        rule(f"1. {t.upper()}: COVERAGE BY SIDE (share of the side's labelled trials)")
        print("  drug half: " + "; ".join(f"[{i}] {x}" for i, x in enumerate(T.DRUG_TIERS)))
        print(f"    {'side':9s} {'n':>7s}  " + "  ".join(f"{'[' + str(i) + ']':>7s}"
                                                       for i in range(len(T.DRUG_TIERS))))
        for s in SIDES_SHOWN:
            print(_row(s, by_side[s], lambda n: dt[n][0], T.DRUG_TIERS))
        print("  disease half: " + "; ".join(f"[{i}] {x}"
                                               for i, x in enumerate(T.DISEASE_TIERS)))
        print(f"    {'side':9s} {'n':>7s}  " + "  ".join(f"{'[' + str(i) + ']':>7s}"
                                                       for i in range(len(T.DISEASE_TIERS))))
        for s in SIDES_SHOWN:
            print(_row(s, by_side[s], lambda n: ds[n], T.DISEASE_TIERS))
        print("  candidates (mechanism target AND a mapped disease):")
        for s in SIDES_SHOWN:
            n, k = T.share(by_side[s], cand)
            print(f"    {s:9s} {n:7,}  {k:7,}  {pct(k, n):>7}")

        rule(f"2. {t.upper()}: TRAINING SIDE BY LABEL (test-side labels not read)")
        moa = lambda n: dt[n][0] == T.DRUG_MOA_TARGET  # noqa: E731
        for name, flag in (("mechanism target", moa), ("candidate", cand)):
            b = T.share_by_label(train, data.label, flag)
            print(f"    {name:17s} label 1: {b[1][1]:6,} of {b[1][0]:6,} {pct(b[1][1], b[1][0]):>7}"
                  f"   label 0: {b[0][1]:6,} of {b[0][0]:6,} {pct(b[0][1], b[0][0]):>7}")
        by_label = T.share_by_label(train, data.label, moa)

        rule(f"3. {t.upper()}: CANDIDATE SHARE BY READOUT ERA (every side; coverage only)")
        era = lambda n: E.year_bin(data.readout[n].year if data.readout.get(n) else None)  # noqa: E731
        per_era = {e: T.share([n for n in ids if era(n) == e], cand) for e in E.bin_labels()}
        per_era = {e: v for e, v in per_era.items() if v[0]}
        mapped = lambda n: ds[n] in T.DISEASE_MAPPED  # noqa: E731
        print(f"    {'era':9s} {'n':>7s}  {'mechanism target':>16s}  {'disease mapped':>14s}  "
              f"{'candidates':>10s}")
        for e, (n, k) in per_era.items():
            in_e = [x for x in ids if era(x) == e]
            m, d = T.share(in_e, moa)[1], T.share(in_e, mapped)[1]
            print(f"    {e:9s} {n:7,}  {pct(m, n):>16}  {pct(d, n):>14}  {pct(k, n):>10}")
        sw = T.swing(per_era)
        print(f"    swing of the candidate share: {'undefined' if sw is None else f'{sw:.2f}'}")

        rule(f"4. {t.upper()}: MECHANISM TARGETS PER CANDIDATE (training side)")
        c = Counter(T.target_count_bucket(len(dt[n][1])) for n in train if cand(n))
        tot = sum(c.values())
        print("    " + "  ".join(f"{b}: {c.get(b, 0):,} ({pct(c.get(b, 0), tot)})"
                                 for _, _, b in T.TARGET_COUNT_BUCKETS))
        results[t] = T.verdict(T.share(train, cand), by_label, sw, E.ERA_SWING_MAX)

    rule("5. D-134's RULES, fixed before this run (ceiling, outcome-following, era drift)")
    for t in TARGETS_ORDER:
        why = results[t]
        print(f"  {t:13s} {T.VERDICT_PASS if not why else 'FAILS'}")
        for w in why:
            print(f"      - {w}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except I.MissingInput as e:
        sys.exit(f"!! {e}. Nothing concluded.")
