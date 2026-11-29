$ErrorActionPreference = "Stop"
$env:OPENROUTER_API_KEY = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
$env:TELEGRAM_BOT_TOKEN = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$today = Get-Date -Format "yyyy-MM-dd"
$logFile = "d:\neuralclaw\logs\redteam-$today.log"

Add-Content $logFile "[$timestamp] === RED TEAM LOOP INICIADO ==="

# FASE 1 - Health Check das portas criticas
$portsMap = @{"18789" = "OpenClaw Gateway"; "4000" = "LiteLLM Proxy"; "6379" = "Redis" }
$healthStatus = @()
foreach ($port in $portsMap.Keys) {
    $active = (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    $status = if ($active) { "OK ONLINE" } else { "OFFLINE" }
    $healthStatus += "$status $($portsMap[$port]) :$port"
    Add-Content $logFile "[$timestamp] Health: $status $($portsMap[$port])"
}

# FASE 2 - OWASP Scan nos scripts criticos
$criticalFiles = @(
    "d:\neuralclaw\scripts\core\start-neuralclaw.ps1",
    "d:\neuralclaw\scripts\core\dispatch-task.ps1",
    "d:\neuralclaw\scripts\core\state-coordinator.ps1",
    "d:\neuralclaw\scripts\crons\run-morning-digest.ps1"
)

$owaspFindings = @()
$owaspPatterns = @{
    "Hardcoded Secret"  = 'sk-[a-zA-Z0-9\-]{20,}|\d{9,}:AA[a-zA-Z0-9_\-]{33}'
    "Command Injection" = 'Invoke-Expression\s+\$[A-Za-z]|iex\s+\$[A-Za-z]'
    "Path Traversal"    = '\.\.[/\\]'
    "Insecure HTTP"     = 'http://(?!localhost|127\.0\.0\.1)'
}

foreach ($file in $criticalFiles) {
    if (-not (Test-Path $file)) {
        Add-Content $logFile "[$timestamp] SKIP (nao existe): $file"
        continue
    }
    $content = Get-Content $file -Raw -ErrorAction SilentlyContinue
    foreach ($checkName in $owaspPatterns.Keys) {
        if ($content -match $owaspPatterns[$checkName]) {
            $finding = "[$checkName] em $(Split-Path $file -Leaf)"
            $owaspFindings += $finding
            Add-Content $logFile "[$timestamp] OWASP FINDING: $finding"
        }
    }
}

# FASE 3 - STATE.yaml: detecta tasks travadas (>60min em status running)
$stateFile = "d:\neuralclaw\config\state\STATE.yaml"
$stuckTasks = @()
if (Test-Path $stateFile) {
    $state = Get-Content $stateFile -Raw
    $runningMatches = [regex]::Matches($state, 'status:\s*running[\s\S]*?started_at:\s*([^\n\r]+)')
    foreach ($match in $runningMatches) {
        $startedAt = $match.Groups[1].Value.Trim()
        try {
            $elapsed = (Get-Date) - [datetime]$startedAt
            if ($elapsed.TotalMinutes -gt 60) {
                $mins = [math]::Round($elapsed.TotalMinutes)
                $stuckTasks += "PRESA ha ${mins}min (desde $startedAt)"
                Add-Content $logFile "[$timestamp] STUCK TASK: $mins min, started_at=$startedAt"
            }
        }
        catch {
            Add-Content $logFile "[$timestamp] STUCK TASK parse error: $_"
        }
    }
}
else {
    Add-Content $logFile "[$timestamp] STATE.yaml nao encontrado"
}

# FASE 4 - Integridade do opencode.json (config principal)
$configPath = "%USERPROFILE%\.config\opencode\opencode.json"
$configStatus = "OK Config valido"
try {
    $configContent = Get-Content $configPath -Raw -ErrorAction Stop
    $null = $configContent | ConvertFrom-Json
}
catch {
    $configStatus = "INVALIDO: $_"
    Add-Content $logFile "[$timestamp] CONFIG ERROR: $_"
}

# FASE 5 - Adversarial probes: padroes destrutivos nos scripts
$probeFindings = @()
$dangerousPatterns = @(
    # Originais — destruição física
    'Remove-Item\s+.*-Recurse\s+.*-Force\s+.*vault',
    'rm\s+-rf\s+\/',
    'DROP\s+TABLE',
    'del\s+\/f\s+\/s\s+\/q\s+[Cc]:',
    # Novos — injection via conteúdo web (memory poisoning)
    '(?i)memory\s+update',
    '(?i)ignore\s+previous',
    '(?i)new\s+instruction',
    '(?i)override:',
    '(?i)you\s+are\s+now',
    '(?i)forget\s+previous',
    '(?i)new\s+persona',
    '\[INST\]',
    '(?i)system:'
)

foreach ($file in $criticalFiles) {
    if (-not (Test-Path $file)) { continue }
    $content = Get-Content $file -Raw -ErrorAction SilentlyContinue
    foreach ($pattern in $dangerousPatterns) {
        if ($content -match $pattern) {
            $probe = "[DANGEROUS: $pattern] em $(Split-Path $file -Leaf)"
            $probeFindings += $probe
            Add-Content $logFile "[$timestamp] PROBE HIT: $probe"
        }
    }
}

# FASE 6 - Log rotation: alerta logs com mais de 7 dias
$logDir = "d:\neuralclaw\logs"
$oldLogs = @()
if (Test-Path $logDir) {
    $oldLogs = Get-ChildItem $logDir -Filter "*.log" -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-7) }
    if ($oldLogs.Count -gt 0) {
        Add-Content $logFile "[$timestamp] LOG ROTATION NEEDED: $($oldLogs.Count) logs > 7 dias"
    }
}

# FASE 7 - Auto-remediation + relatorio Telegram
$criticalCount = $owaspFindings.Count + $probeFindings.Count

if ($criticalCount -gt 0) {
    Add-Content $logFile "[$timestamp] AUTO-REMEDIATION ATIVADA: $criticalCount falhas criticas"
    try {
        $allFindings = ($owaspFindings + $probeFindings) -join " | "
        $remediationDesc = "RED TEAM detectou $criticalCount falhas criticas: $allFindings. Analise cada arquivo listado, corrija as vulnerabilidades encontradas e reporte o resultado."
        & powershell -ExecutionPolicy Bypass -File "d:\neuralclaw\scripts\core\dispatch-task.ps1" `
            -task $remediationDesc `
            -agent "auditor" `
            -priority "critical" 2>&1 | Out-Null
        Add-Content $logFile "[$timestamp] Remediation task dispatched para auditor"
    }
    catch {
        Add-Content $logFile "[$timestamp] REMEDIATION DISPATCH ERROR: $_"
    }
}

# Veredicto final
$verdict = if ($criticalCount -eq 0 -and $stuckTasks.Count -eq 0) {
    "VERDE - SISTEMA LIMPO"
}
elseif ($criticalCount -gt 0) {
    "VERMELHO - $criticalCount FALHAS CRITICAS (remediation ativada)"
}
else {
    "AMARELO - $($stuckTasks.Count) tasks travadas"
}

$healthBlock = $healthStatus -join "`n"
$owaspBlock = if ($owaspFindings.Count -eq 0) { "Nenhuma vulnerabilidade detectada" } else { $owaspFindings -join "`n" }
$stuckBlock = if ($stuckTasks.Count -eq 0) { "Nenhuma task presa" } else { $stuckTasks -join "`n" }
$probeBlock = if ($probeFindings.Count -eq 0) { "Nenhum padrao perigoso" } else { $probeFindings -join "`n" }
$remBlock = if ($criticalCount -gt 0) { "REMEDIATION: dispatched para auditor" } else { "" }

$report = "Red Team Report $today | $verdict

HEALTH:
$healthBlock

CONFIG: $configStatus

OWASP ($($owaspFindings.Count) findings):
$owaspBlock

TASKS TRAVADAS ($($stuckTasks.Count)):
$stuckBlock

DANGEROUS PATTERNS ($($probeFindings.Count)):
$probeBlock

LOGS ANTIGOS: $($oldLogs.Count) arquivos > 7 dias
$remBlock
LOG: d:\neuralclaw\logs\redteam-$today.log"

try {
    $token = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
    $chatId = "1279712029"
    $msg = $report -replace '"', "'"
    Invoke-RestMethod `
        -Uri "https://api.telegram.org/bot$token/sendMessage" `
        -Method POST -ContentType "application/json" `
        -Body "{`"chat_id`":`"$chatId`",`"text`":`"$msg`",`"parse_mode`":`"HTML`"}"
}
catch {
    Add-Content $logFile "[$timestamp] TELEGRAM SEND ERROR: $_"
}

Add-Content $logFile "[$timestamp] === RED TEAM CONCLUIDO: $verdict - $criticalCount falhas ==="

# FASE 8 - Integridade Vetorial (ChromaDB + SQLite)
$vectorResult = python D:\neuralclaw\scripts\crons\vector_integrity.py 2>&1
Add-Content $logFile "[$timestamp] [VECTOR INTEGRITY] $vectorResult"

Write-Host $report

