# D-206 (2026-12-23): the breadth design, step 1 (audit\probe_breadth.py). Outcomes only: no price or return read.
# Local; about 5 to 15 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_breadth.ps1
param([string]$Recent = 'probe_results\20261220_1435_market_assign', [string]$History = 'probe_results\20261222_0804_history_corpus',
      [string]$Backtest = 'probe_results\20261223_0008_backtest', [string]$Clean = 'probe_results\20261220_2322_clean_jump',
      [string]$Rolling = 'probe_results\20261221_0000_rolling_origin', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'breadth'
"inputs: $Recent; $History; $Backtest; $Clean; $Rolling" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'breadth step 1' (Out-Name 'probe_breadth') @('audit\probe_breadth.py', '--recent-dir', $Recent, '--history-dir', $History,
    '--backtest-dir', $Backtest, '--clean-dir', $Clean, '--rolling-dir', $Rolling, '--out-dir', $R) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'probe_breadth') | Write-Host
Write-Host "`nDone. Send the folder $R (probe_breadth_*.txt; breadth_universe.csv holds scores and posted labels, no returns)." -ForegroundColor Green
