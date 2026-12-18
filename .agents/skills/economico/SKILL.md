---
name: economico
description: >-
  Executa pesquisa dupla a custo zero ($0.00) usando LiteLLM/NVIDIA NIM (foco técnico)
  e Gemini API (oráculo estratégico) em paralelo. Use para comparar bibliotecas, validar
  viabilidade técnica/mercado ou pesquisar tópicos sem gastar cota do chat principal.
  Não usar para leitura massiva de arquivos/pastas locais (usar o Gemini CLI; fallback: skill ergo-1-0).
---

# ECONOMICO — Dual Search ($0.00)

Dispara simultaneamente o **Motor Técnico** (`127.0.0.1:4000` `Nemotron 3 Ultra 550B` com fallback NVIDIA NIM) e o **Oráculo Estratégico** (`Gemini 3.5 Flash` com fallback `Gemini 2.5 Flash`) para entregar dois laudos em 1 único turno.

## Execução
```powershell
python "D:\neuralclaw\scripts\tools\modo_economico.py" [--dual|--tech|--oracle] "<tema da pesquisa>"
```
- `--dual` (padrão): executa os 2 motores em paralelo.
- `--tech`: apenas análise técnica (`:4000` / NIM).
- `--oracle`: apenas visão estratégica/produto (Gemini).

## Entrega
Ao receber a saída, sintetize as convergências e divergências entre os dois motores em um veredito executivo direto em PT-BR.
