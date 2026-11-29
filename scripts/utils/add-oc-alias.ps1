$profileDir = Split-Path $PROFILE
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Force $profileDir | Out-Null
}
$line = "function oc { & 'd:\neuralclaw\scripts\utils\oc.ps1' @args }"
if (-not (Get-Content $PROFILE -ErrorAction SilentlyContinue | Select-String "oc.ps1")) {
    Add-Content $PROFILE $line
    Write-Host "[OK] Comando oc disponivel no PowerShell"
} else {
    Write-Host "[OK] Comando oc ja existe no perfil"
}
