# D-106 (2026-11-16): the market-data run in one command (the owner's preference for long runs).
# By default: the gate, the UNII chain into data\labels_unii, D-101's comparison and the
# review-sample draw. Opt in to the heavier checks (2026-11-18, the owner: runs too long):
#   -Probes     D-104's sizing probe and D-106's diagnostics (each builds the dictionary)
#   -SeedCheck  two extra resolver runs under two hash seeds (passed three times by then)
# Stops at the first failing step and prints the end of that step's output file. Never scores
# the sample (that needs answers).
#
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_diagnostics.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_diagnostics.ps1 -Probes -SeedCheck
param([switch]$Probes, [switch]$SeedCheck)

$ErrorActionPreference = 'Stop'
$U = 'data\UNII_Data_20260804'
$L = 'data\labels_unii'
$O = 'probe_results'
$TailLines = 40          # lines of a failing step's output file shown on screen

function Step([string]$Name, [string]$OutFile, [scriptblock]$Cmd) {
    Write-Host "`n== $Name  ($(Get-Date -Format HH:mm:ss))" -ForegroundColor Cyan
    & $Cmd
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        if ($OutFile -and (Test-Path $OutFile)) {
            Write-Host "-- last $TailLines lines of $OutFile --" -ForegroundColor Yellow
            Get-Content $OutFile -Tail $TailLines
        }
        throw "STOPPED at '$Name' (exit $code). Send me the lines above."
    }
}

New-Item -ItemType Directory -Force -Path $O | Out-Null

$f = "$O\run_checks_20261116_v4.txt"
Step 'gate' $f { python scripts\run_checks.py | Out-File -Encoding utf8 $f }
Get-Content $f -Tail 2

$f = "$O\resolve_trial_drugs_20261001_unii_v2.txt"
Step 'resolver' $f { python scripts\resolve_trial_drugs.py --unii-dir $U --out-dir $L --overwrite | Out-File -Encoding utf8 $f }
$f = "$O\match_form_approvals_20261001_unii_v2.txt"
Step 'matcher' $f { python scripts\match_form_approvals.py --unii-dir $U --labels-dir $L --out-dir $L --overwrite | Out-File -Encoding utf8 $f }
$f = "$O\build_drug_first_approvals_20261001_unii_v2.txt"
Step 'first approvals' $f { python scripts\build_drug_first_approvals.py --unii-dir $U --out-dir $L --overwrite | Out-File -Encoding utf8 $f }
$f = "$O\build_targets_20261001_unii_v2.txt"
Step 'targets' $f { python scripts\build_targets.py --snapshot 2026-10-01 --labels-dir $L --out-dir $L --overwrite | Out-File -Encoding utf8 $f }

$f = "$O\compare_market_labels_20261001_v2.txt"
Step 'D-101 compare' $f { python audit\compare_market_labels.py | Out-File -Encoding utf8 $f }
if ($Probes) {
    $f = "$O\size_unii_matches_20261001_v2.txt"
    Step 'D-104 sizing' $f { python audit\size_unii_matches.py --name jaktinib --name midomafetamine --name "granulocyte colony-stimulating factor" | Out-File -Encoding utf8 $f }
    $f = "$O\diagnose_market_labels_20261001.txt"
    Step 'D-106 diagnose' $f { python audit\diagnose_market_labels.py | Out-File -Encoding utf8 $f }
}
$f = "$O\draw_review_sample_20261001.txt"
Step 'D-106 draw' $f { python audit\draw_review_sample.py | Out-File -Encoding utf8 $f }

if ($SeedCheck) {
    try {
        $env:PYTHONHASHSEED = '1'
        Step 'seed check run 1' '' { python scripts\resolve_trial_drugs.py --unii-dir $U --out-dir audit\seed_check_1 --overwrite | Out-Null }
        $env:PYTHONHASHSEED = '987654'
        Step 'seed check run 2' '' { python scripts\resolve_trial_drugs.py --unii-dir $U --out-dir audit\seed_check_2 --overwrite | Out-Null }
    } finally {
        Remove-Item Env:PYTHONHASHSEED -ErrorAction SilentlyContinue
    }
    foreach ($n in 'trial_drug_agents.csv', 'trial_drug_resolution.csv', 'unii_identities.csv') {
        $same = (Get-FileHash "audit\seed_check_1\$n").Hash -eq (Get-FileHash "audit\seed_check_2\$n").Hash
        Write-Host ("  seed check {0,-28} {1}" -f $n, $(if ($same) { 'identical' } else { 'DIFFERS' }))
    }
}

Write-Host "`nDone. Send the files in $O; review audit\review_sample_20261116.csv after reading them." -ForegroundColor Green
