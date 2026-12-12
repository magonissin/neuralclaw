# MANUALCLAW — Guia Rápido de Uso & Sinergia

> **Regra 80/20:** comece pelo degrau mais barato. Filtre texto e fatos antes de chamar o Codex.

## 1. Escada de Decisão (Quando usar o quê)

| Degrau | Recurso | Melhor para | Custo / Limite |
| :--- | :--- | :--- | :--- |
| **1** | **Antigravity (direto)** | Bug fix, ajuste em ≤ 3 arquivos, testes, dúvida direta. | Mais rápido |
| **2** | **`/economico`** | Brainstorm rápido e trade-offs de produto/técnica. | **$0** · *Sem busca web ao vivo* |
| **3** | **`deepwiki`** | Fatos reais de repositórios públicos no GitHub (`owner/repo`). | **$0** · Só repos públicos |
| **4** | **`ergo-1-0`** | Ler/resumir logs enormes, docs longos ou diffs extensos (1M ctx). | **$0** · Só texto · Sem segredos |
| **5** | **`codex-bridge`** | 1 revisão rápida do Codex, `--health`, ou OAuth 1-clique (`Codex Login` no Desktop). | Sob pedido · `read_only` padrão |
| **6** | **`codex-council`** | Planejar missões médias/grandes (1 thread / 2 turnos: `Architect → Packer`). | Prompt cached · `read_only` |
| **7** | **`/autonomo`** | Executar 1 ou mais frentes em worktrees isoladas + `verify_gate.py --codex-review`. | Política A · zero toque na `main` |
| **8** | **`/blitzkrieg`** | Missões grandes em paralelo (Antigravity + Codex `--write`) com Ordem de Batalha. Veja `docs/BLITZMANUAL.md`. | Ótimo: 2–3 agentes (máx. 1–2 Codex; teto 4) |

## 2. Regras de Ouro (Uso Eficiente)
1. **Filtrar barato:** use `ergo-1-0` (logs/docs), `deepwiki` (repos externos) ou `/economico` ($0) para reduzir tudo a poucos pontos antes de acionar o Codex.
2. **Roteador automático do Codex:** sem `--model`/`--effort`, o sistema escolhe sozinho: leve (`gpt-6.2-astra / low`), padrão (`default / medium`) e alto risco/diff grande (`default / high`). Passou `--model` ou `--effort` na mão? O seu override vence.
3. **Paralelismo seguro (`/autonomo` & `/blitzkrieg`):**
   - Cada agente trabalha na sua worktree com **arquivos exclusivos** (travados por `verify_gate.py --allow`).
   - **Só o integrador commita**; arquivos compartilhados (`__init__.py`, docs, configs) ficam só com o integrador.
   - **Quem constrói não revisa:** Antigravity revisa Codex e Codex revisa Antigravity.
   - **Política A na `main`:** baixo risco com `PASS + APPROVE` une automático (`--no-ff`); alto risco (`auth`, segredos, deleção, CI, dependência nova) para na `staging` verde esperando 1 `"go"`. *Nunca faz `git push` sem sua ordem.*
4. **Saúde, Login & Fechamento:**
   - Use **`/pulso`** para checar os sockets locais; se o Codex retornar `auth_expired=true`, dê duplo-clique em **`Codex Login`** no Desktop.
   - Use **`/goal`** (comando nativo do Antigravity) para missões longas até concluir, e finalize com **`/selar`** (snapshot/handoff) e **`/salvar`** (portões + commit + `git push`).

## 3. Prompts Prontos (Linguagem Natural)

### `/economico` · `deepwiki` · `ergo-1-0` (apoio $0)
1. *"Use `/economico` para comparar prós e contras de guardar esse histórico em SQLite ou Redis no nosso caso."*
2. *"Veja no `deepwiki` como `fastapi/fastapi` desliga tarefas em background e me explique em 5 linhas."*
3. *"Use `ergo-1-0` para ler esse log gigante e listar só os 3 erros principais com o horário de cada um."*

### `codex-bridge` & `codex-council` (revisão e plano)
1. *"Peça ao Codex pelo `codex-bridge` para revisar o último `git diff` procurando só bugs P0/P1."*
2. *"Conselho: queremos adicionar suporte a múltiplos perfis sem quebrar o que já funciona. Mostre o plano antes de mexer."*

### `/autonomo` & `/blitzkrieg` (execução paralela até o fim)
1. *"`/autonomo`: adicione limite de taxa em `scripts/tools/ergo_client.py` com testes da Tríade. Siga a Política A."*
2. *"`/blitzkrieg`: AGENTE A (Antigravity) cria `scripts/tools/mod_a.py` + `tests/test_mod_a.py`; AGENTE B (Codex) cria `scripts/tools/mod_b.py` + `tests/test_mod_b.py`. No fim, faça a cola, rode `verify_gate --codex-review` e una na `main`."*
3. *"`/goal` com `/blitzkrieg`: execute as 3 frentes independentes da lista X em paralelo, valide na staging e só me chame se travar ou tocar alto risco."*

## 4. Protocolo Para Agentes Externos (2 Passos)

> **Contexto físico obrigatório:** consulte `docs/NEURAL-TREE.md` (caminhos reais) e `AGENTS.md` (Windows/PowerShell 5.1, UTF-8 sem BOM, `pytest`) antes de propor arquivos ou comandos.

1. **Passo 1 — Pedir `/plan` (sempre antes de editar):**
   - Informe: **Objetivo**, **Modo** (`/autonomo` para 1–3 frentes no Antigravity; `/blitzkrieg` para missão grande dividindo Antigravity + Codex `--write`), **Frentes / Arquivos exclusivos** (ou peça divisão disjunta) e **Critério de Pronto** (`pytest` + `verify_gate`).
2. **Passo 2 — Ordem de Execução:**
   - Após validar o plano retornado, envie **`go`** (ou a **Ordem de Batalha numerada**: `AGENTE A: 1, 2...` / `AGENTE B: 1, 2...`).
3. **Travas & Retorno:**
   - Nunca peça edição direta na `main` nem `git push` automático.
   - O metal retorna **`PASS + merge --no-ff` na `main`** (baixo risco) ou **`staging/<id>` verde aguardando `"go"`** (alto risco).
