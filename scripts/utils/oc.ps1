# OpenCode wrapper — injeta contexto dinâmico
param([string]$args = "")

$context = @"
=== CONTEXTO DO AMBIENTE ===
CWD: $(Get-Location)
GIT_BRANCH: $(git branch --show-current 2>$null)
GIT_STATUS: $(git status --short 2>$null | Select-Object -First 10)
MODIFIED: $(git diff --name-only 2>$null | Select-Object -First 10)
STACK: $(Get-ChildItem -Name "package.json","pyproject.toml","Cargo.toml","go.mod" 2>$null)
NODE: $(node -v 2>$null)
PYTHON: $(python --version 2>$null)
============================
"@

$env:OPENCODE_CONTEXT = $context
Write-Host $context -ForegroundColor DarkCyan

if ($args) {
  opencode run $args
} else {
  opencode
}
