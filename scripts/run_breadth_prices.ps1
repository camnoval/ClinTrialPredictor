# D-206 (2026-12-23): the breadth design's prices and as-of dates, all free. Each step goes on if an earlier one stops;
# every step resumes from its cache, so rerun the same line after a stop (Tiingo's free tier allows ~48 requests an hour).
#   1. (only with -Sweep) SEC sweep of the companies gone since for their releases; by default the documents already
#      on disk are used: every run's anyfiler_docs.csv and the corpora (they hold most gone companies' releases)
#   2. the ticker at the time for each uncovered company (D-197's chain: SEC's dated name must agree), its prices cached
#   3. AACT's quarterly slices 2017-2025: signs in with AACT_USER / AACT_PASSWORD from the environment (as the AACT pull);
#      else pages saved into data\aact_pages, or data\aact_cookie.txt
#   4. the cache census again: coverage after
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_breadth_prices.ps1 -Contact you@example.com -TiingoToken <token>
param([string]$Contact = '', [string]$TiingoToken = '', [string]$Data = 'probe_results\20261223_2105_breadth_data',
      [string]$History = 'probe_results\20261222_0804_history_corpus', [switch]$Sweep, [switch]$AllowFull, [switch]$SkipGate)
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken }
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'breadth_prices'
"inputs: $Data; $History; Tiingo token given: $([bool]$env:TIINGO_TOKEN)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$Mapped = @((Join-Path $Data 'market_reaction_reachable_mapped.csv'), (Join-Path $History 'market_reaction_reachable_mapped.csv')) | Where-Object { Test-Path $_ }
$Corpus = 'data\market\readout_corpus_breadth.csv'
if ($Sweep) {
    Invoke-Py 'step 1: SEC sweep for the companies gone since' (Out-Name 'build_readout_corpus') @('audit\build_readout_corpus.py',
        '--run-dir', $Data, '--contact', $Contact, '--corpus-out', $Corpus) -Ok @(0, 1, 2, 3) | Out-Null
}
$DocFiles = @(Get-ChildItem -Path 'probe_results' -Recurse -Filter 'anyfiler_docs.csv' | ForEach-Object { $_.FullName })
if (Test-Path $Corpus) { $DocFiles += $Corpus }
$docs = @(); if ($DocFiles.Count) { $docs = @('--docs') + $DocFiles }
"documents read for stated tickers: $($DocFiles.Count) files; AACT_USER set: $([bool]$env:AACT_USER)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
Invoke-Py 'step 2: the ticker at the time' (Out-Name 'universe_tickers') (@('audit\universe_tickers.py', '--to-fetch', (Join-Path $Data 'to_fetch.csv'),
    '--out-dir', $R, '--mapped') + $Mapped + $docs) -Ok @(0, 1, 2) | Out-Null
$a = @('audit\fetch_aact_slices.py', '--ids') + $Mapped + @('--first', '2017', '--last', '2025', '--pages-dir', 'data\aact_pages')
if (Test-Path 'data\aact_cookie.txt') { $a += @('--cookie-file', 'data\aact_cookie.txt') }
if ($AllowFull) { $a += '--allow-full' }
Invoke-Py 'step 3: AACT quarterly slices' (Out-Name 'fetch_aact_slices') $a -Ok @(0, 1, 2) | Out-Null
$SymbolRuns = @($R, 'probe_results\20261222_1723_price_history', 'probe_results\20261222_1135_price_history', 'probe_results\20261220_1748_company_size',
    'probe_results\20261220_1145_market_results', 'probe_results\20261217_2353_market_reading') | Where-Object { Test-Path $_ }
Invoke-Py 'step 4: the cache census again' (Out-Name 'price_cache_census') (@('audit\price_cache_census.py', '--out-dir', $R, '--mapped') + $Mapped + @('--symbols-from') + $SymbolRuns) -Ok @(0, 1) | Out-Null
foreach ($n in 'build_readout_corpus', 'universe_tickers', 'fetch_aact_slices', 'price_cache_census') {
    if (Test-Path (Out-Name $n)) { Write-Host "`n== $n (last 20 lines)"; Get-Content (Out-Name $n) -Tail 20 | Write-Host } }
Write-Host "`nDone. Send the folder $R (the *.txt files, universe_tickers.csv, price_cache_census.csv)." -ForegroundColor Green
