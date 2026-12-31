# Start VITA. Creates .env and the Python environment the first time, and rebuilds the web app when it changed.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Stop-Start($message) { Write-Host $message -ForegroundColor Red; exit 1 }
function Test-Exit($step) { if ($LASTEXITCODE -ne 0) { Stop-Start "$step failed. See the messages above." } }

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Stop-Start 'Created .env. Add a model API key to it, then run this again.'
}
if (-not (Test-Path .venv)) {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Stop-Start 'Install Python 3.12 first: https://www.python.org/downloads/' }
    python -c "import sys; sys.exit(sys.version_info < (3, 12))"
    if ($LASTEXITCODE -ne 0) { Stop-Start 'VITA needs Python 3.12 or newer.' }
    python -m venv .venv
    Test-Exit 'Creating the Python environment'
}
.\.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
Test-Exit 'Installing Python packages'

$built = Get-Item web/dist/index.html -ErrorAction SilentlyContinue
$sources = @(Get-ChildItem web/src, web/public -Recurse -File) + @(Get-Item web/index.html, web/package-lock.json)
if (-not $built -or ($sources | Where-Object LastWriteTime -gt $built.LastWriteTime)) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Stop-Start 'Install Node 24 first: https://nodejs.org/' }
    Push-Location web
    npm ci
    Test-Exit 'Installing web packages'
    npm run build
    Test-Exit 'Building the web app'
    Pop-Location
}
.\.venv\Scripts\python.exe -m vita
exit $LASTEXITCODE
