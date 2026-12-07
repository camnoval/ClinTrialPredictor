# D-113 (2026-11-18): the edge sweep for all three targets in one command, training side only.
# The gate, then audit\edge_sweep.py for market, endpoint met and advancement. Writes only
# reports in probe_results; changes no model. Stops at the first failing step.
#
# Run from the repo root (Windows PowerShell 5.1 or PowerShell 7):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_edge_sweep.ps1
$ErrorActionPreference = 'Stop'
$O = 'probe_results'
$TailLines = 40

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
$f = "$O\run_checks_edge_sweep.txt"
Step 'gate' $f { python scripts\run_checks.py | Out-File -Encoding utf8 $f }
Get-Content $f -Tail 2
foreach ($t in 'market', 'endpoint_met', 'advancement') {
    $f = "$O\edge_sweep_$t.txt"
    Step "edge sweep: $t" $f { python audit\edge_sweep.py --target $t | Out-File -Encoding utf8 $f }
    Get-Content $f -Tail 3
}
Write-Host "`nDone. Send probe_results\edge_sweep_*.txt." -ForegroundColor Green
