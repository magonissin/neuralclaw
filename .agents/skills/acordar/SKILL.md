---
name: acordar
description: >-
  Inicializa a sessão com consciência situacional física: carrega ou gera o briefing ativo
  de conversas recentes e verifica a conectividade dos sockets locais do NeuralClaw.
  Use no início de sessões ou quando o usuário pedir /acordar ou contexto recente.
---

# ACORDAR — Briefing Ativo & Pulso Inicial

## 1. Briefing Ativo
Verifique `D:\neuralclaw\memory\ACTIVE_BRIEFING.md`. Se o arquivo não existir, gere-o a partir do banco de conversas do Antigravity e leia-o em seguida:
```powershell
if (-not (Test-Path "D:\neuralclaw\memory\ACTIVE_BRIEFING.md")) {
    python "D:\neuralclaw\scripts\core\services\nc_convo_ingestor.py"
}
```

## 2. Pulso Rápido do Metal (TCP 300ms)
```powershell
$ports = [ordered]@{
    "LiteLLM"=4000; "OpenCode"=4096; "Daemon"=4097; "Dashboard"=8787;
    "Redis"=6379; "Radio"=9333; "AG Mobile"=9340; "MetalDoctor"=9345; "Gateway"=18789; "Ollama"=11434
}
foreach ($k in $ports.Keys) {
    $c = New-Object System.Net.Sockets.TcpClient
    $ar = $c.BeginConnect("127.0.0.1", $ports[$k], $null, $null)
    $ok = $ar.AsyncWaitHandle.WaitOne(300, $false) -and $c.Connected
    if ($ok) { $c.EndConnect($ar) }
    $c.Close()
    Write-Host ("{0,-10} (:{1,-5}): {2}" -f $k, $ports[$k], $(if ($ok) { "ONLINE" } else { "OFFLINE" }))
}
C:\Users\vinic\AppData\Local\Programs\Python\Python313\python.exe "D:\neuralclaw\scripts\core\services\codex_bridge.py" --health
```

## 3. Relatório Executivo (3 Linhas)
1. **Estado da Malha:** resumo dos sockets online/offline.
2. **Última Missão:** o que foi entregue segundo o briefing.
3. **Próximo Alvo:** pendência prioritária da sessão.
