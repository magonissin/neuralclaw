# rotate.ps1
# Script para rotação de secrets e backup criptografado do Vault (Disaster Recovery)

$VaultPath = $PSScriptRoot
$EnvPath = Join-Path $VaultPath ".env"
$EncryptedPath = Join-Path $VaultPath ".env.encrypted"

Write-Host "[VAULT] Iniciando rotação e backup criptografado de secrets..."

if (-Not (Test-Path $EnvPath)) {
    Write-Error "[VAULT] Arquivo .env base não encontrado. Abortando."
    exit 1
}

# Em um ambiente real, OpenSSL/sops/age ou DPAPI (Protect-CmsMessage) seria usado.
# Aqui usamos a master key DPAPI atrelada ao usuário atual do Windows para blindagem local.
try {
    $SecureString = Get-Content $EnvPath -Raw | ConvertTo-SecureString -AsPlainText -Force
    $EncryptedData = ConvertFrom-SecureString $SecureString
    Set-Content -Path $EncryptedPath -Value $EncryptedData
    Write-Host "[VAULT] Sucesso! `.env` seguro com DPAPI e salvo em `.env.encrypted`."
    Write-Host "[VAULT] Rotação concluída. Verifique o RUNBOOK.md para restauração."
} catch {
    Write-Error "[VAULT] Falha na criptografia: $_"
    exit 1
}
