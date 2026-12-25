# D-212 (2026-12-24): R5's hedge (chosen on 2017-21 by a rule fixed in the code, checked on 2022-26) and the POWERED 2009-16
# test (sized before any return is read: under 50 R5 trades it stops). The hedge study is offline but for one Yahoo request
# (IWC); the history test reads the 2009-16 filers' registration statements from SEC (minutes) and prices their symbols
# (Yahoo, then Tiingo with TIINGO_TOKEN at 48 an hour: possibly hours; every answer is cached, so a rerun resumes).
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_d212.ps1 -Contact you@example.com [-Offline] [-SkipHistory]
#   -Offline: prices from the caches already on disk only (no Yahoo or Tiingo request); the run says what is missing.
param([string]$Contact = '', [string]$Events = '', [string]$Data = 'probe_results\20261223_2105_breadth_data',
      [string]$History = 'probe_results\20261222_0804_history_corpus', [string]$Prices = '', [switch]$SkipGate, [switch]$SkipHistory, [switch]$Offline)
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Events) { $Events = Join-Path (Get-ChildItem probe_results -Directory -Filter '*_registry_events' | Sort-Object Name | Select-Object -Last 1).FullName 'registry_events.csv' }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'd212'
"inputs: events $Events; $Data; $History; prices $Prices; TIINGO_TOKEN set: $([bool]$env:TIINGO_TOKEN)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$t = @(); if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $t = @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
$census = Join-Path $Prices 'price_cache_census.csv'
Invoke-Py 'step 1: R5 hedge study' (Out-Name 'hedge_study') (@('audit\hedge_study.py', '--events', $Events, '--mapped',
    (Join-Path $Data 'market_reaction_reachable_mapped.csv'), '--census', $census, '--out-dir', $R) + $t) -Ok @(0) | Out-Null
Get-Content (Out-Name 'hedge_study') | Write-Host
if (-not $SkipHistory) {
    Invoke-Py 'step 2: the powered 2009-16 test (sized first)' (Out-Name 'history_powered') (@('audit\history_powered.py', '--mapped',
        (Join-Path $Data 'market_reaction_reachable_mapped.csv'), (Join-Path $History 'market_reaction_reachable_mapped.csv'),
        '--census', $census, '--contact', $Contact, '--out-dir', $R) + $t + $(if ($Offline) { @('--offline') } else { @() })) -Ok @(0, 1) | Out-Null
    Get-Content (Out-Name 'history_powered') | Write-Host
}
Write-Host "`nDone. Send the folder $R (the *.txt files, hedge_study.json, history_powered.json)." -ForegroundColor Green
