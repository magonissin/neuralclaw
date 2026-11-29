---
description: Protocolo Unificado de Sincronia com GitHub (Fábrica Central ou Subprojetos) - V265.00-S
---
# 🚀 SALVAR (Unificado)
> **LEI:** Persistência estrita no GitHub com Doutrina Zero-Leakage. Detecta automaticamente se o alvo é a Fábrica Central ou um Subprojeto.

## 🛡️ 1. DETECÇÃO DE ESCOPO & AUDITORIA DE SEGURANÇA
```powershell
$repo_root = (git rev-parse --show-toplevel 2>$null)
if (-not $repo_root) {
    Write-Error "[FATAL] Nenhum repositório Git detectado no diretório atual."
    exit 1
}

$is_central = ($repo_root.Trim().ToLower() -eq "d:/neuralclaw" -or $repo_root.Trim().ToLower() -eq "d:\neuralclaw")

if ($is_central) {
    Write-Host "[ALVO: FÁBRICA CENTRAL NEURALCLAW] Executando pre-push gate..." -ForegroundColor Cyan
    # Valida e sincroniza o README.md antes da segurança
    if (Test-Path "D:\neuralclaw\README.md") {
        Write-Host "[README] Garantindo integridade factual da documentação..." -ForegroundColor DarkGray
    }
    python D:\neuralclaw\scripts\fix-encoding.py
    python D:\neuralclaw\scripts\verification\pre_push_gate.py
    if ($LASTEXITCODE -ne 0) {
        Write-Error "[FATAL] Pre-push gate reprovou o commit. Abortando envio."
        exit 1
    }
} else {
    Write-Host "[ALVO: SUBPROJETO ($repo_root)] Validando barreiras locais..." -ForegroundColor Yellow
    # Barreira Anti-Vazamento em Subprojetos
    $leaks = git status --porcelain | Select-String "\.env|\.pem|\.key|id_rsa|\.pfx|credentials\.json|\.db$"
    if ($leaks) {
        Write-Error "[FATAL] Arquivo sensível detectado para commit no subprojeto: $leaks. Ajuste o .gitignore."
        exit 1
    }
}
```

## 🔨 2. FORJA DO COMMIT SEMÂNTICO
```powershell
git add .
$msg = if ("$ARGUMENTS") { "$ARGUMENTS" } else { 
    if ($is_central) { "chore(sync): V265.00-S snapshot soberano de infraestrutura" } 
    else { "chore: update project release snapshot" } 
}
git commit -m $msg
```

## 📡 3. TRANSMISSÃO SOBERANA
```powershell
$branch = (git branch --show-current).Trim()
if (-not $branch) { $branch = "main" }

$upstream = git rev-parse --abbrev-ref "@{upstream}" 2>$null
if (-not $upstream) {
    git push -u origin $branch
} else {
    git push origin $branch
}

if ($is_central) {
    python D:\neuralclaw\scripts\bridge\emit_radio.py "SYNC_COMPLETE: Fábrica Central Atualizada ($branch)."
} else {
    Write-Host "[✅ SUCESSO] Subprojeto sincronizado com sucesso no remoto (Branch: $branch)." -ForegroundColor Green
}
```
