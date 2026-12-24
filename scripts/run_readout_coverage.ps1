# D-202 (2026-12-23): stage 1 of the readout-time route (audit\coverage_readout_time.py): what each traded trial's
# company filed before the readout. Coverage only: it reads no score, prediction or return. Local; minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_readout_coverage.ps1
param([string]$Events = 'probe_results\20261223_0008_backtest', [string]$Price = 'probe_results\20261222_1723_price_history',
      [string]$SizeDir = 'probe_results\20261220_1748_company_size', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'readout_coverage'
"events from $Events; ciks from $Price and $SizeDir" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'stage 1 coverage' (Out-Name 'coverage_readout_time') @('audit\coverage_readout_time.py', '--events-dir', $Events,
    '--price-dir', $Price, '--size-dir', $SizeDir, '--out-dir', $R) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'coverage_readout_time') | Write-Host
Write-Host "`nDone. Send the folder $R (coverage_readout_time_*.txt, coverage_by_event.csv, timing_candidates.csv)." -ForegroundColor Green
