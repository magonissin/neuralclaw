# ==============================================================================
# PAIR-MOBILE.PS1 - Gestão Always-On do Antigravity Mobile Bridge
# ==============================================================================
param(
    [switch]$Start,
    [switch]$Stop,
    [switch]$Restart,
    [switch]$Status,
    [switch]$InstallStartup,
    [switch]$UninstallStartup
)

$BridgeScript = "D:\neuralclaw\scripts\bridge\antigravity_wifi_bridge.py"
$StartupFolder = [System.Environment]::GetFolderPath('Startup')
$ShortcutPath = Join-Path $StartupFolder "AntigravityMobileBridge.lnk"
$PythonW = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $PythonW) {
    $PythonW = "pythonw.exe"
}

function Get-BridgePID {
    $conn = Get-NetTCPConnection -LocalPort 9340 -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        return $conn.OwningProcess
    }
    return $null
}

function Stop-Bridge {
    $pidToKill = Get-BridgePID
    if ($pidToKill) {
        Write-Host "[INFO] Encerrando Bridge na porta 9340 (PID: $pidToKill)..." -ForegroundColor Yellow
        Stop-Process -Id $pidToKill -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
        Write-Host "[OK] Bridge encerrado com sucesso." -ForegroundColor Green
    } else {
        Write-Host "[INFO] Nenhum bridge ativo na porta 9340." -ForegroundColor Gray
    }
}

function Start-BridgeSilent {
    $existingPid = Get-BridgePID
    if ($existingPid) {
        Write-Host "[INFO] Bridge já está ativo na porta 9340 (PID: $existingPid)." -ForegroundColor Cyan
        return
    }
    Write-Host "[INFO] Iniciando Antigravity Mobile Bridge em segundo plano (Always-On)..." -ForegroundColor Yellow
    $res = ([wmiclass]'win32_process').Create("`"$PythonW`" `"$BridgeScript`"")
    if ($res.ReturnValue -eq 0) {
        Start-Sleep -Seconds 1
        $newPid = Get-BridgePID
        Write-Host "[OK] Bridge ativo em segundo plano (PID: $newPid) ouvindo em 0.0.0.0:9340" -ForegroundColor Green
    } else {
        Write-Host "[ERRO] Falha ao iniciar bridge via WMI. Código de retorno: $($res.ReturnValue)" -ForegroundColor Red
    }
}

if ($Stop) {
    Stop-Bridge
    exit 0
}

if ($Restart) {
    Stop-Bridge
    Start-BridgeSilent
    python "D:\neuralclaw\scripts\bridge\pair_mobile.py"
    exit 0
}

if ($InstallStartup) {
    Write-Host "[INFO] Criando atalho silencioso no Windows Startup..." -ForegroundColor Yellow
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $PythonW
    $Shortcut.Arguments = "`"$BridgeScript`""
    $Shortcut.WorkingDirectory = "D:\neuralclaw"
    $Shortcut.WindowStyle = 7 # Minimized/Hidden
    $Shortcut.Description = "NeuralClaw Antigravity Mobile Always-On Bridge"
    $Shortcut.Save()
    Write-Host "[OK] Always-On instalado! O bridge subirá automaticamente no login do Windows." -ForegroundColor Green
    Write-Host "     Destino: $ShortcutPath" -ForegroundColor Gray
    exit 0
}

if ($UninstallStartup) {
    if (Test-Path $ShortcutPath) {
        Remove-Item $ShortcutPath -Force
        Write-Host "[OK] Atalho Always-On removido da pasta de inicialização do Windows." -ForegroundColor Green
    } else {
        Write-Host "[INFO] Nenhum atalho encontrado em $ShortcutPath." -ForegroundColor Gray
    }
    exit 0
}

# Comportamento Padrão ou -Status / -Start
$runningPid = Get-BridgePID
if (-not $runningPid) {
    Start-BridgeSilent
}

python "D:\neuralclaw\scripts\bridge\pair_mobile.py"
