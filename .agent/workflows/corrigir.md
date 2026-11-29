---
name: CORRIGIR
description: Diagnóstico de causa-raiz e sutura cirúrgica (V264.00-S).
version: V264.00-S
triggers: ["/CORRIGIR", "corrigir bug", "fix issue", "resolver erro"]
loop: DIAGNOSTICAR -> REPRODUZIR -> SUTURA_ATOMICA -> VALIDAR_FISICO -> GATE_DNA
---

# 🩺 CORRIGIR — Sutura Cirúrgica de Causa-Raiz

> **LEI:** Nunca altere código por tentativa e erro. Diagnostique a causa física exata antes da mutação.

---

## 🔍 FASE 1 — DIAGNÓSTICO DE CAUSA-RAIZ (@debugger)
1. Inspecionar logs reais em `D:\neuralclaw\logs\` ou executar o comando que gerou o erro.
2. Isolar o traceback exato (arquivo, linha, exceção física).
3. Confirmar se não se trata de erro de porta, timeout ou processo órfão no Windows.

## 🧪 FASE 2 — REPRODUÇÃO CONTROLADA
1. Executar teste ou comando mínimo que reproduz a falha no terminal.
2. Se o teste falhar com o mesmo traceback: causa confirmada.

## ⚡ FASE 3 — SUTURA ATÔMICA (@archie)
1. Aplicar a correção mínima necessária no arquivo alvo.
2. Sem adicionar dependências desnecessárias, sem alterar arquivos fora do raio de explosão.
3. Proibido deixar placeholders (`// rest of code...` ou `// TODO`).

## 🛡️ FASE 4 — VALIDAÇÃO FÍSICA (@paul)
1. Re-executar o teste ou comando da Fase 2.
2. Confirmar saída com código 0 e sem novos tracebacks.
3. Se falhar 2x com o mesmo erro: acionar parada obrigatória (Regra dos 2 Strikes).

## 🔒 FASE 5 — GATE DNA
```powershell
python D:\neuralclaw\scripts\fix-encoding.py
```
