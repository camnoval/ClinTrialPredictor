# D-150 (2026-12-15): D-144's step 2e, the ONE look at advancement's late test, for recent
# financing (D-149's only candidate). audit\score_late_test.py is the only code that parses the
# late test's labels: run this once and log it.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_late_test.ps1

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'late_test'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py '2e: the one late-test look' (Out-Name 'score_late_test') @('audit\score_late_test.py') | Out-Null
Get-Content (Out-Name 'score_late_test') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
