# D-170 (2026-12-20): steps 3 and 4 (prices, then the reading) on the scorer's events (D-169), with
# the any-filer documents read for day 0. Prices come from the cache where held (Yahoo, Tiingo);
# new symbols are fetched (one a second). Exit 3 from step 3 = its coverage rule NOT GOOD: step 4
# does not run.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_results.ps1 -TiingoToken <token>
# -From: the *_market_assign folder (default: the newest holding market_reaction_matched.csv);
# -Anyfiler: the overnight folder (default: the newest holding anyfiler_docs.csv); -SkipGate.
param([string]$From = 'latest', [string]$Anyfiler = 'latest', [string]$TiingoToken = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($From -eq 'latest') { $From = Find-Latest '*_market_assign' 'market_reaction_matched.csv' }
if ($Anyfiler -eq 'latest') { $Anyfiler = Find-Latest '*_overnight' 'anyfiler_docs.csv' }
if (-not $From -or -not $Anyfiler) { throw "No assign folder with market_reaction_matched.csv, or no overnight folder with anyfiler_docs.csv." }
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken } else { Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue }
$R = New-RunFolder 'market_results'
"events from $From; any-filer documents from $Anyfiler" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$code = Invoke-Py 'step 3: prices' (Out-Name 'fetch_prices') @('audit\fetch_prices.py', '--from', $From, '--out-dir', $R, '--extra-docs', (Join-Path $Anyfiler 'anyfiler_docs.csv')) -Ok @(0, 3)
Get-Content (Out-Name 'fetch_prices') | Write-Host
if ($code -eq 0) {
    Invoke-Py 'step 4: the reading' (Out-Name 'read_market_reaction') @('audit\read_market_reaction.py', '--run-dir', $R) | Out-Null
    Get-Content (Out-Name 'read_market_reaction') | Write-Host
} else {
    Write-Host "`nStep 3's rule is NOT GOOD: step 4 did not run (D-154)." -ForegroundColor Yellow
}
Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
