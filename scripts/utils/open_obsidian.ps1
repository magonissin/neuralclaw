param(
    [string]$NoteName = "00_WAR_ROOM"
)

# [CHUNK 3] Obsidian URI Note Launcher - Doutrina Absolute Lean
$NotePath = $NoteName
if ($NoteName -eq "00_WAR_ROOM") {
    $NotePath = "obsidian/00_WAR_ROOM"
} elseif ($NoteName -eq "NEURAL_MAP") {
    $NotePath = "obsidian/NEURAL_MAP"
} elseif ($NoteName -eq "ROADMAP") {
    $NotePath = "ROADMAP"
}

# URL Encoding para garantir caminhos seguros
$EncodedPath = [uri]::EscapeDataString($NotePath)
$Uri = "obsidian://open?vault=neuralclaw&file=$EncodedPath"

Write-Host "[*] Disparando URI: $Uri" -ForegroundColor Cyan
try {
    Start-Process $Uri
    Write-Host "[✅ OK] Obsidian acionado com sucesso para a nota: $NotePath" -ForegroundColor Green
}
catch {
    Write-Host "[❌ ERRO] Falha ao disparar URI do Obsidian: $_" -ForegroundColor Red
}
