param(
    [string]$date     = (Get-Date -Format "yyyy-MM-dd"),
    [bool]$autoMode   = $false
)

$ErrorActionPreference = "Stop"
$timestamp   = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$logFile     = "d:\neuralclaw\logs\evolution.log"
$pendingFile = "d:\neuralclaw\.opencode\pending-evolution-$date.md"
$agentsPath  = "%USERPROFILE%\.config\opencode\AGENTS.md"
$backupPath  = "%USERPROFILE%\.config\opencode\AGENTS.md.bak-$date"

Add-Content $logFile "[$timestamp] apply-evolution iniciado: date=$date autoMode=$autoMode"

# Valida arquivo de proposta
if (-not (Test-Path $pendingFile)) {
    Write-Host "Nenhuma proposta pendente para $date em: $pendingFile"
    Add-Content $logFile "[$timestamp] ERROR: pending file nao encontrado"
    exit 1
}

$proposal = Get-Content $pendingFile -Raw

# Verifica se já foi aplicada
if ($proposal -match 'APPLIED_') {
    Write-Host "Proposta de $date ja foi aplicada anteriormente."
    Add-Content $logFile "[$timestamp] Proposta ja aplicada, skip"
    exit 0
}

# Extrai as regras propostas (REGRA PROPOSTA: ...)
$ruleMatches = [regex]::Matches($proposal, '(?m)^REGRA PROPOSTA:\s*(.+(?:\r?\n(?!GAP |SECAO:|IMPACTO:|##|\z).+)*)')
$sectionMatches = [regex]::Matches($proposal, '(?m)^SECAO:\s*(.+)')

if ($ruleMatches.Count -eq 0) {
    Write-Host "Nenhuma regra encontrada na proposta de $date"
    Add-Content $logFile "[$timestamp] ERROR: zero regras extraidas da proposta"
    exit 1
}

Write-Host "$($ruleMatches.Count) regra(s) encontrada(s) para aplicar."

# Backup do AGENTS.md antes de modificar
Copy-Item $agentsPath $backupPath -Force
Add-Content $logFile "[$timestamp] Backup criado: $backupPath"
Write-Host "Backup: $backupPath"

# Verifica duplicatas antes de aplicar
$agentsContent = Get-Content $agentsPath -Raw
$appliedCount = 0
$skippedCount = 0

$rulesBlock = "`n`n## Weekly Evolution — $date`n"
$rulesBlock += "_(auto-aplicado por apply-evolution.ps1)_`n"

for ($i = 0; $i -lt $ruleMatches.Count; $i++) {
    $rule = $ruleMatches[$i].Groups[1].Value.Trim()
    $section = if ($i -lt $sectionMatches.Count) { $sectionMatches[$i].Groups[1].Value.Trim() } else { "General" }

    # Verifica se primeira linha da regra já existe no AGENTS.md
    $firstLine = ($rule -split "`n")[0].Trim()
    if ($agentsContent -match [regex]::Escape($firstLine)) {
        Write-Host "SKIP (duplicata): $firstLine"
        Add-Content $logFile "[$timestamp] SKIP duplicata: $firstLine"
        $skippedCount++
        continue
    }

    $rulesBlock += "`n### Gap $($i+1) — $section`n$rule`n"
    $appliedCount++
    Add-Content $logFile "[$timestamp] Regra $($i+1) adicionada: $firstLine"
}

if ($appliedCount -eq 0) {
    Write-Host "Todas as regras ja existem no AGENTS.md. Nada aplicado."
    Add-Content $logFile "[$timestamp] Zero regras novas (todas eram duplicatas)"
    # Atualiza status mesmo assim
    (Get-Content $pendingFile -Raw) -replace 'PENDING_APPROVAL', "SKIPPED_DUPLICATES_$date" |
        Set-Content $pendingFile -Encoding UTF8
    exit 0
}

# Aplica ao AGENTS.md
Add-Content $agentsPath $rulesBlock -Encoding UTF8
Add-Content $logFile "[$timestamp] AGENTS.md atualizado: $appliedCount regras, $skippedCount skips"

# Atualiza status da proposta
(Get-Content $pendingFile -Raw) -replace 'PENDING_APPROVAL', "APPLIED_$date ($appliedCount regras)" |
    Set-Content $pendingFile -Encoding UTF8

# Commit
try {
    Push-Location "d:\neuralclaw"
    git add "%USERPROFILE%\.config\opencode\AGENTS.md" 2>$null
    git add "$pendingFile" 2>$null
    git add "d:\neuralclaw\memory\weekly-evolution-$date.md" 2>$null
    $mode = if ($autoMode) { "[auto]" } else { "[manual]" }
    git commit -m "chore: weekly-evolution AGENTS.md $date $mode

$appliedCount regra(s) adicionada(s), $skippedCount duplicata(s) ignorada(s).
Backup: AGENTS.md.bak-$date

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>" 2>&1 | Out-Null
    Pop-Location
    Add-Content $logFile "[$timestamp] Commit criado"
} catch {
    Add-Content $logFile "[$timestamp] GIT ERROR (nao critico): $_"
    Pop-Location -ErrorAction SilentlyContinue
}

# Notifica Telegram
try {
    $modeLabel = if ($autoMode) { "AUTO-APLICADO" } else { "APLICADO" }
    openclaw agent --agent auditor -m "Envie no Telegram: Weekly Evolution $date $modeLabel. $appliedCount regras adicionadas ao AGENTS.md. $skippedCount duplicatas ignoradas." 2>$null
} catch {}

Write-Host "apply-evolution concluido: $appliedCount regras aplicadas, $skippedCount skips."
Add-Content $logFile "[$timestamp] === APPLY EVOLUTION CONCLUIDO: $appliedCount aplicadas ==="
