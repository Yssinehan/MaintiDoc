param([switch]$WithoutMlflow, [switch]$Fixture, [string]$Model = 'qwen2.5:1.5b')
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
if (-not $WithoutMlflow) { $script:ComposeArgs += @('-f','docker-compose.mlflow.yml') }
if (-not $Fixture) {
    if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
        throw 'Installer Ollama, ou relancer avec -Fixture pour les réponses de test.'
    }
    $installed = & ollama list | ForEach-Object { ($_ -split '\s+')[0] }
    foreach ($name in @($Model, 'bge-m3:latest')) {
        if ($installed -notcontains $name) { throw "Modèle local absent. Lancer : ollama pull $name" }
    }
    $env:OLLAMA_MODEL = $Model
    $script:ComposeArgs += @('-f','docker-compose.ollama.yml')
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
if (-not $Fixture) { Invoke-DemoCompose exec -T api python -m scripts.reindex_text }
