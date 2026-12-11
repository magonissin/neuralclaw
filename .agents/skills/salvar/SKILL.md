---
name: salvar
description: >-
  Executa os portões pré-push de segurança (pre_push_gate.py e fix-encoding.py),
  inspeciona git status, cria commit semântico e envia para o remoto no GitHub.
  Use quando o usuário pedir /salvar ou para publicar alterações com segurança.
---

# SALVAR — Gate Zero-Leakage & Push GitHub

## 1. Gate de Segurança & Inspeção (1 Sessão Única)
Execute primeiro a validação e liste os arquivos pendentes (**não use `git add .` cego** se houver arquivos não revisados):
```powershell
$repo_root = (git rev-parse --show-toplevel 2>$null)
if (-not $repo_root) { Write-Error "[FATAL] Nenhum repositório Git detectado."; exit 1 }
$is_central = ($repo_root.Trim().ToLower() -in @("d:/neuralclaw", "d:\neuralclaw"))

if ($is_central) {
    python "D:\neuralclaw\scripts\fix-encoding.py"
    python "D:\neuralclaw\scripts\verification\pre_push_gate.py"
    if ($LASTEXITCODE -ne 0) { Write-Error "[FATAL] Pre-push gate reprovou. Abortando."; exit 1 }
} else {
    $leaks = git status --porcelain | Select-String "\.env|\.pem|\.key|id_rsa|\.pfx|credentials\.json|\.db$"
    if ($leaks) { Write-Error "[FATAL] Arquivo sensível detectado: $leaks"; exit 1 }
}
git status --short
```

## 2. Stage Explícito, Commit & Push
Após confirmar os arquivos desejados:
```powershell
git add <arquivos_revisados>
git commit -m "<mensagem_semantica>"
$branch = (git branch --show-current).Trim(); if (-not $branch) { $branch = "main" }
$upstream = git rev-parse --abbrev-ref "@{upstream}" 2>$null
if (-not $upstream) { git push -u origin $branch } else { git push origin $branch }
if ((git rev-parse --show-toplevel).Trim().ToLower() -in @("d:/neuralclaw", "d:\neuralclaw")) {
    python "D:\neuralclaw\scripts\bridge\emit_radio.py" "SYNC_COMPLETE: Fábrica Central Atualizada ($branch)."
}
```
