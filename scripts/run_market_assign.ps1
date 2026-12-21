# D-169 (2026-12-20): assign readout releases to trials with the locally fitted scorer, on the corpus
# plus the any-filer documents (D-168 v6), and draw fresh test sheets. Local work only: no request
# leaves the computer (every document is read from data\market\docs). A few minutes.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_assign.ps1
# -From: the *_market_linking folder (default: the newest holding the mapped trials);
# -Anyfiler: the overnight folder (default: the newest holding anyfiler_hits.csv); -SkipGate.
# D-173: -Threshold 0.50 uses the owner's threshold in place of D-169's rule; BioSpace's releases
# (data\market\biospace_docs.csv) are read when present. The run prints events at every threshold.
param([string]$From = 'latest', [string]$Anyfiler = 'latest', [string]$Threshold = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($From -eq 'latest') { $From = Find-Latest '*_market_linking' 'market_reaction_reachable_mapped.csv' }
if ($Anyfiler -eq 'latest') { $Anyfiler = Find-Latest '*_overnight' 'anyfiler_hits.csv' }
if (-not $From -or -not $Anyfiler) { throw "No linking folder with mapped trials, or no overnight folder with anyfiler_hits.csv." }
$R = New-RunFolder 'market_assign'
"mapped trials from $From; any-filer documents from $Anyfiler" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$A = @('audit\link_assign.py', '--run-dir', $From, '--anyfiler-dir', $Anyfiler, '--out-dir', $R)
if (Test-Path 'data\market\biospace_docs.csv') { $A += @('--extra-docs', 'data\market\biospace_docs.csv') }
if ($Threshold) { $A += @('--threshold', $Threshold) }
Invoke-Py 'assign releases to trials' (Out-Name 'link_assign') $A | Out-Null
Get-Content (Out-Name 'link_assign') | Write-Host
Write-Host "`nDone. Send the folder $R (link_assign_*.txt, link_test_precision.csv, link_test_recall.csv, market_reaction_matched.csv)." -ForegroundColor Green
