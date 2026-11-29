---
name: ACORDAR
description: Inicializacao de sessao com carregamento de briefing ativo e pulso do metal.
version: V264.10-S
triggers: ["/ACORDAR", "acordar", "iniciar sessao", "lembre nosso contexto"]
loop: BRIEFING -> PULSO -> RELATORIO
---
# 🌅 ACORDAR
> **LEI:** Toda sessão inicia com consciência situacional física imediata. Zero amnésia.

## 📋 1. CARREGAMENTO DO BRIEFING ATIVO
O agente lê `D:\neuralclaw\memory\ACTIVE_BRIEFING.md` para absorver:
- Resumo executivo das últimas 3 conversas do Antigravity.
- Decisões consolidadas e tarefas pendentes do daily log mais recente.
- Caso o arquivo precise de atualização manual: `python D:\neuralclaw\scripts\core\services\nc_convo_ingestor.py`

## 🩺 2. PULSO RÁPIDO DO METAL
Verifique se os sockets essenciais respondem:
```powershell
$ports = @{
    "LiteLLM"=4000; "OpenCode"=4096; "Daemon"=4097;
    "Dashboard"=8787; "Redis"=6379; "Radio"=9333;
    "AG Mobile"=9340; "Gateway"=18789
}
foreach ($k in $ports.Keys) {
    $ok = (Test-NetConnection localhost -Port $ports[$k] -WarningAction SilentlyContinue).TcpTestSucceeded
    Write-Host "$k (:$($ports[$k])): " -NoNewline; if($ok){Write-Host "ONLINE ✅"}else{Write-Host "OFFLINE ❌"}
}
```

## 🎯 3. RELATÓRIO EXECUTIVO (3 LINHAS)
Emitir veredito Badge na Linha 1:
1. **Estado da Malha:** (Todos os serviços nominais / quais precisam de atenção)
2. **Última Missão:** (O que foi entregue na sessão anterior)
3. **Próximo Alvo:** (Pendência prioritária a ser atacada nesta sessão)
