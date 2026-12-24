# D-204 (2026-12-23): part (1) of D-203, the population mismatch (audit\population_mismatch.py). Outcomes only:
# it reads labels, features and the frozen model's inputs, never a price or a return. Local; about 10 to 30 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_population_mismatch.ps1
param([string]$Coverage = 'probe_results\20261223_1134_readout_coverage', [string]$Clean = 'probe_results\20261220_2322_clean_jump',
      [string]$Price = 'probe_results\20261222_1723_price_history', [string]$Matched = 'probe_results\20261220_1435_market_assign',
      [string]$History = 'probe_results\20261222_0930_history_assign', [string]$Rolling = 'probe_results\20261221_0000_rolling_origin',
      [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'population_mismatch'
"inputs: $Coverage; $Clean; $Price; $Matched; $History; $Rolling" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'part (1)' (Out-Name 'population_mismatch') @('audit\population_mismatch.py', '--coverage-dir', $Coverage,
    '--clean-dir', $Clean, '--price-dir', $Price, '--matched-dir', $Matched, '--history-dir', $History,
    '--rolling-dir', $Rolling, '--out-dir', $R) -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'population_mismatch') | Write-Host
Write-Host "`nDone. Send the folder $R (population_mismatch_*.txt, population_mismatch_scores.csv, population_mismatch.json)." -ForegroundColor Green
