# radar-free-api.ps1 — NeuralClaw Free Intelligence Watcher
# Scans external repositories for the best free LLM endpoints.

$REPO_URL = "https://raw.githubusercontent.com/cheahjs/free-llm-api-resources/refs/heads/main/README.md"
$LOG_DIR = "d:\neuralclaw\logs"
if (-not (Test-Path $LOG_DIR)) { New-Item -Path $LOG_DIR -ItemType Directory }
$LOG_FILE = "$LOG_DIR\radar-intelligence.log"

Write-Host "📡 Starting Free AI Radar Scan..." -ForegroundColor Cyan

try {
    $content = Invoke-RestMethod -Uri $REPO_URL -Method Get

    # Extract IDs using simple string splitting or specific patterns
    $lines = $content -split "`n"
    $models = @()

    foreach ($line in $lines) {
        if ($line -like "*openrouter.ai/*:free*") {
            # Extract the ID between 'openrouter.ai/' and the first following ')'
            $parts = $line -split "openrouter.ai/"
            if ($parts.Count -gt 1) {
                $id = $parts[1] -split "\)" | Select-Object -First 1
                if ($id -match ":free") {
                    $models += $id.Trim()
                }
            }
        }
    }

    $models = $models | Select-Object -Unique

    if ($models.Count -gt 0) {
        Write-Host "✅ Found $($models.Count) Free Model Endpoints:" -ForegroundColor Green
        $models | ForEach-Object { Write-Host " - $_" }
    }
    else {
        Write-Host "⚠️ No free models found in this pass." -ForegroundColor Yellow
    }

    # Log findings
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logEntry = "[$timestamp] Found $($models.Count) free models."
    $logEntry | Out-File $LOG_FILE -Append -Encoding UTF8

}
catch {
    Write-Host "❌ Failed to reach intelligence source: $($_.Exception.Message)" -ForegroundColor Red
}
