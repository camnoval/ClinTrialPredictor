# D-199 (2026-12-22): step 5, the backtest (audit\backtest_s11.py): S11 on every verified, priced readout under $10
# billion, both eras, rules fixed before any return of these events is read. Local only; a few minutes. It stops
# BEFORE reading any return unless the events reach 591 at worth (the gate), and stops if a queue is unanswered.
# Run from the repo root, after the assistant's labels (docs\market_reaction\verify_sheet_*_assistant.csv) are in:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_backtest.ps1
param([string]$Price = '', [string]$Assign = 'probe_results\20261222_0930_history_assign',
      [string]$SizeDir = 'probe_results\20261220_1748_company_size', [string]$Rolling = 'probe_results\20261221_0000_rolling_origin',
      [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Price) {
    $p = Get-ChildItem probe_results -Directory -Filter '*_price_history' | Where-Object { Test-Path (Join-Path $_.FullName 'priced_queue.csv') } |
         Sort-Object Name | Select-Object -Last 1
    if (-not $p) { throw "no finished *_price_history run (priced_queue.csv) in probe_results" }
    $Price = Join-Path 'probe_results' $p.Name
}
$R = New-RunFolder 'backtest'
"prices from $Price; queues $Assign; sizes $SizeDir; predictions $Rolling" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'the backtest' (Out-Name 'backtest_s11') @('audit\backtest_s11.py', '--assign-dir', $Assign, '--price-dir', $Price,
    '--size-dir', $SizeDir, '--rolling-dir', $Rolling, '--out-dir', $R) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'backtest_s11') | Write-Host
Write-Host "`nDone. Send the folder $R (backtest_s11_*.txt, backtest_events.csv)." -ForegroundColor Green
