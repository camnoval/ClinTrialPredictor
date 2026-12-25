"""D-213 (2026-12-24): the frozen trial predictions (D-178's forward freeze of 2026-10-01: the registration-only endpoint-met
model, 42,221 trials, its SHA-256 in forward_freeze.json) for the trials of listed universe companies that read out soon,
for the page. Nothing is re-predicted or edited: rows are selected and labelled, so the fingerprint published beside them
proves the predictions predate the readouts. Selected: an anticipated primary completion from WINDOW_BACK days ago to
WINDOW_AHEAD days ahead (a readout follows a median 56 days after completion, D-208); the lead sponsor (data\\aact\\trial_entities.csv,
the pinned AACT pull) matched to a live-universe company by name (breadth_names: exact, then same_entity). The run says how
many trials each step keeps, so a gap shows. Writes data\\live\\predictions_upcoming.csv.

  .venv\\Scripts\\python.exe audit\\upcoming_predictions.py --forward <a *_forward run folder> --tickers <universe_tickers.csv>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from trial_pos.services import breadth_names as BN  # noqa: E402
from trial_pos.services import edgar_live as EL  # noqa: E402

LIVE = ROOT / "data" / "live"
ENTITIES = ROOT / "data" / "aact" / "trial_entities.csv"
WINDOW_BACK, WINDOW_AHEAD = 90, 183
FIELDS = ("nct_id", "company", "ticker", "phase", "primary_completion_date", "primary_completion_date_type", "overall_status",
          "prediction", "phase_rate", "score", "tier")


def main(clock=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--forward", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--entities", type=Path, default=ENTITIES)
    ap.add_argument("--universe", type=Path, default=LIVE / "live_universe.csv")
    ap.add_argument("--out", type=Path, default=LIVE / "predictions_upcoming.csv")
    args = ap.parse_args()
    today = EL.ny_today(clock() if clock else datetime.now(timezone.utc))
    freeze = json.loads((args.forward / "forward_freeze.json").read_text(encoding="utf-8"))
    lo, hi = today - timedelta(days=WINDOW_BACK), today + timedelta(days=WINDOW_AHEAD)
    with (args.forward / "forward_predictions.csv").open(encoding="utf-8-sig", newline="") as h:
        preds = [r for r in csv.DictReader(h) if r.get("primary_completion_date") and lo <= date.fromisoformat(r["primary_completion_date"][:10]) <= hi]
    print(f"frozen predictions as of {freeze.get('as_of')} (SHA-256 {freeze['predictions']['sha256'][:16]}...): "
          f"{freeze['predictions']['rows']:,}; primary completion {lo} to {hi}: {len(preds):,}")
    sponsor = {}
    if args.entities.exists():
        want = {r["nct_id"] for r in preds}
        with args.entities.open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("nct_id") in want and r.get("lead_sponsor_name"):
                    sponsor[r["nct_id"]] = r["lead_sponsor_name"].split("|")[0].strip()
    else:
        print(f"  note: {args.entities} not found: no sponsor names, nothing can be matched")
    print(f"  with a lead sponsor name: {len(sponsor):,}")
    with args.universe.open(encoding="utf-8-sig", newline="") as h:
        uni = {int(r["cik"]): r for r in csv.DictReader(h) if (r.get("cik") or "").isdigit()}
    names = {}
    for f in args.tickers:
        with Path(f).open(encoding="utf-8-sig", newline="") as h:
            for r in csv.DictReader(h):
                if r.get("sec_name") and r.get("cik", "").isdigit() and int(r["cik"]) in uni:
                    names.setdefault(int(r["cik"]), set()).add(r["sec_name"])
    exact = {}
    for c, ns in names.items():
        for n in ns:
            exact.setdefault(BN.normal(n), set()).add(c)
    out, memo = [], {}
    for r in preds:
        sp = sponsor.get(r["nct_id"])
        if not sp:
            continue
        if sp not in memo:
            hit = exact.get(BN.normal(sp), set())
            if not hit:
                hit = {c for c, ns in names.items() if BN.same_entity(sp, sorted(ns))}
            memo[sp] = next(iter(hit)) if len(hit) == 1 else None
        c = memo[sp]
        if c is None:
            continue
        out.append(dict(nct_id=r["nct_id"], company=sorted(names[c])[0], ticker=uni[c].get("ticker", ""), phase=r["phase"],
                        primary_completion_date=r["primary_completion_date"][:10], primary_completion_date_type=r["primary_completion_date_type"],
                        overall_status=r["overall_status"], prediction=r["registration_only_prediction"], phase_rate=r["training_phase_rate"],
                        score=r["score"], tier=r["tier"]))
    print(f"  matched to a listed universe company: {len(out):,} trials of {len({o['ticker'] for o in out}):,} companies")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(out, key=lambda o: o["primary_completion_date"]))
    (args.out.parent / "predictions_freeze.json").write_text(json.dumps(dict(as_of=freeze.get("as_of"), sha256=freeze["predictions"]["sha256"],
                                                                         rows=freeze["predictions"]["rows"], model=freeze.get("model", ""))), encoding="utf-8")
    print(f"  written {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
