# D-177 (2026-12-20): the trading test of the frozen registration-only endpoint met model (D-176):
# ten strategies (retail and institutional), sized, chosen on entries before 2022 and confirmed once
# on entries from 2022. Local except prices: Yahoo for new symbols (one a second), Tiingo for what
# Yahoo lacks. The predictions are written and hashed before any price is read.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_trading.ps1 -TiingoToken <token>
# -MappedFrom: the folder holding market_reaction_reachable_mapped.csv (default: the newest *_market_assign);
# -AssignFrom: the folder holding link_assigned.csv (default: the same newest *_market_assign); -SkipGate.
param([string]$MappedFrom = 'latest', [string]$AssignFrom = 'latest', [string]$TiingoToken = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($MappedFrom -eq 'latest') { $MappedFrom = Find-Latest '*_market_assign' 'market_reaction_reachable_mapped.csv' }
if ($AssignFrom -eq 'latest') { $AssignFrom = Find-Latest '*_market_assign' 'link_assigned.csv' }
if (-not $MappedFrom -or -not $AssignFrom) { throw "No *_market_assign folder with market_reaction_reachable_mapped.csv and link_assigned.csv." }
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken } else { Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue }
$R = New-RunFolder 'trading'
"universe from $MappedFrom; readout dates from $AssignFrom" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'the trading test' (Out-Name 'trade_backtest') @('audit\trade_backtest.py', '--mapped-from', $MappedFrom, '--assign-from', $AssignFrom, '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'trade_backtest') | Write-Host
Remove-Item Env:\TIINGO_TOKEN -ErrorAction SilentlyContinue
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
