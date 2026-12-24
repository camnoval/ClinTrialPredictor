# D-206 (2026-12-23): the breadth design's data, all free. Each step goes on if an earlier one stops.
#   1. the 2017-25 funnel again, keeping companies gone since (--population widened --keep-no-ticker), offline
#   2. AACT's archives, one slice a quarter, 2016-2025 (studies and sponsors; range requests, resumable)
#   3. SEC share counts for every universe company (cached; 5 requests a second)
#   4. the price caches already held (Yahoo and Tiingo, both eras), against every universe company; no request
#   5. Tiingo's free ticker list against the universe (one file; no price request)
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_breadth_data.ps1 -Contact you@example.com
#   options: -AllowFull (download whole AACT archives if ranges are refused), -Urls links.txt, -First 2016 -Last 2025
param([string]$Contact = '', [string]$History = 'probe_results\20261222_0804_history_corpus', [int]$First = 2016,
      [int]$Last = 2025, [string]$Urls = '', [switch]$AllowFull, [switch]$SkipGate)
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder 'breadth_data'
"inputs: history $History; AACT $First to $Last" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
Invoke-Py 'step 1: the 2017-25 funnel, gone companies kept' (Out-Name 'probe_market_reaction') @('audit\probe_market_reaction.py',
    '--population', 'widened', '--keep-no-ticker', '--out-dir', $R) -Ok @(0, 1, 2, 3) | Out-Null
$Mapped = @((Join-Path $R 'market_reaction_reachable_mapped.csv'), (Join-Path $History 'market_reaction_reachable_mapped.csv')) | Where-Object { Test-Path $_ }
$a = @('audit\fetch_aact_slices.py', '--ids') + $Mapped + @('--first', "$First", '--last', "$Last")
if ($Urls) { $a += @('--urls', $Urls) }
if ($AllowFull) { $a += '--allow-full' }
Invoke-Py 'step 2: AACT quarterly slices' (Out-Name 'fetch_aact_slices') $a -Ok @(0, 1, 2) | Out-Null
Invoke-Py 'step 3: SEC share counts' (Out-Name 'fetch_company_facts') (@('audit\fetch_company_facts.py', '--contact', $Contact, '--ciks-from') + $Mapped) -Ok @(0, 1, 2) | Out-Null
$SymbolRuns = @('probe_results\20261222_1723_price_history', 'probe_results\20261222_1135_price_history', 'probe_results\20261220_1748_company_size',
    'probe_results\20261220_1145_market_results', 'probe_results\20261217_2353_market_reading') | Where-Object { Test-Path $_ }
Invoke-Py 'step 4: the price caches already held' (Out-Name 'price_cache_census') (@('audit\price_cache_census.py', '--out-dir', $R, '--mapped') + $Mapped + @('--symbols-from') + $SymbolRuns) -Ok @(0, 1) | Out-Null
Invoke-Py 'step 5: Tiingo coverage' (Out-Name 'tiingo_coverage') (@('audit\tiingo_coverage.py', '--out-dir', $R, '--mapped') + $Mapped) -Ok @(0, 1) | Out-Null
foreach ($n in 'probe_market_reaction', 'fetch_aact_slices', 'fetch_company_facts', 'price_cache_census', 'tiingo_coverage') {
    Write-Host "`n== $n (last 25 lines)"; Get-Content (Out-Name $n) -Tail 25 | Write-Host }
Write-Host "`nDone. Send the folder $R (the *.txt files; price_cache_census.csv, to_fetch.csv, tiingo_coverage.csv). The AACT slices stay in data\aact_slices." -ForegroundColor Green
