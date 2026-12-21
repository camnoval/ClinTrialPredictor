# D-178 (2026-12-20): the forward freeze as of the AACT snapshot (2026-10-01), then the sizing of the
# splits and holds. Local only: no network. The freeze runs first, so the predictions are written and
# hashed before anything else; no price after 2026-10-01 and no trade's return is read.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_forward.ps1
# -TradesFrom: the *_trading folder holding trading_trades.csv (default: the newest); -SkipGate.
param([string]$TradesFrom = 'latest', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if ($TradesFrom -eq 'latest') {
    $TradesFrom = Get-ChildItem 'probe_results' -Directory -Filter '*_trading' | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName 'trading_trades.csv') } | Select-Object -First 1 |
        ForEach-Object { $_.FullName }
}
if (-not $TradesFrom) { throw "No *_trading folder with trading_trades.csv (D-177's run)." }
$R = New-RunFolder 'forward'
"trade universe from $TradesFrom" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'the forward freeze' (Out-Name 'freeze_forward') @('audit\freeze_forward.py', '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'freeze_forward') | Write-Host
Invoke-Py 'the sizing' (Out-Name 'size_trading') @('audit\size_trading.py', '--trades-from', $TradesFrom, '--out-dir', $R) | Out-Null
Get-Content (Out-Name 'size_trading') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
