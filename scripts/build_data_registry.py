#!/usr/bin/env python3
"""The data registry (data_sources.json): what every file under data/ is, and its hash.

D-122 (2026-12-07): the registry is a LOCAL integrity manifest. Publishing to Zenodo is
parked until the owner uploads everything at the end; the publish mode stays for then.
Modes (exactly one):
  --check     every file under data/: declared, excluded (summarised per rule), or neither;
              and declared files that are absent. Writes nothing. Exit 0 when clean.
  --local     after a clean check, hash every declared file into data_sources.json with no
              Zenodo record (record and DOI null). Refuses an existing file without
              --overwrite.
  --verify    re-hash every file the manifest lists and compare: exit 0 only when every one
              is unchanged. A changed frozen file (D-53) is caught here.
  --record ID --doi DOI [--stage DIR]   the parked publish mode: as --local, with the record,
              then stage flat-named copies for the Zenodo upload page.
  --verbose   with --check: list every excluded file, not one line per rule.

Usage (PowerShell), from the repo root:
  .venv\\Scripts\\python.exe scripts\\build_data_registry.py --check
  .venv\\Scripts\\python.exe scripts\\build_data_registry.py --local --overwrite
  .venv\\Scripts\\python.exe scripts\\build_data_registry.py --verify
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trial_pos.services.data_registry import (  # noqa: E402
    NOT_PUBLISHED, STATUS_VERIFIED, TIERS, RegistryError, build_registry, exclusion_summary,
    excluded_files, missing_declared, plan, status_counts, undeclared_files, validate_registry,
)

DEFAULT_OUT = ROOT / "data_sources.json"
EXIT_CLEAN, EXIT_NOT_CLEAN = 0, 2


def _stage(root: Path, registry: dict, stage: Path) -> None:
    stage.mkdir(parents=True, exist_ok=True)
    for entry in registry["files"]:
        src = root / entry["path"]
        dst = stage / entry["zenodo_name"]
        if dst.exists():
            dst.unlink()
        try:
            os.link(src, dst)
            how = "linked"
        except OSError:
            shutil.copy2(src, dst)
            how = "copied"
        print(f"  {how} {entry['zenodo_name']}")


def check(verbose: bool) -> bool:
    """Print the check; -> True when every file is declared or excluded and none is absent."""
    left_out = excluded_files(ROOT)
    print(f"\n  files under data/ EXCLUDED, with the declared reason: {len(left_out)}")
    if verbose:
        for p, reason in left_out:
            print(f"    {p}\n        {reason}")
    else:
        for pattern, reason, n in exclusion_summary(left_out):
            print(f"    {n:>6}  {pattern}\n            {reason}")
    stray = undeclared_files(ROOT)
    print(f"\n  files under data/ neither in the bundle nor excluded: {len(stray)}")
    for p in stray:
        print(f"    !! {p}")
    missing = missing_declared(ROOT)
    print(f"\n  declared but absent: {len(missing)}")
    for p in missing:
        print(f"    !! {p}")
    return not stray and not missing


def write(registry: dict, out: Path, overwrite: bool) -> None:
    if out.exists() and not overwrite:
        raise SystemExit(f"!! {out} exists; pass --overwrite to replace it")
    for tier in TIERS:
        entries = [e for e in registry["files"] if e["tier"] == tier]
        print(f"\n  tier {tier}: {len(entries)} files, {sum(e['bytes'] for e in entries):,} bytes")
    partial = out.with_name(out.name + ".partial")
    partial.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    os.replace(partial, out)
    print(f"\n  wrote {out}")


def verify(path: Path) -> bool:
    if not path.exists():
        raise SystemExit(f"!! {path} not found; build it with --local first")
    registry = validate_registry(json.loads(path.read_text(encoding="utf-8")))
    planned = plan(registry, ROOT, TIERS)
    counts = status_counts(planned)
    print(f"\n  {path.name}: {len(planned)} files; " + ", ".join(f"{k} {v}"
                                                             for k, v in counts.items()))
    bad = [(e["path"], s) for e, s in planned if s != STATUS_VERIFIED]
    for p, s in bad:
        print(f"    !! {s}: {p}")
    return not bad


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--local", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--record", help="the Zenodo record id (parked publish mode)")
    ap.add_argument("--doi", help="the reserved DOI (with --record)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--stage", type=Path, default=None)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    if bool(args.record) != bool(args.doi):
        ap.error("--record and --doi go together")
    if args.stage is not None and not args.record:
        ap.error("--stage is for the publish mode (--record and --doi)")
    print(f"root {ROOT} | out {args.out}")

    if args.verify:
        ok = verify(args.out)
        print(f"\nVERIFY: {'UNCHANGED' if ok else 'CHANGED OR MISSING'}")
        return EXIT_CLEAN if ok else EXIT_NOT_CLEAN
    clean = check(args.verbose)
    if args.check or not clean:
        print(f"\nCHECK: {'CLEAN' if clean else 'NOT CLEAN'}"
              + ("" if args.check else ": declare or exclude every file above. Nothing written."))
        return EXIT_CLEAN if clean else EXIT_NOT_CLEAN
    try:
        registry = build_registry(ROOT, args.record or NOT_PUBLISHED, args.doi or NOT_PUBLISHED)
    except RegistryError as e:
        raise SystemExit(f"!! {e}. Nothing written.")
    write(registry, args.out, args.overwrite)
    if args.record:
        unchecked = [s for s, m in registry["sources"].items() if not m["license_checked"]]
        print(f"\n  sources whose licence is NOT yet checked: {unchecked or 'none'}")
        if unchecked:
            print("  Set license_checked in data_registry.SOURCES only after reading each "
                  "source's terms. Publishing first is the step that cannot be undone.")
        if args.stage is not None:
            print(f"\n  staging into {args.stage}:")
            _stage(ROOT, registry, args.stage)
    return EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
