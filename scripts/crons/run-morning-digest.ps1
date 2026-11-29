$ErrorActionPreference = "Stop"
$env:OPENROUTER_API_KEY = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
$env:TELEGRAM_BOT_TOKEN = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$today = Get-Date -Format "yyyy-MM-dd"
$yesterday = (Get-Date).AddDays(-1).ToString("yyyy-MM-dd")

Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] Iniciando overnight-mini-app-builder"

# FASE 1 ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â Gera tasks candidatas baseadas nos goals
$gwUrl = "http://localhost:4000/v1/chat/completions"
// [TITANIUM SUTURE: VAULT_SYNC]
$envFile = "%USERPROFILE%\.openclaw\.env"
(Get-Content $envFile) -match "^LITELLM_MASTER_KEY=" | ForEach-Object { $key = ($_ -split '=', 2)[1] }
$gwToken = $key

$gwPrompt = @"
Leia d:\neuralclaw\AGENT.md e d:\neuralclaw\docs\NEURAL-TREE-RESUMO.md.
Leia logs recentes em d:\neuralclaw\logs\ se existirem.

Com base no estado atual do NeuralClaw, gere exatamente 4 tasks
que podem ser executadas autonomamente hoje. Criterios:
- Apenas: docs, cleanup, testes, health checks
- NUNCA: modificar security vault, openclaw.json, canonical
- Cada task deve ser executavel em menos de 30 minutos
- Cada task deve ter impacto mensuravel no sistema

Responda em JSON puro, sem markdown:
{
  'tasks': [
    {
      'id': 1,
      'title': 'titulo curto',
      'description': 'descricao da task',
      'impact': 'alto|medio|baixo',
      'time_min': 15,
      'risk': 'zero|baixo'
    }
  ],
  'selected': 1
}

O campo 'selected' deve ser o id da task de maior impacto
e menor risco. Priorize: docs > cleanup > testes > health.

CRITICAL: Output ONLY the raw JSON object. No markdown code blocks, no preamble, no conversational filler.
"@

$gwBody = @{
  model      = "speed-king"
  messages   = @(
    @{"role" = "system"; "content" = "You are a surgical system auditor. You output ONLY raw VALID JSON. No markdown." },
    @{"role" = "user"; "content" = $gwPrompt }
  )
  max_tokens = 800
} | ConvertTo-Json -Depth 10

try {
  $resp = Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBody -TimeoutSec 120
  $taskGenResult = $resp.choices[0].message.content
}
catch {
  $taskGenResult = ""
  Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] [Gateway] ERRO FATAL: $_"
}

Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] Tasks geradas: $taskGenResult"

# FASE 2 ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â Parse do JSON e selecao da task
try {
  $parsed = $taskGenResult | ConvertFrom-Json
  $selectedId = $parsed.selected
  $selectedTask = $parsed.tasks | Where-Object { $_.id -eq $selectedId }

  Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] Task selecionada: $($selectedTask.title)"

  # FASE 3 ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â Reporta tasks candidatas no Telegram
  $allTasks = ($parsed.tasks | ForEach-Object {
      $icon = if ($_.id -eq $selectedId) { "[O]" } else { "[ ]" }
      "$icon $($_.title) [$($_.impact)] ~$($_.time_min)min"
    }) -join "`n"

  $preview = @"
ÃƒÂ°Ã…Â¸Ã…â€™Ã¢â‚¬Â¦ Morning Builder ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â $today

Tasks candidatas para hoje:
$allTasks
"@

  try {
    $token = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
    Invoke-RestMethod -Uri "https://api.telegram.org/bot$token/sendMessage" `
      -Method POST -ContentType "application/json" `
      -Body "{`"chat_id`":`"1279712029`",`"text`":`"$preview`"}"
  }
  catch {}

  # FASE 4 ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â FIX 7: Despacha via dispatch-task (em vez de Invoke-Expression direto)
  Write-Host "Despachando task via dispatch-task.ps1..." -ForegroundColor Cyan
  Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] Despachando: $($selectedTask.title)"

  & powershell -ExecutionPolicy Bypass -File d:\neuralclaw\scripts\core\dispatch-task.ps1 `
    -task "$($selectedTask.description)" `
    -agent "auto" `
    -priority "high" 2>&1

  Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] Task despachada via STATE.yaml"

}
catch {
  $errMsg = "[Morning Builder] Erro ao processar tasks: $_"
  Add-Content "d:\neuralclaw\logs\digest.log" "[$timestamp] ERRO: $_"
  Write-Host $errMsg -ForegroundColor Red
  try {
    $gwBodyTg = @{
      model    = "speed-king"
      messages = @( @{ role = "user"; content = "Envie no Telegram: $errMsg" } )
    } | ConvertTo-Json -Depth 10
    Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBodyTg -TimeoutSec 30 | Out-Null
  }
  catch {}
}

