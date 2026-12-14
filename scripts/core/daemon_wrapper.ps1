# [TITANIUM DOCTRINE] - NeuralClaw FastAPI Daemon Wrapper (Socket :4097)
$env:__PSDisableAMSI = 1

Write-Host "[??? NEURALCLAW] Ignitando FastAPI Daemon C�rtex Central (Socket :4097)..."

# === AMBIENTE TITANIUM ===
$env:HOMEDRIVE = "C:"
$env:PYTHONPATH = "$env:USERPROFILE\AppData\Roaming\Python\Python313\site-packages;$env:USERPROFILE\AppData\Local\Programs\Python\Python313\Lib\site-packages;D:\neuralclaw"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Set-Location -Path "D:\neuralclaw"

$PYTHON_EXE = "$env:USERPROFILE\AppData\Local\Programs\Python\Python313\python.exe"
& $PYTHON_EXE "D:\neuralclaw\scripts\core\api_gateway.py"
