# Self Heal ?" a cada 4h (VERSO LEAN - SEM BUN/CLAUDE-MEM)
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$log = "d:\neuralclaw\logs\self-heal.log"
Add-Content $log "[$timestamp] Self-heal iniciado (Protocolo Titanium)"

# Verifica porta 18789 (OpenClaw Gateway)
$gw = (Get-NetTCPConnection -LocalPort 18789 -State Listen -ErrorAction SilentlyContinue)
if (-not $gw) {
    Add-Content $log "[$timestamp] Gateway offline - reiniciando"
    # Checa e inicia serviço WinSW (idempotente, zero erro se já running)
    $svc = Get-Service -Name "NeuralClawGateway" -ErrorAction SilentlyContinue
    if ($svc -and $svc.Status -eq 'Stopped') { Start-Service -Name "NeuralClawGateway" }
}

# Verifica Binarios e Arquivos Criticos
$bins = @("opencode", "openclaw", "git", "node")
foreach ($bin in $bins) {
    if (-not (Get-Command $bin -ErrorAction SilentlyContinue)) {
        Add-Content $log "[$timestamp] [FAIL] $bin ausente"
    }
}

# Verifica integridade da NEURAL-TREE
if (-not (Test-Path "D:\neuralclaw\docs\NEURAL-TREE.md")) {
    Add-Content $log "[$timestamp] [CRITICAL] NEURAL-TREE AUSENTE!"
}

Add-Content $log "[$timestamp] Self-heal concludo (Sincronizado L84.0)"
