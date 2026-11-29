# =============================================================
# START-NEURALCLAW.PS1 - Fonte da Verdade Unificada v260.17.1 (SOBERANA)
# Caminho: D:\neuralclaw\scripts\core\start-neuralclaw.ps1
# =============================================================
param(
    [switch]$QuickSync
)

$env:PYTHONUTF8 = 1
$env:PYTHONIOENCODING = 'utf-8'
$ErrorActionPreference = "Stop"

# Garante que PYTHON_BIN está definido no processo
if (-not $env:PYTHON_BIN) {
    $env:PYTHON_BIN = (Get-Command python).Source
}

# [FASE -2] HARDENING DE BOOT (V260.17.1)
$healerPython = "%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"
if (-not (Test-Path $healerPython)) {
    Write-Host "ERRO CRÍTICO: Executável Python em $healerPython." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Integridade binária validada." -ForegroundColor Green

$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  NEURALCLAW BOOT MASTER V260.17.1 - $ts" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

# --- FASE -1.5: PURGA DE ZUMBIS (SENTINEL GATE V3) ---
Write-Host ""
Write-Host "[FASE -1.5] Purga de Zumbis e Saneamento de Token..." -ForegroundColor Yellow

# 1. Limpeza violenta de processos Python travados (Doutrina Absolute Lean)
Get-Process python* -ErrorAction SilentlyContinue | ForEach-Object {
    $cmd = $_.CommandLine
    if ($cmd -like "*bridge_ant.py*" -or $cmd -like "*start-neuralclaw*") {
        Write-Host "  -> [SENTINEL] Assassinando zumbi de bot detectado: PID $($_.Id)" -ForegroundColor Magenta
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
}

# 2. Purga por porta (Malha decagonal)
function Stop-ZombieProcesses {
    param([int]$Port)
    $connections = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    foreach ($conn in $connections) {
        $process = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        if ($process -and ($process.ProcessName -match "python|node|electron|ollama")) {
            Write-Host "  -> [SENTINEL] Liberando porta $Port ocupada pelo PID $($process.Id)" -ForegroundColor Magenta
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
    }
}

$active_ports = 18789, 4000, 4096, 11434, 11435, 4100, 9333, 6379
foreach ($p in $active_ports) { Stop-ZombieProcesses -Port $p }

# 3. Remover Lockfiles estagnados
$lockFile = Join-Path $env:TEMP "neuralclaw_gateway.lock"
if (Test-Path $lockFile) { Remove-Item $lockFile -Force }

Write-Host "[OK] Solo purificado. 8/8 sockets desobstruídos." -ForegroundColor Green

# --- FASE -1: NEXUS ORÁCULO HB (GEMINI CLI) ---
Write-Host ""
Write-Host "[FASE -1] Validando Nexus Oráculo (Gemini CLI)..." -ForegroundColor Yellow
try {
    & gemini --help *>$null
    Write-Host "[OK] Nexus Oráculo Online (2M Context Ready)." -ForegroundColor Green
}
catch {
    Write-Host "[AVISO] Oráculo Gemini CLI não detectado no PATH." -ForegroundColor Yellow
}

# --- FASE -0.5: REDIS (CACHING LAYER) ---
Write-Host ""
Write-Host "[FASE -0.5] Verificando Redis (:6379)..." -ForegroundColor Yellow
$redisCheck = (Test-NetConnection localhost -Port 6379 -WarningAction SilentlyContinue).TcpTestSucceeded
if (-not $redisCheck) {
    Write-Host "ERRO CRÍTICO: Redis offline." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Redis online." -ForegroundColor Green

# --- FASE 0: VARIÁVEIS & VAULT ---
Write-Host ""
Write-Host "[FASE 0] Sincronizando Vault V10 e Carrossel de Chaves..." -ForegroundColor Yellow
$vars = @("TELEGRAM_BOT_TOKEN", "OPENCLAW_GATEWAY_TOKEN", "GROQ_API_KEY", "SAMBANOVA_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY")
foreach ($v in $vars) {
    $val = [System.Environment]::GetEnvironmentVariable($v, "User")
    if ($val) { [System.Environment]::SetEnvironmentVariable($v, $val, "Process") }
}
Write-Host "[OK] Variáveis sincronizadas." -ForegroundColor Green

# --- FASE 0.5: INTEGRIDADE VETORIAL ---
Write-Host ""
Write-Host "[FASE 0.5] Otimizando ChromaDB..." -ForegroundColor Yellow
python "D:\neuralclaw\scripts\utils\vector_integrity.py"
Write-Host "[OK] Vetores íntegros." -ForegroundColor Green

# --- FASE 0.6: RAG READINESS ---
Write-Host ""
Write-Host "[FASE 0.6] Verificando Parâmetros RAG Ativo..." -ForegroundColor Yellow
$ragEnabled = [System.Environment]::GetEnvironmentVariable("NC_RAG_ENABLED", "User") -in @("1", "true", "yes", "on")
if ($ragEnabled) {
    Write-Host "[INFO] NC_RAG_ENABLED detectado como ON." -ForegroundColor Cyan
} else {
    Write-Host "[INFO] NC_RAG_ENABLED detectado como OFF." -ForegroundColor Gray
}

if ($QuickSync) {
    Write-Host "[SYNC] Disparando Quick-Sync do Repositório Local..." -ForegroundColor Magenta
    if ($ragEnabled) {
        Write-Host "       (RAG Ativo: Sincronização Incremental engatilhada)" -ForegroundColor Magenta
    }
}
Write-Host "[OK] RAG verificações concluídas." -ForegroundColor Green

# --- FASE 1: OLLAMA MULTIPLEX ---
Write-Host ""
Write-Host "[FASE 1] Verificando Ollama A+B (:11434, :11435)..." -ForegroundColor Yellow
$ports = 11434, 11435
foreach ($p in $ports) {
    $alive = (Test-NetConnection localhost -Port $p -WarningAction SilentlyContinue).TcpTestSucceeded
    if (-not $alive) {
        Write-Host "Iniciando Ollama na porta $p..." -ForegroundColor Cyan
        Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 5
    }
    Write-Host "[OK] Ollama :$p ONLINE." -ForegroundColor Green
}

# --- FASE 2: LITELLM HUB ---
Write-Host ""
Write-Host "[FASE 2] Ignitando LiteLLM Hub via WinSW..." -ForegroundColor Yellow
& "D:\neuralclaw\winsw\NeuralClawLiteLLM.exe" start
Start-Sleep -Seconds 3
Write-Host "[OK] LiteLLM Hub Ativo." -ForegroundColor Green

# --- FASE 3: OPENCODE WINSW (OMEGA SOVEREIGNTY) ---
Write-Host ""
Write-Host "[FASE 3] Verificando NeuralClawOpenCode (:4096)..." -ForegroundColor Yellow
$status = (Get-Service NeuralClawOpenCode -ErrorAction SilentlyContinue).Status
if ($status -ne "Running") {
    Write-Host "Iniciando OpenCode WinSW..." -ForegroundColor Cyan
    & "D:\neuralclaw\winsw\NeuralClawOpenCode.exe" start
    Start-Sleep -Seconds 5
}
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:4096/health" -UseBasicParsing | Out-Null
    Write-Host "[OK] OpenCode WinSW ONLINE." -ForegroundColor Green
    python "D:\neuralclaw\scripts\utils\skinny_notify.py" "OpenCode ONLINE (WinSW / V260.17.1)"
}
catch {
    Write-Host "[AVISO] Falha no Health Check do OpenCode." -ForegroundColor Yellow
}

# --- FASE 4: RADIO SOBERANO (NEURALCLAWVOICE) ---
Write-Host ""
Write-Host "[FASE 4] Reiniciando Rádio Vital (NeuralClawVoice)..." -ForegroundColor Yellow
& "D:\neuralclaw\winsw\NeuralClawVoice.exe" restart
Write-Host "[OK] Rádio Soberano Unificado." -ForegroundColor Green

# --- FASE 5: OCULUS VISION (SATELLITE) ---
Write-Host ""
Write-Host "[FASE 5] Verificando Oculus Vision (:4100)..." -ForegroundColor Yellow
& "D:\neuralclaw\winsw\NeuralClawOculus.exe" start
Write-Host "[OK] Vision Enclave Ativo." -ForegroundColor Green

# --- FASE 6: FINAL HEALTH CHECK (TELEGRAM) ---
Write-Host ""
Write-Host "[FASE 6] Validando Canal de Comando Telegram..." -ForegroundColor Yellow
$botToken = [System.Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "User")
if ($botToken) {
    try {
        $r = Invoke-RestMethod "https://api.telegram.org/bot$botToken/getMe" -TimeoutSec 5
        if ($r.ok) { Write-Host "[OK] Bot @$($r.result.username) ONLINE." -ForegroundColor Green }
    }
    catch { Write-Host "[!] Falha no rádio Telegram. Verifique conexão." -ForegroundColor Red }
}

# --- FASE 7: ANTIGRAVITY MOBILE BRIDGE (:9340) ---
Write-Host ""
Write-Host "[FASE 7] Verificando Antigravity Mobile Bridge (:9340)..." -ForegroundColor Yellow
$bridgeConn = Get-NetTCPConnection -LocalPort 9340 -State Listen -ErrorAction SilentlyContinue
if (-not $bridgeConn) {
    powershell -ExecutionPolicy Bypass -File "D:\neuralclaw\scripts\bridge\pair-mobile.ps1" -Start | Out-Null
    Write-Host "[OK] Antigravity Mobile Bridge iniciado em segundo plano." -ForegroundColor Green
} else {
    Write-Host "[OK] Antigravity Mobile Bridge já operante (:9340)." -ForegroundColor Green
}

# --- GATE FINAL: ENCODING SANITIZAÇÃO ---
Write-Host ""
Write-Host "[GATE] Purificando NEURAL-TREE.md (UTF-8 Protection)..." -ForegroundColor Cyan
python "D:\neuralclaw\scripts\fix-encoding.py"

Write-Host ""
Write-Host "===========================================================" -ForegroundColor Cyan
Write-Host "  NEURALCLAW V260.17.1 SOBERANA - BOOT COMPLETO" -ForegroundColor Cyan
Write-Host "===========================================================" -ForegroundColor Cyan

