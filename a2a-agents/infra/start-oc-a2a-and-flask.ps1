# ============================================================
#  infra/start-oc-a2a-and-flask.ps1
#  启动 opencode-a2a（3 个）+ Flask Web UI
#  前提：opencode serve（4096-4098）已运行
# ============================================================
#  适用场景：
#    - opencode serve 已在外部启动（手动 / TUI / IDE 集成）
#    - 只想启动 oc-a2a + Flask 不动 opencode
#    - 调试 oc-a2a 配置文件时
#
#  用法：
#    powershell -File infra\start-oc-a2a-and-flask.ps1
#    powershell -File infra\start-oc-a2a-and-flask.ps1 -NoFlask   # 不启 Flask
#    powershell -File infra\start-oc-a2a-and-flask.ps1 -Detach    # 不阻塞（推荐）
# ============================================================

param(
    [int]$PortOffset = 0,
    [switch]$NoFlask = $false,
    [switch]$Detach = $false
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$LogDir = Join-Path $ScriptDir "logs"
$OcA2aDir = Join-Path $ScriptDir "opencode-a2a"
$WorkspaceRoot = "D:\trae_Dproject3\shared-workspace"

# 创建必要目录
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Force -Path $LogDir | Out-Null }
if (-not (Test-Path $WorkspaceRoot)) {
    Write-Host "[WARN] 共享工作区不存在: $WorkspaceRoot" -ForegroundColor Yellow
    New-Item -ItemType Directory -Force -Path $WorkspaceRoot | Out-Null
    Write-Host "  已创建: $WorkspaceRoot" -ForegroundColor Green
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  oc-a2a + Flask 启动器" -ForegroundColor Cyan
Write-Host "  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Gray
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# --- 前置检查：opencode 端口必须已监听 ---
Write-Host "[Pre-flight] 检查 opencode serve 端口..." -ForegroundColor Cyan
$OpencodePorts = @(4096, 4097, 4098)
$MissingPorts = @()
foreach ($port in $OpencodePorts) {
    $actualPort = $port + $PortOffset
    $conn = Get-NetTCPConnection -LocalPort $actualPort -State Listen -ErrorAction SilentlyContinue
    if (-not $conn) { $MissingPorts += $actualPort }
}
if ($MissingPorts.Count -gt 0) {
    Write-Host "[ERROR] 以下 opencode 端口未监听: $($MissingPorts -join ', ')" -ForegroundColor Red
    Write-Host "  请先启动 opencode serve，可选方式：" -ForegroundColor Yellow
    Write-Host "    1) powershell -File infra\start-all.ps1                    (推荐：自动 7 进程)" -ForegroundColor Gray
    Write-Host "    2) opencode serve --hostname 127.0.0.1 --port 4096         (GLM)" -ForegroundColor Gray
    Write-Host "       opencode serve --hostname 127.0.0.1 --port 4097         (DeepSeek)" -ForegroundColor Gray
    Write-Host "       opencode serve --hostname 127.0.0.1 --port 4098         (MiniMax)" -ForegroundColor Gray
    exit 1
}
Write-Host "  opencode 端口全部就绪" -ForegroundColor Green
Write-Host ""

# --- 工具函数：从 .env 文件加载环境变量 ---
function Load-EnvFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        Write-Host "[WARN] .env 文件不存在: $Path" -ForegroundColor Yellow
        return
    }
    Get-Content $Path | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]*)=(.*)$') {
            $key = $Matches[1].Trim()
            $val = $Matches[2].Trim()
            [Environment]::SetEnvironmentVariable($key, $val, "Process")
        }
    }
}

# --- 启动 oc-a2a ---
$Agents = @(
    @{ Name = "oc-a2a-glm";      EnvFile = "env-glm.env";      OcPort = 11001; Opencode = 4096; Log = "oc-a2a-glm.log" }
    @{ Name = "oc-a2a-deepseek"; EnvFile = "env-deepseek.env"; OcPort = 11002; Opencode = 4097; Log = "oc-a2a-deepseek.log" }
    @{ Name = "oc-a2a-minimax";  EnvFile = "env-minimax.env";  OcPort = 11003; Opencode = 4098; Log = "oc-a2a-minimax.log" }
)

$StartedPids = @()

foreach ($a in $Agents) {
    $actualOcPort = $a.OcPort + $PortOffset
    $actualOcPort = $a.OcPort + $PortOffset
    $actualOpencodePort = $a.Opencode + $PortOffset

    # 端口占用检查
    $conn = Get-NetTCPConnection -LocalPort $actualOcPort -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        Write-Host "[SKIP] $($a.Name): 端口 $actualOcPort 已被占用 (PID=$($conn.OwningProcess))" -ForegroundColor Yellow
        continue
    }

    # 加载 .env
    Load-EnvFile -Path (Join-Path $OcA2aDir $a.EnvFile)

    # 动态覆盖端口
    [Environment]::SetEnvironmentVariable("A2A_PORT", "$actualOcPort", "Process")
    [Environment]::SetEnvironmentVariable("A2A_PUBLIC_URL", "http://127.0.0.1:$actualOcPort", "Process")
    [Environment]::SetEnvironmentVariable("OPENCODE_BASE_URL", "http://127.0.0.1:$actualOpencodePort", "Process")
    [Environment]::SetEnvironmentVariable("OPENCODE_WORKSPACE_ROOT", $WorkspaceRoot, "Process")

    $logPath = Join-Path $LogDir $a.Log
    $errPath = "$logPath.err"
    Add-Content -Path $logPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] STARTING $($a.Name) (oc-a2a:$actualOcPort -> opencode:$actualOpencodePort)"

    # 启动
    try {
        $proc = Start-Process -FilePath "opencode-a2a.exe" -ArgumentList "serve" `
            -WorkingDirectory $ProjectDir `
            -WindowStyle Hidden `
            -RedirectStandardOutput $logPath `
            -RedirectStandardError $errPath `
            -PassThru

        Write-Host "[START] $($a.Name) PID=$($proc.Id) port=$actualOcPort" -ForegroundColor Cyan
        $StartedPids += @{ Name = $a.Name; Pid = $proc.Id; Port = $actualOcPort }
    } catch {
        Write-Host "[ERROR] $($a.Name) 启动失败: $_" -ForegroundColor Red
    }
}

# --- 启动 Flask Web UI ---
if (-not $NoFlask) {
    $flaskPort = 7860 + $PortOffset
    $conn = Get-NetTCPConnection -LocalPort $flaskPort -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        Write-Host "[SKIP] Flask Web UI: 端口 $flaskPort 已被占用 (PID=$($conn.OwningProcess))" -ForegroundColor Yellow
    } else {
        $logPath = Join-Path $LogDir "web.log"
        $errPath = "$logPath.err"
        Add-Content -Path $logPath -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] STARTING Flask Web UI (port $flaskPort)"

        try {
            $proc = Start-Process -FilePath "python" -ArgumentList "app.py" `
                -WorkingDirectory $ProjectDir `
                -WindowStyle Hidden `
                -RedirectStandardOutput $logPath `
                -RedirectStandardError $errPath `
                -PassThru

            Write-Host "[START] Flask Web UI PID=$($proc.Id) port=$flaskPort" -ForegroundColor Cyan
            $StartedPids += @{ Name = "Flask Web UI"; Pid = $proc.Id; Port = $flaskPort }
        } catch {
            Write-Host "[ERROR] Flask 启动失败: $_" -ForegroundColor Red
        }
    }
}

Write-Host ""
Write-Host "  等待 8 秒让服务就绪..." -ForegroundColor Yellow
Start-Sleep -Seconds 8

# 验证
Write-Host ""
Write-Host "[Verify] 端口状态：" -ForegroundColor Cyan
$AllPorts = @{
    "opencode-glm"      = 4096
    "opencode-deepseek" = 4097
    "opencode-minimax"  = 4098
    "oc-a2a-glm"        = 11001
    "oc-a2a-deepseek"   = 11002
    "oc-a2a-minimax"    = 11003
    "Flask Web UI"      = 7860
}
foreach ($name in $AllPorts.Keys) {
    $port = $AllPorts[$name] + $PortOffset
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        Write-Host "  [OK]  $name :$port (PID=$($conn.OwningProcess), $($proc.ProcessName))" -ForegroundColor Green
    } else {
        Write-Host "  [DOWN] $name :$port" -ForegroundColor Red
    }
}

# 验证 Agent Card
Write-Host ""
Write-Host "[Verify] Agent Card 探测：" -ForegroundColor Cyan
$BearerToken = "dev-poc-token-001"  # 写死 PoC 阶段 token
foreach ($port in @(11001, 11002, 11003)) {
    $actualPort = $port + $PortOffset
    try {
        $headers = @{}
        if ($port -eq 11002) { $BearerToken = "dev-poc-token-002" }
        elseif ($port -eq 11003) { $BearerToken = "dev-poc-token-003" }
        $headers["Authorization"] = "Bearer $BearerToken"
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$actualPort/.well-known/agent-card.json" `
            -Headers $headers -UseBasicParsing -TimeoutSec 5
        $card = $resp.Content | ConvertFrom-Json
        Write-Host "  [OK]  port $actualPort : name=$($card.name) protocol=$($card.protocolVersion)" -ForegroundColor Green
    } catch {
        Write-Host "  [FAIL] port $actualPort : $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  启动完成" -ForegroundColor Green
Write-Host "  日志: $LogDir" -ForegroundColor Gray
Write-Host "  停止: powershell -File infra\stop-all.ps1" -ForegroundColor Yellow
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""

if ($Detach) {
    Write-Host "  -Detach 模式：进程已后台运行，本脚本退出" -ForegroundColor Yellow
    $pidList = ($StartedPids | ForEach-Object { "$($_.Name)=$($_.Pid)" }) -join ', '
    Write-Host "  进程 PID: $pidList" -ForegroundColor Gray
    return
}
