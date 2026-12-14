---
name: codex-both
description: >-
  Orquestra as duas contas do Codex via codex_bridge.py (Conta 1 padrão e
  Conta 2 com --home D:\.codex-pessoal) em modo paralelo (Frente A + Frente B)
  ou sequencial (Construtor + Carrasco/Revisor).
---

# CODEX-BOTH — Orquestração Dual (Conta 1 + Conta 2)

Bridge único: `C:\Users\vinic\AppData\Local\Programs\Python\Python313\python.exe "D:\neuralclaw\scripts\core\services\codex_bridge.py"`
- **Conta 1:** sem `--home` (perfil padrão).
- **Conta 2:** `--home D:\.codex-pessoal`.
- Sempre passar `--cwd <caminho>` e `--json` em cada chamada.

## 1. Modo Paralelo (`/codex-both paralelo`)
1. Dividir a missão em **2 frentes com arquivos exclusivos** e critério de aceite por frente.
2. Se ambas editarem (`--write`), criar uma `git worktree` própria para cada conta a partir do mesmo commit e passar `--cwd <worktree>` explícito para cada uma.
3. Usar `-` como `conversation_id` nas chamadas paralelas para evitar escrita concorrente em `.tmp/codex_threads.json`.
4. Ao concluir as duas frentes, integrar e rodar os testes do conjunto.

## 2. Modo Construtor + Carrasco (`/codex-both revisar`)
1. **Conta 1 (Construtor):** executa com `--write` na worktree alvo (`--cwd <worktree>`) e pausa ao terminar.
2. **Conta 2 (Carrasco/Revisor):** roda na **mesma worktree** sem `--write` (`read_only`, `--home D:\.codex-pessoal`), incluindo arquivos novos, e devolve **`APROVADO`** ou **`CORRIGIR`** (arquivo, falha e critério violado).
3. Se **`CORRIGIR`**: permitir **no máximo 1 rodada** de correção pela Conta 1 + nova leitura pela Conta 2. Se persistir, reportar o bloqueio.
4. Para manter contexto separado nesse modo, usar IDs distintos (`<cid>-c1` e `<cid>-c2`).

## 3. Fail-Fast
Em falha de autenticação ou timeout, interromper a frente afetada imediatamente e reportar o último estado confirmado.
