# oculus_wrapper.ps1 (Hack Oráculo V260.12)
# Limpeza pesada anti-zumbis para o Motor Visual

function Clean-Mutex {
    $mutexPath = "$env:TEMP\oculus.mutex"
    if (Test-Path $mutexPath) { Remove-Item $mutexPath -Force -ErrorAction SilentlyContinue }

    # Tiro de sniper no Python fantasma do Oculus
    Get-Process -Name "python*" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*oculus_eye*" } | Stop-Process -Force -ErrorAction SilentlyContinue
    Get-Process -Name "ffmpeg*" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*oculus*" } | Stop-Process -Force -ErrorAction SilentlyContinue
}

# 1. Se estivermos sendo chamados pelo StopCommand apenas para limpeza, encerramos aqui
if ($args -contains "-CleanupOnly") {
    Clean-Mutex
    exit
}

# 2. Ciclo de Ignição Padrão
Clean-Mutex

# Chama o executável do Python (ajustado para o ambiente local) e o Oculus Eye
%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe -u "D:\neuralclaw\scripts\core\oculus_eye.py"
