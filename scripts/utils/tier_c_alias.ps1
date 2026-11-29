function Invoke-TierC-BlackOps {
    param(
        [Parameter(Mandatory = $true)]
        [string]$TaskName
    )

    $basePath = "D:\neuralclaw-worktrees"
    if (-not (Test-Path $basePath)) { New-Item -ItemType Directory -Path $basePath -Force }

    $worktreePath = "$basePath\$TaskName"
    Write-Host "[*] Instanciando Git Worktree em $worktreePath..." -ForegroundColor Yellow
    git worktree add --detach $worktreePath

    # Copiar Escudos de Conhecimento
    if (Test-Path ".claudesignore") { Copy-Item ".claudesignore" -Destination $worktreePath -Force }
    if (Test-Path ".claude.json") { Copy-Item ".claude.json" -Destination $worktreePath -Force }

    Write-Host "[OK] Worktree blindado. Saltando para a dimensao paralela..." -ForegroundColor Green
    Push-Location $worktreePath

    # Engatar na Malha (LiteLLM Hub)
    $env:ANTHROPIC_BASE_URL = "http://127.0.0.1:4000"

    Write-Host "[FIRE] Lancando O Trator (Claude Code via LiteLLM -> Tier C)..." -ForegroundColor Cyan
    claude

    Pop-Location
}

Set-Alias -Name tcc -Value Invoke-TierC-BlackOps
