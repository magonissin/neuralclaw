$scriptBase = "d:\neuralclaw\scripts\crons"
$tasks = @(
    @{
        Name    = "NeuralClaw-RedTeam"
        Script  = "$scriptBase\run-noturno-audit.ps1"
        Trigger = New-ScheduledTaskTrigger -Daily -At "02:00"
    },
    @{
        Name    = "NeuralClaw-Noturno-Audit"
        Script  = "$scriptBase\run-noturno-audit.ps1"
        Trigger = New-ScheduledTaskTrigger -Daily -At "23:00"
    },
    @{
        Name    = "NeuralClaw-Morning-Digest"
        Script  = "$scriptBase\run-morning-digest.ps1"
        Trigger = New-ScheduledTaskTrigger -Daily -At "08:00"
    },
    @{
        Name    = "NeuralClaw-Weekly-Evolution"
        Script  = "$scriptBase\run-weekly-evolution.ps1"
        Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At "09:00"
    },
    @{
        Name    = "NeuralClaw-Self-Heal"
        Script  = "$scriptBase\run-self-heal.ps1"
        Trigger = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Hours 4) -Once -At (Get-Date)
    }
)

$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5) -StartWhenAvailable

foreach ($task in $tasks) {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$($task.Script)`""
    Register-ScheduledTask -TaskName $task.Name -Action $action -Trigger $task.Trigger -Settings $settings -RunLevel Highest -Force
    Write-Host "✅ $($task.Name) registrado no Windows"
}

Write-Host "`nVerificando registro..."
Get-ScheduledTask | Where-Object { $_.TaskName -match "NeuralClaw" } | Select-Object TaskName, State, @{N = "NextRun"; E = { (Get-ScheduledTaskInfo $_.TaskName).NextRunTime } } | Format-Table -AutoSize
