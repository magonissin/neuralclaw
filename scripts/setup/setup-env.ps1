$ErrorActionPreference = "Stop"
Write-Host "=== NeuralClaw — Setup de Variáveis de Ambiente ===" -ForegroundColor Cyan

$vars = @(
    @{Name = "OPENROUTER_API_KEY"; Hint = "sk-or-v1-..." },
    @{Name = "GROQ_API_KEY"; Hint = "gsk_..." },
    @{Name = "GEMINI_API_KEY"; Hint = "AIza..." },
    @{Name = "TELEGRAM_BOT_TOKEN"; Hint = "8545..." },
    @{Name = "GITHUB_TOKEN"; Hint = "ghp_..." },
    @{Name = "OPENCLAW_GATEWAY_TOKEN"; Hint = "defina-um-token-seguro" }
)

foreach ($v in $vars) {
    $current = [System.Environment]::GetEnvironmentVariable($v.Name, "User")
    if ($current) {
        Write-Host "✅ $($v.Name): já configurado" -ForegroundColor Green
    }
    else {
        $val = Read-Host "Cole $($v.Name) ($($v.Hint))"
        if ($val) {
            [System.Environment]::SetEnvironmentVariable($v.Name, $val, "User")
            Write-Host "✅ $($v.Name) salvo"
        }
    }
}
Write-Host "✅ Setup concluído" -ForegroundColor Green
