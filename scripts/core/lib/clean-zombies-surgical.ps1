# clean-zombies-surgical.ps1 - V260.28 (SOTA)
# Purga Incondicional de Processos Antigravity e Alvos Travados

Write-Host "[PURGE] Iniciando limpeza cirúrgica de zumbis..." -ForegroundColor Yellow

# 1. Matar TUDO que for Antigravity (sem exceção)
$procs = Get-Process Antigravity -ErrorAction SilentlyContinue
if ($procs) {
    Write-Host "[PURGE] Detectados $($procs.Count) processos Antigravity. Purgando..."
    Stop-Process -Name Antigravity -Force -ErrorAction SilentlyContinue
} else {
    Write-Host "[PURGE] Nenhum processo Antigravity ativo."
}

# 2. Matar Python scripts órfãos da ponte (opcional, mas recomendado)
# Filtramos apenas os que rodam o bridge_ant.py para não matar outros serviços
# mas como o Healer vai reiniciar o serviço, o WinSW cuida disso.

Write-Host "[PURGE] Limpeza concluída. Solo limpo." -ForegroundColor Green
