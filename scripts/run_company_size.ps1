# D-180 (2026-12-20): who moves, and by how much, by company size at the readout. Step 3 prices D-173's
# events (the scorer's at 0.50) from the cache and Yahoo; SEC's company facts give each company's share
# count; the last step reads returns by size band and outcome label only (never by prediction).
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_company_size.ps1 -Contact you@example.com -TiingoToken <token>
# -From: the *_market_assign folder with market_reaction_matched.csv (default: the newest);
# -Anyfiler: the *_overnight folder with anyfiler_docs.csv (default: the newest); -SkipGate.
param([string]$Contact = '', [string]$TiingoToken = '', [string]$From = 'latest', [string]$Anyfiler = 'latest',
      [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($From -eq 'latest') { $From = Find-Latest '*_market_assign' 'market_reaction_matched.csv' }
if ($Anyfiler -eq 'latest') { $Anyfiler = Find-Latest '*_overnight' 'anyfiler_docs.csv' }
if (-not $From -or -not $Anyfiler) { throw "No assign folder with market_reaction_matched.csv, or no overnight folder with anyfiler_docs.csv." }
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken } else { Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue }
$R = New-RunFolder 'company_size'
"events from $From; any-filer documents from $Anyfiler" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$docs = @((Join-Path $Anyfiler 'anyfiler_docs.csv'))
if (Test-Path 'data\market\biospace_docs.csv') { $docs += 'data\market\biospace_docs.csv' }
$code = Invoke-Py 'step 3: prices for the events' (Out-Name 'fetch_prices') (@('audit\fetch_prices.py', '--from', $From, '--out-dir', $R, '--extra-docs') + $docs) -Ok @(0, 3)
Get-Content (Out-Name 'fetch_prices') -Tail 25 | Write-Host
Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue
Invoke-Py 'SEC company facts' (Out-Name 'fetch_company_facts') @('audit\fetch_company_facts.py', '--run-dir', $R, '--contact', $Contact) | Out-Null
Get-Content (Out-Name 'fetch_company_facts') | Write-Host
Invoke-Py 'who moves, by company size' (Out-Name 'size_by_company') @('audit\size_by_company.py', '--run-dir', $R) | Out-Null
Get-Content (Out-Name 'size_by_company') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
