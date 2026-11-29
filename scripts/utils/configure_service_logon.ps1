# Script de Reconfiguração de Logon para NeuralClawDashboard
# Deve ser executado como Administrador

# 1. Verifica privilégios de Administrador
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "[❌ ERRO] Este script precisa ser executado como Administrador!" -ForegroundColor Red
    Write-Host "Por favor, abra o PowerShell como Administrador e rode:" -ForegroundColor Yellow
    Write-Host "powershell -ExecutionPolicy Bypass -File D:\neuralclaw\scripts\utils\configure_service_logon.ps1" -ForegroundColor Cyan
    Exit 1
}

$ServiceName = "NeuralClawDashboard"
$User = ".\<USER>"

Write-Host "=== Reconfigurando Logon do Servico $ServiceName ===" -ForegroundColor Cyan
Write-Host "Para que os cookies da Sandbox persistam (DPAPI), o servico deve rodar sob seu usuario local." -ForegroundColor Yellow
Write-Host "Usuario alvo: $User" -ForegroundColor Cyan
Write-Host ""

# 2. Solicita a senha de forma segura
$Password = Read-Host -AsSecureString "Digite a senha do seu usuario Windows '$User'"
if ($null -eq $Password) {
    Write-Host "[❌ ERRO] Senha nao fornecida. Operacao abortada." -ForegroundColor Red
    Exit 1
}

$BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password)
$PlainPassword = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)

# 3. Localiza o serviço
$service = Get-WmiObject Win32_Service -Filter "Name='$ServiceName'"
if (-not $service) {
    Write-Host "[❌ ERRO] Servico '$ServiceName' nao encontrado no sistema." -ForegroundColor Red
    Exit 1
}

Write-Host "[*] Parando servico..." -ForegroundColor Yellow
Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

Write-Host "[*] Alterando credenciais de logon para $User..." -ForegroundColor Yellow
# Signature: Change(DisplayName, PathName, ServiceType, StartMode, ErrorControl, LoadOrderGroup, LoadOrderGroupDependencies, StartName, StartPassword, ServiceDeps)
$result = $service.Change($null, $null, $null, $null, $null, $null, $null, $User, $PlainPassword)

if ($result.ReturnValue -eq 0) {
    Write-Host "[✅ OK] Servico reconfigurado com sucesso!" -ForegroundColor Green
    Write-Host "[*] Iniciando servico..." -ForegroundColor Yellow
    Start-Service -Name $ServiceName
    Start-Sleep -Seconds 2
    $status = Get-Service -Name $ServiceName
    Write-Host "[✅ OK] Status do servico: $($status.Status)" -ForegroundColor Green
} else {
    Write-Host "[❌ ERRO] Falha ao configurar Logon. Codigo de erro WMI: $($result.ReturnValue)" -ForegroundColor Red
    Write-Host "Dica: Garanta que o nome de usuario '$User' e a senha estejam corretos." -ForegroundColor Yellow
}
