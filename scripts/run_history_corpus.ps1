# D-188 (2026-12-21): step 3, part 1, the history corpus: the readouts of 2009 to 2016 (D-187's history
# population) through the 2017 to 2025 pipeline, each part writing its OWN files so nothing of 2017 to 2025 is
# replaced:
#  1. the history funnel (audit\probe_market_reaction.py --population history): the mapped trials, now
#     with the companies gone since kept with no current ticker (dated at pricing, D-188)
#  2. the readout corpus for their windows (SEC's full-text search, then the archive) to
#     data\market\readout_corpus_history.csv
#  3. the linking diagnostic on it (link_pairs.csv in the run folder: the any-filer search's controls)
#  4. the any-filer search (NCT numbers, study codes, drug codes across every filer), retried as the
#     overnight run was (it resumes from its cache); exit 2 = its controls failed: the search stops, the
#     run goes on
#  5. BioSpace's releases 2008 to 2018 for these sponsors to data\market\biospace_docs_history.csv
# Network: SEC and BioSpace, cached and paced; expect many hours. The computer is kept awake.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_history_corpus.ps1 -Contact you@example.com
# Resume after a stop: ... -Contact you@example.com -ResumeFrom latest -SkipGate (steps 1 to 3's outputs are
# taken from the newest *_history_corpus folder holding them, and a finished search from the newest folder
# holding one (D-191); every fetch is cached, so nothing repeats).
param([string]$Contact = '', [string]$ResumeFrom = '', [switch]$SkipGate)

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "SEC and BioSpace ask for a contact email: -Contact you@example.com" }
$Mapped = 'market_reaction_reachable_mapped.csv'
$Corpus = 'data\market\readout_corpus_history.csv'
$Bio = 'data\market\biospace_docs_history.csv'
$Src = ''
if ($ResumeFrom) {
    if ($ResumeFrom -eq 'latest') {
        $Src = Get-ChildItem 'probe_results' -Directory -Filter '*_history_corpus' | Sort-Object Name -Descending |
            Where-Object { Test-Path (Join-Path $_.FullName $Mapped) } | Select-Object -First 1 | ForEach-Object { $_.FullName }
        if (-not $Src) { throw "No probe_results\*_history_corpus folder holds ${Mapped}; run without -ResumeFrom." }
    } else {
        $Src = $ResumeFrom
        if (-not (Test-Path (Join-Path $Src $Mapped))) { throw "$Src holds no $Mapped." }
    }
}
$awake = $false
try {
    Add-Type -Namespace TrialPos -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [TrialPos.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null
    $awake = $true
} catch { Write-Host "note: could not keep the computer awake ($_); set Windows not to sleep while plugged in" -ForegroundColor Yellow }
try {
    $R = New-RunFolder 'history_corpus'
    if ($SkipGate) {
        "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
    } else {
        Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
        Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
    }
    if ($Src) {
        foreach ($f in @($Mapped, 'market_reaction_reachable.csv', 'link_pairs.csv')) {
            $p = Join-Path $Src $f
            if (Test-Path $p) { Copy-Item $p $R }
        }
        Get-ChildItem $Src -Filter 'probe_market_reaction_*.txt' | Copy-Item -Destination $R
        "steps 1 to 3 taken from $Src (resumed)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== steps 1 to 3 taken from $Src (resumed)" -ForegroundColor Cyan
        # D-191: a FINISHED any-filer search (its documents file, and an output that reached its summary) in any
        # earlier *_history_corpus folder, newest first, is taken too, so a resume goes straight to BioSpace
        $Done = Get-ChildItem 'probe_results' -Directory -Filter '*_history_corpus' | Sort-Object Name -Descending |
            Where-Object { (Test-Path (Join-Path $_.FullName 'anyfiler_docs.csv')) -and
                           (Get-ChildItem $_.FullName -Filter 'search_all_filers_*.txt' | Select-String -Pattern 'WHAT IT FOUND' -Quiet) } |
            Select-Object -First 1 | ForEach-Object { $_.FullName }
        if ($Done) {
            foreach ($f in @('anyfiler_docs.csv', 'anyfiler_hits.csv')) { Copy-Item (Join-Path $Done $f) $R }
            Get-ChildItem $Done -Filter 'search_all_filers_*.txt' | Copy-Item -Destination $R
            "step 4 taken from $Done (its search had finished)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
            Write-Host "== step 4 taken from $Done (its search had finished)" -ForegroundColor Cyan
        }
    } else {
        Invoke-Py 'step 1: the history funnel' (Out-Name 'probe_market_reaction') @('audit\probe_market_reaction.py', '--population', 'history', '--out-dir', $R) | Out-Null
        Get-Content (Out-Name 'probe_market_reaction') | Select-String -Pattern 'D-188|reachable|THE RULE' | Write-Host
    }
    if (-not (Test-Path (Join-Path $R 'link_pairs.csv'))) {
        # D-189: retried as the search is (exit 1: stopped; the cache keeps everything, so a rerun resumes)
        for ($i = 1; $i -le 6; $i++) {
            $code = Invoke-Py "step 2: the history corpus, attempt $i of 6" (Out-Name "build_readout_corpus_$i") @('audit\build_readout_corpus.py', '--run-dir', $R, '--contact', $Contact, '--corpus-out', $Corpus) -Ok @(0, 1)
            Get-Content (Out-Name "build_readout_corpus_$i") -Tail 12 | Write-Host
            if ($code -eq 0) { break }
            if ($i -eq 6) { throw "step 2 stopped six times; send me $R" }
            Write-Host "`nattempt $i stopped; the cache keeps everything; waiting 15 minutes" -ForegroundColor Yellow; Start-Sleep -Seconds 900
        }
        Invoke-Py 'step 3: the linking diagnostic' (Out-Name 'link_diagnostic') @('audit\link_diagnostic.py', '--run-dir', $R, '--corpus', $Corpus) | Out-Null
        Get-Content (Out-Name 'link_diagnostic') -Tail 20 | Write-Host
    }
    for ($i = 1; ($i -le 6) -and -not (Test-Path (Join-Path $R 'anyfiler_docs.csv')); $i++) {
        $code = Invoke-Py "step 4: any-filer search, attempt $i of 6" (Out-Name "search_all_filers_$i") @('audit\search_all_filers.py', '--run-dir', $R, '--out-dir', $R, '--contact', $Contact) -Ok @(0, 1, 2)
        Get-Content (Out-Name "search_all_filers_$i") -Tail 25 | Write-Host
        if ($code -ne 1) { break }
        if ($i -lt 6) { Write-Host "`nattempt $i stopped; the cache keeps everything; waiting 15 minutes" -ForegroundColor Yellow; Start-Sleep -Seconds 900 }
    }
    for ($i = 1; $i -le 6; $i++) {
        $code = Invoke-Py "step 5: BioSpace 2008 to 2018, attempt $i of 6" (Out-Name "fetch_biospace_$i") @('audit\fetch_biospace.py', '--assign-dir', $R, '--contact', $Contact, '--out', $Bio, '--first-year', '2008', '--last-year', '2018') -Ok @(0, 1)
        Get-Content (Out-Name "fetch_biospace_$i") -Tail 12 | Write-Host
        if ($code -eq 0) { break }
        if ($i -lt 6) { Write-Host "`nattempt $i stopped; waiting 15 minutes" -ForegroundColor Yellow; Start-Sleep -Seconds 900 }
    }
    Write-Host "`nDone. Send the folder $R (its .txt files and link_pairs.csv if under 20 MB)." -ForegroundColor Green
} finally {
    if ($awake) { [TrialPos.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null }
}
