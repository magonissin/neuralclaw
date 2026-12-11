# [TITANIUM DOCTRINE] - LiteLLM Hub Wrapper v265.00 (SOTA 2027)

Write-Host "[NEURALCLAW] LiteLLM: Carregando Cofre de Chaves..."

# 1. Carrega variáveis do D:\neuralclaw\.env
$envFile = "D:\neuralclaw\.env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            $k = $parts[0].Trim()
            $v = $parts[1].Trim().Trim('"').Trim("'")
            [System.Environment]::SetEnvironmentVariable($k, $v, "Process")
        }
    }
    Write-Host "[OK] Variáveis carregadas do .env." -ForegroundColor Green
}

# === AMBIENTE TITANIUM ===
$env:OPENCLAW_CONFIG_PATH = "D:\neuralclaw\config\openclaw.json"
$env:PYTHONPATH = "$env:USERPROFILE\AppData\Roaming\Python\Python313\site-packages;$env:USERPROFILE\AppData\Local\Programs\Python\Python313\Lib\site-packages;D:\neuralclaw"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:REDIS_HOST = "127.0.0.1"
$env:REDIS_PORT = "6379"

# === RESOLUÇÃO DO EXECUTÁVEL ===
$candidates = @(
    "$env:USERPROFILE\AppData\Local\Programs\Python\Python313\Scripts\litellm.exe",
    "$env:USERPROFILE\AppData\Roaming\Python\Python313\Scripts\litellm.exe"
)
$LITELLM_EXE = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $LITELLM_EXE) {
    $cmd = Get-Command litellm -ErrorAction SilentlyContinue
    if ($cmd) { $LITELLM_EXE = $cmd.Source }
}
if (-not $LITELLM_EXE) {
    Write-Error "[ERRO] Executável litellm.exe não encontrado."
    exit 1
}

# === IGNIÇÃO ===
Write-Host "[NEURALCLAW] Ignitando LiteLLM Hub (127.0.0.1:4000) via $LITELLM_EXE..."
& $LITELLM_EXE --config "D:\neuralclaw\config\litellm_config.yaml" --port 4000 --host 127.0.0.1