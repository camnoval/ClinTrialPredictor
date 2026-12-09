# D-121 (2026-12-06): train_target.py now takes its split and slices from
# services\training_side.py. This run shows the move changed nothing.
# D-121 addendum (2026-12-07), fixed before the second run:
#  1. THE CODE CHECK: audit\compare_splits.py compares the split and every slice, old code
#     against the service, on the real files. It trains nothing, so a library upgrade cannot
#     confound it. Not good if it prints DIFFERENT; the run stops.
#  2. The model rerun, into data\models_repro (never data\models; not an attempt on any test
#     side). compare_model_runs: IDENTICAL or DIFFERENT when the library versions match
#     (DIFFERENT stops the run); VERSIONS DIFFER when they do not, reported for the record.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_reproduction.ps1
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'reproduction'
$Repro = 'data\models_repro'
$IdenticalOrVersionsDiffer = @(0, 3)    # audit\compare_model_runs.py's exit codes

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'split check' (Out-Name 'compare_splits') @('audit\compare_splits.py') | Out-Null
Get-Content (Out-Name 'compare_splits') -Tail 1 | Write-Host
foreach ($t in 'endpoint_met', 'advancement') {
    Invoke-Py "train $t (rerun)" (Out-Name "train_${t}_repro") @('scripts\train_target.py', '--target', $t, '--out-dir', $Repro) | Out-Null
    Invoke-Py "compare $t" (Out-Name "compare_${t}") @('audit\compare_model_runs.py', '--target', $t, '--a', 'data\models', '--b', $Repro) -Ok $IdenticalOrVersionsDiffer | Out-Null
    Get-Content (Out-Name "compare_${t}") -Tail 2 | Write-Host
}
Write-Host "`nDone. Send the folder $R (environment.txt included)." -ForegroundColor Green
