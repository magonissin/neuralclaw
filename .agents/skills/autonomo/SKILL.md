---
name: autonomo
description: >-
  Executa missões autônomas com paralelismo seguro em git worktrees isoladas,
  portão determinístico único e auditoria cross-model via Codex antes de unir na
  main (Política A). Use quando o usuário pedir /autonomo ou desenvolvimento
  autônomo em paralelo sem revisão manual a cada passo.
---

# AUTONOMO — Fábrica Paralela com Cross-Model Gate (Política A)

Zero novo orquestrador Python: usa `WorktreeManager` + subagentes nativos do Antigravity + `verify_gate.py` + `codex_worker`. Pode ser combinado com `/goal` (missões longas) e `/teamwork`.

## Fase 1 — Classificar & Isolar
- Use nomes de branch e worktree exclusivos por missão. Em colisão, pare e preserve o trabalho anterior.
- **Tarefa acoplada ou ≤ 3 arquivos:** crie 1 worktree (`WorktreeManager.create_worktree`) e execute direto.
- **≥ 2 frentes com arquivos disjuntos:** opcionalmente rode `codex_council.py` (se ≥ 4 arquivos/contrato) para dividir `target_files` sem colisão e crie 1 worktree por frente em `D:\neuralclaw-worktrees\`.

## Fase 2 — Execução Paralela (Strike-2)
- Dispare subagentes `self` em paralelo (`Workspace="inherit"`), cada um confinado ao caminho absoluto da sua worktree.
- Cada subagente implementa, roda o portão local com teste direcionado e entrega o diff sem commit. Só o integrador revisa, adiciona os arquivos autorizados explicitamente e faz o commit na branch de cada frente.
  ```powershell
  python "D:\neuralclaw\scripts\verification\verify_gate.py" --cwd "<worktree_dir>" --pytest-target "<tests/test_alvo.py>" --json
  ```

## Fase 3 — Staging + Cross-Model Gate
- Confirme que todas as frentes estão commitadas e limpas antes de remover worktrees (`delete_branch=False`). Integre na staging sem tocar na `main`:
  - `WorktreeManager.stage_branches(branches, auto_merge=False, preserve_on_fail=True, test_cmd=[sys.executable, r"D:\neuralclaw\scripts\verification\verify_gate.py", "--codex-review", "--json"])`
- Se o Codex retornar `REJECT`, faça **no máximo 1 rodada de correção** na staging. Se falhar novamente, pare e preserve as branches intactas.

## Fase 4 — Política A (Merge por Risco na `main`)
- **Baixo risco** + `verify_gate.py --codex-review` = `PASS + APPROVE` + `main` limpa: faça merge `--no-ff` do commit de staging efetivamente revisado na `main`. Limpe apenas as worktrees limpas e branches integradas da missão. Nunca rode `git push` sem autorização explícita.
- **Alto risco** (`auth`, segredos, deleção crítica, CI/CD, dependência nova, `codex_bridge.py`, `worktree_manager.py`): **sempre** pare na branch `staging/<id>` verde e apresente resumo de 5 linhas aguardando `"go"`.
