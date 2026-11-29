---
name: LIGAR
description: Boot completo do NeuralClaw V264.10-S. Gateway, LiteLLM, Daemon, Dashboard, Redis, Radio, Mobile Bridge, Ollama.
version: V264.10-S
triggers: ["LIGAR", "boot neuralclaw", "subir tudo"]
loop: NEXUS_CHECK -> START_PS1 -> STATUS_9/9 -> RADIO
---
# 🚀 LIGAR
> **DOUTRINA:** Solo limpo antes da ignição. Oráculo primeiro.

## ⚡ 0. PRE-FLIGHT
1. **Gemini CLI:** `gemini --help` (Oráculo Vivo?)
2. **Scan Malha:** `netstat -ano | findstr "18789 4000 4096 4097 8787 9333 9340 11434 6379"`
3. **Mutex:** `Remove-Item $env:TEMP\neuralclaw_gateway.lock -ErrorAction SilentlyContinue`

## 🏁 1. IGNICAO MASTER
```powershell
powershell -ExecutionPolicy Bypass -File "D:\neuralclaw\scripts\core\start-neuralclaw.ps1"
```

## 🟢 2. SOBERANIA (9/9)
- [ ] **:18789** Gateway (WinSW)
- [ ] **:4000**  LiteLLM Hub (Nemotron 550B Free)
- [ ] **:4096**  OpenCode Motor
- [ ] **:4097**  NeuralClaw Daemon (FastAPI)
- [ ] **:8787**  Dashboard
- [ ] **:9333**  Healer / Radio
- [ ] **:9340**  Antigravity Mobile Bridge (Always-On HTTPS)
- [ ] **:11434** Ollama Local (qwen2.5:0.5b)
- [ ] **:6379**  Redis Cache
- [ ] **[Vault]** `.git_pat_encrypted` DPAPI Sealed
- [ ] **Telegram** Rádio operante

> **MORTOS (ignorar):** `:4050`, `:4100` (Oculus), `:11435/36` (Ollama B/C)

---
## 🩹 3. DIAGNÓSTICO DE FALHA
Se Sockets < 9:
- **LiteLLM:** `python D:\neuralclaw\config\litellm_config.yaml` via WinSW ou manual
- **Ollama:** `D:\neuralclaw\winsw\NeuralClawOllamaA.exe restart`
- **Gateway:** `D:\neuralclaw\winsw\NeuralClawGateway.exe restart`
- **Radio:** `powershell D:\neuralclaw\scripts\core\launch_antigravity.ps1`
- **Daemon:** `python -m uvicorn scripts.core.api_gateway:app --port 4097`

---
## 🛡️ 4. GATE DE DNA
1. `python D:\neuralclaw\scripts\fix-encoding.py`
2. `python D:\neuralclaw\scripts\utils\vector_integrity.py`
3. Rádio: `python D:\neuralclaw\scripts\bridge\emit_radio.py "BOOT COMPLETO V264.10-S"`
4. `/SALVAR`
