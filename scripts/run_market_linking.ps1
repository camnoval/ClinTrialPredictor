# D-167 (2026-12-18): the linking rethink, first delivery: the widened population, the corpus topped
# up for it, and the document-first linking diagnostic (counts and sheets only; nothing assigned,
# no label read by the diagnostic, no price).
#  1. step 1 with --population widened (trials started before 2017 that completed after it are
#     added: the model never saw their outcomes); writes the mapped trials to the run folder
#  2. the readout corpus rebuilt for the widened windows (SEC's full-text search, then the archive;
#     the cache serves every query and document already fetched, so a stopped run resumes where it
#     stopped; the corpus before this run is copied to the run folder first); about half an hour
#  3. audit\link_diagnostic.py: every readout-looking release against its company's trials
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_market_linking.ps1 -Contact you@example.com
# Resume after a stop (step 1 already done): a new run folder takes step 1's files from the stopped
# one ('latest' = the newest *_market_linking folder holding them) and runs steps 2 and 3:
#   ... scripts\run_market_linking.ps1 -Contact you@example.com -ResumeFrom latest -SkipGate
# -SkipGate leaves the gate out (the owner, 2026-12-18: it passes and takes minutes); steps.txt says so.
param([string]$Contact = '', [string]$ResumeFrom = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
$Mapped = 'market_reaction_reachable_mapped.csv'
$Src = ''
if ($ResumeFrom) {
    if ($ResumeFrom -eq 'latest') {
        $Src = Get-ChildItem 'probe_results' -Directory -Filter '*_market_linking' | Sort-Object Name -Descending |
            Where-Object { Test-Path (Join-Path $_.FullName $Mapped) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
        if (-not $Src) { throw "No probe_results\*_market_linking folder holds ${Mapped}; run without -ResumeFrom." }
    } else {
        $Src = $ResumeFrom
        if (-not (Test-Path (Join-Path $Src $Mapped))) { throw "$Src holds no $Mapped (step 1's output)." }
    }
}
$R = New-RunFolder 'market_linking'

if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
if ($Src) {
    foreach ($f in @($Mapped, 'market_reaction_reachable.csv', "probe_market_reaction_aact$AactSnapshot.txt", 'readout_corpus_before.csv')) {
        $p = Join-Path $Src $f
        if (Test-Path $p) { Copy-Item $p $R }
    }
    "step 1 taken from $Src (resumed)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    Write-Host "`n== step 1 taken from $Src (resumed)" -ForegroundColor Cyan
} else {
    Invoke-Py 'step 1: widened population' (Out-Name 'probe_market_reaction') @('audit\probe_market_reaction.py', '--out-dir', $R, '--population', 'widened') | Out-Null
    Get-Content (Out-Name 'probe_market_reaction') | Write-Host
}
if (-not (Test-Path (Join-Path $R 'readout_corpus_before.csv')) -and (Test-Path 'data\market\readout_corpus.csv')) {
    Copy-Item 'data\market\readout_corpus.csv' (Join-Path $R 'readout_corpus_before.csv')
}
Invoke-Py 'corpus: widened windows' (Out-Name 'build_readout_corpus') @('audit\build_readout_corpus.py', '--run-dir', $R, '--contact', $Contact) | Out-Null
Get-Content (Out-Name 'build_readout_corpus') | Write-Host
Invoke-Py 'linking diagnostic' (Out-Name 'link_diagnostic') @('audit\link_diagnostic.py', '--run-dir', $R) | Out-Null
Get-Content (Out-Name 'link_diagnostic') | Write-Host
Write-Host "`nDone. Send the folder $R (the two sheets and the printed counts; link_pairs.csv too if it is under 20 MB)." -ForegroundColor Green
