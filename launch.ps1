param([int]$Port = 8501)
$ErrorActionPreference = 'Stop'
$studioRoot = $PSScriptRoot
$pythonCandidates = @(
    (Join-Path $studioRoot '.venv\Scripts\python.exe'),
    (Join-Path (Split-Path $studioRoot -Parent) '.poster-venv\Scripts\python.exe')
)
$studioPython = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $studioPython) {
    throw 'Create a virtual environment and install requirements.txt first. See README.md.'
}
Push-Location -LiteralPath $studioRoot
try {
    & $studioPython -m streamlit run app.py --server.address 127.0.0.1 --server.port $Port
} finally {
    Pop-Location
}
