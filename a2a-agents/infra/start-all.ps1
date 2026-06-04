# ============================================================
#  infra/start-all.ps1
#  一键启动所有服务（带 watchdog，崩溃自动重启）
# ============================================================
#  阶段 1 架构（7 进程）：
#    1. opencode-glm       :4096   (Go TUI/serve)
#    2. opencode-deepseek  :4097
#    3. opencode-minimax   :4098
#    4. oc-a2a-glm         :11001  (Python opencode-a2a)
#    5. oc-a2a-deepseek    :11002
#    6. oc-a2a-minimax     :11003
#    7. Flask Web UI       :7860   (Python app.py)
#
#  注：3 个 opencode 进程需先通过 `opencode auth login` 配置 Provider
#      3 个 oc-a2a 进程需先通过 `uv tool install opencode-a2a` 安装
# ============================================================

param(
    [switch]$NoWatchdog = $false,
    [int]$PortOffset = 0,
    [int]$MaxRestarts = 5,
    [switch]$SkipOpencode = $false,
    [switch]$SkipFlask = $false
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$LogDir = Join-Path $ScriptDir "logs"
$OcA2aDir = Join-Path $ScriptDir "opencode-a2a"
$OcDir = Join-Path $ScriptDir "opencode"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  A2A Multi-Agent System - 全服务启动" -ForegroundColor Cyan
Write-Host "  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Gray
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# 启动前检测端口
Write-Host "[Pre-flight] 检测端口..." -ForegroundColor Cyan
& powershell -ExecutionPolicy Bypass -File "$ScriptDir\check-ports.ps1" -PortOffset $PortOffset
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] 端口检测失败，请先解决冲突" -ForegroundColor Red
    Write-Host "  提示: 使用 -PortOffset 参数偏移端口，或先运行 stop-all.ps1" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# --- 服务配置 ---
$Services = @()

# 1-3: opencode serve（3 个 Provider）
if (-not $SkipOpencode) {
    $Services += @{
        Name    = "opencode-glm"
        Cmd     = "opencode.cmd"
        Args    = "serve --hostname 127.0.0.1 --port $(4096 + $PortOffset)"
        Cwd     = $ProjectDir
        Log     = "opencode-glm.log"
        EnvFile = ""
        EnvVars = @{
            "OPENCODE_CONFIG" = Join-Path $OcDir "config-glm.jsonc"
        }
    }
    $Services += @{
        Name    = "opencode-deepseek"
        Cmd     = "opencode.cmd"
        Args    = "serve --hostname 127.0.0.1 --port $(4097 + $PortOffset)"
        Cwd     = $ProjectDir
        Log     = "opencode-deepseek.log"
        EnvFile = ""
        EnvVars = @{
            "OPENCODE_CONFIG" = Join-Path $OcDir "config-deepseek.jsonc"
        }
    }
    $Services += @{
        Name    = "opencode-minimax"
        Cmd     = "opencode.cmd"
        Args    = "serve --hostname 127.0.0.1 --port $(4098 + $PortOffset)"
        Cwd     = $ProjectDir
        Log     = "opencode-minimax.log"
        EnvFile = ""
        EnvVars = @{
            "OPENCODE_CONFIG" = Join-Path $OcDir "config-minimax.jsonc"
        }
    }
}

# 4-6: opencode-a2a serve（3 个 A2A Adapter）
if (-not $SkipOpencode) {
    $ocA2aAgents = @(
        @{
            Name    = "oc-a2a-glm"
            Log     = "oc-a2a-glm.log"
            EnvFile = Join-Path $OcA2aDir "env-glm.env"
            EnvVars = @{
                "OPENCODE_BASE_URL"              = "http://127.0.0.1:$(4096 + $PortOffset)"
                "OPENCODE_WORKSPACE_ROOT"         = "D:\trae_Dproject3\shared-workspace"
                "A2A_HOST"                        = "127.0.0.1"
                "A2A_PORT"                        = "$(11001 + $PortOffset)"
                "A2A_PUBLIC_URL"                  = "http://127.0.0.1:$(11001 + $PortOffset)"
                "A2A_TITLE"                       = "GLM-Agent"
                "A2A_BEARER_TOKEN"                = "dev-poc-token-001"
                "A2A_STATIC_AUTH_CREDENTIALS"     = '[{"scheme":"bearer","token":"dev-poc-token-001","principal":"glm-agent"}]'
                "A2A_TASK_STORE_DATABASE_URL"     = "sqlite+aiosqlite:///./opencode-a2a-glm.db"
                "A2A_STREAM_SSE_PING_SECONDS"     = "15"
                "A2A_ALLOW_DIRECTORY_OVERRIDE"    = "true"
            }
        },
        @{
            Name    = "oc-a2a-deepseek"
            Log     = "oc-a2a-deepseek.log"
            EnvFile = Join-Path $OcA2aDir "env-deepseek.env"
            EnvVars = @{
                "OPENCODE_BASE_URL"              = "http://127.0.0.1:$(4097 + $PortOffset)"
                "OPENCODE_WORKSPACE_ROOT"         = "D:\trae_Dproject3\shared-workspace"
                "A2A_HOST"                        = "127.0.0.1"
                "A2A_PORT"                        = "$(11002 + $PortOffset)"
                "A2A_PUBLIC_URL"                  = "http://127.0.0.1:$(11002 + $PortOffset)"
                "A2A_TITLE"                       = "DeepSeek-Agent"
                "A2A_BEARER_TOKEN"                = "dev-poc-token-002"
                "A2A_STATIC_AUTH_CREDENTIALS"     = '[{"scheme":"bearer","token":"dev-poc-token-002","principal":"deepseek-agent"}]'
                "A2A_TASK_STORE_DATABASE_URL"     = "sqlite+aiosqlite:///./opencode-a2a-deepseek.db"
                "A2A_STREAM_SSE_PING_SECONDS"     = "15"
                "A2A_ALLOW_DIRECTORY_OVERRIDE"    = "true"
            }
        },
        @{
            Name    = "oc-a2a-minimax"
            Log     = "oc-a2a-minimax.log"
            EnvFile = Join-Path $OcA2aDir "env-minimax.env"
            EnvVars = @{
                "OPENCODE_BASE_URL"              = "http://127.0.0.1:$(4098 + $PortOffset)"
                "OPENCODE_WORKSPACE_ROOT"         = "D:\trae_Dproject3\shared-workspace"
                "A2A_HOST"                        = "127.0.0.1"
                "A2A_PORT"                        = "$(11003 + $PortOffset)"
                "A2A_PUBLIC_URL"                  = "http://127.0.0.1:$(11003 + $PortOffset)"
                "A2A_TITLE"                       = "MiniMax-Agent"
                "A2A_BEARER_TOKEN"                = "dev-poc-token-003"
                "A2A_STATIC_AUTH_CREDENTIALS"     = '[{"scheme":"bearer","token":"dev-poc-token-003","principal":"minimax-agent"}]'
                "A2A_TASK_STORE_DATABASE_URL"     = "sqlite+aiosqlite:///./opencode-a2a-minimax.db"
                "A2A_STREAM_SSE_PING_SECONDS"     = "15"
                "A2A_ALLOW_DIRECTORY_OVERRIDE"    = "true"
            }
        }
    )

    foreach ($agent in $ocA2aAgents) {
        $Services += @{
            Name    = $agent.Name
            Cmd     = "opencode-a2a.exe"
            Args    = "serve"
            Cwd     = $ProjectDir
            Log     = $agent.Log
            EnvFile = $agent.EnvFile
            EnvVars = $agent.EnvVars
        }
    }
}

# 7: Flask Web UI
if (-not $SkipFlask) {
    $Services += @{
        Name    = "Flask Web UI"
        Cmd     = "python"
        Args    = "app.py"
        Cwd     = $ProjectDir
        Log     = "web.log"
        EnvFile = ""
        EnvVars = @{}
    }
}

# --- 启动函数 ---
function Write-ServiceHeader {
    param([string]$Name, [string]$Status, [string]$Color = "Cyan")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "  [$ts] $Status $Name ..." -ForegroundColor $Color
}

# --- 并行启动所有服务（每个在独立 Job 中）---
$Jobs = @()
foreach ($svc in $Services) {
    Write-ServiceHeader -Name $svc.Name -Status "注册服务"

    $jobs += Start-Job -Name $svc.Name -ScriptBlock {
        param($s, $logDir, $noWd, $maxR)

        $restartCount = 0
        $logPath = Join-Path $logDir $s.Log

        while ($restartCount -lt $maxR) {
            $startTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            Add-Content -Path $logPath -Value "[$startTime] START $($s.Name)"

            # 设置环境变量
            if ($s.EnvVars -and $s.EnvVars.Count -gt 0) {
                foreach ($key in $s.EnvVars.Keys) {
                    [Environment]::SetEnvironmentVariable($key, $s.EnvVars[$key], "Process")
                }
            }

            # 读取 .env 文件中的环境变量
            if ($s.EnvFile -and (Test-Path $s.EnvFile)) {
                Get-Content $s.EnvFile | ForEach-Object {
                    if ($_ -match '^\s*([^#][^=]*)=(.*)$') {
                        $ek = $Matches[1].Trim()
                        $ev = $Matches[2].Trim()
                        [Environment]::SetEnvironmentVariable($ek, $ev, "Process")
                    }
                }
            }

            try {
                $proc = Start-Process -FilePath $s.Cmd -ArgumentList $s.Args `
                    -WorkingDirectory $s.Cwd -NoNewWindow -PassThru `
                    -RedirectStandardOutput $logPath `
                    -RedirectStandardError "$logPath.err"

                $proc.WaitForExit()
                $endTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
                $exitCode = $proc.ExitCode
                Add-Content -Path $logPath -Value "[$endTime] EXIT $($s.Name) (code=$exitCode)"

                if ($noWd) { break }

                $restartCount++
                if ($restartCount -ge $maxR) {
                    Add-Content -Path $logPath -Value "[$(Get-Date)] FATAL: 超过最大重启次数 ($maxR)"
                    break
                }

                Start-Sleep -Seconds 5
            } catch {
                Add-Content -Path $logPath -Value "[$(Get-Date)] ERROR: $_"
                break
            }
        }
    } -ArgumentList $svc, $LogDir, $NoWatchdog, $MaxRestarts
}

# 等待服务启动
Write-Host ""
Write-Host "  等待服务就绪..." -ForegroundColor Yellow
Start-Sleep -Seconds 8

# 显示端口状态
Write-Host ""
& powershell -ExecutionPolicy Bypass -File "$ScriptDir\status.ps1"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  所有服务已启动" -ForegroundColor Green
Write-Host "  日志目录: $LogDir" -ForegroundColor Gray
Write-Host "  按 Ctrl+C 停止所有服务" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""

# 等待用户中断 + 端口级健康检查
$HealthCheckPorts = @{
    "opencode-glm"      = 4096
    "opencode-deepseek" = 4097
    "opencode-minimax"  = 4098
    "oc-a2a-glm"        = 11001
    "oc-a2a-deepseek"   = 11002
    "oc-a2a-minimax"    = 11003
}
$HealthFailCount = @{}
$HealthFailThreshold = 3

try {
    while ($true) {
        Start-Sleep -Seconds 30

        # 周期显示 Job 状态
        foreach ($job in $Jobs) {
            $state = $job.State
            if ($state -ne "Running") {
                Write-Host "  [WARN] Job $($job.Name) 状态: $state" -ForegroundColor Yellow
            }
        }

        # 端口级健康检查
        foreach ($svcName in $HealthCheckPorts.Keys) {
            $port = $HealthCheckPorts[$svcName] + $PortOffset
            $listening = $false
            try {
                $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
                $listening = ($null -ne $conn -and $conn.Count -gt 0)
            } catch { }

            if (-not $listening) {
                if (-not $HealthFailCount.ContainsKey($svcName)) {
                    $HealthFailCount[$svcName] = 0
                }
                $HealthFailCount[$svcName]++
                $ts = Get-Date -Format "HH:mm:ss"
                Write-Host "  [$ts] [HEALTH] $svcName 端口 $port 未监听 (连续 $($HealthFailCount[$svcName]) 次)" -ForegroundColor Red

                if ($HealthFailCount[$svcName] -ge $HealthFailThreshold) {
                    Write-Host "  [$ts] [ALERT] $svcName 连续 $HealthFailThreshold 次健康检查失败，检查日志" -ForegroundColor Red
                }
            } else {
                if ($HealthFailCount.ContainsKey($svcName) -and $HealthFailCount[$svcName] -gt 0) {
                    $ts = Get-Date -Format "HH:mm:ss"
                    Write-Host "  [$ts] [HEALTH] $svcName 端口 $port 已恢复" -ForegroundColor Green
                }
                $HealthFailCount[$svcName] = 0
            }
        }
    }
}
finally {
    Write-Host ""
    Write-Host "正在停止所有服务..." -ForegroundColor Yellow

    # 停止 Job
    foreach ($job in $Jobs) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
        Remove-Job -Job $job -ErrorAction SilentlyContinue
    }

    # 停止进程
    $procNames = @("opencode-a2a")
    foreach ($pn in $procNames) {
        Get-Process -Name $pn -ErrorAction SilentlyContinue |
            ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
    }

    # 停止 opencode 进程（通过端口查找）
    $opencodePorts = @(4096, 4097, 4098)
    foreach ($port in $opencodePorts) {
        $conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue |
                Where-Object { $_.State -eq "Listen" }
        if ($conn) {
            Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }

    # 停止 Flask (python app.py)
    Get-Process -Name "python" -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle -eq "" } |
        ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }

    Write-Host "所有服务已停止" -ForegroundColor Green
}
