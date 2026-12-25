# D-210 (2026-12-24): the ONE confirmation of the six S-1/F-1 rules on 2022-25 (then 2026 for any that pass), and the four
# mechanics ideas in discovery. Offline: the caches and D-208's event dates. About 10 to 30 minutes.
#   1. audit\confirm_financing.py: runs once (data\live\confirmation_D-210.json refuses a second run without -RerunReason)
#   2. audit\mechanics_probe.py: reverse splits, lockups, the first S-1/A, repeat issuers (discovery only, to 2021)
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_confirm_financing.ps1
param([string]$Events = '', [string]$Data = 'probe_results\20261223_2105_breadth_data', [string]$Prices = '',
      [string]$RerunReason = '', [switch]$SkipGate)
. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Events) { $Events = Join-Path (Get-ChildItem probe_results -Directory -Filter '*_registry_events' | Sort-Object Name | Select-Object -Last 1).FullName 'registry_events.csv' }
if (-not $Prices) { $Prices = (Get-ChildItem probe_results -Directory -Filter '*_breadth_prices' | Sort-Object Name | Select-Object -Last 1).FullName }
$R = New-RunFolder 'confirm_financing'
"inputs: events $Events; $Data; prices $Prices; rerun reason: '$RerunReason'" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
if (-not $SkipGate) {
    Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
    Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
}
$common = @('--events', $Events, '--mapped', (Join-Path $Data 'market_reaction_reachable_mapped.csv'),
            '--census', (Join-Path $Prices 'price_cache_census.csv'), '--out-dir', $R)
if (Test-Path (Join-Path $Prices 'universe_tickers.csv')) { $common += @('--tickers', (Join-Path $Prices 'universe_tickers.csv')) }
$c = @('audit\confirm_financing.py') + $common
if ($RerunReason) { $c += @('--rerun-reason', $RerunReason) }
Invoke-Py 'step 1: the one confirmation (2022-25, then 2026)' (Out-Name 'confirm_financing') $c -Ok @(0, 2) | Out-Null
Get-Content (Out-Name 'confirm_financing') | Write-Host
Invoke-Py 'step 2: four mechanics ideas (discovery only)' (Out-Name 'mechanics_probe') (@('audit\mechanics_probe.py') + $common) -Ok @(0) | Out-Null
Get-Content (Out-Name 'mechanics_probe') | Write-Host
Write-Host "`nDone. Send the folder $R (the *.txt files, confirmation.json, confirmation_trades.csv, mechanics_cells.csv)." -ForegroundColor Green
