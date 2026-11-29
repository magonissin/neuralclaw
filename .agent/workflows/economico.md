---
name: ECONOMICO
description: Modo Econômico de Zero Taxa de Contexto com Dual Search (OpenCode :4000 + Gemini CLI em paralelo). Pesquisa factual ou código sem queimar a cota da conta do Antigravity.
version: V2.0.0 (Dual Engine Soberano)
triggers: ["/ECONOMICO", "modo economico", "busca dupla", "dual search"]
loop: DUAL_DISPATCH (OpenCode + Gemini) -> SYNC_PARALLEL -> ENTREGA_LIMPA
---
# 💰 /ECONOMICO — Modo Econômico Dual Search

> **DOUTRINA:** O Antigravity age como maestro enxuto: dispara simultaneamente o **OpenCode** (foco técnico/código via `:4000`) e o **Gemini CLI** (foco estratégico/oráculo via SDK externo), sem queimar cota de tokens do chat.

## ⚡ 1. EXECUÇÃO DETERMINÍSTICA
```powershell
python "D:\neuralclaw\scripts\tools\modo_economico.py" "$ARGUMENTS"
```

## 🟢 2. ARQUITETURA DUAL
1. **Worker 1 (OpenCode / LiteLLM :4000):** Analisa viabilidade técnica, código, dependências e esforço de desenvolvimento.
2. **Worker 2 (Gemini CLI):** Validação factual, oportunidades de negócio e decisão de produto.
3. **Consolidação no Antigravity:** O Antigravity recebe os dois laudos prontos em 1 único turno, organiza as divergências e entrega o veredito ao usuário.
