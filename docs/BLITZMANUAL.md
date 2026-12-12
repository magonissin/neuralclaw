# BLITZMANUAL — Manual de Operação em Alto Nível (`/blitzkrieg`)

> **Regra 80/20:** Só use `/blitzkrieg` quando houver **≥ 2 frentes independentes** com arquivos exclusivos. Para 1–3 arquivos acoplados, use Antigravity direto ou `/autonomo`.

---

## 1. Capacidade Real & Limites Sem Gargalos

| Parâmetro | Ponto Ótimo (Sem Gargalo) | Teto Máximo | Por quê |
| :--- | :---: | :---: | :--- |
| **Agentes em paralelo** | **2 a 3 agentes** | **4** *(provisório)* | Acima de 3–4 frentes, a costura final no integrador vira gargalo. *(Validado ao vivo com 2 agentes.)* |
| **Codex `--write` simultâneos** | **1** (ou 2) | **2** | Evita rate-limit na conta ChatGPT Team; complete as demais frentes com subagentes Antigravity (`flash`). |
| **Tarefas por agente** | **2 a 3 itens numerados** | **4** | Mais que isso aumenta risco de erro no turno único e dificulta o debug. |
| **Arquivos por agente** | **1 módulo + 1 arquivo de teste** | **5** | Mantém `--allow` cirúrgico e revisão rápida. |
| **Voltas de debug** | **0 a 1** | **2 (Strike-2)** | Passou de 2 voltas, pare e preserve as branches para análise. |

---

## 2. Molde Oficial da Ordem de Batalha

Copie e preencha os **4 blocos** abaixo:

```text
/blitzkrieg
MISSÃO: <objetivo em 1 linha>
CONTRATOS: <assinaturas exatas, tipos de retorno, exceções, schemas JSON>
ARQUIVOS COMPARTILHADOS (só integrador): <__init__.py, configs, docs>

AGENTE A (Antigravity):
  Arquivos: <lista exclusiva A>
  1 - <implementar X conforme contrato>
  2 - <testes da Tríade (happy, edge, failure) usando tmp_path>

AGENTE B (Codex --write):
  Arquivos: <lista exclusiva B>
  1 - <implementar Y conforme contrato>
  2 - <testes da Tríade (happy, edge, failure) usando tmp_path>

INTEGRADOR: <como unir A + B na cola final + critério de pronto>
```

---

## 3. Regras de Ouro (Zero Erros & Zero Retrabalho)

1. **Contratos congelados antes:** defina assinaturas e formatos de erro no bloco `CONTRATOS`. Se B depende de algo que A vai criar, faça a interface antes em série — nunca paralelize dependência.
2. **Arquivos 100% disjuntos:** nenhum arquivo pode aparecer em dois agentes. Todo arquivo compartilhado (`__init__.py`, `NEURAL-TREE.md`, `configs`) fica **só com o integrador**.
3. **Trava física `--allow`:** cada branch é validada com `verify_gate.py --allow <arquivos> --pytest-target <teste>`. Se o agente tocar fora da lista, o portão bloqueia.
4. **Testes limpos:** exija sempre `tmp_path` ou `tempfile.TemporaryDirectory()`. Criar arquivo fora de `.tmp/` dispara violação no `--allow`.
5. **Só o integrador commita:** o sandbox do Codex bloqueia escrita no `.git` de worktrees; os agentes só escrevem e testam.
6. **Quem constrói não revisa:** Antigravity revisa Codex e Codex revisa Antigravity (`--codex-review`).
7. **Política A na `main`:** baixo risco com `PASS + APPROVE` une automático (`--no-ff`); alto risco (`auth`, segredos, deleção, CI, dependência nova) para na `staging` verde esperando 1 `"go"`. *Nunca faz `git push` sem sua ordem.*
8. **Fechamento:** após unir na `main`, finalize com **`/selar`** e **`/salvar`**.

---

## 4. Para Agentes Externos (Protocolo em 2 Passos)

> **Contexto obrigatório:** consulte `docs/NEURAL-TREE.md` e `AGENTS.md` (Windows/PowerShell 5.1, UTF-8 sem BOM, `pytest`).

1. **Passo 1 (`/plan`):** envie `Objetivo` + `Frentes desejadas` + `Critério de Pronto` pedindo `/plan` com `/blitzkrieg` (sem editar código ainda).
2. **Passo 2 (`Execução`):** valide a Ordem de Batalha retornada e responda **`go`** (ou envie a Ordem de Batalha ajustada).
