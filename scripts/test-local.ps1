$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $repo '.runtime/local.env'
if (-not (Test-Path -LiteralPath $envFile)) { throw 'Run scripts/start-local.ps1 first' }
$compose = @('-p', 'resolveai_local', '-f', (Join-Path $repo 'docker-compose.yml'), '--env-file', $envFile)
foreach ($module in @('app.smoke_stack', 'app.smoke_investigation', 'app.smoke_runner')) {
    $ErrorActionPreference = 'Continue'
    & docker compose @compose exec -T api python -m $module
    $status = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($status -ne 0) { throw "Local check failed: $module" }
}
Write-Output 'Local authentication, fixture investigation and runner checks passed.'
