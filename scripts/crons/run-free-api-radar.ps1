$ErrorActionPreference = "Stop"
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$logFile = "d:\neuralclaw\logs\free-api-radar.log"
Add-Content $logFile "[$timestamp] Free API Radar iniciado"

$providers = @(
    @{
        name  = "Gemini 2.5 Flash:free"
        url   = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        model = "gemini-2.5-flash"
        key   = [System.Environment]::GetEnvironmentVariable("GOOGLE_AI_STUDIO_KEY", "User")
    },
    @{
        name  = "OpenRouter qwen3-80b:free"
        url   = "https://openrouter.ai/api/v1/chat/completions"
        model = "openrouter/qwen/qwen3-next-80b-a3b-instruct:free"
        key   = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
    },
    @{
        name  = "OpenRouter llama-3.3:free"
        url   = "https://openrouter.ai/api/v1/chat/completions"
        model = "meta-llama/llama-3.3-70b-instruct:free"
        key   = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
    },
    @{
        name  = "DeepSeek v3 0324:free"
        url   = "https://openrouter.ai/api/v1/chat/completions"
        model = "deepseek/deepseek-chat-v3-0324:free"
        key   = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
    },
    @{
        name  = "Nemotron 3 Nano:free"
        url   = "https://openrouter.ai/api/v1/chat/completions"
        model = "nvidia/nemotron-3-nano-30b-a3b:free"
        key   = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
    },
    @{
        name  = "MiMo V2 Flash:free"
        url   = "https://openrouter.ai/api/v1/chat/completions"
        model = "xiaomi/mimo-v2-flash:free"
        key   = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
    },
    @{
        name  = "Groq llama-3.3-70b"
        url   = "https://api.groq.com/openai/v1/chat/completions"
        model = "llama-3.3-70b-versatile"
        key   = [System.Environment]::GetEnvironmentVariable("GROQ_API_KEY", "User")
    }
)

$results = @()
foreach ($p in $providers) {
    if (-not $p.key) {
        $results += "--- $($p.name): sem key configurada"
        continue
    }
    try {
        if ($p.name -match "Gemini") {
            $body = @{ contents = @(@{ parts = @(@{ text = "reply only: ok" }) }) } | ConvertTo-Json -Depth 10
            $headers = @{ "x-goog-api-key" = $p.key; "Content-Type" = "application/json" }
        } else {
            $body = @{ model = $p.model; messages = @(@{ role = "user"; content = "reply only: ok" }); max_tokens = 5 } | ConvertTo-Json
            $headers = @{ Authorization = "Bearer $($p.key)"; "Content-Type" = "application/json" }
        }
        $start = Get-Date
        $null = Invoke-RestMethod -Uri $p.url -Method POST -Headers $headers -Body $body -TimeoutSec 15
        $ms = [math]::Round(((Get-Date) - $start).TotalMilliseconds)
        $results += "OK  $($p.name): ONLINE ($ms ms)"
        Add-Content $logFile "[$timestamp] OK: $($p.name) - $ms ms"
    }
    catch {
        $results += "FAIL $($p.name): $($_.Exception.Message.Substring(0,[Math]::Min(50,$_.Exception.Message.Length)))"
        Add-Content $logFile "[$timestamp] FAIL: $($p.name) - $_"
    }
}

$report = "[RADAR] Free API Radar - $(Get-Date -Format 'yyyy-MM-dd')`n`n" + ($results -join "`n")
$gwUrl = "http://localhost:18789/v1/chat/completions"
$gwToken = $env:OPENCLAW_GATEWAY_TOKEN
if ([string]::IsNullOrWhiteSpace($gwToken)) {
    throw "OPENCLAW_GATEWAY_TOKEN ausente."
}
$gwBody = @{
    model = "auditor"
    messages = @( @{ role = "user"; content = $report } )
} | ConvertTo-Json -Depth 10

try {
    Invoke-RestMethod -Uri $gwUrl -Method POST -Headers @{ "Authorization" = "Bearer $gwToken" } -ContentType "application/json" -Body $gwBody -TimeoutSec 30 | Out-Null
    Add-Content $logFile "[$timestamp] [Gateway] Relatorio enviado com sucesso (200 OK)"
} catch {
    Add-Content $logFile "[$timestamp] [Gateway] Falha ao enviar relatorio: $_"
}

Write-Host $report
Add-Content $logFile "[$timestamp] Radar concluído"