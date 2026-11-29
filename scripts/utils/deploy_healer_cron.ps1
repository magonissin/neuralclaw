# deploy_healer_cron.ps1 - Injetor de Batida de Coração Titanium
# Doutrina: Imortalidade via Task Scheduler. Privilégios SYSTEM.

$TaskName = "NeuralClawPredictiveHealer"
$PythonPath = "%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"
$ScriptPath = "D:\neuralclaw\scripts\crons\predictive_healer.py"
$WorkDir    = "D:\neuralclaw"

# 1. Definir Ação (Invisível, com WorkingDir engessado)
$Action = New-ScheduledTaskAction -Execute $PythonPath -Argument $ScriptPath -WorkingDirectory $WorkDir

# 2. Definir Gatilho (A cada 5 minutos, indefinidamente)
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)

# 3. Blindagem Zombie e Configurações (SYSTEM)
$Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Compatibility Win8

# 4. Injeção no Kernel (SYSTEM + Força Bruta)
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -User "SYSTEM" -RunLevel Highest -Force

Write-Host "[✅] STRIKE 6: Tarefa $TaskName registrada com SUCESSO."
