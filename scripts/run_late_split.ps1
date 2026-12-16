# D-147 (2026-12-15): D-144's steps 2b and 2a in one run: pin, then measure all four features.
#  1. scripts\download_late_sources.py: LIST and SIZE Open Targets' credible_set and SEC's
#     form indexes and Financial Statement Data Sets; stop with nothing downloaded if the total
#     is over -MaxGB or would leave under 5 GB free; else pin them (a rerun resumes; once pinned
#     it only verifies). SEC asks for a contact email: -Contact, else git user.email.
#  2. audit\probe_late_split.py: the late split's sizes (the 1,000 rule) and the coverage of
#     G7, GD, SP and SF; the SP/SF hand-check sample into this run's folder.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_late_split.ps1
param([string]$Contact = '', [double]$MaxGB = 15)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) {
    try { $Contact = (& git -C $RepoRoot config user.email) } catch { $Contact = '' }
}
if (-not $Contact) {
    throw 'No contact email: pass -Contact you@yourdomain (SEC asks for one in the User-Agent).'
}
$R = New-RunFolder 'late_split'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py '2b: size and pin' (Out-Name 'download_late_sources') @('scripts\download_late_sources.py', '--contact', $Contact, '--max-gb', "$MaxGB") | Out-Null
Get-Content (Out-Name 'download_late_sources') -Tail 12 | Write-Host
Invoke-Py '2a: sizes and coverage' (Out-Name 'probe_late_split') @('audit\probe_late_split.py', '--sample-out', $R) | Out-Null
Get-Content (Out-Name 'probe_late_split') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
