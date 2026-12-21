# D-182 (2026-12-20): step 1's reading, the readout jump on clean links, by D-182's rules (fixed before any
# label existed). Local only: no network. Integrity and the spot check first; then the controls; then the
# primary. D-184: the owner's blind sheet and his final calls (default: docs\market_reaction\verify_spotcheck_owner_2.csv
# and verify_adjudication_2.csv), or -WaiveSpotCheck (D-183: marked on every line of the output).
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_clean_jump.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_clean_jump.ps1 -WaiveSpotCheck
# -Events / -Sheet / -From: the *_company_size, *_verify_sheet and *_market_assign folders (default: newest).
param([string]$Spot = 'docs\market_reaction\verify_spotcheck_owner_2.csv',
      [string]$Adjudication = 'docs\market_reaction\verify_adjudication_2.csv', [switch]$WaiveSpotCheck, [string]$Events = 'latest', [string]$Sheet = 'latest',
      [string]$From = 'latest', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if ($WaiveSpotCheck) { $Spot = ''; $Adjudication = '' }
foreach ($f in @($Spot, $Adjudication)) { if ($f -and -not (Test-Path $f)) { throw "No file at $f." } }
function Find-Latest([string]$Filter, [string]$File) {
    Get-ChildItem 'probe_results' -Directory -Filter $Filter | Sort-Object Name -Descending |
        Where-Object { Test-Path (Join-Path $_.FullName $File) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
}
if ($Events -eq 'latest') { $Events = Find-Latest '*_company_size' 'market_reaction_returns.csv' }
if ($Sheet -eq 'latest') { $Sheet = Find-Latest '*_verify_sheet' 'verify_sheet.csv' }
if ($From -eq 'latest') { $From = Find-Latest '*_market_assign' 'link_assigned.csv' }
if (-not $Events -or -not $Sheet -or -not $From) {
    throw "Need a *_company_size, a *_verify_sheet and a *_market_assign folder."
}
$R = New-RunFolder 'clean_jump'
"events from $Events; sheet from $Sheet; assignment from $From; spot $Spot; final calls $Adjudication; waived $WaiveSpotCheck" |
    Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$a = @('audit\read_clean_jump.py', '--events-dir', $Events, '--sheet-dir', $Sheet, '--assign-dir', $From, '--out-dir', $R)
if ($Spot) { $a += @('--spot', $Spot, '--adjudication', $Adjudication) } else { $a += @('--waive-spot-check') }
$code = Invoke-Py 'the clean jump' (Out-Name 'read_clean_jump') $a -Ok @(0, 3)
Get-Content (Out-Name 'read_clean_jump') | Write-Host
Write-Host "`nDone (exit $code). Send the folder $R." -ForegroundColor Green
