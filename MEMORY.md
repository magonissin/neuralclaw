# MEMORY.md — NEURALCLAW TIER 1 (NOW) — POINTER INDEX
> **LEI:** Apenas LOCALIZADORES aqui. Dados ficam nos arquivos referenciados. Max 200 linhas.
> Atualizado: 2026-11-27T22:23Z | Sessão: 7be64147-d0c7-4b1e-950e-dbe31df69f1b | Versão: V264.25-S

## [SISTEMA OPERANTE]
- PROMPT MESTRE (L1) → `C:\Users\<USER>\AppData\Local\Programs\Python\Python313\Lib\site-packages\...` / `C:\Users\<USER>\.gemini\GEMINI.md` — Comandante Antigravity 2.35.2
- EXECUTOR TÁTICO (L2) → `<WORKSPACE>\DRAGON.md` — Regras de cirurgia no metal e QA
- DAEMON GATEWAY → `<WORKSPACE>\scripts\core\api_gateway.py` — :4097 FastAPI Swarm+Dashboard
- DAEMON WRAPPER → `<WORKSPACE>\scripts\core\daemon_wrapper.ps1` — WinSW Boot isolado
- LITELLM HUB → `<WORKSPACE>\config\litellm_config.yaml` — :4000 Anti-429 + Auto-Cura 4s fail-safe
- AUTO-CURA MODELOS → `<WORKSPACE>\scripts\tools\refresh_free_models.py` — Auto-discovery no Boot
- OLLAMA A → `:11434` — Instância local única (`qwen2.5:0.5b` fallback offline)
- GEMINI CLI → `C:\Users\<USER>\AppData\Roaming\npm\gemini.cmd` — Oráculo 2M tokens (`gemini-2.5-flash`)
- CHROMA → `<WORKSPACE>\chroma_db` — Singleton Double-Check Lock (4 collections)
- MEMÓRIA CAUSAL → `<WORKSPACE>\.claw\causal_memory.db` — SQLite WAL + AST Indexing

## [FASE ATUAL]
- V264.25-S OSINT SOBERANO & DATA INTEL → 100% 💎 SELADA (Filtro 4-Camadas Anti-Artigos/Wikis + Dorks Comerciais de Conversão + Portão Fornecedor Real + Purga Atômica + 19/19 Testes)
- V264.10-S MOBILE & DUAL SEARCH → 100% 💎 SELADA (Ponte Móvel HTTPS Always-On + Dual Search OpenCode/Gemini + Purga 1.2k Skills)

## [INFRAESTRUTURA MÓVEL & REDUÇÃO DE COTA — 2026-11-26]
- AG MOBILE BRIDGE → `<WORKSPACE>\scripts\bridge\antigravity_wifi_bridge.py` — :9340 HTTPS Always-On (PWA Fullscreen + Microfone)
- PAIR MOBILE CLI → `<WORKSPACE>\pair-mobile.ps1` — Gestão silenciosa via WMI (-Start, -Stop, -Restart, -InstallStartup)
- STARTUP SHORTCUT → `shell:startup\AntigravityMobileBridge.lnk` — Inicialização invisível no boot do Windows via `pythonw`
- MODO ECONÔMICO DUAL → `<WORKSPACE>\scripts\tools\modo_economico.py` — Despacho paralelo OpenCode (:4000) + Gemini CLI
- WORKFLOW ECONOMICO → `<WORKSPACE>\.agent\workflows\economico.md` — Workflow /ECONOMICO
- SKILLS EXPURGADAS → `C:\Users\<USER>\.gemini\config\skills_archive` — 1.209 skills arquivadas (-20k tokens/prompt)

## [CONTEXTO CRÍTICO]
- NEURAL-TREE → `<WORKSPACE>\docs\NEURAL-TREE.md`
- WAR ROOM DMZ → `<WORKSPACE>\obsidian\00_WAR_ROOM.md`
- DAILY LOGS → `<WORKSPACE>\memory\daily\2026-11-26.md`
- ACTIVE BRIEFING → `<WORKSPACE>\memory\ACTIVE_BRIEFING.md`
- SWEEPER → `<WORKSPACE>\scripts\core\memory_sweeper.py`
- TOOLS → `<WORKSPACE>\TOOLS.md`

## [MALHA DE MOTORES]
- ANTIGRAVITY 2.35.2 → Orquestrador Maestro + `/swarm` nativo (worktrees isoladas)
- OPENCODE MOTOR → `:4096` / `opencode` — Cirurgião atômico via LiteLLM `:4000` ($0)
- GEMINI CLI → `gemini` — Auditoria massiva e oráculo 2M tokens
- CLAUDE CODE → `tcc` — Refatorações lógicas profundas
- OPENCLAW GATEWAY → `:18789` — OSINT e automações em background

## [INFRA CONGELADA]
- ghost_seal.py → `<WORKSPACE>\scripts\tools\ghost_seal.py`
- freeze.py → `<WORKSPACE>\scripts\utils\freeze.py`
- emit_radio.py → `<WORKSPACE>\scripts\bridge\emit_radio.py`
