# D-192 (2026-12-22): step 3(b) and 3(c), the history assignment and its verification sheets, and the 2017 to
# 2025 extension sheet (audit\link_assign_history.py). Local work only: no request leaves the computer (every
# document is read from data\market\docs). About 40 minutes (D-173's fit is rebuilt and checked first).
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_history_assign.ps1
# The folders are pinned: D-173's fit must reproduce from D-173's own inputs, and the history run is D-188's.
# -Threshold 0.50 replaces D-192's proposed 0.30 (the lean rule still applies); -NoExtension leaves out the
# 2017 to 2025 extension sheet; -SkipGate.
param([string]$Fit = 'probe_results\20261218_1710_market_linking', [string]$FitAnyfiler = 'probe_results\20261219_1638_overnight',
      [string]$History = 'probe_results\20261222_0804_history_corpus', [string]$Threshold = '', [switch]$NoExtension,
      [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
foreach ($p in @((Join-Path $Fit 'market_reaction_reachable_mapped.csv'), (Join-Path $FitAnyfiler 'anyfiler_hits.csv'),
                 (Join-Path $History 'anyfiler_docs.csv'), 'data\market\readout_corpus_history.csv', 'data\market\biospace_docs_history.csv')) {
    if (-not (Test-Path $p)) { throw "$p not found" }
}
$R = New-RunFolder 'history_assign'
"fit from $Fit and $FitAnyfiler; history from $History" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$A = @('audit\link_assign_history.py', '--fit-run-dir', $Fit, '--fit-anyfiler-dir', $FitAnyfiler, '--history-dir', $History, '--out-dir', $R)
if ($Threshold) { $A += @('--threshold', $Threshold) }
if ($NoExtension) { $A += @('--no-extension') }
Invoke-Py 'history assignment and sheets' (Out-Name 'link_assign_history') $A -Ok @(0, 3) | Out-Null
Get-Content (Out-Name 'link_assign_history') | Write-Host
Write-Host "`nDone. Send the folder $R (link_assign_history_*.txt, verify_sheet_history.csv and .json, verify_sheet_extension.csv and .json, history_assigned.csv)." -ForegroundColor Green
