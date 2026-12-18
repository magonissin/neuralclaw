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

O gateway lê as chaves de orçamento K1–K5 do `.env` local. Variáveis de ambiente têm prioridade.
Em ordem, use `NC_BUDGET_ALPHA_ORCHESTRATOR_KEY`, `NC_BUDGET_BUILD_KEY`, `NC_BUDGET_REVIEWER_KEY`, `NC_BUDGET_ORACLE_RAG_KEY` e `NC_BUDGET_LOW_BUDGET_TEST_KEY`.

---

## Portas & Serviços

Boot local: `NeuralClawBoot` → `scripts/core/ligar_malha.ps1`. Os serviços WinSW legados estão parados.

| Porta | Serviço | Bind | Função |
| :--- | :--- | :--- | :--- |
| `:4000` | LiteLLM Hub | `127.0.0.1` | Roteador OpenAI-compatible com fallback |
| `:4096` | OpenCode | `127.0.0.1` | Engine de terminal |
| `:4097` | NeuralClaw Daemon | `127.0.0.1` | Gateway FastAPI e barramento |
| `:6379` | Redis | `127.0.0.1` | Buffer de estado em memória |
| `:8787` | Dashboard | `127.0.0.1` | Telemetria local |
| `:9333` | Antigravity CDP | `127.0.0.1` | Depuração remota |
| `:9340` | Wi-Fi Bridge | `0.0.0.0` | Acesso móvel pelo Wi-Fi local via HTTPS (TLS 1.3) |
| `:9345` | Metal Doctor | `127.0.0.1` | Monitoramento e recuperação |
| `:11434` | Ollama | `127.0.0.1` | Embeddings / fallback offline |
| `:18789` | OpenClaw Gateway | `127.0.0.1` / `::1` | Heartbeat desativado |

O Wi-Fi Bridge escuta em todas as interfaces IPv4. O acesso pela rede depende do firewall.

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

### Retomar uma sessão

Na raiz do repositório, gere o resumo das quatro fontes com o comando abaixo.

```powershell
python scripts/utils/live_handoff.py
```

Leia `.tmp/LIVE_HANDOFF.md` e confira a data e o workspace de cada fonte.
Se todas falharem, o arquivo anterior permanece no disco.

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

Antes de cada push, execute o gate na raiz do repositório.

```powershell
python scripts/verification/pre_push_gate.py
```

Se o comando falhar, corrija os problemas apontados e repita a verificação antes de enviar os commits.
