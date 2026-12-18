#requires -Version 5.1
<#
 ligar_malha.ps1 - Supervisor da malha NeuralClaw (v2, sem WinSW).
 - So INICIA servicos; nunca mata processos.
 - Idempotente: porta ja em escuta = online. Porta de outro dono = CONFLITO (nao inicia).
 - Instancia unica (mutex) em modo -Watch. Backoff 30/60/120s e circuit breaker (3 falhas).
 - Guarda de RAM para servicos opcionais. Logs rotacionados, sem segredos.
 Uso: ligar_malha.ps1 [-Watch] [-DryRun] [-IntervalSec 30]
#>
param(
    [switch]$Watch,
    [switch]$DryRun,
    [int]$IntervalSec = 30,
    [int]$MinFreeMbOptional = 2560
)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$py   = Join-Path $env:USERPROFILE 'AppData\Local\Programs\Python\Python313\python.exe'
$logs = Join-Path $root '.tmp\acordar_logs'
New-Item -ItemType Directory -Force $logs | Out-Null
$supLog = Join-Path $logs 'supervisor.log'

function Write-Log([string]$m) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
    Write-Host $line
    Add-Content -Path $supLog -Value $line -Encoding UTF8
}
function Invoke-LogRotation([string]$path) {
    if ((Test-Path $path) -and ((Get-Item $path).Length -gt 5MB)) {
        Move-Item -Force $path ($path + '.1')
    }
}
function Test-Port([int]$p) {
    $c = New-Object Net.Sockets.TcpClient
    try {
        $ar = $c.BeginConnect('127.0.0.1', $p, $null, $null)
        return ($ar.AsyncWaitHandle.WaitOne(300, $false) -and $c.Connected)
    } finally { $c.Close() }
}
function Get-ServicePortState($s) {
    $reachable = Test-Port $s.p
    $listeners = @(Get-NetTCPConnection -LocalPort $s.p -State Listen -ErrorAction SilentlyContinue)
    if (-not $listeners.Count) {
        if ($reachable) { return 'CONFLITO (dono desconhecido)' }
        return 'LIVRE'
    }
    $localListener = $false
    foreach ($listener in $listeners) {
        $proc = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
        if (-not $proc) { return 'CONFLITO (dono desconhecido)' }
        if ($s.owners -notcontains $proc.ProcessName) { return "CONFLITO ($($proc.ProcessName))" }
        if ($listener.LocalAddress -in '127.0.0.1','0.0.0.0','::','::ffff:127.0.0.1') { $localListener = $true }
    }
    if ($reachable -and $localListener) { return 'ONLINE' }
    return 'OCUPADA'
}
function Get-FreeMb {
    [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
}

if ($Watch -and -not $DryRun) {
    $created = $false
    $mutex = New-Object System.Threading.Mutex($true, 'Global\NeuralClawSupervisor', [ref]$created)
    if (-not $created) { Write-Log 'Outra instancia do supervisor ja esta ativa. Saindo.'; exit 0 }
}

$env:PYTHONUTF8 = '1'
$npm = Join-Path $env:USERPROFILE 'AppData\Roaming\npm'

# Ordem de subida. opt=true respeita a guarda de RAM. owners = nomes de processo aceitaveis na porta.
$svcs = @(
    @{ n='LiteLLM';   p=4000;  exe='powershell.exe'; a=('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f (Join-Path $root 'scripts\core\litellm_wrapper.ps1')); grace=90; opt=$false; owners=@('python','litellm','powershell') },
    @{ n='OpenCode';  p=4096;  exe=(Join-Path $npm 'opencode.cmd'); a='serve --port 4096 --hostname 127.0.0.1'; grace=45; opt=$false; owners=@('opencode','node','bun') },
    @{ n='Daemon';    p=4097;  exe=$py; a='scripts\core\api_gateway.py'; grace=90; opt=$false; owners=@('python') },
    @{ n='Ollama';    p=11434; exe=(Join-Path $env:USERPROFILE 'AppData\Local\Programs\Ollama\ollama.exe'); a='serve'; grace=30; opt=$true; owners=@('ollama');
       env=@{ OLLAMA_HOST='127.0.0.1:11434'; OLLAMA_MODELS='D:\Ollama_A\models'; OLLAMA_ORIGINS='*' } },
    @{ n='Gateway';   p=18789; exe='node.exe'; a=('"{0}" gateway run --port 18789' -f (Join-Path $npm 'node_modules\openclaw\dist\index.js')); grace=60; opt=$false; owners=@('node'); vault=$true;
       env=@{ OPENCLAW_CONFIG_PATH="$root\config\openclaw.json" } },
    @{ n='Dashboard'; p=8787;  exe=$py; a='scripts\dashboard.py'; grace=60; opt=$true; owners=@('python') },
    @{ n='MetalDoc';  p=9345;  exe=$py; a='scripts\metal_doctor\dashboard_server.py'; grace=30; opt=$true; owners=@('python') }
)
$state = @{}
foreach ($s in $svcs) { $state[$s.n] = @{ pid=0; started=[datetime]::MinValue; tries=0; next=[datetime]::MinValue; failed=$false; conflict=$false } }

function Get-OpenRouterKey {
    $u = Join-Path $root 'scripts\utils\unseal_openrouter.py'
    if (-not (Test-Path $u)) { return $null }
    $k = & $py $u 2>$null
    if ($k) { return ($k | Select-Object -First 1).ToString().Trim() }
    return $null
}

function Start-Svc($s, $st) {
    $out = Join-Path $logs "$($s.n).out.log"; $err = Join-Path $logs "$($s.n).err.log"
    Invoke-LogRotation $out; Invoke-LogRotation $err
    $saved = @{}
    if ($s.env) { foreach ($k in $s.env.Keys) { $saved[$k] = [Environment]::GetEnvironmentVariable($k, 'Process'); [Environment]::SetEnvironmentVariable($k, $s.env[$k], 'Process') } }
    $vaultSet = $false
    if ($s.vault) {
        $key = Get-OpenRouterKey
        if ($key) { $saved['OPENROUTER_API_KEY'] = [Environment]::GetEnvironmentVariable('OPENROUTER_API_KEY', 'Process'); $env:OPENROUTER_API_KEY = $key; $vaultSet = $true }
        else { Write-Log "$($s.n): cofre OpenRouter indisponivel; sobe em modo degradado." }
    }
    try {
        $p = Start-Process -FilePath $s.exe -ArgumentList $s.a -WorkingDirectory $root -WindowStyle Hidden -PassThru `
             -RedirectStandardOutput $out -RedirectStandardError $err
        $st.pid = $p.Id; $st.started = Get-Date; $st.tries++
        Write-Log "$($s.n): iniciado PID $($p.Id) (tentativa $($st.tries))."
    } catch {
        $st.tries++
        Write-Log "$($s.n): ERRO ao iniciar: $($_.Exception.Message)"
    } finally {
        foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], 'Process') }
    }
}

function Invoke-Pass {
    foreach ($s in $svcs) {
        $st = $state[$s.n]; $now = Get-Date
        $status = Get-ServicePortState $s
        if ($status -eq 'ONLINE') {
            $st.tries = 0; $st.failed = $false; $st.conflict = $false
            Write-Host ('{0,-10} :{1,-5} ONLINE' -f $s.n, $s.p)
            continue
        }
        if ($status -ne 'LIVRE') {
            if (-not $st.conflict) { Write-Log "$($s.n): porta $($s.p) $status. Partida adiada." }
            $st.conflict = $true
            continue
        }
        $st.conflict = $false
        if ($st.failed) { continue }
        if ($st.pid -ne 0 -and (Get-Process -Id $st.pid -ErrorAction SilentlyContinue) -and (($now - $st.started).TotalSeconds -lt $s.grace)) {
            Write-Host ('{0,-10} :{1,-5} iniciando (PID {2})' -f $s.n, $s.p, $st.pid); continue
        }
        if ($now -lt $st.next) { continue }
        if ($st.tries -ge 3) {
            $st.failed = $true
            Write-Log "$($s.n): CIRCUIT BREAKER apos 3 falhas. Verifique $logs\$($s.n).err.log. Sem novas tentativas ate reiniciar o supervisor."
            continue
        }
        if ($s.opt) {
            $free = Get-FreeMb
            if ($free -lt $MinFreeMbOptional) { Write-Log "$($s.n): RAM livre ${free}MB < ${MinFreeMbOptional}MB. Adiado."; continue }
        }
        if ($DryRun) { Write-Log "$($s.n): [DRYRUN] iniciaria '$($s.exe) $($s.a)'."; continue }
        Start-Svc $s $st
        $st.next = $now.AddSeconds(30 * [math]::Pow(2, [math]::Max(0, $st.tries - 1)))
        if (-not $Watch) {
            $t = 0
            $r = Get-ServicePortState $s
            while ($t -lt $s.grace -and $r -in 'LIVRE','OCUPADA') {
                Start-Sleep 1
                $t++
                $r = Get-ServicePortState $s
            }
            if ($r -in 'LIVRE','OCUPADA') { $r = 'FALHA' }
            Write-Log "$($s.n): $r apos ${t}s."
        }
    }
}

# Inicia o watcher local uma vez por execucao.
if (-not $DryRun) {
    $autoCopyRunning = Get-CimInstance Win32_Process -Filter "Name LIKE '%python%'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match 'agy_autocopy_notify\.py' }
    if (-not $autoCopyRunning) {
        $pythonw = Join-Path (Split-Path -Parent $py) 'pythonw.exe'
        $watcher = Join-Path $root 'scripts\utils\agy_autocopy_notify.py'
        Start-Process -FilePath $pythonw -ArgumentList ('"{0}"' -f $watcher) -WorkingDirectory $root -WindowStyle Hidden
    }
}
try {
    do {
        Invoke-Pass
        if ($Watch) { Start-Sleep $IntervalSec }
    } while ($Watch)
} finally {
    if ($mutex) { $mutex.ReleaseMutex(); $mutex.Dispose() }
}
