# D-171 (2026-12-20): the news and release sites probe. Ten sites (BioSpace, Fierce Biotech, Fierce
# Pharma, GlobeNewswire, PR Newswire, Business Wire, Endpoints News, STAT, PMLive, Clinical Leader):
# each site's robots.txt, then only the sitemaps it lists or allows, one request a second, at most
# 30 minutes and 600 sitemaps per site; measured on the scorer's events, the readouts SEC missed,
# and coverage by label. Every answer cached (data\market\news_sitemaps); a rerun resumes. Up to
# about five hours; the computer is kept awake.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_news_probe.ps1 -Contact you@example.com
param([string]$Contact = '', [string]$From = 'latest', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "A contact email for the sites' logs: -Contact you@example.com" }
if ($From -eq 'latest') {
    $From = Get-ChildItem 'probe_results' -Directory -Filter '*_market_assign' | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName 'market_reaction_matched.csv') } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if (-not $From) { throw "No *_market_assign folder with market_reaction_matched.csv." }
$awake = $false
try {
    Add-Type -Namespace TrialPos -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [TrialPos.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null
    $awake = $true
} catch { Write-Host "note: could not keep the computer awake ($_)" -ForegroundColor Yellow }
try {
    $R = New-RunFolder 'news_probe'
    "events from $From" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    if ($SkipGate) {
        "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
    } else {
        Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
        Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
    }
    Invoke-Py 'news and release sites probe' (Out-Name 'probe_news_sites') @('audit\probe_news_sites.py', '--assign-dir', $From, '--out-dir', $R, '--contact', $Contact) | Out-Null
    Get-Content (Out-Name 'probe_news_sites') -Tail 40 | Write-Host
    Write-Host "`nDone. Send the folder $R (probe_news_sites_*.txt, news_sites_probe.csv, news_sites_hits.csv)." -ForegroundColor Green
} finally {
    if ($awake) { [TrialPos.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null }
}
