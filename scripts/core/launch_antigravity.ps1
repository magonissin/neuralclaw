# launch_antigravity.ps1 - V260.16 (ASCII PURE)
# Target: Antigravity IDE (Electron-based)

$antigravityPath = "C:\Program Files\Google\Antigravity\Antigravity.exe"
$profileDir = "%USERPROFILE%\.gemini\antigravity-radio-profile"

# 1. Clean zombie processes (Surgical - V260.28)
& "D:\neuralclaw\scripts\core\lib\clean-zombies-surgical.ps1"
Remove-Item -Recurse -Force "$env:APPDATA\Antigravity\Cache" -ErrorAction SilentlyContinue

Write-Host "[INIT] Launching Antigravity in Sovereign Mode..."

Start-Process $antigravityPath -ArgumentList `
    "--remote-debugging-port=9333", `
    "--remote-debugging-address=127.0.0.1", `
    "--remote-allow-origins=*", `
    "--disable-web-security", `
    "--enable-features=WebAssembly,SharedArrayBuffer", `
    "--disable-features=IsolateOrigins,site-per-process,RendererCodeIntegrity,CrossOriginOpenerPolicy", `
    "--disable-site-isolation-trials", `
    "--no-sandbox", `
    "--disable-renderer-backgrounding", `
    "--disable-backgrounding-occluded-windows", `
    "--enable-gpu-rasterization", `
    "--ignore-gpu-blocklist", `
    "--user-data-dir=$profileDir" `
    -PassThru

# 2. Waiting for readiness
Write-Host "[WAIT] Waiting for window handle..."
$hwnd = 0
$timeout = 30
$count = 0
while ($hwnd -eq 0 -and $count -lt $timeout) {
    $hwnd = (Get-Process Antigravity -ErrorAction SilentlyContinue | Select-Object -First 1).MainWindowHandle
    Start-Sleep -Seconds 1
    $count++
}

if ($hwnd -eq 0) {
    Write-Error "Failed to find Antigravity window."
    exit 1
}

Write-Host "[OK] Window handle found: $hwnd"

# 3. Final verification loop (IsWindowVisible)
do {
    $ready = (Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public class Win32 { [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd); }
"@ -PassThru)::IsWindowVisible($hwnd)
    Start-Sleep -Milliseconds 250
} while (-not $ready)

Write-Host "[OK] Antigravity READY - Port 9333 exposed"
