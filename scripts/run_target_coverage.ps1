# D-134 (2026-12-10): genetic support, step 0: the coverage probe (audit\probe_target_coverage.py).
# Read-only and downloads nothing: checks the pinned DrugCentral release against
# data_sources.json, streams its act_table_full through pg_restore (no file written under
# data\), and reports how many labelled trials could carry a genetic-support value, against
# D-134's rules fixed before the run. The gate is skipped when nothing changed since the last
# GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_target_coverage.ps1
#   ... -PgRestore "$HOME\miniconda3\envs\pgtools\Library\bin\pg_restore.exe"   (the owner's)
param([string]$PgRestore = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'target_coverage'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$ProbeArgs = @('audit\probe_target_coverage.py')
if ($PgRestore) { $ProbeArgs += @('--pg-restore', $PgRestore) }
Invoke-Py 'coverage probe' (Out-Name 'probe_target_coverage') $ProbeArgs | Out-Null
Get-Content (Out-Name 'probe_target_coverage') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
