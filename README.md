# NeuralClaw

> Sistema operacional multi-agente local para engenharia de software (Windows + PowerShell 5.1 + Python 3.12+ / `uv`).

## Índice
- [Setup Rápido](#setup-rápido)
- [Portas & Serviços](#portas--serviços)
- [Skills & Fluxos](#skills--fluxos)
- [Estrutura do Repositório](#estrutura-do-repositório)
- [Regras para Agentes](#regras-para-agentes)

---

## Setup Rápido

```powershell
git clone https://github.com/magonissin/neuralclaw.git
cd neuralclaw
uv sync --locked
```

Crie `.env` na raiz (ignorado pelo Git) com suas chaves (`NVIDIA_API_KEY_*`, `GEMINI_API_KEY_*`, `OPENROUTER_API_KEY_*`).

---

## Portas & Serviços

Boot local: `NeuralClawBoot` → `scripts/core/ligar_malha.ps1`. Os serviços WinSW legados estão parados.

| Porta | Serviço | Função |
| :--- | :--- | :--- |
| `:4000` | LiteLLM Hub | Roteador OpenAI-compatible com fallback |
| `:4096` | OpenCode | Engine de terminal |
| `:4097` | NeuralClaw Daemon | Gateway FastAPI e barramento |
| `:6379` | Redis | Buffer de estado em memória |
| `:8787` | Dashboard | Telemetria local |
| `:9333` | Antigravity CDP | Depuração remota |
| `:9340` | Wi-Fi Bridge | Acesso móvel |
| `:9345` | Metal Doctor | Monitoramento e recuperação |
| `:11434` | Ollama | Embeddings / fallback offline |
| `:18789` | OpenClaw Gateway | Heartbeat desativado |

---

## Skills & Fluxos

| Comando | Uso |
| :--- | :--- |
| `/acordar` | Carrega `memory/ACTIVE_BRIEFING.md` e testa os sockets locais + Codex |
| `/pulso` | Health check read-only dos serviços |
| `/economico` | Pesquisa dupla a custo `$0.00` (LiteLLM/NIM + Gemini) |
| `/autonomo` / `/blitzkrieg` | Execução autônoma e trabalho paralelo em worktrees |
| `/codex-bridge` (global) | Delegação ao Codex por perfil |
| `/handoff` | Troca rápida de contexto via `.tmp/LIVE_HANDOFF.md` |
| `/purga` | Limpeza segura de caches (`__pycache__`, `*.pyc`, `.tmp/`) |
| `/selar` / `/salvar` | Snapshot de sessão, portões pré-push e `git push` |

---

## Estrutura do Repositório

Mapa dos arquivos locais não ignorados, sem backups, em [docs/NEURAL-TREE.md](docs/NEURAL-TREE.md).

- `.agents/skills/`: skills compartilhadas entre Antigravity, Codex CLI e Gemini CLI
- `config/`: configurações do LiteLLM (`litellm_config.yaml`)
- `docs/`: arquitetura (`NEURAL-TREE.md`, `MANUALCLAW.md`, `BLITZMANUAL.md`)
- `memory/`: briefings e âncoras de sessão (`ACTIVE_BRIEFING.md`)
- `scripts/`: `core/`, `bridge/`, `tools/`, `utils/`, `verification/`
- `tests/`: suíte `pytest` (`python -m pytest tests/ -v`)

---

## Regras para Agentes

Antes de editar código, leia:
1. [AGENTS.md](AGENTS.md) — constituição, PowerShell 5.1, UTF-8 sem BOM, `StaticSyntaxGate` (`ast.parse`).
2. [MEMORY.md](MEMORY.md) — topologia física e portas.
3. `memory/ACTIVE_BRIEFING.md` — contexto local, quando disponível.
