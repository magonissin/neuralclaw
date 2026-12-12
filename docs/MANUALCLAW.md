# MANUALCLAW — Guia Rápido de Uso & Sinergia

> **Regra 80/20:** comece pelo degrau mais barato. Filtre texto e fatos antes de chamar o Codex.

## 1. Escada de Decisão (Quando usar o quê)

| Degrau | Recurso | Melhor para | Custo / Limite |
| :--- | :--- | :--- | :--- |
| **1** | **Antigravity (direto)** | Bug fix, ajuste em ≤ 3 arquivos, testes, dúvida direta. | Mais rápido |
| **2** | **`/economico`** | Brainstorm rápido e trade-offs de produto/técnica. | **$0** · *Sem busca web ao vivo* |
| **3** | **`deepwiki`** | Fatos reais de repositórios públicos no GitHub (`owner/repo`). | **$0** · Só repos públicos |
| **4** | **`ergo-1-0`** | Ler/resumir logs enormes, docs longos ou diffs extensos (1M ctx). | **$0** · Só texto · Sem segredos |
| **5** | **`codex-bridge`** | 1 revisão rápida do Codex, `--health`, ou OAuth 1-clique (`Codex Login` no Desktop). | Sob pedido · `read_only` padrão |
| **6** | **`codex-council`** | Missões médias/grandes (1 thread / 2 turnos: `Architect [medium] → Packer [low]`). | Prompt cached · `read_only` |
| **7** | **`/blitzkrieg`** | Missões grandes em paralelo (Antigravity + Codex `--write`, `--allow`, staging e revisão cruzada). | Máx. 4 agentes (2 testados) |

## 2. Regra de Ouro da Sinergia
1. **Filtrar barato:** use `ergo-1-0` (logs/docs) ou `deepwiki` (repos externos) ou `/economico` (opinião $0) para reduzir tudo a poucos pontos.
2. **Planejar/Revisar:** passe só o resumo para `codex-council` (CONSELHO ou AVONTADE) ou `codex-bridge` (1 turno).
3. **Executar e validar:** o Antigravity implementa, roda `pytest` direcionado e só aciona o Codex de novo se você pedir revisão final.

## 3. Prompts Prontos (Linguagem Natural)

### `/economico` (brainstorm / segunda opinião $0)
1. *"Use `/economico` para comparar prós e contras de guardar esse histórico em SQLite ou Redis no nosso caso."*
2. *"Rode `/economico` e me dê 3 riscos reais antes de eu decidir se vale criar essa automação."*
3. *"Com `/economico`, avalie se essa ideia tem retorno prático ou se é complicação desnecessária."*

### `deepwiki` (entender repositório público sem clonar)
1. *"Veja no `deepwiki` como o repositório `pydantic/pydantic-ai` estrutura retries e me explique em 5 linhas."*
2. *"Consulte o `deepwiki` em `fastapi/fastapi` e confirme qual é o jeito recomendado de desligar tarefas em background."*
3. *"Compare no `deepwiki` `openai/codex` com `anomalyco/opencode` sobre como ambos isolam contexto de agentes."*

### `ergo-1-0` (mastigar arquivo ou log grande a $0)
1. *"Use `ergo-1-0` para ler esse log gigante e me listar só os 3 erros principais com o horário de cada um."*
2. *"Passe esse documento enorme pelo `ergo-1-0` e resuma apenas o que muda na nossa rotina em 5 tópicos."*
3. *"Peça ao `ergo-1-0` para ler esse arquivo longo e apontar onde existem trechos duplicados ou confusos."*

### `codex-bridge` (1 revisão rápida ou thread contínua do Codex)
1. *"Peça ao Codex pelo `codex-bridge`, só em leitura, para revisar o que acabamos de mudar e dizer se vê algum bug."*
2. *"Continue na mesma conversa do Codex (`codex-bridge`) e pergunte se esses testes novos cobrem os casos de falha."*
3. *"Mande o Codex (`codex-bridge`, só leitura) dar uma segunda opinião rápida se essa função ficou simples ou confusa."*

### `codex-council` — CONSELHO & AVONTADE (missões maiores)
1. *"Conselho: queremos adicionar suporte a múltiplos perfis no projeto sem quebrar o que já funciona. Me mostre o plano antes de mexer."*
2. *"AVONTADE (sessão perfil-v2): implemente essa mudança no módulo X com testes e só me pare se travar ou antes de salvar no Git."*
3. *"Conselho com `deepwiki`: veja como `owner/repo` resolve filas assíncronas e feche os passos para aplicarmos aqui."*

### Sinergia Combinada (juntando motores sem desperdício)
1. *"Use `ergo-1-0` para resumir esse log de erro em 5 linhas e leve esse resumo ao Conselho para planejar a correção."*
2. *"Pesquise o padrão certo no `deepwiki` do repo X, faça a mudança aqui no projeto e peça uma revisão final rápida ao `codex-bridge`."*
3. *"Rode `/economico` para levantar 2 caminhos; depois use o `AVONTADE` para executar o melhor caminho e só me chame no fim."*
