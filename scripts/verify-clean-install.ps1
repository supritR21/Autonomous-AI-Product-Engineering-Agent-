param([switch]$KeepStack)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $repo '.runtime'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$project = 'resolveai_clean_' + ([guid]::NewGuid().ToString('N').Substring(0, 8))
if ($project -notmatch '^resolveai_clean_[0-9a-f]{8}$') { throw 'Invalid isolated project name' }
$envPath = Join-Path $runtime ($project + '.env')
$logPath = Join-Path $runtime ($project + '.log')

function New-Secret {
    $bytes = [byte[]]::new(32)
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) }
    finally { $generator.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

$platformPassword = New-Secret
$collectopsPassword = New-Secret
$readerPassword = New-Secret
$replacements = @{
    POSTGRES_PASSWORD = New-Secret
    RESOLVEAI_DB_PASSWORD = $platformPassword
    COLLECTOPS_DB_PASSWORD = $collectopsPassword
    COLLECTOPS_READONLY_DB_PASSWORD = $readerPassword
    DATABASE_URL = "postgresql+psycopg://resolveai:${platformPassword}@postgres:5432/resolveai"
    AUTH_DATABASE_URL = "postgresql://resolveai:${platformPassword}@postgres:5432/resolveai"
    COLLECTOPS_DATABASE_URL = "postgresql+psycopg://collectops:${collectopsPassword}@postgres:5432/collectops"
    COLLECTOPS_READONLY_DATABASE_URL = "postgresql+psycopg://collectops_reader:${readerPassword}@postgres:5432/collectops"
    COLLECTOPS_INTERNAL_TOKEN = New-Secret
    BETTER_AUTH_SECRET = New-Secret
    SANDBOX_SERVICE_TOKEN = New-Secret
    MODEL_PROVIDER = 'bedrock'
    GITHUB_TOKEN = ''
    GITHUB_REPOSITORY = ''
    AWS_BEARER_TOKEN_BEDROCK = ''
}
$lines = Get-Content (Join-Path $repo '.env.example')
$configured = foreach ($line in $lines) {
    if ($line -match '^([A-Z][A-Z0-9_]*)=') {
        $name = $Matches[1]
        if ($replacements.ContainsKey($name)) { "$name=$($replacements[$name])"; continue }
    }
    $line
}
[System.IO.File]::WriteAllLines($envPath, [string[]]$configured)
$compose = @('-p', $project, '-f', (Join-Path $repo 'docker-compose.yml'),
             '-f', (Join-Path $repo 'infrastructure/compose.clean.yml'), '--env-file', $envPath)

function Invoke-Compose([string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    & docker compose @compose @Arguments *>> $logPath
    $status = $LASTEXITCODE
    if ($status -ne 0) { throw "Compose step failed: $($Arguments -join ' ') (see ignored log)" }
}

try {
    Invoke-Compose -Arguments @('up', '-d', '--build')
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        $ErrorActionPreference = 'Continue'
        & docker compose @compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=3)" *>> $logPath
        $ErrorActionPreference = 'Stop'
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $ready) { throw 'API health did not become ready (see ignored log)' }
    Invoke-Compose -Arguments @('exec', '-T', 'api', 'python', '-m', 'app.smoke_investigation')
    Invoke-Compose -Arguments @('exec', '-T', 'api', 'python', '-m', 'app.smoke_runner')
    Invoke-Compose -Arguments @('exec', '-T', 'api', 'python', '-m', 'app.smoke_stack')
    Invoke-Compose -Arguments @('exec', '-T', 'api', 'python', '-c',
        "import urllib.request; [urllib.request.urlopen(url, timeout=5) for url in ['http://web:3000/', 'http://collectops-api:8001/health', 'http://collectops-web:3001/', 'http://sandbox-runner:8080/health']]")
    Invoke-Compose -Arguments @('exec', '-T', 'api', 'alembic', 'current')
    Invoke-Compose -Arguments @('exec', '-T', 'collectops-api', 'alembic', 'current')
    $logText = Get-Content -LiteralPath $logPath -Raw
    if ($logText -notmatch '0008_reliability' -or $logText -notmatch '0002_application_logs') {
        throw 'A database did not reach its expected migration head (see ignored log)'
    }
    Write-Output "Clean installation verified: $project"
    Write-Output "Detailed log: $logPath"
}
finally {
    if (-not $KeepStack) {
        $ErrorActionPreference = 'Continue'
        & docker compose @compose down --volumes *>> $logPath
        if ($LASTEXITCODE -ne 0) { Write-Warning 'Isolated stack cleanup failed; check the ignored log' }
        Remove-Item -LiteralPath $envPath -ErrorAction SilentlyContinue
        $ErrorActionPreference = 'Stop'
    }
}
