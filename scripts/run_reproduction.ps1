# D-121 (2026-12-06): train_target.py now takes its split and slices from
# services\training_side.py. This rerun shows it reproduces the served endpoint-met and
# advancement models exactly. It writes ONLY to data\models_repro, never data\models, and
# is not an attempt on any test side (the same model is refitted; nothing is chosen).
# Not good if compare_model_runs prints DIFFERENT for either target.
#
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_reproduction.ps1
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'reproduction'
$Repro = 'data\models_repro'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
foreach ($t in 'endpoint_met', 'advancement') {
    Invoke-Py "train $t (rerun)" (Out-Name "train_${t}_repro") @('scripts\train_target.py', '--target', $t, '--out-dir', $Repro) | Out-Null
    Invoke-Py "compare $t" (Out-Name "compare_${t}") @('audit\compare_model_runs.py', '--target', $t, '--a', 'data\models', '--b', $Repro) | Out-Null
    Get-Content (Out-Name "compare_${t}") -Tail 1 | Write-Host
}
Write-Host "`nDone: both IDENTICAL. Send the folder $R." -ForegroundColor Green
