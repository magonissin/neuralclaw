$ErrorActionPreference = "Stop"
$env:OPENROUTER_API_KEY = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
$env:TELEGRAM_BOT_TOKEN = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$today = Get-Date -Format "yyyy-MM-dd"
$logFile = "d:\neuralclaw\logs\evolution.log"

Add-Content $logFile "[$timestamp] === WEEKLY EVOLUTION INICIADA ==="

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# FASE 1 â€” Coleta de mÃ©tricas da semana (STATE.yaml + logs)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
$completedCount = 0
$failedCount = 0
$redteamFindings = 0
$digestErrors = 0
$coordErrors = 0
$lastWeek = (Get-Date).AddDays(-7)

# 1a. Tasks do STATE.yaml
$stateFile = "d:\neuralclaw\config\state\STATE.yaml"
if (Test-Path $stateFile) {
    $stateContent = Get-Content $stateFile -Raw
    $completedCount = ([regex]::Matches($stateContent, 'status:\s*completed')).Count
    $failedCount = ([regex]::Matches($stateContent, 'status:\s*failed')).Count
    Add-Content $logFile "[$timestamp] STATE: completed=$completedCount failed=$failedCount"
}

# 1b. Red team findings da semana
if (Test-Path "d:\neuralclaw\logs") {
    $redteamLogs = Get-ChildItem "d:\neuralclaw\logs" -Filter "redteam-*.log" -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -gt $lastWeek }
    foreach ($log in $redteamLogs) {
        $c = Get-Content $log.FullName -Raw -ErrorAction SilentlyContinue
        $redteamFindings += ([regex]::Matches($c, 'OWASP FINDING|PROBE HIT')).Count
    }
    Add-Content $logFile "[$timestamp] Red team findings (7d): $redteamFindings"
}

# 1c. Digest errors
if (Test-Path "d:\neuralclaw\logs\digest.log") {
    $dc = Get-Content "d:\neuralclaw\logs\digest.log" -Raw -ErrorAction SilentlyContinue
    $digestErrors = ([regex]::Matches($dc, 'ERRO:|ERROR:')).Count
}

# 1d. Coordinator errors
if (Test-Path "d:\neuralclaw\logs\coordinator.log") {
    $cc = Get-Content "d:\neuralclaw\logs\coordinator.log" -Raw -ErrorAction SilentlyContinue
    $coordErrors = ([regex]::Matches($cc, 'ERROR|FAILED|TIMEOUT')).Count
}

$successRate = if (($completedCount + $failedCount) -gt 0) {
    [math]::Round(($completedCount / ($completedCount + $failedCount)) * 100)
}
else { 100 }

$metricsBlock = @"
Tasks concluidas: $completedCount
Tasks falhas:     $failedCount
Taxa de sucesso:  ${successRate}%
Red team findings (7d): $redteamFindings
Digest errors:    $digestErrors
Coordinator erros: $coordErrors
"@

Add-Content $logFile "[$timestamp] Metricas coletadas. Success rate: ${successRate}%"

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# FASE 2 â€” AnÃ¡lise @architect: identifica gaps e propÃµe melhorias
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
$analysisPrompt = @"
Voce e o arquiteto do NeuralClaw realizando a evolucao semanal do sistema.

METRICAS DA SEMANA ($today):
$metricsBlock

Leia os seguintes arquivos para contexto:
1. d:\neuralclaw\AGENT.md
2. %USERPROFILE%\.config\opencode\AGENTS.md
3. d:\neuralclaw\logs\coordinator.log (tail 20 linhas)
4. d:\neuralclaw\logs\evolution.log (tail 10 linhas)

COM BASE NAS METRICAS E NO CONTEXTO, entregue exatamente este formato:

GAP 1: [descricao objetiva do problema identificado]
EVIDENCIA: [linha de log ou metrica que prova o problema]
REGRA PROPOSTA: [texto exato (max 3 linhas) para adicionar ao AGENTS.md]
SECAO: [nome da secao existente onde adicionar]
IMPACTO: [qual metrica deve melhorar e em quanto]

GAP 2: [...]
GAP 3: [...]

RESTRICOES OBRIGATORIAS:
- Apenas regras que previnam falhas identificadas
- Zero duplicacao com regras existentes no AGENTS.md
- Maximo 3 linhas por regra
- Se todas as metricas sao 0: proponha 3 melhorias proativas baseadas em NEURAL-TREE.md
- Se taxa de sucesso > 95%: foco em velocidade e resiliencia, nao em corretude
"@

$analysisResult = ""
$gwUrl = "http://localhost:18789/v1/chat/completions"
$gwToken = $env:OPENCLAW_GATEWAY_TOKEN
if ([string]::IsNullOrWhiteSpace($gwToken)) {
    throw "OPENCLAW_GATEWAY_TOKEN ausente."
}

$gwBody = @{
    model    = "architect"
    messages = @( @{ role = "user"; content = $analysisPrompt } )
} | ConvertTo-Json -Depth 10

try {
    $resp = Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBody -TimeoutSec 120
    $analysisResult = $resp.choices[0].message.content
    Add-Content $logFile "[$timestamp] [Gateway] Analise architect recebida com sucesso (200 OK): $($analysisResult.Length) chars"
}
catch {
    $analysisResult = "ERRO na analise: $_"
    Add-Content $logFile "[$timestamp] [Gateway] ARCHITECT ERROR: $_"
}

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# FASE 3 â€” Salva proposta em pending-evolution
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
$memDir = "d:\neuralclaw\memory"
$pendingDir = "d:\neuralclaw\config\state"
if (-not (Test-Path $memDir)) { New-Item -ItemType Directory -Path $memDir     | Out-Null }
if (-not (Test-Path $pendingDir)) { New-Item -ItemType Directory -Path $pendingDir | Out-Null }

$pendingFile = "$pendingDir\pending-evolution-$today.md"
$evolutionFile = "$memDir\weekly-evolution-$today.md"

$proposalContent = @"
# Weekly Evolution Proposal â€” $today

## Metricas da Semana
$metricsBlock

## Analise do Architect
$analysisResult

## Status
PENDING_APPROVAL

## Como Aplicar
Para aprovar e aplicar automaticamente:
  powershell -ExecutionPolicy Bypass -File d:\neuralclaw\scripts\core\apply-evolution.ps1 -date $today

Para rejeitar:
  Remove-Item $pendingFile
"@

Set-Content $pendingFile   $proposalContent -Encoding UTF8
Set-Content $evolutionFile $proposalContent -Encoding UTF8
Add-Content $logFile "[$timestamp] Proposta salva: $pendingFile"

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# FASE 4 â€” Telegram: envia proposta para approval humano
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
$gapLines = ($analysisResult -split "`n") | Where-Object { $_ -match '^GAP [1-3]:' }
$gapSummary = if ($gapLines) { $gapLines -join "`n" } else { "(ver arquivo de proposta)" }

$telegramMsg = @"
Weekly Evolution $today

METRICAS:
$metricsBlock
GAPS IDENTIFICADOS:
$gapSummary

Para aplicar:
powershell -File d:\neuralclaw\scripts\core\apply-evolution.ps1 -date $today

Proposta completa: $pendingFile
"@

$gwBodyTg = @{
    model    = "auditor"
    messages = @( @{ role = "user"; content = "Envie no Telegram: $telegramMsg" } )
} | ConvertTo-Json -Depth 10

try {
    Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBodyTg -TimeoutSec 30 | Out-Null
    Add-Content $logFile "[$timestamp] [Gateway] Telegram notificado"
}
catch {
    Add-Content $logFile "[$timestamp] [Gateway] TELEGRAM ERROR: $_"
}

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# FASE 5 â€” Auto-aplica se taxa de sucesso for perfeita (100%)
#          e nÃ£o hÃ¡ findings de seguranÃ§a (zero risco)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if ($successRate -eq 100 -and $redteamFindings -eq 0 -and $failedCount -eq 0) {
    Add-Content $logFile "[$timestamp] AUTO-APPLY: sistema perfeito esta semana, aplicando automaticamente"
    try {
        & powershell -ExecutionPolicy Bypass -File "d:\neuralclaw\scripts\core\apply-evolution.ps1" `
            -date $today -autoMode $true 2>&1 | Out-Null
        Add-Content $logFile "[$timestamp] AUTO-APPLY concluido"
    }
    catch {
        Add-Content $logFile "[$timestamp] AUTO-APPLY ERROR: $_ (proposta continua pendente)"
    }
}

Add-Content $logFile "[$timestamp] === WEEKLY EVOLUTION CONCLUIDA: proposta em $pendingFile ==="
Write-Host "Weekly Evolution $today concluida."
Write-Host $metricsBlock
