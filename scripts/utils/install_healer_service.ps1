# install_healer_service.ps1 - Injetor WinSW do Anticorpo Titanium
# Doutrina: Elevação de Privilérios via Simetria WinSW (SYSTEM nativo).

$BaseExe = "D:\neuralclaw\winsw\NeuralClawGateway.exe"
$DestExe = "D:\neuralclaw\winsw\NeuralClawHealer.exe"
$XmlPath = "D:\neuralclaw\winsw\NeuralClawHealer.xml"

Set-Location "D:\neuralclaw\winsw\"

Write-Host "[*] Higienizando instalacoes anteriores..."
.\NeuralClawHealer.exe stop | Out-Null
.\NeuralClawHealer.exe uninstall | Out-Null

Write-Host "[*] Aplicando Simetria WinSW..."
Copy-Item -Path $BaseExe -Destination $DestExe -Force

$xmlContent = @"
<service>
  <id>NeuralClawHealer</id>
  <name>NeuralClaw Predictive Healer</name>
  <description>Anticorpo Autonomo de Auto-Ressurreicao Inteligente (Titaniun Doctrine)</description>
  <executable>%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe</executable>
  <arguments>D:\neuralclaw\scripts\crons\predictive_healer.py</arguments>
  <logmode>roll</logmode>
  <startmode>Automatic</startmode>
  <workingdirectory>D:\neuralclaw</workingdirectory>
  <env name="PYTHONUTF8" value="1"/>
  <env name="PYTHONIOENCODING" value="utf-8"/>
</service>
"@

Set-Content -Path $XmlPath -Value $xmlContent -Encoding UTF8
Write-Host "[*] XML Forjado: NeuralClawHealer.xml"

Write-Host "[*] Instalando e Injetando Padrao Ouro..."
.\NeuralClawHealer.exe install
.\NeuralClawHealer.exe start

Write-Host "[✅] STRIKE 6: Serviço NeuralClawHealer INSTALADO e EM EXECUÇÃO via WinSW (SYSTEM)."
