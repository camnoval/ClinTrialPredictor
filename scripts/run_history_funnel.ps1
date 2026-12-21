# D-187 (2026-12-21): step 3a, the history funnel: the readouts of 2009 to 2016 through D-154's reach funnel
# (industry sponsor, SEC filer, a periodic report, an 8-K or 6-K in the window, a current ticker), every stage
# by endpoint met label, and D-154's rule (the met-against-not-met gap at the reachable stage, at most 0.10).
# Counts only: no price, no return, no prediction. Local only: the pinned SEC indexes and ticker file.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_history_funnel.ps1
param([switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'history_funnel'
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'the history funnel' (Out-Name 'probe_market_reaction') @('audit\probe_market_reaction.py', '--population', 'history', '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'probe_market_reaction') | Select-Object -First 60 | Write-Host
Write-Host "`nDone. Send the folder $R (the full output is probe_market_reaction_*.txt)." -ForegroundColor Green
