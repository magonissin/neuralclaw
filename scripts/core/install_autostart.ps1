#requires -Version 5.1
# Registra (idempotente) a tarefa NeuralClawBoot: supervisor da malha ao logon do usuario atual.
# -Remove desfaz o registro.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'NeuralClawBoot'
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Host "Tarefa $name removida."
}
if ($Remove) { exit 0 }

$user = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "D:\neuralclaw\scripts\core\ligar_malha.ps1" -Watch' `
    -WorkingDirectory 'D:\neuralclaw'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = 'PT1M'
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description 'NeuralClaw: supervisor da malha (LiteLLM, OpenCode, Daemon, Ollama, Gateway, Dashboard)' | Out-Null
Write-Host "Tarefa $name registrada para $user (AtLogOn +60s, Limited)."
