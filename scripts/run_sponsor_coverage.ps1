# D-142 (2026-12-11): sponsor resources, step 0, in one run.
#  1. scripts\download_sec_cik_list.py: pin SEC's cumulative CIK list (about 13 MB) into
#     data\sec\ with a manifest; once pinned it only verifies. SEC asks for a contact email in
#     the User-Agent: -Contact, else this repo's git user.email. Sent to SEC only, not stored.
#  2. audit\probe_sponsor_coverage.py: how many labelled trials have a lead sponsor that is an
#     SEC filer; the rules fixed before the run; the review sample into this run's folder.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_sponsor_coverage.ps1
param([string]$Contact = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) {
    try { $Contact = (& git -C $RepoRoot config user.email) } catch { $Contact = '' }
}
if (-not $Contact) {
    throw 'No contact email: pass -Contact you@yourdomain (SEC asks for one in the User-Agent).'
}
$R = New-RunFolder 'sponsor_coverage'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'SEC CIK list (pin)' (Out-Name 'download_sec_cik_list') @('scripts\download_sec_cik_list.py', '--contact', $Contact) | Out-Null
Get-Content (Out-Name 'download_sec_cik_list') | Write-Host
Invoke-Py 'sponsor coverage' (Out-Name 'probe_sponsor_coverage') @('audit\probe_sponsor_coverage.py', '--sample-out', $R) | Out-Null
Get-Content (Out-Name 'probe_sponsor_coverage') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
