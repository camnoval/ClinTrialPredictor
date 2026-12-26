# D-215 (2026-12-24): R5's risk. 1. the stress test (audit\stress_test.py): the real-fee trades of the latest D-213 run (v62 or later)
# under squeezes worse than any seen, at a tenth, a twentieth and a thirtieth a position; 2. the squeeze-risk filter
# (audit\squeeze_filter.py): explored on 2017-21, decided ONCE on 2022-26 by its pre-registered rule; adopted, the monitor skips
# signals with a readout likely in the hold. Offline (the caches, the monthly AACT slices). About 5 to 15 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_d215.ps1
param([string]$Events = '', [string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$Prices = '', [string]$Borrow = '',
      [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Events) { $Events = Join-Path (Get-ChildItem probe_results -Directory -Filter '*_registry_events' | Sort-Object Name | Select-Object -Last 1).FullName 'registry_events.csv' }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
if (-not $Borrow) { $Borrow = (Get-ChildItem probe_results -Directory -Filter '*_borrow_history' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'd215'
"inputs: events $Events; $Data; prices $Prices; borrow $Borrow" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'step 1: the stress test' (Out-Name 'stress_test') @('audit\stress_test.py', '--borrow', $Borrow, '--out-dir', $R) -Ok @(0) | Out-Null
Get-Content (Out-Name 'stress_test') | Write-Host
Invoke-Py 'step 2: the squeeze-risk filter (decided once)' (Out-Name 'squeeze_filter') @('audit\squeeze_filter.py', '--events', $Events, '--mapped',
    (Join-Path $Data 'market_reaction_reachable_mapped.csv'), '--census', (Join-Path $Prices 'price_cache_census.csv'), '--tickers',
    (Join-Path $Prices 'universe_tickers.csv'), '--out-dir', $R) -Ok @(0) | Out-Null
Get-Content (Out-Name 'squeeze_filter') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, stress_test.json, squeeze_filter.json)." -ForegroundColor Green
