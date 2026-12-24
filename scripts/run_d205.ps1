# D-205 (2026-12-23): the three levers in one probe (audit\probe_d205.py): (a) the yearly refits and the
# small-sponsor recipe on outcomes, (c) the assumptions and each design's power, (b) the one trade look.
# Local; about 20 to 60 minutes (eighteen refits and the resamples).
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_d205.ps1
param([string]$Backtest = 'probe_results\20261223_0008_backtest', [string]$Coverage = 'probe_results\20261223_1134_readout_coverage',
      [string]$Clean = 'probe_results\20261220_2322_clean_jump', [string]$Price = 'probe_results\20261222_1723_price_history',
      [string]$Matched = 'probe_results\20261220_1435_market_assign', [string]$History = 'probe_results\20261222_0930_history_assign',
      [string]$Rolling = 'probe_results\20261221_0000_rolling_origin', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'd205'
"inputs: $Backtest; $Coverage; $Clean; $Price; $Matched; $History; $Rolling" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'D-205 probe' (Out-Name 'probe_d205') @('audit\probe_d205.py', '--backtest-dir', $Backtest, '--coverage-dir', $Coverage,
    '--clean-dir', $Clean, '--price-dir', $Price, '--matched-dir', $Matched, '--history-dir', $History,
    '--rolling-dir', $Rolling, '--out-dir', $R) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'probe_d205') | Write-Host
Write-Host "`nDone. Send the folder $R (probe_d205_*.txt, d205.json; d205_events.csv holds returns, keep it on your machine)." -ForegroundColor Green
