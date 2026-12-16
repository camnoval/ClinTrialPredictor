# D-148 (2026-12-15): D-144's step 2d, selection on the late split's training side, for curated
# genetic support and sponsor public before registration, on endpoint met and advancement.
#  audit\compare_late_split.py: first reproduces D-143's V0 at the served boundary (stops if it
#  differs); recomputes sponsor public with v2's form fix and its coverage rule; then V0, V1 and
#  the coverage-only control on both looks in both families; the rule fixed before the run.
#  Downloads nothing (every pinned file is verified); the late test is never read.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_late_split_2d.ps1

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'late_split_2d'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py '2d: selection on the late training side' (Out-Name 'compare_late_split') @('audit\compare_late_split.py') | Out-Null
Get-Content (Out-Name 'compare_late_split') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
