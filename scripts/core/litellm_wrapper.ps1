# [TITANIUM DOCTRINE] - LiteLLM Hub Wrapper v265.00 (SOTA 2027)

Write-Host "[??? NEURALCLAW] LiteLLM: Carregando Cofre de Chaves..."

$PYTHON_EXE = "%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"

# 1. Carrega variáveis do D:\neuralclaw\.env
if (Test-Path "D:\neuralclaw\.env") {
    Get-Content "D:\neuralclaw\.env" | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            [System.Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
        }
    }
    Write-Host "[OK] Chaves NVIDIA e OpenRouter carregadas do .env." -ForegroundColor Green
}

# === AMBIENTE TITANIUM ===
$env:USERPROFILE = "%USERPROFILE%"
$env:HOMEDRIVE = "C:"
$env:HOMEPATH = "\Users\<USER>"
$env:OPENCLAW_CONFIG_PATH = "D:\neuralclaw\config\openclaw.json"
$env:PYTHONPATH = "%USERPROFILE%\AppData\Roaming\Python\Python313\site-packages;%USERPROFILE%\AppData\Local\Programs\Python\Python313\Lib\site-packages;D:\neuralclaw"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

# === IGNIÇÃO ===
Write-Host "[??? NEURALCLAW] Ignitando LiteLLM Hub (Socket :4000)..."
$LITELLM_EXE = "%USERPROFILE%\AppData\Roaming\Python\Python313\Scripts\litellm.exe"
& $LITELLM_EXE --config "D:\neuralclaw\config\litellm_config.yaml" --port 4000 --host 127.0.0.1
