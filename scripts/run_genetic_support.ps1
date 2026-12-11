# D-140 (2026-12-11): genetic support, step 2 (endpoint met), in one run.
#  audit\probe_genetic_support.py: 2a the dating audit of the nine genetic sources; 2b the
#  disease bridge (MONDO -> Open Targets ids -> descendants, broad nodes excepted); 2c the
#  as-of support (headline: eight sources, GWAS a diagnostic), with every rule's verdict.
#  Reads the pinned release (data\open_targets\26.12\, verified first); downloads nothing,
#  writes nothing under data\. Reading about 8 million evidence rows takes a few minutes.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_genetic_support.ps1
param([string]$Release = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'genetic_support'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$Rel = @()
if ($Release) { $Rel = @('--release', $Release) }
Invoke-Py 'genetic support, step 2' (Out-Name 'probe_genetic_support') (@('audit\probe_genetic_support.py') + $Rel) | Out-Null
Get-Content (Out-Name 'probe_genetic_support') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
