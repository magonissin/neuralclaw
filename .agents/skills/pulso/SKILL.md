---
name: pulso
description: >-
  Verifica em modo estritamente read-only a saúde física dos 9 sockets locais do NeuralClaw,
  serviços WinSW e liveliness do LiteLLM (:4000). Use quando o usuário pedir /pulso,
  status do sistema ou health check da infraestrutura local.
---

# PULSO — Saúde Física da Malha (Read-Only)

> **Regra:** Apenas leitura. Não execute scripts de escrita como `fix-encoding.py` durante o pulso.

## 1. Check dos 9 Sockets + WinSW + LiteLLM
```powershell
$ports = [ordered]@{
    "Gateway"=18789; "LiteLLM"=4000; "OpenCode"=4096;
    "Daemon"=4097;   "Dashboard"=8787; "Radio"=9333;
    "AG Mobile"=9340; "Redis"=6379; "Ollama"=11434
}
foreach ($n in $ports.Keys) {
    $c = New-Object System.Net.Sockets.TcpClient
    $ar = $c.BeginConnect("127.0.0.1", $ports[$n], $null, $null)
    $ok = $ar.AsyncWaitHandle.WaitOne(300, $false) -and $c.Connected
    if ($ok) { $c.EndConnect($ar) }
    $c.Close()
    Write-Host ("{0,-10} (:{1,-5}): {2}" -f $n, $ports[$n], $(if ($ok) { "ONLINE" } else { "OFFLINE" }))
}
Get-Service "NeuralClaw*" -ErrorAction SilentlyContinue | Select-Object Name, Status | Format-Table -AutoSize
try { Invoke-RestMethod "http://127.0.0.1:4000/health/liveliness" -TimeoutSec 3 } catch { Write-Host "LiteLLM liveliness: OFFLINE" }
```
*Portas desativadas a ignorar:* `:4050`, `:4100` (Oculus), `:11435/36`.

## 2. Classificação
- **CRÍTICO:** Gateway, Daemon ou LiteLLM offline.
- **DEGRADADO:** Redis, Radio ou Dashboard offline.
- **SOBERANO:** 9/9 sockets online.
