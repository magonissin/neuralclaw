# 🛠️ TOOLS.md — MANIFESTO DE FERRAMENTAS FÍSICAS DO NEURALCLAW (V263.30-S)
> **Autoridade:** Antigravity Sovereign Runtime | **Doutrina:** Absolute Lean & Titanium

Este manifesto documenta o inventário físico de ferramentas nativas e executáveis disponíveis para o DRAGON e todos os agentes especialistas da malha.

---

## 1. Ferramentas Nativas da IDE Antigravity (Soberanas)

| Ferramenta | Parâmetros Principais | Função e Limites |
| :--- | :--- | :--- |
| `read_file` | `Path`, `StartLine`, `EndLine`, `ByteOffset` | Leitura atômica de arquivos no disco (máximo 800 linhas por chamada). |
| `edit_file` | `Path`, `Target`, `Replacement` | Edição cirúrgica de bloco contíguo existente. Target deve bater 100% caractere por caractere. |
| `write_file` | `Path`, `Content`, `Overwrite`, `Append` | Criação ou sobrescrita atômica de arquivos. Cria pastas-pai automaticamente. |
| `run_command` | `CommandLine`, `WaitMsBeforeAsync`, `toolSummary` | Execução de comandos no shell Windows (PowerShell/CMD). Timeout explícito. |
| `search_web` | `query`, `domain` | Pesquisa externa na web para inteligência de domínio e documentação oficial. |
| `invoke_subagent`| `TypeName`, `Role`, `Prompt`, `Model` | Disparo de subagente secundário com contexto próprio. |
| `manage_subagents`| `Action` (list/kill/kill_all), `ConversationIds` | Gestão do ciclo de vida dos subagentes ativos. |
| `send_message` | `Recipient`, `Message` | Comunicação IPC direta entre agentes em conversas ativas. |
| `manage_task` | `Action` (list/status/kill/send_input), `TaskId` | Gestão de tarefas assíncronas em background. |
| `schedule` | `DurationSeconds` ou `CronExpression`, `Prompt` | Agendamento de timers e cron jobs autônomos. |
| `ask_question` | `questions` | Solicitação de esclarecimento estruturado ao operador. |
| `list_plugin_accounts` | N/A | Listagem de contas e autenticações de plugins conectados. |
| `search_marketplace` | `queries`, `kind`, `limit` | Busca no catálogo de plugins e skills da IDE. |

---

## 2. Ferramentas do Motor NeuralClaw (CLI & Scripts)

| Script / Módulo | Caminho Físico | Responsabilidade |
| :--- | :--- | :--- |
| `AgentAPIWorker` | `scripts/core/agentapi_worker.py` | Despacho headless via `language_server.exe agentapi new-conversation`. |
| `WorktreeManager`| `scripts/core/worktree_manager.py` | Ciclo de vida de Git Worktrees e Staging isolado. |
| `MultiAgentQAGate`| `scripts/verification/multiagent_qa_gate.py`| 5 Portões de qualidade adversarial antes do merge. |
| `MultiAgentOrchestrator`| `scripts/core/multiagent_orchestrator.py` | Semáforo de concorrência ($\le 2$ workers) e jitter de 3s. |
| `AntigravityBridgeTest`| `scripts/tools/test_antigravity_bridge.py` | Smoke test pré-flight de 2s e auto-adaptação a updates. |
| `MemorySweeper` | `scripts/core/memory_sweeper.py` | Condensação de causalidade SQLite e decay de imunidade. |
| `RadioEmitter` | `scripts/bridge/emit_radio.py` | Transmissão de pacotes para o Telegram Radio Bridge (`:9333`). |

---

## 3. Diretrizes de Uso Obrigatórias
1. **Evidence-First:** Nunca presuma que um arquivo existe ou tem certo conteúdo sem chamar `read_file` antes.
2. **Caminhos Absolutos:** Sempre use caminhos absolutos começando por `D:\neuralclaw\...` ou `D:\neuralclaw-worktrees\...`.
3. **Encoding UTF-8:** Todas as mutações em código devem preservar codificação UTF-8 pura (No-BOM).
