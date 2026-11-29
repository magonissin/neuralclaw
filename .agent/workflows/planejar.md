---
name: planejar
description: >
  WORKFLOW SOBERANO DE PLANEJAMENTO ATÔMICO (V264.22-S).
  Gera SPEC Diamante de alto nível com escopo fechado, blast radius e roadmap em chunks.
  Aciona a esteira /ECONOMICO ($0.00) para pesquisa preliminar sem queimar tokens do Antigravity.
version: V264.22-S (Soberania Diamante)
triggers:
  - "/PLANEJAR"
  - "planejar"
  - "spec"
  - "plano de implementacao"
allowed-tools:
  - Read
  - Bash
  - Write
---

# 📐 PLANEJAR — GATE DE ESCOPO & IMPLEMENTAÇÃO SOTA 2027

> **REGRA DE OURO:** Nenhum código é alterado sem SPEC aprovada e medição de Blast Radius.
> Economia de tokens: o raciocínio pesado de busca preliminar é delegado via `/ECONOMICO`.

---

## FASE 0 — PESQUISA PRELIMINAR ECONÔMICA ($0.00)

Se a missão demandar análise de concorrência, benchmarks ou arquitetura de bibliotecas, execute a esteira dual search:

```powershell
python D:\neuralclaw\scripts\tools\modo_economico.py "[DESCRIÇÃO DA MISSÃO]"
```

*Resultado:* O laudo técnico e estratégico é condensado em 1 único turno sem sobrecarregar a janela de contexto.

---

## FASE 1 — ANÁLISE DE BLAST RADIUS

Antes de redigir o plano, mapeie fisicamente:
1. **Arquivos Afetados:** Máximo de 1 a 5 arquivos por chunk para evitar regressão.
2. **Serviços Impactados:** Quais portas (:4000, :4097, :6379, :8787) dependem da alteração.
3. **Dependências:** Novas bibliotecas precisam ser justificadas contra a política *Zero Overengineering*.

---

## FASE 2 — ESTRUTURAÇÃO DA SPEC DIAMANTE

Todo plano gerado deve seguir o esqueleto atômico:

```markdown
# SPEC: [Nome da Funcionalidade / Correção]

## 1. Escopo MVP (1 Frase)
- Declaração objetiva do que será entregue e do que está explicitamente FORA de escopo.

## 2. Blast Radius & Dependências
- Arquivos modificados / criados
- Impacto em rotas, cache ou serviços

## 3. Roadmap Chunk a Chunk (Max 4 Chunks)
- **Chunk 1:** Modificação do backend / serviço com idempotência.
- **Chunk 2:** Modificação de rota / interface / frontend.
- **Chunk 3:** Testes unitários automatizados (pytest).
- **Chunk 4:** Verificação física e saneamento.

## 4. Métricas de Sucesso
- Comando de teste automatizado para validação binária (PASS/FAIL).
```

---

## FASE 3 — SINCRONIZAÇÃO NA DMZ

1. Registre o resumo executivo da missão em `D:\neuralclaw\obsidian\00_WAR_ROOM.md`.
2. Emita o rádio de prontidão:
   ```powershell
   python D:\neuralclaw\scripts\bridge\emit_radio.py "SPEC APROVADA: Pronta para /EXECUTAR"
   ```
3. Avance para a execução cirúrgica chunk-a-chunk com `/EXECUTAR`.
