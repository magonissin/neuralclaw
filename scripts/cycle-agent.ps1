Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Text;
public class Win32 {
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")]
    public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);
}
"@

function Get-ActiveWindowTitle {
    $hWnd = [Win32]::GetForegroundWindow()
    $Title = New-Object System.Text.StringBuilder 256
    $null = [Win32]::GetWindowText($hWnd, $Title, 256)
    return $Title.ToString()
}

$Whitelist = @("Visual Studio Code", "Windows PowerShell", "ClawX", "Command Prompt", "Claude")

while ($true) {
    $CurrentTitle = Get-ActiveWindowTitle
    $match = $false
    foreach ($item in $Whitelist) {
        if ($CurrentTitle -match $item) {
            $match = $true
            break
        }
    }

    if (-not $match) {
        # Janela nao-tecnica detectada. Pula a captura para preservar privacidade.
        Start-Sleep -Seconds 60
        continue
    }

    # Se chegou aqui, a janela eh tecnica. Faz o log.
    $status = (Get-NetTCPConnection -LocalPort 18789 -ErrorAction SilentlyContinue).State
    $log = "[CYCLE] $(Get-Date) - Porta 18789: $status | Window: $CurrentTitle"
    Add-Content -Path "D:\neuralclaw\memory\journal.md" -Value $log -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 60
}
