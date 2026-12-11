# D-137 (2026-12-10): genetic support, step 1b, in one run.
#  1. scripts\download_open_targets.py: download and pin Open Targets' release (about 540 MB of
#     26.12) into data\open_targets\<release>\, with a manifest of every file's SHA-256; a rerun
#     resumes, and once pinned only verifies.
#  2. audit\probe_ot_coverage.py: D-134's rules rerun with Open Targets' mechanisms (manual;
#     manual and electronic); each genetic source's date fill. Reads only allow-listed fields.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_open_targets_1b.ps1
param([string]$Release = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'open_targets_1b'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$Rel = @()
if ($Release) { $Rel = @('--release', $Release) }
Invoke-Py 'download (pin)' (Out-Name 'download_open_targets') (@('scripts\download_open_targets.py') + $Rel) | Out-Null
Get-Content (Out-Name 'download_open_targets') -Tail 3 | Write-Host
Invoke-Py 'coverage on Open Targets' (Out-Name 'probe_ot_coverage') (@('audit\probe_ot_coverage.py') + $Rel) | Out-Null
Get-Content (Out-Name 'probe_ot_coverage') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
