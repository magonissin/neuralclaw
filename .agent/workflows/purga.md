---
name: PURGA
description: Purgacao Cirurgica de Lixo Residual V264.10-S. Elimina apenas o que e inequivocamente lixo.
version: V264.10-S
triggers: ["/PURGA", "purga", "limpa lixo", "limpar residuos"]
loop: INVENTARIAR -> CLASSIFICAR -> CONFIRMAR -> PURGAR -> VERIFICAR
---
# 🗑️ PURGA
> **LEI DE OURO:** Em caso de dúvida mínima, NÃO DELETE. Marque como suspeito e reporte ao Comando.
> **INVARIANTE:** Nenhum workflow, skill, script, memória ou schema é tocado sem confirmação explícita.

---

## 🛡️ FASE 1 — WHITELIST (NÃO TOCAR NUNCA)
```
D:\neuralclaw\.agent\          → Workflows e agentes
D:\neuralclaw\arsenal_skills\  → Skills soberanas
D:\neuralclaw\scripts\         → Motores e utilitários
D:\neuralclaw\docs\            → NEURAL-TREE.md e grimório
D:\neuralclaw\memory\          → Memória operacional
D:\neuralclaw\security\        → PathGuard, Nemoclaw, certs
D:\neuralclaw\chroma_db\       → Vector Memory
D:\neuralclaw\obsidian\        → Bus DMZ e War Room
D:\neuralclaw\.git\            → Histórico Git (JAMAIS TOCAR)
```
**Arquivos protegidos por extensão:** `*.md, *.py, *.ts, *.tsx, *.json, *.yaml, *.toml, *.lock, *.env*, *.pem, *.db`

---

## 🎯 FASE 2 — ALVOS LEGÍTIMOS DE PURGA
```powershell
# Resíduos de cache Python
Get-ChildItem "D:\neuralclaw" -Filter "*.pyc" -Recurse -Exclude ".git"
Get-ChildItem "D:\neuralclaw" -Filter "__pycache__" -Recurse -Directory -Exclude ".git"

# Arquivos temporários
Get-ChildItem "D:\neuralclaw\tmp\" -Recurse -ErrorAction SilentlyContinue
Get-ChildItem "D:\neuralclaw" -Include "*.tmp","*.bak","*.swp","*~" -Recurse

# Resíduos de OS
Get-ChildItem "D:\neuralclaw" -Filter "Thumbs.db" -Recurse
Get-ChildItem "D:\neuralclaw" -Filter ".DS_Store" -Recurse
```

---

## 🔪 FASE 3 — EXECUÇÃO (Sempre -WhatIf primeiro)
```powershell
# Pré-visualizar (obrigatório)
Remove-Item "D:\neuralclaw\tmp\*" -Recurse -Force -WhatIf
Get-ChildItem "D:\neuralclaw" -Filter "*.pyc" -Recurse | Remove-Item -Force -WhatIf

# Executar só após validação visual do output do WhatIf
Remove-Item "D:\neuralclaw\tmp\*" -Recurse -Force
Get-ChildItem "D:\neuralclaw" -Filter "*.pyc" -Recurse | Remove-Item -Force
Get-ChildItem "D:\neuralclaw" -Filter "__pycache__" -Recurse -Directory | Remove-Item -Recurse -Force
```

---

## ✅ FASE 4 — VERIFICAÇÃO PÓS-PURGA
```powershell
# Confirmar integridade dos canônicos
Get-ChildItem "D:\neuralclaw\.agent\workflows\" | Measure-Object  # Deve ser 14 workflows
python D:\neuralclaw\scripts\fix-encoding.py
python D:\neuralclaw\scripts\bridge\emit_radio.py "[PURGA] Sistema limpo. Soberania mantida."
```

---

## 🚫 RESTRIÇÕES INVIOLÁVEIS
1. **NUNCA** deletar sem `-WhatIf` primeiro.
2. **NUNCA** deletar fora dos padrões listados na Fase 2.
3. **SEMPRE** aguardar confirmação do Comando para qualquer deleção fora de `tmp/`.
4. **SE_SUSPEITO** → Reportar, não deletar.
