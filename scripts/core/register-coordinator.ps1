$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File d:\neuralclaw\scripts\core\state-coordinator.ps1"
$trigger = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Minutes 15) -Once -At (Get-Date)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
$existing = Get-ScheduledTask -TaskName "NeuralClaw-StateCoordinator" -ErrorAction SilentlyContinue
if ($existing) { Unregister-ScheduledTask -TaskName "NeuralClaw-StateCoordinator" -Confirm:$false }
Register-ScheduledTask -TaskName "NeuralClaw-StateCoordinator" -Action $action -Trigger $trigger -Settings $settings -Force
Write-Host "NeuralClaw-StateCoordinator registrado"
