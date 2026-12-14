---
name: handoff
description: >-
  Passa ou recebe contexto, planos e tarefas entre o Antigravity e o Codex CLI
  usando o arquivo compartilhado D:\neuralclaw\.tmp\handoff.md.
---

# HANDOFF — Ponte Rápida Antigravity ↔ Codex CLI

Arquivo único de troca: `D:\neuralclaw\.tmp\handoff.md`

## 1. Enviar Handoff (`/handoff`)
Quando o usuário pedir para passar a tarefa/contexto para o outro agente, escreva `D:\neuralclaw\.tmp\handoff.md` (UTF-8) com exatamente estes 4 blocos:

```markdown
# Handoff
- **Origem:** <Antigravity | Codex CLI>
- **Data/Hora:** <YYYY-MM-DD HH:MM>

## Objetivo
<1-2 linhas do que precisa ser feito>

## Estado Atual & Arquivos
- <arquivo ou o que já foi feito/validado>

## Próximo Passo
<ordem exata do que o próximo agente deve fazer>
```

## 2. Receber Handoff (`/handoff ler`)
Quando o usuário pedir para ler o handoff:
1. Leia `D:\neuralclaw\.tmp\handoff.md`.
2. Confirme em 2 linhas o objetivo e execute (ou peça `"go"` se for plano) o **Próximo Passo**.
