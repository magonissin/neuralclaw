# NEURALCLAW: SENTINEL CLEANUP GATE (V140.5)
# Doutrina Titanium: Manutenção Preventiva de Sockets

$SentinelPath = "D:\neuralclaw\scripts\utils\process_sentinel.py"
$LogPath = "D:\neuralclaw\logs\sentinel_history.log"

if (!(Test-Path "D:\neuralclaw\logs")) { New-Item -ItemType Directory -Path "D:\neuralclaw\logs" }

Write-Host "🚀 Iniciando Ciclo de Purificação Sentinel..." -ForegroundColor Cyan

# Executa purga e anexa ao log histórico
$Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
echo "--- [ $Timestamp ] Cycle Start ---" >> $LogPath
python $SentinelPath >> $LogPath 2>&1
echo "--- Cycle Complete ---" >> $LogPath

Write-Host "✅ Malha Sincronizada. Verifique o log em: $LogPath" -ForegroundColor Green
