# D-211 (2026-12-24): the frozen D-210 rules on 2009-16 (pre-registered, out of sample), and the price-artefact audit of the
# 2022-25 confirmation trades (a diagnostic). Offline: the caches and the SEC form indexes on disk. About 5 to 20 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_history_audit.ps1
param([string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$History = 'probe_results\20261222_0804_history_corpus',
      [string]$Prices = '', [string]$Confirm = '', [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
if (-not $Confirm) { $Confirm = (Get-ChildItem probe_results -Directory -Filter '*_confirm_financing' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'history_audit'
"inputs: $Data; $History; prices $Prices; confirmation $Confirm" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$t = @(); if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $t = @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
Invoke-Py 'step 1: the frozen rules on 2009-16' (Out-Name 'history_financing') (@('audit\history_financing.py', '--mapped',
    (Join-Path $Data 'market_reaction_reachable_mapped.csv'), (Join-Path $History 'market_reaction_reachable_mapped.csv'),
    '--census', (Join-Path $Prices 'price_cache_census.csv'), '--out-dir', $R) + $t) -Ok @(0) | Out-Null
Get-Content (Out-Name 'history_financing') | Write-Host
Invoke-Py 'step 2: price artefacts in the confirmation trades' (Out-Name 'artefact_audit') (@('audit\artefact_audit.py', '--trades',
    (Join-Path $Confirm 'confirmation_trades.csv'), '--census', (Join-Path $Prices 'price_cache_census.csv'), '--out-dir', $R) + $t) -Ok @(0) | Out-Null
Get-Content (Out-Name 'artefact_audit') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, history.json, artefact_audit.csv)." -ForegroundColor Green
