# D-209 (2026-12-24): the financing paths as trades, then the live monitor's first pass.
#   1. audit\financing_paths.py: from information already on disk (D-208's event dates, the price caches; no download):
#      every filing path exactly, the S-1/F-1 short in every variant, the luck line, daily books, a RECOMMENDATION under
#      criteria fixed in the code, and the live universe (data\live\live_universe.csv). Discovery only: no price after
#      2021-12-31 is read. About 5 to 15 minutes.
#   2. audit\edgar_monitor.py: SEC's current filings plus the daily indexes of the last 10 days (backfilled rows say so),
#      appended to data\live\signals_log.csv. Needs -Contact (SEC's fair-access rule; kept out of every file).
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_financing_paths.ps1 -Contact you@example.com
param([string]$Contact = '', [string]$Events = '', [string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$Prices = '',
      [int]$Backfill = 10, [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Events) { $Events = Join-Path (Get-ChildItem probe_results -Directory -Filter '*_registry_events' | Sort-Object Name | Select-Object -Last 1).FullName 'registry_events.csv' }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'financing_paths'
"inputs: events $Events; $Data; prices $Prices; contact given: $([bool]$Contact)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$t = @(); if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $t = @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
Invoke-Py 'step 1: the financing paths as trades' (Out-Name 'financing_paths') (@('audit\financing_paths.py', '--events', $Events,
    '--mapped', (Join-Path $Data 'market_reaction_reachable_mapped.csv'), '--census', (Join-Path $Prices 'price_cache_census.csv'),
    '--out-dir', $R) + $t) -Ok @(0) | Out-Null
Get-Content (Out-Name 'financing_paths') | Write-Host
if ($Contact) {
    Invoke-Py 'step 2: the live monitor (current filings, last days backfilled)' (Out-Name 'edgar_monitor') @('audit\edgar_monitor.py',
        '--contact', $Contact, '--backfill-days', "$Backfill") -Ok @(0, 1) | Out-Null
    Get-Content (Out-Name 'edgar_monitor') | Write-Host
    if (Test-Path 'data\live\signals_log.csv') { Copy-Item 'data\live\signals_log.csv' (Join-Path $R 'signals_log_snapshot.csv') }
} else {
    Write-Host "step 2 skipped: no -Contact" -ForegroundColor Yellow
}
Write-Host "`nDone. Send the folder $R (the *.txt files, recommended_rules.json, financing_variants.csv, signals_log_snapshot.csv)." -ForegroundColor Green
