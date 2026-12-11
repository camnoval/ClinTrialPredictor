# D-135 (2026-12-10): two read-only probes in one run.
#  1. audit\probe_data_usage.py: everything under data\ against the D-122 manifest, by size,
#     and whether live code names it (seconds; hashes nothing).
#  2. audit\probe_open_targets.py: genetic support step 1a. Open Targets' listing and schemas
#     (index pages, HEAD requests and Parquet footer ranges only: no dataset is downloaded),
#     and how the training-side tested drugs could join it. Needs the internet.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_source_probes.ps1
#   ... -Release 26.12   (default: the newest release at or after 26.12)
param([string]$Release = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'source_probes'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'data usage' (Out-Name 'probe_data_usage') @('audit\probe_data_usage.py') | Out-Null
Get-Content (Out-Name 'probe_data_usage') | Write-Host
$OtArgs = @('audit\probe_open_targets.py')
if ($Release) { $OtArgs += @('--release', $Release) }
Invoke-Py 'open targets' (Out-Name 'probe_open_targets') $OtArgs | Out-Null
Get-Content (Out-Name 'probe_open_targets') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
