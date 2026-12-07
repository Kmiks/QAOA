$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Project virtual environment not found: $Python"
}

function Invoke-PythonScript {
    param(
        [Parameter(Mandatory = $true)][string]$Script,
        [string[]]$Arguments = @()
    )

    Write-Host "=== $Script"
    & $Python $Script @Arguments
    $scriptExitCode = $LASTEXITCODE
    if ($scriptExitCode -ne 0) {
        throw "$Script failed with exit code $scriptExitCode"
    }
}

Invoke-PythonScript 'validate_environment.py'
Invoke-PythonScript '01_honeypot_params.py'
Invoke-PythonScript '02_rba_params.py' @('data/rba-dataset.zip')
Invoke-PythonScript '02b_attack_ip_check.py' @('data/rba-dataset.zip')
Invoke-PythonScript '03_lanl_params.py' @('data/lanl-auth-dataset-1-00.bz2')
Invoke-PythonScript '04_build_parameters.py'
Invoke-PythonScript '05_run_experiment.py'
Invoke-PythonScript '06_qiskit_crosscheck.py'

Write-Host '=== 07_review_analyses.py'
$reviewOutput = & $Python '07_review_analyses.py' 2>&1
$reviewExitCode = $LASTEXITCODE
$reviewOutput | Tee-Object -FilePath 'outputs/review_analyses.log'
if ($reviewExitCode -ne 0) {
    throw "07_review_analyses.py failed with exit code $reviewExitCode"
}

Invoke-PythonScript '07a_trace_measured.py'
