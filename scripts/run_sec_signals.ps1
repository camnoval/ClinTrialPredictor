# D-149 (2026-12-15): sponsor signals derived from the pinned SEC data, screened and selected
# on the late split's training side, for endpoint met and advancement (audit\compare_sec_signals.py):
#  a descriptive screen, D-144's coverage rule, then V0, V1 and the coverage-only control on both
#  looks in both families; the rules fixed before the run.
#  Downloads nothing (every pinned file is verified); the late test is never read.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_sec_signals.ps1

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'sec_signals'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'SEC signals: screen and selection' (Out-Name 'compare_sec_signals') @('audit\compare_sec_signals.py') | Out-Null
Get-Content (Out-Name 'compare_sec_signals') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
