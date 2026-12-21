# D-186 (2026-12-20): step 2, rolling-origin predictions for readouts of 2008 to 2016. The frozen
# registration-only endpoint met model refitted at each origin year on the outcomes known before it; the 2017
# origin must reproduce the frozen fit exactly. Local only: no network; no return or price is read.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_rolling_origin.ps1
param([switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'rolling_origin'
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$code = Invoke-Py 'the rolling origins' (Out-Name 'rolling_origin') @('audit\rolling_origin.py', '--out-dir', $R) -Ok @(0, 3)
Get-Content (Out-Name 'rolling_origin') | Write-Host
Write-Host "`nDone (exit $code). Send the folder $R." -ForegroundColor Green
