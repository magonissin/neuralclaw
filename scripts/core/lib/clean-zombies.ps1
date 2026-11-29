# scripts\core\lib\clean-zombies.ps1
# Snipper de Zumbis V116.5.0 (Titanium Edition)

$Ports = @(18789, 4000, 11434, 11435, 6379)

foreach ($Port in $Ports) {
    Write-Host "Vigilância: Escaneando porta :$Port..." -ForegroundColor Cyan
    $Connection = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' -or $_.State -eq 'Established' }

    if ($Connection) {
        foreach ($Conn in $Connection) {
            $TargetPID = $Conn.OwningProcess
            try {
                $Process = Get-Process -Id $TargetPID -ErrorAction Stop
                Write-Host "ALVO DETECTADO: PID $TargetPID ($($Process.Name)) sequestrando porta :$Port" -ForegroundColor Red
                Stop-Process -Id $TargetPID -Force -ErrorAction SilentlyContinue
                Write-Host "ALVO EXTERMINADO [OK]" -ForegroundColor Green
            }
            catch {
                Write-Host "ZUMBI FANTASMA DETECTADO NO PID $TargetPID. Purificando socket..." -ForegroundColor Yellow
                # Força via taskkill se Get-Process falhar
                taskkill /F /PID $TargetPID /T 2>$null
            }
        }
    }
    else {
        Write-Host "Porta :$Port está limpa. [✅]" -ForegroundColor Green
    }
}

exit 0
