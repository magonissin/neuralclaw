---
name: purga
description: >-
  Higieniza resíduos transitórios (.tmp/, __pycache__, *.pyc, Thumbs.db, .DS_Store)
  com pré-visualização obrigatória (-WhatIf) e whitelist estrita. Use quando o usuário
  pedir /purga ou limpeza de arquivos temporários e cache no repositório.
---

# PURGA — Higienização Segura com Whitelist

> **Lei de Ouro:** Em caso de dúvida, não delete. Nunca apague fora da lista abaixo e sempre rode `-WhatIf` primeiro.

## 1. Whitelist Inviolável (NUNCA TOCAR)
`.agent/`, `.agents/`, `archive/`, `arsenal_skills/`, `scripts/`, `docs/`, `memory/`, `security/`, `chroma_db/`, `obsidian/`, `.git/`, e extensões `*.md, *.py, *.ts, *.tsx, *.json, *.yaml, *.toml, *.lock, *.env*, *.pem, *.db`.

## 2. Pré-Visualização Obrigatória (`-WhatIf`)
```powershell
if (Test-Path "D:\neuralclaw\.tmp") {
    Get-ChildItem "D:\neuralclaw\.tmp" -Recurse | Remove-Item -Recurse -Force -WhatIf
}
Get-ChildItem "D:\neuralclaw" -Filter "*.pyc" -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\\.git\\" } | Remove-Item -Force -WhatIf
Get-ChildItem "D:\neuralclaw" -Filter "__pycache__" -Recurse -Directory -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\\.git\\" } | Remove-Item -Recurse -Force -WhatIf
Get-ChildItem "D:\neuralclaw" -Include "Thumbs.db",".DS_Store" -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\\.tmp\\|\\\.git\\" } | Remove-Item -Force -WhatIf
```

## 3. Execução & Rádio
Somente após validar o output do `-WhatIf` (e com confirmação do usuário para qualquer item fora de `.tmp/`), execute os mesmos comandos sem `-WhatIf` e emita:
```powershell
python "D:\neuralclaw\scripts\bridge\emit_radio.py" "[PURGA] Sistema limpo. Soberania mantida."
```
