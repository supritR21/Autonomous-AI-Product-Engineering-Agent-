$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $repo '.runtime/local.env'
if (-not (Test-Path -LiteralPath $envFile)) { throw 'Run scripts/start-local.ps1 first' }
docker compose -p resolveai_local -f (Join-Path $repo 'docker-compose.yml') --env-file $envFile exec -T collectops-api python -m app.seed
if ($LASTEXITCODE -ne 0) { throw 'CollectOps seed failed' }
