# D-121 (2026-12-06): the shared step runner, dot-sourced by every scripts\run_*.ps1.
# Works under Windows PowerShell 5.1 and PowerShell 7.
#
# What it fixes in the earlier runners (each had its own copy of Step):
#  - Python's stderr (tracebacks, warnings) now reaches the step's output file. It is merged
#    with 2>&1 under a LOCAL ErrorActionPreference of 'Continue': under 'Stop', Windows
#    PowerShell 5.1 turns the first stderr line of a native command, even a warning, into a
#    terminating error. Success is judged by the exit code alone.
#  - $LASTEXITCODE is reset before each step, so a step can never read a previous one's code.
#  - Python writes UTF-8 and the console decodes UTF-8 (PYTHONIOENCODING and
#    [Console]::OutputEncoding), so non-ASCII drug names are not mangled on the way to the
#    file. Out-File -Encoding utf8 writes a BOM under 5.1 and none under 7; both read fine.
#  - Every run writes into its own folder, probe_results\<yyyyMMdd_HHmm>_<runner>, and refuses
#    an existing one, so a rerun never overwrites an output the handoff cites. File names
#    keep the AACT snapshot date (_aact20261001); the folder carries the run's own time.
#  - steps.txt in the run folder records each step's command, exit code and times.
#  - The interpreter is the repo's own .venv\Scripts\python.exe when it exists, whether or
#    not the shell activated it: a run on 2026-12-06 resolved 'python' to conda base (3.13,
#    no pytest) instead. Without a .venv the runner says so loudly and uses 'python'.

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false   # PowerShell 7.3+; harmless elsewhere
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch {
    Write-Host 'note: this host has no console encoding to set; output files are unaffected'
}
$AactSnapshot = '20261001'          # services/aact_snapshot.py PINNED; names output files
$TailLines = 40                     # lines of a failing step's output shown on screen
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
if (Test-Path $VenvPython) {
    $Python = $VenvPython
} else {
    $Python = 'python'
    Write-Host "WARNING: no $VenvPython; using 'python' from PATH. Reproduction and training" -ForegroundColor Yellow
    Write-Host "         need the project's environment: stop here unless that is intended." -ForegroundColor Yellow
}

function New-RunFolder([string]$Runner) {
    $stamp = Get-Date -Format 'yyyyMMdd_HHmm'
    $dir = Join-Path 'probe_results' "${stamp}_$Runner"
    if (Test-Path $dir) { throw "Run folder $dir already exists; wait a minute and rerun." }
    New-Item -ItemType Directory -Path $dir | Out-Null
    $script:RunDir = $dir
    $script:StepLog = Join-Path $dir 'steps.txt'
    "run $Runner started $(Get-Date -Format s)" | Out-File -FilePath $script:StepLog -Encoding utf8
    $exe = & $Python -c 'import sys; print(sys.executable)'
    "python $exe" | Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    # D-121 (2026-12-07): every run records its full environment. numpy moved from 2.3.0 to
    # 2.5.2 between the served training run and the first reproduction, unrecorded.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Python -m pip freeze 2>&1 | ForEach-Object { "$_" } |
            Out-File -FilePath (Join-Path $dir 'environment.txt') -Encoding utf8
    } finally {
        $ErrorActionPreference = $prev
    }
    Write-Host "Run folder: $dir   (python: $exe)" -ForegroundColor Cyan
    return $dir
}

function Out-Name([string]$Step) {
    # The output file of a step: <step>_aact<snapshot>.txt inside the run folder.
    return Join-Path $script:RunDir "${Step}_aact$AactSnapshot.txt"
}

function Invoke-Py {
    # Runs python with $PyArgs, stdout AND stderr into $OutFile. Throws unless the exit code
    # is in $Ok. Returns the exit code.
    param([string]$Name, [string]$OutFile, [string[]]$PyArgs, [int[]]$Ok = @(0))
    Write-Host "`n== $Name  ($(Get-Date -Format HH:mm:ss))" -ForegroundColor Cyan
    $global:LASTEXITCODE = 0
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Python @PyArgs 2>&1 | ForEach-Object { "$_" } | Out-File -FilePath $OutFile -Encoding utf8
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    "$(Get-Date -Format HH:mm:ss) exit $code  $Name  $Python $($PyArgs -join ' ')  -> $OutFile" |
        Out-File -FilePath $script:StepLog -Encoding utf8 -Append
    if ($Ok -notcontains $code) {
        if (Test-Path $OutFile) {
            Write-Host "-- last $TailLines lines of $OutFile --" -ForegroundColor Yellow
            Get-Content $OutFile -Tail $TailLines | Write-Host
        }
        throw "STOPPED at '$Name' (exit $code). Send me $script:RunDir."
    }
    return $code
}
