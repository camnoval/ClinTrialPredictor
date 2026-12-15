# D-145 (2026-12-14): THE STANDING RE-TEST of genetic support, run at EVERY data refresh (a new
# AACT snapshot, a new Open Targets release pinned, or relabelled targets), and logged in the
# handoff each time with the run folder. Genetic support is a newer signal: as newer trials
# read out and join the training side, it may earn its weight; this run decides, by the rules
# fixed before any result, whether it does.
#  1. audit\probe_genetic_support.py     step 2: dating audit, disease bridge, as-of support
#  2. audit\compare_genetic_support.py   step 3: V0 / V1 / VC on the training side (D-143 rule).
#     If V1 PASSES, genetic support becomes a candidate FEATURE for a logged test-side attempt
#     and the adjustment below retires.
#  3. audit\compare_genetic_adjustment.py  step 3b: the targeted adjustment (D-145 rule), the
#     fallback while the feature does not pass.
# Reads the pinned release (pass -Release when more than one is pinned); the test side is never
# read; writes nothing under data\.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_genetic_retest.ps1
param([string]$Release = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'genetic_retest'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$Rel = @()
if ($Release) { $Rel = @('--release', $Release) }
Invoke-Py 'step 2: as-of support' (Out-Name 'probe_genetic_support') (@('audit\probe_genetic_support.py') + $Rel) | Out-Null
Get-Content (Out-Name 'probe_genetic_support') -Tail 12 | Write-Host
Invoke-Py 'step 3: the feature' (Out-Name 'compare_genetic_support') (@('audit\compare_genetic_support.py') + $Rel) | Out-Null
Get-Content (Out-Name 'compare_genetic_support') -Tail 12 | Write-Host
Invoke-Py 'step 3b: the adjustment' (Out-Name 'compare_genetic_adjustment') (@('audit\compare_genetic_adjustment.py') + $Rel) | Out-Null
Get-Content (Out-Name 'compare_genetic_adjustment') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
