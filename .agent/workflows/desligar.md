---
name: DESLIGAR
description: Shutdown ordenado do NeuralClaw V264.10-S. Purga de zumbis via Kernel Strike.
version: V264.10-S
triggers: ["DESLIGAR", "shutdown", "stop neuralclaw"]
loop: SCAN -> STOP_WINSW -> KILL_ENGINES -> PURGE_ZOMBIES
---
# 🛑 DESLIGAR
> **DOUTRINA:** Ordem inversa do boot. Gateway é lei (WinSW). Ollama Local permanece (qwen offline fallback).

## ⚡ 1. SHUTDOWN SOBERANO
1. **Gateway (:18789):** `Stop-Service "NeuralClawGateway" -Force`
2. **Dashboard (:8787):** `Stop-Process -Id (Get-NetTCPConnection -LocalPort 8787).OwningProcess -Force -ErrorAction SilentlyContinue`
3. **OpenCode (:4096):** `Stop-Process -Id (Get-NetTCPConnection -LocalPort 4096).OwningProcess -Force -ErrorAction SilentlyContinue`
4. **LiteLLM (:4000):** `Stop-Process -Id (Get-NetTCPConnection -LocalPort 4000).OwningProcess -Force -ErrorAction SilentlyContinue`
5. **Redis (:6379):** `redis-cli shutdown`

## 🗡️ 2. PURGA CIRÚRGICA (Kernel Strike)
Elimina processos órfãos e zumbis incondicionalmente:
```powershell
powershell -ExecutionPolicy Bypass -File "D:\neuralclaw\scripts\core\clean-zombies-surgical.ps1"
```

## 📊 3. LAUDO
| Socket | Alvo | Resultado |
|---|---|---|
| :18789 | Gateway | OFFLINE ✅ |
| :4000 | LiteLLM | OFFLINE ✅ |
| :4096 | OpenCode | OFFLINE ✅ |
| :9333 | Radio | OFFLINE ✅ |
| :11434 | Ollama | STAY ALIVE 🟢 |

---
## 🛡️ GATE DNA
`powershell -Command "python D:\neuralclaw\scripts\fix-encoding.py"`
