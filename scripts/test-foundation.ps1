$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Create .venv and install both requirements files first.' }
Push-Location 'apps/api'
try { & $python -m pytest tests -q } finally { Pop-Location }
Push-Location 'sandbox-app/backend'
try { & $python -m pytest ../trusted-tests -q } finally { Pop-Location }
