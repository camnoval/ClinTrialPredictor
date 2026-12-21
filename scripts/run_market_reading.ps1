# D-165 (2026-12-18): steps 3 and 4 of the market reaction test (D-154), on step 2's matches (v19).
#  3. audit\fetch_prices.py: day 0 by D-164's rule, Yahoo's daily adjusted closes (one request a second;
#     each response pinned in data\market\prices\ with a manifest; a rerun reads the cache), D-165's
#     three legs against XBI. Exit 3 = step 3's rule NOT GOOD (over 10% of events lack days -1 to +1):
#     step 4 does not run.
# D-166: a free Tiingo token (tiingo.com, account page) adds a second source for delisted stocks:
#   -TiingoToken <token>; passed to Python through the environment only, never written to a file.
#  4. audit\read_market_reaction.py: the registration-only endpoint met model refitted and checked
#     against its logged score, then (a) validity and (b) each leg, both looks.
# Inputs come from step 2's run folder (-From); outputs go to a new run folder.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_reading.ps1
param([string]$From = 'probe_results\20261216_2253_market_reaction', [string]$TiingoToken = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not (Test-Path (Join-Path $From 'market_reaction_matched.csv'))) {
    throw "No market_reaction_matched.csv in $From (step 2's run folder)."
}
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken } else { Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue }
$R = New-RunFolder 'market_reading'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
$code = Invoke-Py 'step 3: prices' (Out-Name 'fetch_prices') @('audit\fetch_prices.py', '--from', $From, '--out-dir', $R) -Ok @(0, 3)
Get-Content (Out-Name 'fetch_prices') | Write-Host
if ($code -eq 0) {
    Invoke-Py 'step 4: the reading' (Out-Name 'read_market_reaction') @('audit\read_market_reaction.py', '--run-dir', $R) | Out-Null
    Get-Content (Out-Name 'read_market_reaction') | Write-Host
} else {
    Write-Host "`nStep 3's rule is NOT GOOD: step 4 did not run (D-154)." -ForegroundColor Yellow
}
Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
