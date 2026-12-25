# D-214 (2026-12-24): R5 as it would have been traded in 2024-26 (IBKR's real fees from D-213's cache, the 100% cap, the volume
# caps) beside the S&P 500 (SPY) and XBI on the same days, their correlation, and 90/10 and 80/20 mixes. A description, not a
# test. Offline but for one Yahoo request (SPY); IB Gateway is NOT needed (the fees are read from the cache). About 2 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_r5_vs_index.ps1
param([string]$Events = '', [string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$Prices = '', [string]$Borrow = '',
      [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Events) { $Events = Join-Path (Get-ChildItem probe_results -Directory -Filter '*_registry_events' | Sort-Object Name | Select-Object -Last 1).FullName 'registry_events.csv' }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
if (-not $Borrow) { $Borrow = (Get-ChildItem probe_results -Directory -Filter '*_borrow_history' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'r5_vs_index'
"inputs: events $Events; $Data; prices $Prices; borrow $Borrow" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'R5 beside the S&P 500 and XBI' (Out-Name 'r5_vs_index') @('audit\r5_vs_index.py', '--events', $Events, '--mapped',
    (Join-Path $Data 'market_reaction_reachable_mapped.csv'), '--census', (Join-Path $Prices 'price_cache_census.csv'), '--tickers',
    (Join-Path $Prices 'universe_tickers.csv'), '--borrow', $Borrow, '--out-dir', $R) -Ok @(0) | Out-Null
Get-Content (Out-Name 'r5_vs_index') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, r5_vs_index.json)." -ForegroundColor Green
