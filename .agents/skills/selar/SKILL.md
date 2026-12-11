---
name: selar
description: >-
  Executa o protocolo de encerramento e persistência de contexto do NeuralClaw ou de
  subprojetos (memory sweeper, snapshot, freeze binário, fix-encoding e rádio).
  Use quando o usuário pedir /selar, handoff ou encerrar a sessão.
---

# SELAR — Persistência Contextual e Snapshot

Execute tudo em **uma única sessão PowerShell** para preservar o escopo detectado:
```powershell
$repo_root = (git rev-parse --show-toplevel 2>$null)
$is_central = ($repo_root -and ($repo_root.Trim().ToLower() -in @("d:/neuralclaw", "d:\neuralclaw")))

if ($is_central) {
    Write-Host "[SELAGEM: FÁBRICA CENTRAL NEURALCLAW]" -ForegroundColor Cyan
    python "D:\neuralclaw\scripts\core\memory_sweeper.py"
    python "D:\neuralclaw\scripts\tools\ghost_seal.py" --seal
    python "D:\neuralclaw\scripts\utils\freeze.py"
    python "D:\neuralclaw\scripts\fix-encoding.py"
    python "D:\neuralclaw\scripts\bridge\emit_radio.py" "SESSAO SELADA. SOBERANIA MANTIDA."
} elseif ($repo_root) {
    Write-Host "[SELAGEM: SUBPROJETO ($repo_root)]" -ForegroundColor Yellow
    if (Test-Path "D:\neuralclaw\scripts\tools\selar_projeto_generator.py") {
        python "D:\neuralclaw\scripts\tools\selar_projeto_generator.py" . "Resumo da missão cumprida" "Próximos passos"
    }
} else {
    Write-Error "[ERRO] Nenhum repositório Git detectado."
    exit 1
}
```
Após selar, informe o resultado dos passos e sugira `/salvar` caso haja alterações para enviar ao GitHub.
