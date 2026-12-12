$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
& python (Join-Path $PSScriptRoot 'generate-local-env.py')
if ($LASTEXITCODE -ne 0) { throw 'Unable to create local environment' }
$envFile = Join-Path $repo '.runtime/local.env'
$logFile = Join-Path $repo '.runtime/local-start.log'
$ErrorActionPreference = 'Continue'
& docker compose -p resolveai_local -f (Join-Path $repo 'docker-compose.yml') --env-file $envFile up -d --build *>> $logFile
$status = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($status -ne 0) { throw "Local stack did not start. Check $logFile and confirm ports 3000, 3001, 8000 and 8001 are free." }
$checks = @('http://localhost:8000/ready', 'http://localhost:3000/api/health',
            'http://localhost:8001/ready', 'http://localhost:3001/api/health')
$ready = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    $ready = $true
    foreach ($url in $checks) {
        try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 | Out-Null }
        catch { $ready = $false; break }
    }
    if ($ready) { break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw "Local services did not become ready. Check $logFile" }
Write-Output 'Local stack started. Open http://localhost:3000/signup'
Write-Output 'CollectOps: http://localhost:3001'
Write-Output 'Run scripts/test-local.ps1 for authentication, fixture and runner checks.'
