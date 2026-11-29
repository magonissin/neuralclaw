param(
  [string]$task,
  [string]$agent = "auto",
  [string]$priority = "medium"
)

$stateFile = "d:\neuralclaw\config\state\STATE.yaml"
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$taskId = [System.Guid]::NewGuid().ToString().Substring(0, 8)
$logFile = "d:\neuralclaw\logs\coordinator.log"

function Write-StateAtomic {
  param([string]$stateFile, [scriptblock]$updateFn)
  $lockFile = "$stateFile.lock"
  $maxWait = 10
  $waited = 0
  while (Test-Path $lockFile) {
    Start-Sleep -Milliseconds 200
    $waited += 0.2
    if ($waited -ge $maxWait) {
      Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
      break
    }
  }
  [System.IO.File]::WriteAllText($lockFile, (Get-Date -Format "o"), [System.Text.UTF8Encoding]::new($false))
  try {
    $current = Get-Content $stateFile -Raw
    $updated = & $updateFn $current
    [System.IO.File]::WriteAllText($stateFile, $updated, [System.Text.UTF8Encoding]::new($false))
  }
  finally {
    Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
  }
}

Write-Host "Despachando task: $task" -ForegroundColor Yellow

if ($agent -eq "auto") {
  Write-Host "Analisando task para selecionar agente..." -ForegroundColor Cyan
  try {
    $suggestion = opencode run "@architect qual agente e melhor para: $task" 2>&1 | Select-String "explorer|architect|auditor|build|pm" | Select-Object -First 1
    if ($suggestion) {
      $agent = (($suggestion -split "@")[1] -split " ")[0]
    }
    else {
      $agent = "build"
    }
  }
  catch {
    $agent = "build"
  }
  Write-Host "Agente selecionado: @$agent" -ForegroundColor Green
}

Write-StateAtomic $stateFile {
  param($state)
  $state = $state -replace '(updated: ")[^"]*(")', "`$1$timestamp`$2"
  $taskEntry = @"

  - id: $taskId
    task: "$task"
    agent: "$agent"
    priority: "$priority"
    status: pending
    created: "$timestamp"
    started_at: null
    timeout_min: 30
"@
  $state -replace '(active_tasks: \[\])', "active_tasks: []$taskEntry"
}

Write-Host "Task $taskId adicionada ao STATE.yaml" -ForegroundColor Green
Add-Content $logFile "[$timestamp] Task $taskId adicionada: $task -> @$agent"

try {
  $gwUrl = "http://localhost:4000/v1/chat/completions"
  // [TITANIUM SUTURE: VAULT_SYNC]
$envFile = "%USERPROFILE%\.openclaw\.env"
(Get-Content $envFile) -match "^LITELLM_MASTER_KEY=" | ForEach-Object { $key = ($_ -split '=', 2)[1] }
$gwToken = $key
  $tgText = "Task adicionada: $task -> @$agent (ID: $taskId)"
  $gwBodyTg = @{
    model    = "speed-king"
    messages = @( @{ role = "user"; content = "Envie no Telegram: $tgText" } )
  } | ConvertTo-Json -Depth 10
  Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBodyTg -TimeoutSec 30 | Out-Null
}
catch {}

Write-Host "Dispatch completo!" -ForegroundColor Green

