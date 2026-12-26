"""D-215 (2026-12-24, the owner: "yes stress test them"): R5's book under squeezes worse than any seen, on its trades after the
fees IBKR actually charged (a D-213 run of v62 or later: fees in %, costs as fractions), skipping fees over 100% as live,
the 50% assumption where IBKR had no fee. services/stress.py: five years, 3,000 paths, a tenth, a twentieth and a thirtieth
of the R5 money a position. A description of risk, not a test; the simulation ignores the volume caps, so its returns run high.

  .venv\\Scripts\\python.exe audit\\stress_test.py --borrow <a *_borrow_history run folder> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src",):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import borrow as BW  # noqa: E402
from trial_pos.services import stress as ST  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

SCENARIOS = (("history only", 0.0, 0.0), ("1 in 100 trades a 5x squeeze", 0.01, -4.0), ("1 in 100 trades a 10x squeeze", 0.01, -9.0),
             ("1 in 50 trades a 10x squeeze", 0.02, -9.0))
SIZES = (1 / 10, 1 / 20, 1 / 30)


def trade_returns(path: Path) -> np.ndarray:
    out = []
    with path.open(encoding="utf-8-sig", newline="") as h:
        for x in csv.DictReader(h):
            g = float(x["gross"])
            days = (date.fromisoformat(x["exit"]) - date.fromisoformat(x["entry"])).days
            if x.get("fee") not in ("", None) and x.get("cost") not in ("", None):
                if float(x["fee"]) > BW.FEE_CAP:
                    continue
                out.append(g - 0.01 - float(x["cost"]))
            else:
                out.append(g - 0.01 - 0.5 * days / 360)
    return np.array(out)


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--borrow", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--years-of-trades", type=float, default=4.75, help="the span the trades cover (2022-01 to 2026-09)")
    args = ap.parse_args()
    banner("D-215: R5 UNDER SQUEEZES WORSE THAN ANY SEEN (real fees; 5 years; 3,000 paths)")
    r = trade_returns(args.borrow / "borrow_history_trades.csv")
    if len(r) and np.median(np.abs(r)) < 0.02:
        raise SystemExit("!! these returns look like a pre-v62 run (fees 100 times too small): rerun scripts\\run_borrow_history.ps1 first")
    rate = len(r) / args.years_of_trades
    print(f"  trades {len(r)}: mean {r.mean() * 100:+.1f}%, median {np.median(r) * 100:+.1f}%, worst {r.min() * 100:+.0f}%, losing over 50%: "
          f"{int(np.sum(r < -0.5))}; {rate:.1f} a year")
    print(f"  {'scenario':<32}{'size':>6}{'ruin':>8}{'dd>50%':>8}{'dd>30%':>8}{'median a year':>15}{'worst 5% a year':>17}{'median worst dd':>17}")
    out = {}
    for name, tp, tl in SCENARIOS:
        for f in SIZES:
            s = ST.simulate(r, rate, 5, f, tp, tl, 3000)
            out[f"{name} 1/{round(1 / f)}"] = s
            print(f"  {name:<32}{'1/' + str(round(1 / f)):>6}{s['ruin']:>8.1%}{s['dd50']:>8.1%}{s['dd30']:>8.1%}{s['median_cagr'] * 100:>14.1f}%"
                  f"{s['p5_cagr'] * 100:>16.1f}%{s['median_mdd'] * 100:>16.1f}%")
    print("  (ruin: the R5 money reaches 0; the simulation ignores the volume caps, so returns run high: the risk columns are the point)")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "stress_test.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
