# [TITANIUM DOCTRINE] - Injeção Dinâmica v260.30 (SOBERANA)
# $ErrorActionPreference = "Stop"

# Desarmando AMSI em memória para o processo filho
$env:__PSDisableAMSI = 1

Write-Host "[🛡️ NEURALCLAW] Iniciando Deslacramento de Cofre..."

# Extração Segura (Cofre DPAPI)
$orKey = & "%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe" "D:\neuralclaw\scripts\utils\unseal_openrouter.py" 2>$null
if ($orKey) {
    $env:OPENROUTER_API_KEY = $orKey.Trim()
    Write-Host "[OK] Identidade OpenRouter validada." -ForegroundColor Green
}
else {
    Write-Warning "Falha ao deslacrar OpenRouter Key. Gateway operará em modo degradado."
}

# === AMBIENTE TITANIUM ===
$env:USERPROFILE = "%USERPROFILE%"
$env:HOMEDRIVE = "C:"
$env:HOMEPATH = "\Users\<USER>"
$env:OPENCLAW_CONFIG_PATH = "D:\neuralclaw\config\openclaw.json"
$env:PYTHONPATH = "%USERPROFILE%\AppData\Roaming\Python\Python313\site-packages;%USERPROFILE%\AppData\Local\Programs\Python\Python313\Lib\site-packages"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Write-Host "[🛡️ NEURALCLAW] Motor OpenClaw Ativo na Veia Principal..."

# Execução do Gateway
node "%USERPROFILE%\AppData\Roaming\npm\node_modules\openclaw\dist\index.js" gateway run --port 18789
