$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$keyPath = Join-Path $root 'secrets/demo/gemini_api_key.txt'
if (Test-Path -LiteralPath $keyPath) {
    Write-Host 'La clé Gemini est déjà configurée.'
    return
}

$secret = Read-Host 'Colle ta clé Gemini, puis appuie sur Entrée (saisie masquée)' -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim()
    if ($key -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Clé Gemini vide ou format invalide.' }
    [void] [IO.Directory]::CreateDirectory((Split-Path -Parent $keyPath))
    $file = [IO.File]::Open($keyPath, [IO.FileMode]::CreateNew)
    try {
        $bytes = [Text.Encoding]::ASCII.GetBytes($key)
        $file.Write($bytes, 0, $bytes.Length)
    } finally {
        $file.Dispose()
    }
    Write-Host 'Clé Gemini enregistrée localement.'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    Remove-Variable key, bytes -ErrorAction SilentlyContinue
    $secret.Dispose()
}
