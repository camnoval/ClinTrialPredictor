# D-125 (2026-12-09): attempt 3's training-side choice for market. Rebuilds the UNII features
# from the D-124 labels, then compares today's framing with the survival framing
# (audit\compare_market_framings.py) on the training side only. Nothing is scored on the test
# side. The gate is skipped when nothing changed since the last GREEN run.
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_framing_choice.ps1
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'market_framing_choice'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
Invoke-Py 'features (UNII labels, D-124)' (Out-Name 'build_features_unii') @('scripts\build_features.py', '--labels-dir', 'data\labels_unii', '--out-dir', 'data\features_unii') | Out-Null
Invoke-Py 'framing choice' (Out-Name 'compare_market_framings') @('audit\compare_market_framings.py') | Out-Null
Get-Content (Out-Name 'compare_market_framings') | Write-Host
Write-Host "`nDone. Send the folder $R." -ForegroundColor Green
