---
description: >
---

# [TRIGGER]
O comando `/EXECUTAR` ou intenção diretiva de codificar/implementar um plano tático aprovado previamente.

# [AGENTS]
- `@build`: O cirurgião de código. Codifica as tarefas atà´micas uma a uma no disco, escrevendo arquivos e testes, e atualiza o Roadmap progressivamente.
- `@reviewer`: O carrasco adversarial. Faz a auditoria implacável do diff buscando débitos técnicos, vãos de segurança ou excesso de escopo antes de selar a missão.

# [PHASE 1 - ROADMAP INGESTION]
1. O `@build` deve engajar localizando a fonte da verdade no diretório mestre do HUD (ex: `D:\neuralclaw\docs\` ou no `/brain` do cliente).
2. Puxa para o contexto a `SPEC.md` (para lembrar as restriçàµes da arquitetura) e o `ROADMAP.md` (a fila de execução deixada pelo `@architect`).
3. Làª a primeira tarefa pendente `[ ]` e estabelece internamente o plano do Surgical Strike **restrito apenas a ela**.

# [PHASE 2 - SURGICAL STRIKE]
Ataque fà­sico e atà´mico Ã  base de código fonte:
1. **Isolamento de Mutex:** O `@build` deve modificar estritamente UM arquivo por vez (ou em bloco atà´mico coerente de no máximo 2-3 arquivos atrelados).
2. O ciclo TDD (se ordenado) deve ser honrado, gerando o teste antes da implementação real.
3. Fecha rapidamente a operação de I/O em disco para liberar *locks* e permitir que o compilador/Watcher atue.
4. **Zero Overengineering:** Qualquer desvio que encareça recursos além da SPEC barra o processo, exigindo que o agente congele e solicite ordens do Comando.

# [PHASE 3 - HUD UPDATE]
**[A Atualização Visual Passiva]**
Imediatamente após uma fatiada atà´mica de código estar compilável e salva, o `@build` é TERMINANTEMENTE obrigado a gerar reflexo no monitor de telemetria do Comandante:
1. Usa ferramentas de I/O de disco nativas (`write_file` ou `replace_file_content`) contra o arquivo raiz do `ROADMAP.md`.
2. **Checklist Viva:** Marca a caixa de pendàªncia para conclusão com X: de `[ ]` para `[x]`.
3. **Teia de Código (Wikilinks OBRIGATÓRIOS):** Ao lado da tarefa concluà­da, anexa um `[[Wikilink]]` exato do(s) arquivo(s) de código que implementou a solução. Com a extensão real.
   - *Exemplo:* `- [x] Implementar rota de Auth -> Forjado em [[auth_router.ts]] e [[auth_router.test.ts]]`
4. A gravação deste arquivo disparará o Obsidian File Watcher, fazendo o node de código nascer instantaneamente no Graph View de Guerra do Comandante.

# [HAND-OFF]
Após os checks do Roadmap previstos para a iteração (ou todos) serem completados e validados, o `@reviewer` checa os `diffs`. A missão então emite um sinal conclusivo ao chat, sempre exibindo o link URI raiz do ROADMAP para auditoria final do Comando pelo visor 2D.

**Output Obrigatório no Chat:**
Resumo ciràºrgico devolvendo o link do HUD e confirmando as URIs atualizadas.

Exemplo de formato:
```text
[… OK] Missão de Código Selada pelas Mãos de @build.
Arquivo(s) escrito(s) e HUD Passivo interconectado.

Verifique no Visor de Guerra o nascimento da Teia (Graph View):
- [ROADMAP.md](obsidian://open?vault=docs&file=ROADMAP.md)

Comandante, revisar diff ou dou "git commit"? GO.
```

- Executar python scripts/review/canvas_health_group.py

- Executar `python scripts/review/canvas_health_group.py`

- Executar `python scripts/review/canvas_health_group.py`


## 🛡️ SANITIZACAO DE DNA (OBRIGATORIO)
`python D:\neuralclaw\scripts\fix-encoding.py`