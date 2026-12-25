# D-208 (2026-12-24): registry-change and filing events. Each step goes on if an earlier one stops.
#   1. AACT's MONTHLY archives 2017 to 2026 (studies and sponsors, the extra D-208 columns, each archive's header kept),
#      into data\aact_slices_monthly; range requests through AACT's API (AACT_API_KEY); resumable: a month already
#      written is skipped, so a rerun picks up where a stop left off. The quarterly slices already held that date their
#      updates (2018-04 on, 31) are COPIED from data\aact_slices, not downloaded (the owner, 2026-12-24); about 89
#      archives are fetched, about 3 to 4 hours (AACT's hourly limit).
#   2. the probe (audit\registry_events.py): the slices' columns, every period's event counts, the timing census, the
#      filing events, then DISCOVERY ONLY (day 0 to 2021-12-31; no price after that day is read): the positive control,
#      every event against its own-stock placebos, the cells, the family luck line, the negative control, a planted
#      edge, and the sizing of confirmation and of 2026 from counts. Offline. About 20 to 60 minutes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_registry_events.ps1
#   options: -SkipFetch (the probe only, on the slices already written), -SkipGate
param([string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$History = 'probe_results\20261222_0804_history_corpus',
      [string]$Breadth = 'probe_results\20261223_2011_breadth', [string]$Backtest = 'probe_results\20261223_0008_backtest',
      [string]$Prices = '', [switch]$SkipFetch, [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'registry_events'
"inputs: $Data; $History; $Breadth; $Backtest; prices $Prices; AACT_API_KEY set: $([bool]$env:AACT_API_KEY)" |
    Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if ($SkipGate) {
    "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
} else {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$Mapped = (Join-Path $Data 'market_reaction_reachable_mapped.csv')
if (-not $SkipFetch) {
    $ids = @($Mapped, (Join-Path $History 'market_reaction_reachable_mapped.csv')) | Where-Object { Test-Path $_ }
    Invoke-Py 'step 1: AACT monthly slices 2017-2026' (Out-Name 'fetch_aact_slices') (@('audit\fetch_aact_slices.py', '--ids') + $ids +
        @('--first', '2017', '--last', '2026', '--monthly', '--out', 'data\aact_slices_monthly', '--reuse', 'data\aact_slices')) -Ok @(0, 1, 2) | Out-Null
    Get-Content (Out-Name 'fetch_aact_slices') -Tail 6 | Write-Host
}
$t = @(); if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $t = @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
Invoke-Py 'step 2: the registry and filing events' (Out-Name 'registry_events') (@('audit\registry_events.py', '--mapped', $Mapped,
    '--census', (Join-Path $Prices 'price_cache_census.csv'), '--scores', (Join-Path $Breadth 'breadth_universe.csv'),
    '--readouts', (Join-Path $Backtest 'backtest_events.csv'), '--slices', 'data\aact_slices_monthly', '--out-dir', $R) + $t) -Ok @(0, 2, 3) | Out-Null
Get-Content (Out-Name 'registry_events') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, registry_events.json, discovery_cells.csv). The slices stay in data\aact_slices_monthly." -ForegroundColor Green
