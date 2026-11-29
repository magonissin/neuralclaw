# 📡 NEURALCLAW SOCKET WATCHER [V260.28]
# Monitoramento de resiliência para MCP Sockets.

$STITCH_PORT = 4096
$NLM_PORT = 18789 # Exemplo do OpenClaw/NLM bridge

function Check-Socket {
    param($Port)
    $connection = New-Object System.Net.Sockets.TcpClient
    $wait = $connection.BeginConnect("127.0.0.1", $Port, $null, $null)
    $success = $wait.AsyncWaitHandle.WaitOne(300) # Timeout 300ms
    if ($success -and $connection.Connected) {
        $connection.Close()
        return $true
    }
    return $false
}

while($true) {
    if (-not (Check-Socket $STITCH_PORT)) {
        Write-Host "🔴 STITCH DOWN. Restarting service..."
        Restart-Service "StitchMCP" -Force
    }
    
    if (-not (Check-Socket $NLM_PORT)) {
        Write-Host "🔴 NLM DOWN. Restarting service..."
        Restart-Service "NotebookLM_MCP" -Force
    }

    Start-Sleep -Seconds 45
}
