param(
  [string]$checkInterval = 15
)

$stateFile = "d:\neuralclaw\config\state\STATE.yaml"
$archiveDir = "d:\neuralclaw\memory\state-archive"
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$logFile = "d:\neuralclaw\logs\coordinator.log"
$maxCompleted = 50
$keepRecent = 20

function Write-StateAtomic {
  param([string]$stateFile, [scriptblock]$updateFn)
  $lockFile = "$stateFile.lock"
  $maxWait = 10
  $waited = 0
  while (Test-Path $lockFile) {
    Start-Sleep -Milliseconds 200
    $waited += 0.2
    if ($waited -ge $maxWait) {
      Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
      break
    }
  }
  [System.IO.File]::WriteAllText($lockFile, (Get-Date -Format "o"), [System.Text.UTF8Encoding]::new($false))
  try {
    $current = Get-Content $stateFile -Raw
    $updated = & $updateFn $current
    [System.IO.File]::WriteAllText($stateFile, $updated, [System.Text.UTF8Encoding]::new($false))
  }
  finally {
    Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
  }
}

function Mark-TaskDone {
  param([string]$taskId, [string]$result = "")
  Write-StateAtomic $stateFile {
    param($state)
    $state -replace "(id: $taskId[\s\S]*?)status: running", "`$1status: completed"
  }
  $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
  Add-Content $logFile "[$ts] COMPLETED: $taskId"
}

$state = Get-Content $stateFile -Raw -ErrorAction SilentlyContinue

if (-not $state) {
  Write-Host "[$timestamp] STATE.yaml nao encontrado" -ForegroundColor Red
  Add-Content $logFile "[$timestamp] ERRO: STATE.yaml nao encontrado"
  exit 1
}

$pendingCount = ([regex]::Matches($state, "status: pending")).Count
$runningCount = ([regex]::Matches($state, "status: running")).Count

Write-Host "[$timestamp] Coordinator: $pendingCount pending, $runningCount running" -ForegroundColor Cyan
Add-Content $logFile "[$timestamp] Coordinator: $pendingCount pending, $runningCount running"

# FIX 2: Verificar timeout de tasks running
if ($runningCount -gt 0) {
  $lines = $state -split "`n"
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($line -match "^\s+-\s+id:\s*(\S+)") {
      $currentId = $Matches[1]
      $currentTask = $null
      $startedAt = $null
      $timeout = 30
    }
    if ($line -match "started_at:\s*(.+)") {
      $startedAt = $Matches[1].Trim()
    }
    if ($line -match "timeout_min:\s*(\d+)") {
      $timeout = [int]$Matches[1]
    }
    if ($line -match "status:\s*running") {
      if ($startedAt -and $startedAt -ne "null") {
        try {
          $startTime = [DateTime]::Parse($startedAt)
          $elapsed = (Get-Date) - $startTime
          if ($elapsed.TotalMinutes -gt $timeout) {
            Write-Host "Timeout task $currentId ($elapsed.TotalMinutes min)" -ForegroundColor Red
            Add-Content $logFile "[$timestamp] TIMEOUT: $currentId ($elapsed.TotalMinutes min)"

            Write-StateAtomic $stateFile {
              param($s)
              $s -replace "(id: $currentId`n[^}]+?)status: running", "`$1status: timeout"
            }

            try {
              python D:\neuralclaw\scripts\utils\skinny_notify.py "ALERTA TÁTICO: Task timeout detectado: $currentId"
            }
            catch {}
          }
        }
        catch {}
      }
    }
  }
}

# FIX 3: Executar tasks pending
if ($pendingCount -gt 0) {
  $lines = $state -split "`n"
  $inTask = $false
  $currentId = $null
  $currentTask = $null
  $currentAgent = $null

  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]

    if ($line -match "^\s+-\s+id:\s*(\S+)") {
      $currentId = $Matches[1]
      $inTask = $true
      $currentTask = $null
      $currentAgent = $null
    }

    if ($inTask) {
      if ($line -match "task:\s*`"(.+)`"") {
        $currentTask = $Matches[1]
      }
      if ($line -match "agent:\s*(\S+)") {
        $currentAgent = $Matches[1]
      }
      if ($line -match "status:\s*pending") {
        if ($currentId -and $currentTask -and $currentAgent) {
          Write-Host "Executando task $currentId com @$currentAgent..." -ForegroundColor Yellow

          Write-StateAtomic $stateFile {
            param($s)
            $s -replace "(id: $currentId`n[^}]+?)status: pending", "`$1status: running" `
              -replace "(id: $currentId`n[^}]+?)started_at: null", "`$1started_at: $timestamp"
          }

          Add-Content $logFile "[$timestamp] Executando: $currentId -> @$currentAgent"

          $taskCmd = "@$currentAgent $currentTask"
          Write-Host "Comando: $taskCmd" -ForegroundColor Cyan

          try {
            opencode run $taskCmd 2>&1 | Out-Null
            Mark-TaskDone -taskId $currentId
          }
          catch {
            Write-Host "Erro ao executar: $_" -ForegroundColor Red
            Add-Content $logFile "[$timestamp] ERRO execucao: $_"
          }

          break
        }
      }
    }
  }
}

# FIX 5: Limpeza automatica
Write-StateAtomic $stateFile {
  param($s)
  $completedMatches = [regex]::Matches($s, "(?s)id: (\S+)\n[^}]+?status: completed")
  if ($completedMatches.Count -gt $maxCompleted) {
    Write-Host "Archiving $($completedMatches.Count) completed tasks..." -ForegroundColor Cyan

    if (-not (Test-Path $archiveDir)) {
      New-Item -ItemType Directory -Force $archiveDir | Out-Null
    }

    $archiveFile = "$archiveDir\$(Get-Date -Format 'yyyy-MM').yaml"
    $archived = $completedMatches | Select-Object -Last ($completedMatches.Count - $keepRecent)
    $archivedContent = $archived | ForEach-Object { $_.Value } | ForEach-Object { "  - $_" }
    $archiveEntry = "`n# Archived $(Get-Date -Format 'yyyy-MM-dd HH:mm')`n$archivedContent"

    Add-Content $archiveFile $archiveEntry -Encoding UTF8

    foreach ($match in $archived) {
      $id = $match.Groups[1].Value
      $s = $s -replace "(?s)\s*- id: $id`n[^}]+?status: completed\n?", ""
    }
  }
  $s
}

Write-Host "[$timestamp] Coordinator ciclo completo" -ForegroundColor Green
Add-Content $logFile "[$timestamp] Coordinator ciclo completo"

# --- Consolidado do agent-coordinator.ps1 ---
function Start-ParallelWorkflow {
  param(
    [string]$workflow = "research",
    [string]$task = "",
    [int]$maxParallel = 4
  )

  $workflows = @{
    "research"    = @(
      @{ agent = "explorer"; prompt = "Pesquisa: $task" }
      @{ agent = "architect"; prompt = "Sintetiza pesquisa: $task" }
      @{ agent = "pm"; prompt = "Prioriza achados: $task" }
    )
    "audit"       = @(
      @{ agent = "auditor"; prompt = "Auditoria OWASP: $task" }
      @{ agent = "auditor"; prompt = "Auditoria performance: $task" }
    )
    "deep-dive"   = @(
      @{ agent = "architect"; prompt = "Planeja: $task" }
      @{ agent = "explorer"; prompt = "Investiga: $task" }
      @{ agent = "auditor"; prompt = "Audita riscos: $task" }
      @{ agent = "pm"; prompt = "Decide: $task" }
    )
    "code-review" = @(
      @{ agent = "build"; prompt = "Implementa: $task" }
      @{ agent = "auditor"; prompt = "Revisa seguranca: $task" }
    )
  }

  $selected = $workflows[$workflow]
  if (-not $selected) {
    Write-Host "Workflows: research, audit, deep-dive, code-review"
    return
  }

  Write-Host "Workflow: $workflow | Task: $task" -ForegroundColor Cyan

  $jobs = @()
  foreach ($step in ($selected | Select-Object -First $maxParallel)) {
    $jobs += Start-Job -ScriptBlock {
      param($a, $p)
      @{ agent = $a; result = (opencode run "@$a $p" 2>&1) }
    } -ArgumentList $step.agent, $step.prompt
    Write-Host "[@ $($step.agent)] iniciado"
  }

  $jobs | Wait-Job | Receive-Job | ForEach-Object {
    Write-Host "=== @ $($_.agent) ===" -ForegroundColor Cyan
    Write-Host $_.result
  }
  $jobs | Remove-Job
  Write-Host "Workflow $workflow concluÃ­do" -ForegroundColor Green
}
