# D-111 (2026-11-18): market attempt 2 in one command, in the pre-registered order (D-102,
# D-103): the gate; features for the rebuilt labels into data\features_unii; the orphan screen
# on the training side; then, ONLY IF the screen does not pass, market attempt 2 (W=5) and its
# W=3 sensitivity run into data\models_unii. On a pass it stops: the feature must be built
# into the features file first, in the next delivery, logged before attempt 2 runs.
#
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_attempt2.ps1
$ErrorActionPreference = 'Stop'
$L = 'data\labels_unii'; $FT = 'data\features_unii'; $MD = 'data\models_unii'; $O = 'probe_results'
$TailLines = 40
$PassExit = 10          # audit\screen_orphan_market.py PASS_EXIT

function Step([string]$Name, [string]$OutFile, [scriptblock]$Cmd, [int[]]$Ok = @(0)) {
    Write-Host "`n== $Name  ($(Get-Date -Format HH:mm:ss))" -ForegroundColor Cyan
    & $Cmd
    $code = $LASTEXITCODE
    if ($Ok -notcontains $code) {
        if ($OutFile -and (Test-Path $OutFile)) {
            Write-Host "-- last $TailLines lines of $OutFile --" -ForegroundColor Yellow
            Get-Content $OutFile -Tail $TailLines
        }
        throw "STOPPED at '$Name' (exit $code). Send me the lines above."
    }
    return $code
}

New-Item -ItemType Directory -Force -Path $O | Out-Null
$f = "$O\run_checks_20261118_attempt2.txt"
Step 'gate' $f { python scripts\run_checks.py | Out-File -Encoding utf8 $f } | Out-Null
Get-Content $f -Tail 2

$f = "$O\build_features_20261001_unii.txt"
Step 'features (UNII labels)' $f { python scripts\build_features.py --labels-dir $L --out-dir $FT | Out-File -Encoding utf8 $f } | Out-Null

$f = "$O\screen_orphan_market_20261001.txt"
$screen = Step 'D-102 orphan screen' $f { python audit\screen_orphan_market.py | Out-File -Encoding utf8 $f } @(0, $PassExit)
Get-Content $f -Tail 3
if ($screen -eq $PassExit) {
    Write-Host "`nThe orphan feature PASSED. Attempt 2 is NOT run: send $f; the next delivery adds the feature." -ForegroundColor Green
    exit 0
}

$f = "$O\train_market_attempt2_20261001.txt"
Step 'market attempt 2 (W=5)' $f { python scripts\train_target.py --target market --labels-dir $L --features-dir $FT --out-dir $MD | Out-File -Encoding utf8 $f } | Out-Null
$f = "$O\train_market_attempt2_sensitivity_20261001.txt"
Step 'market attempt 2 sensitivity (W=3)' $f { python scripts\train_target.py --target market --labels-dir $L --features-dir $FT --out-dir $MD --sensitivity | Out-File -Encoding utf8 $f } | Out-Null

Write-Host "`nDone. Send the files in $O named *attempt2*, *screen_orphan*, *build_features_*unii*." -ForegroundColor Green
