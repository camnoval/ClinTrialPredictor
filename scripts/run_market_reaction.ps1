# D-154 (2026-12-16): the market reaction test, step 1 (sizing: counts only, no prices, no returns),
# and D-159's step 2 (announcement days; report-only, no prices, no returns).
#  1. scripts\download_sec_tickers.py: pin SEC's current ticker file (about 1 MB) into
#     data\market\ with a manifest; once pinned it only verifies. SEC asks for a contact email
#     in the User-Agent: -Contact, else this repo's git user.email. Sent to SEC only, not stored.
#  2. audit\probe_market_reaction.py: the pre-readout population, the reach funnel to a stock
#     (small, big, combined), the label-gap rule fixed before the run, step 2's budget; the
#     reachable trials (no labels) into this run's folder.
# The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_reaction.ps1
param([string]$Contact = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) {
    try { $Contact = (& git -C $RepoRoot config user.email) } catch { $Contact = '' }
}
if (-not $Contact) {
    throw 'No contact email: pass -Contact you@yourdomain (SEC asks for one in the User-Agent).'
}
$R = New-RunFolder 'market_reaction'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'SEC ticker file (pin)' (Out-Name 'download_sec_tickers') @('scripts\download_sec_tickers.py', '--contact', $Contact) | Out-Null
Get-Content (Out-Name 'download_sec_tickers') | Write-Host
Invoke-Py 'step 1: sizing' (Out-Name 'probe_market_reaction') @('audit\probe_market_reaction.py', '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'probe_market_reaction') | Write-Host
# D-159: step 2, each reachable US-route trial's announcement day by SEC full-text search
# (about 30 to 60 minutes the first time; the cache in data\market\efts\ makes a rerun fast)
Invoke-Py 'step 2: announcement days' (Out-Name 'find_announcements') @('audit\find_announcements.py', '--run-dir', $R, '--contact', $Contact) | Out-Null
Get-Content (Out-Name 'find_announcements') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
