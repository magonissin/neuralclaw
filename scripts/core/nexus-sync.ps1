param(
    [Parameter(Mandatory=$true)]
    [string]$Summary,
    [string]$Level = "L90.0"
)

$treeFile = "d:\neuralclaw\docs\NEURAL-TREE.md"
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm"
$entry = "
### $Level - $timestamp
- **Mutao**: $Summary
"

Write-Host "--- NEXUS-SYNC: ATUALIZANDO ARVORE NEURAL ---"
try {
    # Atomic append to the end of file (or before specialized closing tags)
    Add-Content -Path $treeFile -Value $entry -Encoding utf8
    Write-Host "âœ… NEURAL-TREE sincronizada."

    # Trigger fix-encoding to ensure Titanium standard
    python d:\neuralclaw\scripts\utils\fix-encoding.py $treeFile
    Write-Host "âœ… Encoding sanitizado."
} catch {
    Write-Host "â Œ FALHA NO SYNC: $_.Exception.Message"
}