"""D-211 (2026-12-24, the owner: "i could make a page and sell access to it after the fact"): a static page of D-210 R5's
signals, built ONLY from the append-only ledger (data\\live\\signals_log.csv) and sizing log (data\\live\\sizing_log.csv), so
the record shown is the record as it was first seen: every signal, the skipped and the missed ones too. A signal's result
is its short-and-hedge return from real closes (entry at the close of its entry day; to its exit, or to the latest close
while open), before costs, with the after-costs figure beside: 1% a round trip and the borrow fee IBKR quoted on the day
(data\\live\\borrow_log.csv, D-212), or 50% a year when no quote was logged. Each R5 signal also says whether it was
EXECUTABLE that day (shares to lend, a fee at most 100%). Writes site\\index.html and site\\signals.csv.

  .venv\\Scripts\\python.exe audit\\publish_signals.py [--out site]
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "audit"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from trial_pos.services import edgar_live as EL  # noqa: E402
from trial_pos.services import financing_paths as FPS  # noqa: E402
from trial_pos.services import financing_rules as FR  # noqa: E402

LIVE = ROOT / "data" / "live"
R5_HOLD = next(r for r in FR.RULES if r.name == "R5").hold
CSS = """:root{--bg:#fbfbf9;--fg:#1d1d1b;--mute:#6b6b66;--line:#deded8;--pos:#1f7a4d;--neg:#b03a2e;--card:#ffffff}
@media (prefers-color-scheme: dark){:root{color-scheme:dark;--bg:#141413;--fg:#ecebe6;--mute:#9c9b95;--line:#33332f;--pos:#5cc08b;--neg:#e5786d;--card:#1c1c1a}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;margin:0;padding:32px;max-width:1100px}
h1{font-size:24px;margin:0 0 4px}p.sub{color:var(--mute);margin:0 0 24px}.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px;min-width:150px}.card b{display:block;font-size:20px}
table{border-collapse:collapse;width:100%;background:var(--card)}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;font-size:13px}
th{color:var(--mute);font-weight:600}.pos{color:var(--pos)}.neg{color:var(--neg)}.mute{color:var(--mute)}footer{color:var(--mute);font-size:12px;margin-top:28px}"""


def results(rows, sizing, prices, today: date, borrow=()):
    """One line a kept S-1/F-1 signal: status and result. prices.get(symbol, today) -> (bars, name)."""
    size = {r["accession"]: r for r in sizing}
    bor = {r["accession"]: r for r in borrow}
    xb = {d: b[1] for d, b in prices.get("XBI", today)[0].items()}
    out = []
    for r in rows:
        if r["signal"] not in ("SHORT", "MISSED"):
            continue
        s = size.get(r["accession"], {})
        b = bor.get(r["accession"], {})
        line = dict(filing_date=r["filing_date"], company=r["company"], ticker=r["ticker"], form=r["form"], entry_date=r["entry_date"],
                    exit_date=r["exit_date"], first_seen=r["first_seen_utc"], result=None, status="",
                    executable="" if not b else ("yes" if b.get("executable") in ("True", True) else "no: " + (b.get("why") or "")),
                    fee=b.get("fee", ""))
        if r["signal"] == "MISSED":
            line["status"] = "missed (first seen after its entry day)"
        elif s.get("qualifies") not in ("True", True):
            line["status"] = "skipped: " + (s.get("why") or "not checked")
        elif date.fromisoformat(r["entry_date"]) > today:
            line["status"] = "to enter"
        else:
            bars, _n = prices.get(r["ticker"], today)
            px = FPS.build(bars, xb, today) if bars and xb else None
            e = FPS.entry(px, date.fromisoformat(r["filing_date"])) if px else None
            if not e:
                line["status"] = "no price: check"
            else:
                pth, gone = FPS.path(px, e)
                done = date.fromisoformat(r["exit_date"]) <= today
                k = sum(1 for d in px.days[e[0] + 1:] if d <= min(today, date.fromisoformat(r["exit_date"])))
                g = 0.0 if gone and k < R5_HOLD and done else (float(pth[k - 1]) if k else 0.0)
                days = (min(today, date.fromisoformat(r["exit_date"])) - date.fromisoformat(r["entry_date"])).days
                fee = float(line["fee"]) / 100 if line["fee"] not in ("", None) else None
                cost = fee * days / 360 if fee is not None else FR.BORROW * k / 252
                line.update(result=g, net=g - FR.ROUND_TRIP - cost, status="closed" if done else f"open ({k} of {R5_HOLD} days)")
        out.append(line)
    return out


def predictions_section(upcoming, freeze: dict) -> str:
    """D-213: the frozen trial forecasts for listed companies reading out soon (outcome forecasts, not trading signals)."""
    if not upcoming:
        return ""
    rows = "".join(
        f"<tr><td>{html.escape(r['primary_completion_date'])}{' (est.)' if 'estim' in r['primary_completion_date_type'].lower() or 'antic' in r['primary_completion_date_type'].lower() else ''}</td>"
        f"<td>{html.escape(r['company'])}</td><td>{html.escape(r['ticker'])}</td><td>{html.escape(r['phase'])}</td>"
        f"<td><a href='https://clinicaltrials.gov/study/{html.escape(r['nct_id'])}'>{html.escape(r['nct_id'])}</a></td>"
        f"<td><b>{float(r['prediction']):.0%}</b></td><td class='mute'>{float(r['phase_rate']):.0%}</td></tr>" for r in upcoming)
    return f"""<h2 style="margin-top:36px">Trial outcome forecasts: listed biotechs reading out soon</h2>
<p class="sub">The chance each trial meets its primary endpoint, from a model that sees only what was registered (AUROC 0.70 on 3,950 held-out
trials, calibrated). Frozen on {html.escape(str(freeze.get('as_of', '')))} before these trials read out; the full file's SHA-256 is
<code>{html.escape(str(freeze.get('sha256', '')))}</code>, so anyone can check later that no forecast was changed. These are forecasts of
clinical results, NOT trading signals: tested four ways, the market already prices what they know.</p>
<table><tr><th>primary completion</th><th>company</th><th>ticker</th><th>phase</th><th>trial</th><th>forecast: meets endpoint</th><th>phase base rate</th></tr>
{rows}</table>"""


def page(lines, confirmation: dict, built: str, extra: str = "") -> str:
    closed = [x for x in lines if x["status"] == "closed"]
    execd = [x for x in closed if x.get("executable") == "yes"]
    emean = np.mean([x["net"] for x in execd]) if execd else float("nan")
    openp = [x for x in lines if x["status"].startswith("open")]
    mean = np.mean([x["net"] for x in closed]) if closed else float("nan")
    wins = np.mean([x["net"] > 0 for x in closed]) if closed else float("nan")
    f = lambda v: "" if v is None or not np.isfinite(v) else f"{v * 100:+.1f}%"          # noqa: E731
    cls = lambda v: "" if v is None or not np.isfinite(v) else ("pos" if v > 0 else "neg")   # noqa: E731
    c = (confirmation.get("confirmation") or {}).get("R5", {})
    fw = (confirmation.get("forward") or {}).get("R5", {})
    rows = "".join(
        f"<tr><td>{html.escape(x['filing_date'])}</td><td>{html.escape(x['company'])}</td><td>{html.escape(x['ticker'])}</td>"
        f"<td>{html.escape(x['form'])}</td><td>{html.escape(x['entry_date'])}</td><td>{html.escape(x['exit_date'])}</td>"
        f"<td>{html.escape(x['status'])}</td><td class='mute'>{html.escape(x.get('executable') or '')}</td>"
        f"<td class='{cls(x.get('result'))}'>{f(x.get('result'))}</td>"
        f"<td class='{cls(x.get('net'))}'>{f(x.get('net'))}</td><td class='mute'>{html.escape(x['first_seen'][:16])}</td></tr>"
        for x in sorted(lines, key=lambda x: x["filing_date"], reverse=True))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>S-1/F-1 short signals (D-210 R5)</title><style>{CSS}</style></head><body>
<h1>Biotech financing short signals</h1>
<p class="sub">Rule R5: short a biotech filing an S-1 or F-1 at the close of the next trading day, unless its stock already fell over 12.7% in the
prior 20 trading days; hedge with XBI; cover after 60 trading days. Every signal since the record began, as first seen. Built {html.escape(built)}.</p>
<div class="cards"><div class="card">closed signals<b>{len(closed)}</b></div><div class="card">mean, after 1% and 50% borrow<b class="{cls(mean)}">{f(mean)}</b></div>
<div class="card">executable on the day (closed)<b>{len(execd)}{'' if not execd else ' · ' + f(emean)}</b></div>
<div class="card">winning share<b>{'' if not np.isfinite(wins) else f'{wins:.0%}'}</b></div><div class="card">open<b>{len(openp)}</b></div>
<div class="card">2022-25 test (98 trades)<b>{f(c.get('net'))}</b></div><div class="card">2026 test (17 trades)<b>{f(fw.get('net'))}</b></div></div>
<table><tr><th>filed</th><th>company</th><th>ticker</th><th>form</th><th>entry</th><th>exit</th><th>status</th><th>executable</th><th>result</th><th>after costs</th><th>first seen (UTC)</th></tr>
{rows}</table>
{extra}
<footer>Research, not investment advice; not an offer to buy or sell any security. Short selling can lose more than the amount invested, and the
cost and availability of borrowing small companies' shares vary widely and can change daily. Results before costs come from closing prices; the
after-costs column takes 1% a round trip and the borrow fee quoted on the day (50% a year where none was logged). Past results, tested or
live, do not promise future ones.</footer></body></html>"""


def main(prices_factory=None, clock=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", type=Path, default=LIVE / "signals_log.csv")
    ap.add_argument("--sizing", type=Path, default=LIVE / "sizing_log.csv")
    ap.add_argument("--confirmation", type=Path, default=LIVE / "confirmation_D-210.json")
    ap.add_argument("--borrow-log", type=Path, default=LIVE / "borrow_log.csv")
    ap.add_argument("--upcoming", type=Path, default=LIVE / "predictions_upcoming.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    args = ap.parse_args()
    now = clock() if clock else datetime.now(timezone.utc)
    today = EL.ny_today(now)
    if prices_factory is None:
        import edgar_monitor as M
        prices_factory = M.LivePrices
    prices = prices_factory(LIVE / "prices")
    rows = EL.read_ledger(args.ledger)
    sizing = EL.read_ledger(args.sizing)
    conf = json.loads(args.confirmation.read_text(encoding="utf-8")) if args.confirmation.exists() else {}
    lines = results(rows, sizing, prices, today, EL.read_ledger(args.borrow_log))
    args.out.mkdir(parents=True, exist_ok=True)
    upcoming = EL.read_ledger(args.upcoming)
    fz = args.upcoming.parent / "predictions_freeze.json"
    extra = predictions_section(upcoming, json.loads(fz.read_text(encoding="utf-8")) if fz.exists() else {})
    (args.out / "index.html").write_text(page(lines, conf, now.isoformat(timespec="minutes"), extra), encoding="utf-8")
    with (args.out / "signals.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=["filing_date", "company", "ticker", "form", "entry_date", "exit_date", "status", "executable",
                                          "fee", "result", "net", "first_seen"])
        w.writeheader()
        for x in lines:
            w.writerow({k: x.get(k, "") for k in w.fieldnames})
    print(f"page written: {args.out / 'index.html'} ({len(lines)} signals; closed {sum(x['status'] == 'closed' for x in lines)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
