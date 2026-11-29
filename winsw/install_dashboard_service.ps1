# install_dashboard_service.ps1
# Execute como Administrador para registrar e dar permissões SDDL ao NeuralClawDashboard

$ErrorActionPreference = "Stop"

Write-Host "[1/3] Instalando Servico WinSW..." -ForegroundColor Cyan
& "D:\neuralclaw\winsw\NeuralClawDashboard.exe" install

Write-Host "[2/3] Setando SDDL para $env:USERNAME (Soberania Userland)..." -ForegroundColor Cyan
$sid = (New-Object System.Security.Principal.NTAccount("$env:USERNAME")).Translate([System.Security.Principal.SecurityIdentifier]).Value
sc.exe sdset NeuralClawDashboard "D:(A;;RPWPCR;;;$sid)(A;;FA;;;SY)(A;;FA;;;BA)"

Write-Host "[3/3] Iniciando Servico..." -ForegroundColor Cyan
& "D:\neuralclaw\winsw\NeuralClawDashboard.exe" start

Write-Host ""
Write-Host "✅ SUCESSO: NeuralClawDashboard instalado com SDDL configurado!" -ForegroundColor Green
Write-Host "SID aplicado: $sid" -ForegroundColor Magenta
