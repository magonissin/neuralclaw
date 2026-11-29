---
name: AUDITAR
description: >
  PERÍCIA TÁTICA E DEFESA ADVERSARIAL SOTA 2027 (V264.22-S).
  Auditoria profunda de 3 vetores físicos: Metal (Infra & Sockets), Cofre (Segurança & Zero-Leakage) e Integridade (Pytest & Encoding).
  Executado de forma autônoma e cirúrgica sem subagentes intermediários.
version: V264.22-S (Soberania Diamante)
triggers:
  - "/AUDITAR"
  - "/VARREDURA"
  - "audit"
  - "varredura completa"
allowed-tools:
  - Read
  - Bash
  - Glob
  - Grep
---

# 🛡️ WORKFLOW: AUDITAR — [O OLHO DO DRAGÃO SOTA 2027]

> **DIRETRIZ MASTER:** "Confie apenas na evidência física. O que não é auditado no metal, não existe."
> Barreira de contenção contra regressão, vazamento de sinal e serviços zumbis.

---

## FASE 1 — AUDITORIA DE METAL (Topologia Ativa)

Validação física dos sockets obrigatórios e serviços em background:

1. **Check de Sockets Ativos:**
   ```powershell
   Get-NetTCPConnection -LocalPort 4000, 4097, 6379, 8787, 9340, 18789 -ErrorAction SilentlyContinue | Select-Object LocalPort, State, OwningProcess
   ```
   - `:4000` — LiteLLM Hub (Free-tier router & Nemotron 550B)
   - `:4097` — NeuralClaw Daemon (FastAPI, OSINT & Telemetria)
   - `:6379` — Redis Server (IPC, Cache & Anti-Duplicação)
   - `:8787` — Dashboard / UI Server
   - `:9340` — Mobile Bridge Always-On (HTTPS/PWA)
   - `:18789` — OpenClaw Gateway Dispatcher

2. **Check de Serviços WinSW (Core Daemons):**
   ```powershell
   Get-Service NeuralClaw* | Select-Object Name, Status
   ```
   *Exigência:* Status `Running`.

3. **Check de Rotas Vitais:**
   ```powershell
   curl.exe -s http://127.0.0.1:4097/health
   curl.exe -s -H "X-API-Key: nc_live_sota2027" http://127.0.0.1:4097/v1/osint/stats
   ```

---

## FASE 2 — AUDITORIA DE COFRE & ZERO-LEAKAGE

1. **Scanner Pré-Push de Segredos:**
   ```powershell
   python D:\neuralclaw\scripts\verification\pre_push_gate.py
   ```
   *Exigência:* Retorno `[✅ OK] Portão Pré-Push: Zero vazamentos detectados`.

2. **Varredura Anti-Plaintext:**
   Garantir ausência de tokens de API (`ghp_`, `sk-`, `AIza`, `AQ.`) em arquivos `.py` ou `.md` rastreados.

---

## FASE 3 — QUALIDADE DE CÓDIGO & INTEGRIDADE

1. **Suíte Automatizada de Testes:**
   ```powershell
   python -m pytest tests/test_osint_engine.py -q
   ```
   *Exigência:* 23/23 testes passando.

2. **Sanitização de Encoding DNA:**
   ```powershell
   python D:\neuralclaw\scripts\fix-encoding.py
   ```
   *Exigência:* UTF-8 No-BOM verificado em todos os arquivos markdown e código.

---

## FASE 4 — LAUDO DE VARREDURA

```text
===============================================
📋 LAUDO DE VARREDURA SOBERANA — [TIMESTAMP]
===============================================
📡 ESTADO DA MALHA (METAL):
   - Sockets Vitais (4000, 4097, 6379, 9340): [OK ✅ | FALHA ❌]
   - Serviços Core WinSW:                     [OK ✅ | FALHA ❌]
   - Endpoints OSINT & Health:                [OK ✅ | FALHA ❌]

🔐 SEGURANÇA (COFRE):
   - Zero-Leakage Gate:                       [PASS ✅]
   - Variáveis Sensíveis em .env:             [BLINDADO ✅]

⚡ QUALIDADE & INTEGRIDADE:
   - Suíte Pytest OSINT:                      [23/23 PASS ✅]
   - Encoding DNA (UTF-8 No-BOM):             [LIMPO ✅]

VEREDITO: [✅ LIMPO SOBERANO | 🟡 SUTURA NECESSÁRIA | ❌ CRÍTICO]
===============================================
```
