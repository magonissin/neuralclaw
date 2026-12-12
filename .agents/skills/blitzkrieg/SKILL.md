---
name: blitzkrieg
description: >-
  Manual de operação paralela Blitzkrieg: divide missões grandes em frentes
  numeradas e exclusivas entre Antigravity e Codex, compila em staging, revisa
  cruzado, encaixa e testa antes de unir na main. Use quando o usuário pedir
  /blitzkrieg, "Blitzkrieg:" ou entrega paralela coordenada de missão grande.
---

# BLITZKRIEG — Manual de Missões Grandes em Paralelo

Camada tática sobre o `/autonomo`. Motores disponíveis: **Antigravity (Comandante/Integrador)**, **Subagentes Antigravity** (construtores), **Codex Council** (plano), **Codex Bridge `--write`** (construtor ou auditor), **Ergo / DeepWiki / Economico** (apoio read-only).

## 1. Ciclo Obrigatório
`RECON → PLANO → DELEGAR → COMPILAR → REVISAR → ENCAIXAR → TESTAR → DEBUG (máx. 2) → MERGE (Política A)`

1. **Recon:** `ergo-1-0`, `deepwiki` ou `codex-bridge` (read-only) mapeiam o terreno.
2. **Plano:** `codex_council.py` (opcional se ≥ 4 arquivos) divide em frentes com **arquivos exclusivos**. Contratos (assinaturas, schemas) vão como **texto** no briefing; se a costura for complexa, faça a interface em série antes de paralelizar.
3. **Delegar:** crie 1 worktree por agente (`WorktreeManager.create_worktree("blitz-wt-a", "blitz-a")`) e dispare em paralelo (teto provisório: **4 agentes**; validado ao vivo com 2).
4. **Compilar:** rode `verify_gate.py --allow ...` em cada worktree, faça `git add && git commit` (só o integrador commita) e una via `WorktreeManager.stage_branches(branches, auto_merge=False, preserve_on_fail=True)`.
5. **Revisar + Encaixar:** crie `create_worktree("blitz-wt-final", "blitz-final", base_ref=<staging_branch>)`, escreva a cola/arquivos compartilhados/testes de integração e rode `verify_gate.py --codex-review --json`.
6. **Testar + Debug:** se falhar, delegue de volta **só o agente culpado** com o log do erro (máx. **2 voltas**).
7. **Merge:** `main` limpa → merge `--no-ff` (Política A) e `--clear` nos IDs do Codex.

## 2. Formato da Ordem de Batalha
```text
MISSÃO: <objetivo em 1 linha> | CRITÉRIO DE PRONTO: <testes + verify_gate>
CONTRATOS: <assinaturas, tipos, schemas>
ARQUIVOS COMPARTILHADOS (só integrador): <__init__.py, configs, docs>

AGENTE A [Subagente AG | blitz-wt-a | blitz-a]
  Arquivos exclusivos: <lista>
  1 - <tarefa 1>
  2 - <tarefa 2 + testes unitários>

AGENTE B [Codex --write | blitz-wt-b | blitz-b]
  Arquivos exclusivos: <lista>
  1 - <tarefa 1>
  2 - <tarefa 2 + testes unitários>
```

## 3. Prompt Autocontido por Agente
Subagentes não veem uns aos outros. Todo prompt deve conter:
1. Caminho absoluto da worktree (`D:\neuralclaw-worktrees\blitz-wt-x`) e proibição de editar `D:\neuralclaw`.
2. Lista exata de arquivos exclusivos.
3. Contratos congelados e tarefas numeradas.
4. Ordem explícita: **"NÃO faça git commit"** + comando `verify_gate.py --cwd "<wt>" --allow <arquivos> --pytest-target <teste> --json`.

**Comando do construtor Codex (validado ao vivo):**
```powershell
python "D:\neuralclaw\scripts\core\services\codex_bridge.py" "blitz-<missao>-b" "<prompt>" --write --cwd "D:\neuralclaw-worktrees\blitz-wt-b" --effort medium --timeout 600 --json
```

## 4. Regras de Ferro
- **Só o integrador commita** (sandbox do Codex bloqueia escrita no `.git` de worktrees).
- **Quem constrói não revisa:** Antigravity revisa Codex e Codex revisa Antigravity.
- **Arquivos compartilhados** (`__init__.py`, `NEURAL-TREE.md`, configs) pertencem só ao integrador.
