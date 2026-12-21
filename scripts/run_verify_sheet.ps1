# D-182 (2026-12-20): step 1 of D-181's plan, the verification sheet. Every priced phase 2 or later event of
# D-180's run at a company under $10 billion or of unknown size, sized as D-180 sized it (the band counts
# must reproduce D-180 RESULT's), shown blind: the trial beside the release's opening and endpoint
# sentences. Local only: no network. No return, price, prediction, size or label is written to the sheet.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_verify_sheet.ps1
# -Events: the *_company_size folder (default: the newest with market_reaction_returns.csv);
# -From: the *_market_assign folder (default: the newest with market_reaction_matched.csv);
# -Anyfiler: the *_overnight folder (default: the newest with anyfiler_docs.csv); -SkipGate.
param([string]$Events = 'latest', [string]$From = 'latest', [string]$Anyfiler = 'latest', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($Events -eq 'latest') { $Events = Find-Latest '*_company_size' 'market_reaction_returns.csv' }
if ($From -eq 'latest') { $From = Find-Latest '*_market_assign' 'market_reaction_matched.csv' }
if ($Anyfiler -eq 'latest') { $Anyfiler = Find-Latest '*_overnight' 'anyfiler_docs.csv' }
if (-not $Events -or -not $From -or -not $Anyfiler) {
    throw "Need a *_company_size folder (D-180's run), a *_market_assign folder and an *_overnight folder."
}
$R = New-RunFolder 'verify_sheet'
"events from $Events; releases from $From; any-filer documents from $Anyfiler" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$docs = @()
if (Test-Path 'data\market\biospace_docs.csv') { $docs += 'data\market\biospace_docs.csv' }
$a = @('audit\build_verify_sheet.py', '--events-dir', $Events, '--assign-dir', $From, '--anyfiler-dir', $Anyfiler, '--out-dir', $R)
if ($docs.Count) { $a += @('--extra-docs') + $docs }
Invoke-Py 'the verification sheet' (Out-Name 'build_verify_sheet') $a | Out-Null
Get-Content (Out-Name 'build_verify_sheet') | Write-Host
Write-Host "`nDone. Send the folder $R (verify_sheet.csv is the one to label)." -ForegroundColor Green
