# [TITANIUM DOCTRINE] - NeuralClaw FastAPI Daemon Wrapper (Socket :4097)
$env:__PSDisableAMSI = 1

Write-Host "[??? NEURALCLAW] Ignitando FastAPI Daemon Córtex Central (Socket :4097)..."

# === AMBIENTE TITANIUM ===
$env:USERPROFILE = "%USERPROFILE%"
$env:HOMEDRIVE = "C:"
$env:HOMEPATH = "\Users\<USER>"
$env:PYTHONPATH = "%USERPROFILE%\AppData\Roaming\Python\Python313\site-packages;%USERPROFILE%\AppData\Local\Programs\Python\Python313\Lib\site-packages;D:\neuralclaw"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Set-Location -Path "D:\neuralclaw"

$PYTHON_EXE = "%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe"
& $PYTHON_EXE "D:\neuralclaw\scripts\core\api_gateway.py"
