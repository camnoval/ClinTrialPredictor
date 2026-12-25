"""D-211 (2026-12-24): a diagnostic of D-210's confirmation trades for price artefacts (D-210 RESULT: one R3 trade lost 2,450%,
a 25-fold move that split_flag could not see). Each trade's window is checked for a one-day move of 3x or more in either
direction (financing_paths.jumps) and against the other vendor's prices where both are cached. Verdicts are NOT changed:
the confirmation ran once; this says how much of each rule's mean rests on suspect windows.

  .venv\\Scripts\\python.exe audit\\artefact_audit.py --trades <confirmation_trades.csv> --census <census> --tickers <tickers> --out-dir <run folder>
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import financing_paths as FPA  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402
from trial_pos.services.report_format import rule as banner  # noqa: E402

CUT = date(2026, 12, 15)
VENDOR_GAP = 0.15


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trades", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    ap.add_argument("--tickers", type=Path, nargs="*", default=[])
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    banner("D-211: PRICE ARTEFACTS IN D-210'S CONFIRMATION TRADES (a diagnostic; no verdict changes)")
    bars, other, xbi, _c = FPA.price_sources(args.census, args.tickers)
    xb = {k: v for k, v in xbi.items() if k <= CUT}
    mode = {r.name: r.mode for r in FR.RULES}
    memo, out = {}, []
    with args.trades.open(encoding="utf-8-sig", newline="") as h:
        trades = list(csv.DictReader(h))
    for t in trades:
        c, d0, days = int(t["cik"]), date.fromisoformat(t["day0"]), int(t["days"])
        key = (c, d0.year)
        if key not in memo:
            got = bars(*key)
            o = other(*key)
            memo[key] = (FPS.build(got[1], xb, CUT) if got else None, FPS.build(o, xb, CUT) if o else None)
        p, q = memo[key]
        why = []
        if p is not None:
            e = FPS.entry(p, d0, mode.get(t["rule"], FPS.CLOSE1))
            if e:
                js = FPS.jumps(p, e[0], e[0] + days)
                if js:
                    why.append("one-day move of 3x or more on " + ", ".join(f"{p.days[j]} ({p.close[j] / p.close[j - 1]:.1f}x)" for j in js))
                if q is not None:
                    e2 = FPS.entry(q, d0, mode.get(t["rule"], FPS.CLOSE1))
                    g2 = FPS.trade(*FPS.path(q, e2), days)[0] if e2 else None
                    if g2 is not None and abs(g2 - float(t["gross"])) > VENDOR_GAP:
                        why.append(f"the other vendor gives {g2 * 100:+.0f}%")
        out.append(dict(t, suspect="; ".join(why)))
    by = defaultdict(list)
    for t in out:
        by[(t["look"], t["rule"])].append(t)
    print(f"  {'look':<9}{'rule':<6}{'trades':>7}{'suspect':>8}{'mean gross':>12}{'without suspects':>18}")
    for (look, rule), ts in sorted(by.items()):
        g = np.array([float(t["gross"]) for t in ts])
        k = np.array([float(t["gross"]) for t in ts if not t["suspect"]])
        print(f"  {look:<9}{rule:<6}{len(ts):>7}{len(ts) - len(k):>8}{g.mean() * 100:>+11.1f}%{(k.mean() * 100 if len(k) else float('nan')):>+17.1f}%")
    print("\n  suspect trades:")
    seen = set()
    for t in out:
        if t["suspect"] and (t["cik"], t["day0"]) not in seen:
            seen.add((t["cik"], t["day0"]))
            print(f"    CIK {t['cik']} filed {t['day0']} ({t['rule']} {float(t['gross']) * 100:+.0f}%): {t['suspect']}")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "artefact_audit.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(out[0]) if out else ["suspect"])
        w.writeheader()
        w.writerows(out)
    print("  written artefact_audit.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
