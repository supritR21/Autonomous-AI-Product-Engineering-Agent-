$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $repo '.runtime/local.env'
if (-not (Test-Path -LiteralPath $envFile)) { throw 'Ignored local environment is missing' }
$ErrorActionPreference = 'Continue'
& docker compose -p resolveai_local -f (Join-Path $repo 'docker-compose.yml') --env-file $envFile down
$status = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($status -ne 0) { throw 'Unable to stop local stack' }
Write-Output 'Local stack stopped; database volume and credentials were preserved.'
