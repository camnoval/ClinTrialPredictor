# D-151 (2026-12-15): the December check, an early out-of-sample look at endpoint met.
# D-151 RESULT: repeated monthly; each pull goes to data\aact_monthly\<yyyyMM>\ (the first,
# December 2026, is in data\aact_202612\).
#  1. audit\december_check.py --write-ids: the October candidates (unlabelled for want of a
#     posted result, in the features file);
#  2. scripts\pull_aact_results.py --ids-file: their December results from the AACT database,
#     into data\aact_202612\ ONLY (the October files are never touched), dated today;
#  3. audit\december_check.py --labels: relabel with build_targets' own eligibility, score with
#     the served model from the October features (nothing refit), grade.
# Needs $env:AACT_USER and $env:AACT_PASSWORD set first, each on its own line.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_december_check.ps1
param([switch]$Reuse, [int]$MinGraded = 200)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $env:AACT_USER -or -not $env:AACT_PASSWORD) {
    throw 'Set $env:AACT_USER and $env:AACT_PASSWORD first (each on its own line).'
}
$Month = Get-Date -Format 'yyyyMM'
$Pull = if ($Month -eq '202612') { Join-Path $RepoRoot 'data\aact_202612' } else { Join-Path $RepoRoot "data\aact_monthly\$Month" }
$Labels = Join-Path $Pull 'trial_labels.csv'
if ((Test-Path $Labels) -and -not $Reuse) {
    throw "$Labels exists: pass -Reuse to grade it again without pulling."
}
$R = New-RunFolder 'december_check'
$Ids = Join-Path $R 'december_candidates.txt'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'candidates' (Out-Name 'december_candidates') @('audit\december_check.py', '--write-ids', $Ids) | Out-Null
Get-Content (Out-Name 'december_candidates') | Write-Host
if (-not $Reuse) {
    New-Item -ItemType Directory -Force -Path $Pull | Out-Null
    $Today = Get-Date -Format 'yyyy-MM-dd'
    Invoke-Py 'pull December results' (Out-Name "pull_aact_results_$Month") @('scripts\pull_aact_results.py', '--ids-file', $Ids, '--out', $Labels, '--raw-prefix', (Join-Path $Pull 'results_raw'), '--entities', (Join-Path $Pull 'trial_entities.csv'), '--as-of', $Today) | Out-Null
    Get-Content (Out-Name "pull_aact_results_$Month") -Tail 15 | Write-Host
}
Invoke-Py 'grade' (Out-Name 'december_check') @('audit\december_check.py', '--labels', $Labels, '--min-graded', "$MinGraded") | Out-Null
Get-Content (Out-Name 'december_check') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
