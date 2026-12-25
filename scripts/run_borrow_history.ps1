# D-213 (2026-12-24): R5's 2022-26 trades on the borrow fees Interactive Brokers actually charged (historical FEE_RATE, about
# 3 years back), pre-registered in audit\borrow_history.py. Needs TWS or IB Gateway running and logged in, its API enabled
# (Configure > API > Settings: Enable ActiveX and Socket Clients; read-only is enough), and ib_async in the .venv:
#   .venv\Scripts\python.exe -m pip install ib_async
#   .venv\Scripts\python.exe scripts\lock_env.py --write --note "D-213: ib_async for IBKR's fee history"
# Paced under IB's limit (60 requests in 10 minutes): about 10 to 20 minutes; fees are cached in data\live\borrow_hist.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_borrow_history.ps1 [-Port 7497]   (7496 for a live TWS)
param([int]$Port = 7497, [string]$Confirm = '', [string]$Prices = '', [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Confirm) { $Confirm = (Get-ChildItem probe_results -Directory -Filter '*_confirm_financing' | Sort-Object Name | Select-Object -Last 1).FullName }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'borrow_history'
"inputs: confirmation $Confirm; prices $Prices; port $Port" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'R5 on the fees IBKR charged' (Out-Name 'borrow_history') @('audit\borrow_history.py', '--trades', (Join-Path $Confirm 'confirmation_trades.csv'),
    '--tickers', (Join-Path $Prices 'universe_tickers.csv'), '--census', (Join-Path $Prices 'price_cache_census.csv'), '--out-dir', $R,
    '--port', "$Port") -Ok @(0, 1) | Out-Null
Get-Content (Out-Name 'borrow_history') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, borrow_history.json, borrow_history_trades.csv)." -ForegroundColor Green
