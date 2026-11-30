param([switch]$WithMlflow, [switch]$WithGemini)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)

function Invoke-DemoCompose {
    & docker compose @script:ComposeArgs @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose a échoué. Code $LASTEXITCODE." }
}

$python = '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
& $python -B scripts/setup_demo.py
if ($LASTEXITCODE -ne 0) { throw 'Échec de la préparation locale.' }

$script:ComposeArgs = @('-p','maintidoc-demo','--env-file','.env.demo','-f','docker-compose.cpu.yml','-f','docker-compose.garage.yml','-f','docker-compose.application.yml')
if ($WithMlflow) { $script:ComposeArgs += @('-f','docker-compose.mlflow.yml') }
if ($WithGemini) {
    & (Join-Path $PSScriptRoot 'configure_gemini.ps1')
    $script:ComposeArgs += @('-f','docker-compose.gemini.yml')
}

Invoke-DemoCompose config --quiet
Invoke-DemoCompose up -d --wait postgres qdrant object-storage
Invoke-DemoCompose build api
Invoke-DemoCompose run --rm --no-deps api python -m alembic upgrade head
$envFile = Get-Content -LiteralPath .env.demo
$seedEnv = @('--env','MAINTIDOC_DEMO=1')
foreach ($line in $envFile) {
    if ($line -match '^(PASSWORD_[A-Z_]+)=(.+)$') {
        Set-Item -LiteralPath ('Env:' + $Matches[1]) -Value $Matches[2]
        $seedEnv += @('--env', $Matches[1])
    }
}
try {
    Invoke-DemoCompose run --rm --no-deps @seedEnv api python -m scripts.seed_demo
} finally {
    foreach ($name in $seedEnv) {
        if ($name -like 'PASSWORD_*') { Remove-Item -LiteralPath ('Env:' + $name) }
    }
}

Invoke-DemoCompose up -d --build --wait
