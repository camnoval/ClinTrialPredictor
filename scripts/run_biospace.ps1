# D-172 (2026-12-20): BioSpace readout releases, then the scorer again with them. Long: the pages are
# fetched one a second (likely several thousand; hours); cached, so a stop resumes (the runner
# waits 15 minutes and reruns, up to 6 times). The computer is kept awake. The scorer then runs on
# the corpus, the any-filer documents and BioSpace together, prints the lean check, and draws fresh
# test sheets for the assistant's labels. No price is read.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_biospace.ps1 -Contact you@example.com
param([string]$Contact = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "A contact email for BioSpace's logs: -Contact you@example.com" }
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
$Assign = Find-Latest '*_market_assign' 'market_reaction_reachable_mapped.csv'
$Linking = Find-Latest '*_market_linking' 'market_reaction_reachable_mapped.csv'
$Anyfiler = Find-Latest '*_overnight' 'anyfiler_docs.csv'
if (-not $Assign -or -not $Linking -or -not $Anyfiler) { throw "Need an assign, a linking and an overnight folder." }
$awake = $false
try {
    Add-Type -Namespace TrialPos -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [TrialPos.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null
    $awake = $true
} catch { Write-Host "note: could not keep the computer awake ($_)" -ForegroundColor Yellow }
try {
    $R = New-RunFolder 'biospace'
    "assign $Assign; linking $Linking; any filer $Anyfiler" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    if ($SkipGate) {
        "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
    } else {
        Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
        Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
    }
    for ($i = 1; $i -le 6; $i++) {
        $code = Invoke-Py "BioSpace releases, attempt $i of 6" (Out-Name "fetch_biospace_$i") @('audit\fetch_biospace.py', '--assign-dir', $Assign, '--contact', $Contact) -Ok @(0, 1)
        Get-Content (Out-Name "fetch_biospace_$i") -Tail 12 | Write-Host
        if ($code -eq 0) { break }
        if ($i -lt 6) { Write-Host "attempt $i stopped (exit $code); waiting 15 minutes, then resuming from the cache" -ForegroundColor Yellow; Start-Sleep -Seconds 900 }
    }
    Invoke-Py 'assign releases to trials (with BioSpace)' (Out-Name 'link_assign') @('audit\link_assign.py', '--run-dir', $Linking, '--anyfiler-dir', $Anyfiler, '--out-dir', $R, '--extra-docs', 'data\market\biospace_docs.csv') | Out-Null
    Get-Content (Out-Name 'link_assign') | Write-Host
    Write-Host "`nDone. Send the folder $R (the .txt files, link_test_precision.csv, link_test_recall.csv, market_reaction_matched.csv)." -ForegroundColor Green
} finally {
    if ($awake) { [TrialPos.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null }
}
