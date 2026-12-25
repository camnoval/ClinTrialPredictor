# D-209/D-211 (2026-12-24): the live monitor for D-210 R5, once each trading day (after 5:30 pm New York is best), then the page.
#   1. audit\edgar_monitor.py: appends to data\live\signals_log.csv and data\live\sizing_log.csv (never rewritten); prints
#      R5's actions (enter with a size, skip with the reason, or missed). Needs -Contact (SEC's fair-access rule).
#   2. audit\upcoming_predictions.py (D-213): the frozen trial forecasts of listed companies reading out within six months.
#   3. audit\publish_signals.py: site\index.html and site\signals.csv from those files alone.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_monitor.ps1 -Contact you@example.com [-Equity 100000]
param([string]$Contact = '', [int]$Backfill = 10, [double]$Equity = 100000)
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'monitor'
Invoke-Py 'the live monitor (R5)' (Out-Name 'edgar_monitor') @('audit\edgar_monitor.py', '--contact', $Contact, '--backfill-days', "$Backfill",
    '--equity', "$Equity") -Ok @(0, 1) | Out-Null
Get-Content (Out-Name 'edgar_monitor') | Write-Host
$Fwd = (Get-ChildItem probe_results -Directory -Filter '*_forward' | Sort-Object Name | Select-Object -Last 1).FullName
$Px = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName
if ($Fwd -and (Test-Path (Join-Path $Fwd 'forward_predictions.csv'))) {
    Invoke-Py 'the frozen forecasts reading out soon' (Out-Name 'upcoming_predictions') @('audit\upcoming_predictions.py', '--forward', $Fwd,
        '--tickers', (Join-Path $Px 'universe_tickers.csv')) -Ok @(0) | Out-Null
    Get-Content (Out-Name 'upcoming_predictions') | Write-Host
}
Invoke-Py 'the signals page' (Out-Name 'publish_signals') @('audit\publish_signals.py') -Ok @(0) | Out-Null
Get-Content (Out-Name 'publish_signals') | Write-Host
foreach ($f in 'signals_log.csv', 'sizing_log.csv') { if (Test-Path "data\live\$f") { Copy-Item "data\live\$f" (Join-Path $R "snapshot_$f") } }
