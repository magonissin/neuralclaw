throw "Sincronizacao desativada para proteger a configuracao global do OpenCode."

$canonical = "d:\neuralclaw\config\opencode.canonical.json"
$target = "$env:USERPROFILE\.config\opencode\opencode.json"
$auth = "$env:USERPROFILE\.local\share\opencode\auth.json"

# Valida canonical
$json = Get-Content $canonical -Raw
try {
  $null = $json | ConvertFrom-Json
  Write-Host "✅ Canonical válido"
}
catch {
  Write-Host "❌ CANONICAL CORROMPIDO: $_"
  exit 1
}

# Sincroniza config
Copy-Item $canonical $target -Force
Write-Host "✅ opencode.json sincronizado"

# Sincroniza instruções
$instructions = @("AGENTS.md", "SOUL.md", "MEMORY.md")
foreach ($file in $instructions) {
  if (Test-Path "d:\neuralclaw\$file") {
    Copy-Item "d:\neuralclaw\$file" "$env:USERPROFILE\.config\opencode\$file" -Force
    Write-Host "✅ $file sincronizado"
  }
}

# Garante auth.json
$key = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
if ($key) {
  Set-Content $auth "{`"openrouter`":`"$key`"}" -Encoding UTF8
  Write-Host "✅ auth.json atualizado"
}
else {
  Write-Host "⚠️  OPENROUTER_API_KEY não definida"
}

Write-Host "✅ Sistema validado e pronto"
