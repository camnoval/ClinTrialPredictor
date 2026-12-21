# D-168 (2026-12-18): the overnight run. Two measurements, SEC first:
#  1. audit\search_all_filers.py: for every reachable trial of the widened population, SEC's
#     full-text search across ALL filers' 8-Ks and 6-Ks (NCT number, study codes, drug codes; wide
#     window), then the documents those hits name. Hours: about 27,000 searches at 3 a second and
#     the documents at 5 a second. Every answer is cached, so when SEC blocks for a while or the
#     connection drops, the runner waits 15 minutes and runs it again, up to 6 times: it resumes.
#     v6 (D-168 RESULT): SEC's forms filter is no longer sent (it dropped the hits), and 20 positive
#     controls run first: the search stops at once (exit 2) unless it finds 75% of them.
#  2. with -Probe only: audit\probe_web_archive.py (D-168 RESULT: the Internet Archive answered 503
#     to most requests at one a second; not rerun by default).
# The computer is kept awake while this runs (Windows' SetThreadExecutionState), and released at
# the end. Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_overnight.ps1 -Contact you@example.com
# -From: the *_market_linking folder with step 1's mapped trials (default: the newest that has them).
# -SkipGate: leave the gate out.
param([string]$Contact = '', [string]$From = 'latest', [switch]$SkipGate, [switch]$Probe)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
$Mapped = 'market_reaction_reachable_mapped.csv'
if ($From -eq 'latest') {
    $From = Get-ChildItem 'probe_results' -Directory -Filter '*_market_linking' | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $Mapped) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
    if (-not $From) { throw "No probe_results\*_market_linking folder holds ${Mapped}." }
} elseif (-not (Test-Path (Join-Path $From $Mapped))) { throw "$From holds no ${Mapped}." }
$Attempts = 6
$WaitMinutes = 15

$awake = $false
try {
    Add-Type -Namespace TrialPos -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [TrialPos.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null    # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    $awake = $true
} catch { Write-Host "note: could not keep the computer awake ($_); set Windows not to sleep while plugged in" -ForegroundColor Yellow }

try {
    $R = New-RunFolder 'overnight'
    "mapped trials from $From" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    if ($SkipGate) {
        "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
    } else {
        Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
        Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
    }
    for ($i = 1; $i -le $Attempts; $i++) {
        $code = Invoke-Py "any-filer search, attempt $i of $Attempts" (Out-Name "search_all_filers_$i") @('audit\search_all_filers.py', '--run-dir', $From, '--out-dir', $R, '--contact', $Contact) -Ok @(0, 1)
        Get-Content (Out-Name "search_all_filers_$i") -Tail 30 | Write-Host
        if ($code -eq 0) { break }
        if ($i -lt $Attempts) {
            Write-Host "`nattempt $i stopped (exit $code); the cache keeps everything; waiting $WaitMinutes minutes, then resuming" -ForegroundColor Yellow
            Start-Sleep -Seconds ($WaitMinutes * 60)
        }
    }
    if ($Probe) {
        Invoke-Py 'web archive probe' (Out-Name 'probe_web_archive') @('audit\probe_web_archive.py', '--run-dir', $From, '--out-dir', $R) -Ok @(0, 1) | Out-Null
        Get-Content (Out-Name 'probe_web_archive') | Write-Host
    }
    Write-Host "`nDone. Send the folder $R (its .txt files and anyfiler_hits.csv; anyfiler_docs.csv if under 20 MB)." -ForegroundColor Green
} finally {
    if ($awake) { [TrialPos.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null }   # ES_CONTINUOUS: sleep allowed again
}
