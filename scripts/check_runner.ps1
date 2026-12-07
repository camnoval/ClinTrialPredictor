# D-121 (2026-12-06): a one-off self-test of scripts\_runner.ps1 on the owner's machine, under
# BOTH Windows PowerShell 5.1 and PowerShell 7 (the sandbox has no PowerShell). Expected:
#   PASS a warning on stderr does not stop a step, and reaches the output file
#   PASS a failing step stops with its exit code, and its traceback reaches the output file
#   PASS a non-ASCII name survives the trip to the file
# Run from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_runner.ps1
#   pwsh -NoProfile -File scripts\check_runner.ps1
. (Join-Path $PSScriptRoot '_runner.ps1')
$R = New-RunFolder "check_runner_ps$($PSVersionTable.PSVersion.Major)"
$fails = 0
function Report([bool]$Ok, [string]$What) {
    Write-Host ("{0} {1}" -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $What)
    if (-not $Ok) { $script:fails++ }
}

$f1 = Out-Name 'warning_step'
$code = Invoke-Py 'warning on stderr' $f1 @('-c', 'import sys, warnings; print(chr(116)+chr(946)+chr(52)); warnings.warn(chr(119)+chr(49)); print(chr(100)+chr(111)+chr(110)+chr(101))')
$text = Get-Content $f1 -Encoding utf8 -Raw
Report ($code -eq 0 -and $text -match 'UserWarning' -and $text -match 'done') 'a warning on stderr does not stop a step, and reaches the output file'
Report ($text -match ([string][char]0x03B2)) 'a non-ASCII name survives the trip to the file'

$f2 = Out-Name 'failing_step'
Write-Host "(the next step fails ON PURPOSE: its stop message and tail are expected)"
$stopped = $false
try {
    Invoke-Py 'failing step' $f2 @('-c', 'import sys; print(chr(111)+chr(117)+chr(116)); raise SystemExit(chr(98)+chr(111)+chr(111)+chr(109))') | Out-Null
} catch {
    $stopped = $_.Exception.Message -match 'exit 1'
}
$text = Get-Content $f2 -Encoding utf8 -Raw
Report ($stopped -and $text -match 'boom' -and $text -match 'out') 'a failing step stops with its exit code, and its message reaches the output file'

if ($fails) { Write-Host "`n$fails check(s) FAILED. Send me $R." -ForegroundColor Red; exit 1 }
Write-Host "`nAll runner checks passed. ($R)" -ForegroundColor Green
