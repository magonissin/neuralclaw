---
name: PULSO
description: Malha Octal (8 Sockets NOMINAIS). Verdade física imediata.
version: V264.10-S
triggers: ["PULSO", "status do sistema", "health check"]
loop: COLETAR -> VALIDAR -> REPORTAR
---
# 🩺 PULSO
> **LEI:** Verdade física agora. Proibido presumir por logs antigos.

## 📡 1. METAL (8 Sockets Ativos)
```powershell
$p = [ordered]@{
    "Gateway"   = 18789; "LiteLLM"   = 4000; "OpenCode"  = 4096;
    "Daemon"    = 4097;  "Dashboard" = 8787; "Radio"     = 9333;
    "AG Mobile" = 9340;  "Redis"     = 6379; "Ollama"    = 11434
}
foreach ($n in $p.Keys) {
    $ok = (Test-NetConnection localhost -Port $p[$n] -WarningAction SilentlyContinue).TcpTestSucceeded
    Write-Host "$n (:$($p[$n])): " -NoNewline; if($ok){Write-Host "ONLINE ✅"}else{Write-Host "OFFLINE ❌"}
}
```

## 🧠 2. STATUS SOBERANO
- **WinSW:** `Get-Service "NeuralClaw*" | Select Name, Status`
- **LiteLLM:** `Invoke-RestMethod "http://localhost:4000/health" -Headers @{"Authorization"="Bearer sk-litellm-openclaw"}`
- **Cofre:** Verifique existência de `D:\neuralclaw\.git_pat_encrypted`.

## 📊 3. LAUDO
| Nível | Condição | Prioridade |
|---|---|---|
| 🔴 **CRÍTICO** | Gateway, Daemon ou LiteLLM Offline | MÁXIMA |
| 🟡 **DEGRADADO** | Redis, Radio ou Dashboard Offline | ALTA |
| 🟢 **SOBERANO** | 9/9 Sockets Online + WinSW Running | LIMPO |

> **MORTOS (não testar):** `:4050` (old LiteLLM), `:4100` (Oculus — desativado V263.60-S), `:11435/36` (Ollama B/C — unificados)

---
## 🛡️ GATE DNA
Obrigatório rodar após o Pulso:
`powershell -Command "python D:\neuralclaw\scripts\fix-encoding.py"`
