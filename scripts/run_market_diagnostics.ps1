# D-106 (2026-11-16): the market-data run in one command (the owner's preference for long runs).
# D-124 (2026-12-07): with market's label fixes (the resolver's --label-fixes d124, the
# matcher's --combination-rule new-moieties); the targets file before the rebuild is kept in
# the run folder and compared with the new one (audit\compare_label_versions.py).
# D-121 (2026-12-06): on the shared runner (scripts\_runner.ps1): stderr in each output file,
# one folder per run under probe_results, never overwriting an earlier run.
# By default: the gate, the UNII chain into data\labels_unii, D-101's comparison and the
# review-sample draw. Opt in to the heavier checks (2026-11-18, the owner: runs too long):
#   -Probes     D-104's sizing probe and D-106's diagnostics (each builds the dictionary)
#   -SeedCheck  two extra resolver runs under two hash seeds, compared by file hash
# Stops at the first failing step and prints the end of that step's output file. Never scores
# the sample (that needs answers).
#
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_diagnostics.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_diagnostics.ps1 -Probes -SeedCheck
# D-125 (2026-12-09): the gate is skipped when nothing changed since the last GREEN run on
# this machine (services/gate_cache.py); the review-sample draw is opt-in (-Draw): it needs
# the earlier answers carried over (audit\carry_review_answers.py) and refuses a filled sheet.
param([switch]$Probes, [switch]$SeedCheck, [switch]$Draw)

. (Join-Path $PSScriptRoot '_runner.ps1')
$U = 'data\UNII_Data_20260804'
$L = 'data\labels_unii'
$R = New-RunFolder 'market_diagnostics'

Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host

$Before = Join-Path $R 'trial_targets_before.csv'
Copy-Item (Join-Path $L 'trial_targets.csv') $Before
Invoke-Py 'resolver' (Out-Name 'resolve_trial_drugs_unii') @('scripts\resolve_trial_drugs.py', '--unii-dir', $U, '--out-dir', $L, '--overwrite', '--label-fixes', 'd124') | Out-Null
Invoke-Py 'matcher' (Out-Name 'match_form_approvals_unii') @('scripts\match_form_approvals.py', '--unii-dir', $U, '--labels-dir', $L, '--out-dir', $L, '--overwrite', '--combination-rule', 'new-moieties') | Out-Null
Invoke-Py 'first approvals' (Out-Name 'build_drug_first_approvals_unii') @('scripts\build_drug_first_approvals.py', '--unii-dir', $U, '--out-dir', $L, '--overwrite') | Out-Null
Invoke-Py 'targets' (Out-Name 'build_targets_unii') @('scripts\build_targets.py', '--snapshot', '2026-10-01', '--labels-dir', $L, '--out-dir', $L, '--overwrite') | Out-Null

Invoke-Py 'D-124 label moves' (Out-Name 'compare_label_versions') @('audit\compare_label_versions.py', '--old', $Before, '--new', (Join-Path $L 'trial_targets.csv')) | Out-Null
Get-Content (Out-Name 'compare_label_versions') | Write-Host
Invoke-Py 'D-101 compare' (Out-Name 'compare_market_labels') @('audit\compare_market_labels.py') | Out-Null
if ($Probes) {
    Invoke-Py 'D-104 sizing' (Out-Name 'size_unii_matches') @('audit\size_unii_matches.py', '--name', 'jaktinib', '--name', 'midomafetamine', '--name', 'granulocyte colony-stimulating factor') | Out-Null
    Invoke-Py 'D-106 diagnose' (Out-Name 'diagnose_market_labels') @('audit\diagnose_market_labels.py') | Out-Null
}
if ($Draw) {
    Invoke-Py 'D-106 draw' (Out-Name 'draw_review_sample') @('audit\draw_review_sample.py') | Out-Null
}

if ($SeedCheck) {
    $s1 = Join-Path $R 'seed_check_1'; $s2 = Join-Path $R 'seed_check_2'
    try {
        $env:PYTHONHASHSEED = '1'
        Invoke-Py 'seed check run 1' (Out-Name 'seed_check_1') @('scripts\resolve_trial_drugs.py', '--unii-dir', $U, '--out-dir', $s1, '--overwrite', '--label-fixes', 'd124') | Out-Null
        $env:PYTHONHASHSEED = '987654'
        Invoke-Py 'seed check run 2' (Out-Name 'seed_check_2') @('scripts\resolve_trial_drugs.py', '--unii-dir', $U, '--out-dir', $s2, '--overwrite', '--label-fixes', 'd124') | Out-Null
    } finally {
        Remove-Item Env:PYTHONHASHSEED -ErrorAction SilentlyContinue
    }
    foreach ($n in 'trial_drug_agents.csv', 'trial_drug_resolution.csv', 'unii_identities.csv') {
        $same = (Get-FileHash (Join-Path $s1 $n)).Hash -eq (Get-FileHash (Join-Path $s2 $n)).Hash
        $line = "  seed check {0,-28} {1}" -f $n, $(if ($same) { 'identical' } else { 'DIFFERS' })
        Write-Host $line
        $line | Out-File -FilePath $StepLog -Encoding utf8 -Append
    }
}

Write-Host "`nDone. Send the folder $R; review the sheet the draw names after reading it." -ForegroundColor Green
