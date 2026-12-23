# D-194 (2026-12-22): the training-side importance report for the frozen registration-only endpoint met model
# (audit\importance_report.py). Local only, report-only; the test side is never read. About 20 to 40 minutes.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_importance.ps1 [-SkipGate]
param([switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'importance'
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'importance report' (Out-Name 'importance_report') @('audit\importance_report.py', '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'importance_report') | Write-Host
Write-Host "`nDone. Send the folder $R (importance_report_*.txt, importance_features.csv)." -ForegroundColor Green
