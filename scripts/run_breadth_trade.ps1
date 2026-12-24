# D-207 (2026-12-24): the breadth trade (audit\breadth_trade.py): the primary and eight variations, one look each,
# rules fixed in services\breadth_trade.py before any return is read. Offline; reads no outcome label.
# Uses the latest *_breadth_prices run (its price census and tickers) unless -Prices is given. About 10 to 30 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_breadth_trade.ps1
param([string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$Prices = '', [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'breadth_trade'
"inputs: $Data; prices $Prices" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$t = @(); if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $t = @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
Invoke-Py 'the breadth trade' (Out-Name 'breadth_trade') (@('audit\breadth_trade.py', '--mapped', (Join-Path $Data 'market_reaction_reachable_mapped.csv'),
    '--census', (Join-Path $Prices 'price_cache_census.csv'), '--out-dir', $R) + $t) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'breadth_trade') | Write-Host
Write-Host "`nDone. Send the folder $R (breadth_trade_*.txt, breadth_trade.json)." -ForegroundColor Green
