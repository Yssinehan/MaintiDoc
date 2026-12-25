param([string]$User = 'tech-pumps', [switch]$Stop)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$container = 'maintidoc-demo-telegram'

if (& docker ps -aq --filter "name=^$container$") { & docker rm -f $container | Out-Null }
if ($Stop) { Write-Host 'Client Telegram arrêté.'; return }

$passwordName = 'PASSWORD_' + $User.ToUpper().Replace('-', '_')
$line = Get-Content -LiteralPath .env.demo | Where-Object { $_ -like "$passwordName=*" }
if (-not $line) { throw "Compte de démonstration inconnu : $User." }

$secure = Read-Host 'Jeton du bot (saisie masquée)' -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)).Trim()
if ($token -notmatch '^\d+:[A-Za-z0-9_-]+$') { throw 'Jeton non reconnu. Le copier depuis BotFather.' }

try {
    $api = "https://api.telegram.org/bot$token"
    try { $bot = (Invoke-RestMethod "$api/getMe").result } catch { throw 'Telegram a refusé ce jeton.' }
    Write-Host "Bot trouvé : @$($bot.username). Envoyez-lui /start depuis votre téléphone."
    $chat = $null
    for ($i = 0; $i -lt 40 -and -not $chat; $i++) {
        try { $updates = (Invoke-RestMethod "$api/getUpdates").result } catch { throw 'Lecture du bot impossible. Vérifier que ce bot est réservé à MaintiDoc.' }
        $chat = $updates | ForEach-Object { $_.message } |
            Where-Object { $_.chat.type -eq 'private' -and $_.chat.id -eq $_.from.id } |
            Select-Object -Last 1 -ExpandProperty chat
        if (-not $chat) { Start-Sleep -Seconds 3 }
    }
    if (-not $chat) { throw 'Aucun message reçu. Envoyer /start au bot, puis relancer.' }
    # A pasted token can carry a line break that would answer this prompt.
    do { $reply = Read-Host "Autoriser uniquement la conversation avec $($chat.first_name) ? Taper O ou N" } until ($reply -match '^\s*[oOnN]')
    if ($reply -match '^\s*[nN]') { return }

    $env:TELEGRAM_BOT_TOKEN = $token
    $env:TELEGRAM_CHAT_ID = [string]$chat.id
    $env:TELEGRAM_MAINTIDOC_USER = $User
    $env:TELEGRAM_MAINTIDOC_PASSWORD = $line.Substring($passwordName.Length + 1).Trim()
    & docker compose -p maintidoc-demo --env-file .env.demo -f docker-compose.cpu.yml -f docker-compose.garage.yml `
        -f docker-compose.application.yml run -d --no-deps --name $container `
        -e TELEGRAM_BOT_TOKEN -e TELEGRAM_CHAT_ID -e TELEGRAM_MAINTIDOC_USER -e TELEGRAM_MAINTIDOC_PASSWORD `
        ui python -m scripts.telegram_client | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Échec du démarrage du client Telegram.' }
    Write-Host 'Client Telegram démarré. Posez une question au bot, par exemple : Que signifie AL-03 ?'
} finally {
    foreach ($name in 'BOT_TOKEN', 'CHAT_ID', 'MAINTIDOC_USER', 'MAINTIDOC_PASSWORD') {
        Remove-Item -LiteralPath "Env:TELEGRAM_$name" -ErrorAction SilentlyContinue
    }
}
