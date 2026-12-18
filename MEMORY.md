# MEMORY.md — NEURALCLAW TIER 1 (NOW) — POINTER INDEX
> **LEI:** Apenas LOCALIZADORES aqui. Dados ficam nos arquivos referenciados. Max 200 linhas.
> Atualizado: 2026-12-18

## [CONSTELAÇÃO DE REPOSITÓRIOS SOBERANOS]
- FÁBRICA CENTRAL → `D:\neuralclaw` (GitHub: `magonissin/neuralclaw`) — Hub Central, Orquestração e OSINT
- SATÉLITE 1 (FINOPS) → `D:\llm-finops-gateway` (GitHub: `magonissin/llm-finops-gateway`) — v2.1 Zero-Model Semantic Cache + Budget Guard (:8780)
- SATÉLITE 2 (CACHE) → `D:\semantic-cache-gateway` (GitHub: `magonissin/semantic-cache-gateway`) — Ultra-lean N-gram Cache (<1ms, $0)
- SATÉLITE 3 (MESH) → `D:\git-worktree-agent-mesh` (GitHub: `magonissin/git-worktree-agent-mesh`) — Multi-Agent Git Worktrees Sandboxing
- SATÉLITE 4 (MOBILE) → `D:\antigravity-mobile-bridge` (GitHub: `magonissin/antigravity-mobile-bridge`) — HTTPS Always-On Mobile PWA (:9340)

## [SISTEMA OPERANTE]
- PROMPT MESTRE (L1) → `C:\Users\<USER>\.gemini\GEMINI.md` — Comandante Antigravity 2.39.0 (V265.00-S)
- EXECUTOR TÁTICO (L2) → `<WORKSPACE>\DRAGON.md` — Regras de cirurgia no metal e QA
- DAEMON GATEWAY → `<WORKSPACE>\scripts\core\api_gateway.py` — :4097 FastAPI Swarm+Dashboard
- BOOT → `NeuralClawBoot` → `scripts/core/ligar_malha.ps1`. WinSW legado parado, `winsw/NeuralClawOculus.exe` ausente.
- LITELLM HUB → `<WORKSPACE>\config\litellm_config.yaml` — :4000 Anti-429 + Auto-Cura 4s fail-safe
- DAEMON → `scripts/op_churn/` ausente (skfolio e Redis IPC inativos). Injeção do Vault indisponível sem `scripts/tools/seal_token.py` e `scripts/tools/seal_openrouter.py`.
- OLLAMA A → `:11434` — Instância local única (`qwen2.5:0.5b` fallback offline)
- GEMINI MOTOR 2 → Pool Rotativo 7 Chaves API (REST Direto + CLI Fallback) no `modo_economico.py`
- CHROMA → `<WORKSPACE>\chroma_db` — Singleton Double-Check Lock (4 collections)
- BANCOS LOCAIS → `.claw/causal_memory.db` e `chroma_db/nc_memory.db` ausentes na verificação.

## [FASE ATUAL]
- V265.00-S FASE 14 CONSTELAÇÃO MULTI-REPO & RESILIÊNCIA ECONÔMICA → 100% 💎 SELADA (4 Satélites Públicos + 7 Chaves Gemini + REST Nativo)
- OSINT → rotas `/v1/osint` inativas sem `scripts/core/services/scrapling_engine.py`.
- V264.10-S MOBILE & DUAL SEARCH → 100% 💎 SELADA (Ponte Móvel HTTPS Always-On + Dual Search OpenCode/Gemini)

## [INFRAESTRUTURA MÓVEL & REDUÇÃO DE COTA — 2026-11-26]
- AG MOBILE BRIDGE → `<WORKSPACE>\scripts\bridge\antigravity_wifi_bridge.py` — :9340 HTTPS Always-On (PWA Fullscreen + Microfone)
- PAIR MOBILE CLI → `<WORKSPACE>\pair-mobile.ps1` — Gestão silenciosa via WMI (-Start, -Stop, -Restart, -InstallStartup)
- STARTUP SHORTCUT → `shell:startup\AntigravityMobileBridge.lnk` — Inicialização invisível no boot do Windows via `pythonw`
- MODO ECONÔMICO DUAL → `<WORKSPACE>\scripts\tools\modo_economico.py` — Despacho paralelo OpenCode (:4000) + Gemini CLI
- SKILLS WORKSPACE → `.agents/skills/` (`acordar`, `autonomo`, `blitzkrieg`, `economico`, `handoff`, `pulso`, `purga`, `salvar`, `selar`). Globais locais: `codex-bridge` e `ergo-1-0`.
- SKILLS EXPURGADAS → `C:\Users\<USER>\.gemini\config\skills_archive` — 1.209 skills arquivadas (-20k tokens/prompt)

## [CONTEXTO CRÍTICO]
- NEURAL-TREE → `<WORKSPACE>\docs\NEURAL-TREE.md`
- ACTIVE BRIEFING → `<WORKSPACE>\memory\ACTIVE_BRIEFING.md`
- SWEEPER → `<WORKSPACE>\scripts\core\memory_sweeper.py`
- TOOLS → `docs/TOOLS.md`

## [MALHA DE MOTORES]
- ANTIGRAVITY 2.35.2 → Orquestrador Maestro + `/swarm` nativo (worktrees isoladas)
- OPENCODE MOTOR → `:4096` / `opencode` — Cirurgião atômico via LiteLLM `:4000` ($0)
- GEMINI CLI → `gemini` — Auditoria massiva e oráculo 2M tokens
- CLAUDE CODE → `tcc` — Refatorações lógicas profundas
- OPENCLAW GATEWAY → `:18789` — heartbeat desligado em `config/openclaw.json`
- REDIS → `:6379` | DASHBOARD → `:8787` | ANTIGRAVITY CDP → `:9333` | METAL DOCTOR → `:9345`

## [INFRA CONGELADA]
- ghost_seal.py → `<WORKSPACE>\scripts\tools\ghost_seal.py`
- freeze.py → `<WORKSPACE>\scripts\utils\freeze.py`
- emit_radio.py → `scripts/bridge/emit_radio.py` → `memory/radio/response.md`
