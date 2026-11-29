$ErrorActionPreference = "Stop"

Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host " INJEÇÃO DO CÓRTEX VISUAL (OBSIDIAN MCP)" -ForegroundColor Cyan
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan

$VaultPath = Read-Host "Digite o Caminho Absoluto do Vault do Obsidian (ex: D:\Vault)"
$ApiKey = Read-Host "Digite a API Key gerada pelo plugin Local REST API"

$ConfigDir = "$env:APPDATA\Claude"
$ConfigFile = Join-Path $ConfigDir "claude_desktop_config.json"

if (-not (Test-Path $ConfigDir)) {
    New-Item -ItemType Directory -Path $ConfigDir | Out-Null
}

$Config = @{}
if (Test-Path $ConfigFile) {
    try {
        $RawJson = Get-Content $ConfigFile -Raw
        if (-not [string]::IsNullOrWhiteSpace($RawJson)) {
            $Config = $RawJson | ConvertFrom-Json -AsHashtable
        }
    }
    catch {
        Write-Host "[🟡 WARN] claude_desktop_config.json inválido ou corrompido, criando um novo." -ForegroundColor Yellow
        $Config = @{}
    }
}

if (-not $Config.Contains("mcpServers")) {
    $Config["mcpServers"] = @{}
}

$ObsidianServer = @{
    command = "npx"
    args    = @("-y", "obsidian-mcp-server")
    env     = @{
        OBSIDIAN_API_KEY    = $ApiKey
        OBSIDIAN_VAULT_PATH = $VaultPath
    }
}

$Config["mcpServers"]["obsidian"] = $ObsidianServer

$Config | ConvertTo-Json -Depth 10 | Set-Content $ConfigFile -Encoding UTF8

Write-Host "[✅ OK] Obsidian MCP Server acoplado. Reinicie o Claude Desktop/CLI." -ForegroundColor Green
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
