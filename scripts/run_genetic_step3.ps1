# D-143 (2026-12-14): genetic support, step 3 (endpoint met): the direct test, training side only.
#  audit\compare_genetic_support.py: V0 the served features, V1 plus genetic support, VC plus a
#  candidate-only control, fitted on the inner training trials and scored on the validation
#  and early slices, both families; the rule fixed before the run prints its verdict.
#  Reads the pinned Open Targets release (verified first) and data\models\endpoint_met's served
#  feature list; the test side is never read; writes nothing under data\. About 8 million
#  evidence rows and twelve model fits: a few minutes.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_genetic_step3.ps1
param([string]$Release = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'genetic_step3'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$Rel = @()
if ($Release) { $Rel = @('--release', $Release) }
Invoke-Py 'genetic support, step 3' (Out-Name 'compare_genetic_support') (@('audit\compare_genetic_support.py') + $Rel) | Out-Null
Get-Content (Out-Name 'compare_genetic_support') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
