---
name: SELAR
description: Protocolo Unificado de Imortalidade Contextual V265.00-S (Fábrica Central ou Subprojetos).
version: V265.00-S
triggers: ["SELAR", "HANDOFF", "encerra sessao"]
---
# 🔒 SELAR (Unificado)
> **LEI:** O chat morre. O disco é eterno. Selagem fraca = amnésia e retrabalho amanhã.

## ⚡ 1. EXECUÇÃO DETERMINÍSTICA CONFORME O ESCOPO
```powershell
$repo_root = (git rev-parse --show-toplevel 2>$null)
$is_central = ($repo_root -and ($repo_root.Trim().ToLower() -eq "d:/neuralclaw" -or $repo_root.Trim().ToLower() -eq "d:\neuralclaw"))

if ($is_central) {
    Write-Host "[SELAGEM: FÁBRICA CENTRAL NEURALCLAW]" -ForegroundColor Cyan
    # 1. Compacta memória e varre contexto
    python D:\neuralclaw\scripts\core\memory_sweeper.py

    # 2. Sintetiza skills do grimório
    python D:\neuralclaw\scripts\core\skill_synthesizer.py

    # 3. Sela snapshot físico
    python D:\neuralclaw\scripts\tools\ghost_seal.py --seal

    # 4. Congela âncora binária (anchor.bin)
    python D:\neuralclaw\scripts\utils\freeze.py

    # 5. Gate DNA UTF-8 No-BOM
    python D:\neuralclaw\scripts\fix-encoding.py

    # 6. Sinaliza conclusão no rádio
    python D:\neuralclaw\scripts\bridge\emit_radio.py "SESSAO SELADA. SOBERANIA MANTIDA."
} else {
    Write-Host "[SELAGEM: SUBPROJETO ($repo_root)]" -ForegroundColor Yellow
    # Gera PROJECT-TREE.md e documenta o estado do produto
    if (Test-Path "D:\neuralclaw\scripts\tools\selar_projeto_generator.py") {
        python D:\neuralclaw\scripts\tools\selar_projeto_generator.py . "Resumo da missão cumprida" "Próximos passos"
    }
}
```

## 📊 VEREDITO FINAL
- [ ] Estado do repo documentado no disco.
- [ ] Código e dependências sem leaks.
- [ ] Executar `/salvar` em seguida para persistir no GitHub.
