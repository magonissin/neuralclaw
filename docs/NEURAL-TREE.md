# 📖 NEURAL-TREE.md — Arquitetura Física Real V265.20-S
> *"Physical Evidence > Any Assumption."*
> **Versão:** V265.20-S | **Data:** 2026-12-11 | **Ambiente:** Windows + PowerShell 5.1 + Python 3.13.1 + Antigravity 2.39.0

---

## 1. Camadas de Governança & Constelação

| Camada / Repo | Localização Real | Papel |
| :--- | :--- | :--- |
| **Layer 1 (Comandante)** | `%USERPROFILE%\.gemini\GEMINI.md` | Identidade Co-Founder, Gates Zero-Defect, PT-BR |
| **Layer 2 (Executor)** | `DRAGON.md` | Contrato tático e squad |
| **Constituição Compartilhada** | `AGENTS.md` | Regras PowerShell 5.1, AST Gate, pytest |
| **OpenCode Executor** | `%USERPROFILE%\.config\opencode\SOUL.md` | Cirurgia atômica no terminal |
| **Fábrica Central** | `D:\neuralclaw` (`github.com/magonissin/neuralclaw`) | Hub principal de orquestração, skills e scripts |
| **Satélite 1 (FinOps)** | `D:\llm-finops-gateway` | Semantic Cache + Budget Guard (`:8780`) |
| **Satélite 2 (Cache)** | `D:\semantic-cache-gateway` | Proxy N-gram ultra-lean |
| **Satélite 3 (Mesh)** | `D:\git-worktree-agent-mesh` | Sandboxes Git Worktree |
| **Satélite 4 (Mobile)** | `D:\antigravity-mobile-bridge` | PWA Bridge HTTPS |

---

## 2. Topologia Real do Metal (9 Sockets & WinSW)

| Porta | Serviço | Config WinSW em `winsw/` | Operação Atual |
| :-: | :--- | :--- | :--- |
| `:4000` | LiteLLM Hub | `winsw/NeuralClawLiteLLM.xml` | Ativo via `scripts/core/litellm_wrapper.ps1` |
| `:6379` | Redis Cache | Nativo Windows | Ativo em `127.0.0.1:6379` |
| `:9333` | Watchdog / Radio | `winsw/NeuralClawHealer.xml` | Ativo em `127.0.0.1:9333` |
| `:9340` | Mobile PWA Bridge | `pair-mobile.ps1` | Ativo em `:9340` (HTTPS) |
| `:4096` | OpenCode Engine | `winsw/NeuralClawOpenCode.xml` | Sob demanda (WinSW `Stopped`) |
| `:4097` | FastAPI Daemon | `winsw/NeuralClawDaemon.xml` | Sob demanda (`scripts/core/daemon_wrapper.ps1`) |
| `:8787` | Dashboard UI | `winsw/NeuralClawDashboard.xml` | Sob demanda (`public/causal-dashboard.html`) |
| `:11434` | Ollama Local | `winsw/NeuralClawOllamaA.xml` | Sob demanda (WinSW `Stopped`) |
| `:18789` | OpenClaw Gateway | `winsw/NeuralClawGateway.xml` | Sob demanda (`config/openclaw.json`) |

*(Nota: `winsw/NeuralClawVoice.xml` também permanece em `winsw/`. Serviços desativados `NeuralClawOculus`, `NeuralClawOllamaB` e `NeuralClawOllamaC` já tiveram seus `.xml` removidos do repositório.)*

---

## 3. Roteamento de Inferência (`$0.00`)

- **LiteLLM Hub (`:4000` — `config/litellm_config.yaml`):**
  - Aliases `speed-king`, `claude-3-5-sonnet-20241022`, `gpt-4o-mini` e `deep-reasoning` roteiam para **`nvidia/nemotron-3-ultra-550b-a55b`** (NVIDIA NIM chaves A/B, `timeout: 60`) com fallback `openrouter/free` e cache Redis (`litellm_settings.cache_params`).
- **Dual Search `/economico` (`scripts/tools/modo_economico.py`):**
  - **Motor 1 (Técnico):** `Nemotron 3 Ultra 550B` (`127.0.0.1:4000` + fallback direto NVIDIA NIM).
  - **Motor 2 (Oráculo):** **`gemini-3.5-flash`** (configurado também em `%USERPROFILE%\.gemini\settings.json`) com fallback automático para **`gemini-2.5-flash`** sobre pool rotativo de chaves no `.env`.
- **Ergo 1.0 & Raio-X (`scripts/tools/ergo_client.py` + `scripts/tools/raio_x.py`):**
  - Failover `LiteLLM :4000` → **Numes** (`https://api.numes.ai/api/v1`, `amazon/ergo-1.0:free`) → **CoArena** (`https://coarena.ai/api/v1`, `ergo-1-0`) → fallback opcional NIM 550B, com *hard wall-clock deadline* (`--deadline 270`).
- **OpenAI Codex SDK (`openai_codex 0.174.0`):**
  - Núcleo enxuto (`scripts/core/codex_worker.py`, roteador determinístico `select_model_profile()`: `gpt-6.2-astra/low` leve, `default/medium` padrão, `default/high` alto risco/diff grande), ponte 1-turno (`scripts/core/services/codex_bridge.py`, threads em `.tmp/codex_threads.json`, ícone Desktop `Codex Login.lnk`) e Conselho 1-thread / 2-turnos (`scripts/core/services/codex_council.py`, `Architect` → `Packer [low]`).

---

## 4. Agent Skills Nativas (Antigravity v2.39.0) & Subagentes

### 4.1 Skills do Workspace (`.agents/skills/`)
| Comando | Arquivo | Função Real |
| :--- | :--- | :--- |
| `/acordar` | `.agents/skills/acordar/SKILL.md` | Gera/lê `memory/ACTIVE_BRIEFING.md` (`scripts/core/services/nc_convo_ingestor.py`) + pulso TCP |
| `/autonomo` | `.agents/skills/autonomo/SKILL.md` | Missões autônomas em worktrees paralelas + `verify_gate.py --codex-review` (Política A) |
| `/blitzkrieg` | `.agents/skills/blitzkrieg/SKILL.md` | Operação paralela coordenada (Ordem de Batalha, `--allow`, staging + cola + revisão cruzada) |
| `/pulso` | `.agents/skills/pulso/SKILL.md` | Check read-only dos 9 sockets, `Get-Service NeuralClaw*` e liveliness `:4000` |
| `/economico` | `.agents/skills/economico/SKILL.md` | Dual Search paralelo `$0.00` (`Nemotron 550B` + `Gemini 3.5 Flash`) |
| `/purga` | `.agents/skills/purga/SKILL.md` | Higienização de `.tmp/`, `*.pyc`, `__pycache__`, `Thumbs.db` com `-WhatIf` obrigatório |
| `/selar` | `.agents/skills/selar/SKILL.md` | `memory_sweeper.py` → `ghost_seal.py --seal` → `freeze.py` → `fix-encoding.py` → `emit_radio.py` |
| `/salvar` | `.agents/skills/salvar/SKILL.md` | `fix-encoding.py` + `pre_push_gate.py` + stage explícito + commit semântico + `git push` |

### 4.2 Skills Globais & Dynamic Workflows
- **Globais (`%USERPROFILE%\.gemini\config\skills\`):** `clean-code`, `codex-bridge`, `codex-council`, `deepwiki`, **`ergo-1-0`** (inclui `scripts/tools/raio_x.py`), `fastapi-pro`, `powershell-windows`, `python-pro`.
- **Dynamic Workflows:** Orquestração paralela multi-agente via `/run-workflow` nativo do Antigravity 2.39.
- **10 Subagentes (`.agent/agents/`):** `archie.md`, `architect.md`, `debugger.md`, `hermes.md`, `paul.md`, `researcher.md`, `reviewer.md`, `security-monitor.md`, `seed.md`, `technical-writer.md`.
- *(Os 14 workflows legados foram arquivados em `archive/workflows_legacy_2026/`.)*

---

## 5. Inventário de Módulos Reais & Suíte de Testes (`24/24 PASS`)

- **Core & Orquestração:** `scripts/core/api_gateway.py`, `scripts/core/multiagent_orchestrator.py`, `scripts/core/worktree_manager.py`, `scripts/core/agentapi_worker.py`, `scripts/core/codex_worker.py`, `scripts/core/services/codex_bridge.py`, `scripts/core/services/codex_council.py`, `scripts/core/services/nc_convo_ingestor.py`, `scripts/core/services/chroma_repository.py`, `scripts/core/memory_sweeper.py`, `scripts/core/mutex_lock.py`, `scripts/mcp_server_neuralclaw.py`.
- **Mobile Bridge & Rádio:** `pair-mobile.ps1`, `scripts/bridge/antigravity_wifi_bridge.py`, `scripts/bridge/antigravity_port_finder.py`, `scripts/bridge/pair_mobile.py`, `scripts/bridge/emit_radio.py`.
- **Gates, Selagem & Ferramentas:** `scripts/verification/verify_gate.py`, `scripts/verification/pre_push_gate.py`, `scripts/verification/multiagent_qa_gate.py`, `scripts/verification/unify_gate.py`, `scripts/tools/ghost_seal.py`, `scripts/tools/auditar_diff.py`, `scripts/utils/freeze.py`, `scripts/utils/unseal_pat.py`, `scripts/utils/auto_sync.py`, `scripts/utils/sanitize_encoding.py`, `scripts/fix-encoding.py`.
- **UI & Documentação:** `public/causal-dashboard.html`, `public/vendor/cytoscape.min.js`, `README.md`, `AGENTS.md`, `DRAGON.md`, `MEMORY.md`, `SPEC.md`, `docs/NEURAL-TREE.md`, `docs/MANUALCLAW.md`.
- **Testes (`pytest.ini` → `testpaths = tests`, 8 arquivos / 24 testes):**
  - `tests/test_adversarial_scenarios.py`
  - `tests/test_codex_bridge.py`
  - `tests/test_codex_council.py`
  - `tests/test_codex_worker.py`
  - `tests/test_ergo_client.py`
  - `tests/test_multiagent_engine.py`
  - `tests/test_new_project_simulation.py`
  - `tests/test_verify_gate.py`

---

## 6. Segurança, Higiene & Dívidas Técnicas Abertas

- **Segurança:** Segredos isolados em `D:\neuralclaw\.env` (ignorado no `.gitignore`), Gateway auth via `${OPENCLAW_GATEWAY_TOKEN}` em `config/openclaw.json`, validação pré-push obrigatória via `scripts/verification/pre_push_gate.py`, codificação UTF-8 sem BOM (`archive/` e `.claw/` no `.gitignore`).
- **Dívidas Técnicas P1 Conhecidas (Transparência Física):**
  1. `13` scripts `.ps1` legados em `scripts/` ainda contêm `"%USERPROFILE%"` literal (corrigir os wrappers vivos `scripts/core/start-neuralclaw.ps1`, `scripts/core/daemon_wrapper.ps1`, `scripts/core/service-wrapper.ps1` e arquivar os mortos).
  2. `3` serviços WinSW desativados ainda registrados no Windows SCM (`NeuralClawOculus`, `NeuralClawOllamaB`, `NeuralClawOllamaC` — aguardam `sc delete` em terminal Admin).
  3. Sprawl de scripts em `scripts/core/` e `scripts/utils/` aguardando inventário AST para arquivamento de 0-callers em `archive/`.
