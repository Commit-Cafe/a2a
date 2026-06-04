# ============================================================
#  infra/stop-all.ps1
#  停止所有 A2A 相关进程
# ============================================================

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

Write-Host "正在停止所有 A2A 相关进程..." -ForegroundColor Yellow

# 1. 停止 python 启动的 agent 子进程
$pyPatterns = @("agents.glm_agent", "agents.deepseek_agent", "agents.minimax_agent", "app.py")
Get-Process python -ErrorAction SilentlyContinue | ForEach-Object {
    $cmdline = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)" -ErrorAction SilentlyContinue).CommandLine
    if ($cmdline -match "agents\.(glm|deepseek|minimax)_agent|app\.py") {
        Write-Host "  停止 PID $($_.Id): $($cmdline.Substring(0, [Math]::Min(80, $cmdline.Length)))..." -ForegroundColor Gray
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
}

# 2. 停止 opencode-a2a 进程
Get-Process -Name "opencode-a2a" -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host "  停止 opencode-a2a PID $($_.Id)" -ForegroundColor Gray
    Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
}

# 3. 停止 opencode 进程（通过端口查找，避免误杀其他 opencode 实例）
$opencodePorts = @(4096, 4097, 4098)
foreach ($port in $opencodePorts) {
    $conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue |
            Where-Object { $_.State -eq "Listen" }
    if ($conn) {
        $pid = $conn.OwningProcess
        Write-Host "  停止 opencode (:$port) PID $pid" -ForegroundColor Gray
        Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
    }
}

Start-Sleep -Seconds 2

Write-Host ""
Write-Host "状态检查：" -ForegroundColor Cyan
& powershell -ExecutionPolicy Bypass -File "$ProjectDir\infra\status.ps1" | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] 所有服务已停止" -ForegroundColor Green
} else {
    Write-Host "[WARN] 部分端口仍有进程占用，请手动检查" -ForegroundColor Yellow
}
