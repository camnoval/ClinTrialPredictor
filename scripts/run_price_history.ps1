# D-197 (2026-12-22): step 3(d) and 3(e) on the releases D-192 queued (audit\price_history_queue.py): the ticker
# dated to the readout, prices from 2008 (their own caches), the size at day -5. NO RETURN is computed or written.
# Network: Yahoo (one request a second), SEC company facts (five a second), Tiingo for companies gone since
# (D-198: back to back up to 48 in any hour, its free plan's 50, and 950 a run). Resumable: every answer is
# cached; a refusal stops the run and the runner tries again after 15 minutes (six attempts). The computer is kept
# awake; set "When plugged in: Do nothing" for the lid.
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_price_history.ps1 -Contact you@example.com -TiingoToken <token>
# The token is set for this run's process only and passed to Python through the environment, never as an argument:
# steps.txt records only whether one was given.
param([string]$Contact = '', [string]$Assign = 'probe_results\20261222_0930_history_assign',
      [string]$History = 'probe_results\20261222_0804_history_corpus', [string]$Fit = 'probe_results\20261218_1710_market_linking',
      [string]$FitAnyfiler = 'probe_results\20261219_1638_overnight', [string]$SizeDir = 'probe_results\20261220_1748_company_size',
      [switch]$SkipGate, [string]$TiingoToken = '')

. (Join-Path $PSScriptRoot '_runner.ps1')
if (-not $Contact) { throw "SEC asks for a contact email: -Contact you@example.com" }
if ($TiingoToken) { $env:TIINGO_TOKEN = $TiingoToken }
foreach ($p in @((Join-Path $Assign 'verify_sheet_history.csv'), (Join-Path $Assign 'verify_sheet_extension.csv'),
                 (Join-Path $SizeDir 'market_reaction_returns.csv'), 'data\sec\full_index')) {
    if (-not (Test-Path $p)) { throw "$p not found" }
}
$awake = $false
try {
    Add-Type -Namespace TrialPos -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
    [TrialPos.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null
    $awake = $true
} catch { Write-Host "note: could not keep the computer awake ($_)" -ForegroundColor Yellow }
try {
    $R = New-RunFolder 'price_history'
    "queue from $Assign; history $History; fit $Fit; sizes $SizeDir; Tiingo token given: $([bool]$env:TIINGO_TOKEN)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    if ($SkipGate) {
        "gate skipped (-SkipGate)" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
        Write-Host "`n== gate skipped (-SkipGate)" -ForegroundColor Yellow
    } else {
        Invoke-Py 'gate' (Out-Name 'run_checks') @('scripts\run_checks.py', '--skip-if-unchanged') | Out-Null
        Get-Content (Out-Name 'run_checks') -Tail 2 | Write-Host
    }
    $A = @('audit\price_history_queue.py', '--assign-dir', $Assign, '--history-dir', $History, '--fit-run-dir', $Fit,
           '--fit-anyfiler-dir', $FitAnyfiler, '--size-dir', $SizeDir, '--out-dir', $R, '--contact', $Contact)
    for ($i = 1; $i -le 6; $i++) {
        $code = Invoke-Py "dated tickers, prices and sizes, attempt $i of 6" (Out-Name "price_history_queue_$i") $A -Ok @(0, 1)
        Get-Content (Out-Name "price_history_queue_$i") -Tail 40 | Write-Host
        if ($code -eq 0) { break }
        if ($i -eq 6) { throw "stopped six times; send me $R" }
        Write-Host "`nattempt $i stopped; the cache keeps everything; waiting 15 minutes" -ForegroundColor Yellow; Start-Sleep -Seconds 900
    }
    Write-Host "`nDone. Send the folder $R (price_history_queue_*.txt, priced_queue.csv, sized_2017_unknowns.csv)." -ForegroundColor Green
} finally {
    if ($awake) { [TrialPos.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null }
}
