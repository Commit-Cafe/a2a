# ============================================================
#  infra/check-ports.ps1
#  启动前检测端口占用，避免 6 进程部署时的端口冲突
# ============================================================
#  Usage:
#     powershell -ExecutionPolicy Bypass -File infra/check-ports.ps1
#     powershell -ExecutionPolicy Bypass -File infra/check-ports.ps1 -PortOffset 1
# ============================================================

param(
    [int]$PortOffset = 0
)

$ErrorActionPreference = "Stop"

# 阶段 1 端口：opencode 4096-4098 + oc-a2a 11001-11003 + Flask 7860
$Ports = @(
    @{ Port = 4096 + $PortOffset; Name = "opencode-glm" },
    @{ Port = 4097 + $PortOffset; Name = "opencode-deepseek" },
    @{ Port = 4098 + $PortOffset; Name = "opencode-minimax" },
    @{ Port = 11001 + $PortOffset; Name = "oc-a2a-glm" },
    @{ Port = 11002 + $PortOffset; Name = "oc-a2a-deepseek" },
    @{ Port = 11003 + $PortOffset; Name = "oc-a2a-minimax" },
    @{ Port = 7860 + $PortOffset; Name = "Flask Web UI" }
)

$conflicts = @()
foreach ($p in $Ports) {
    $conn = Get-NetTCPConnection -LocalPort $p.Port -ErrorAction SilentlyContinue |
            Where-Object { $_.State -eq "Listen" }
    if ($conn) {
        $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        $conflicts += "[$($p.Port)] 被占用: $($proc.ProcessName) (PID $($conn.OwningProcess)) — 服务: $($p.Name)"
    }
}

Write-Host ""
Write-Host "  端口检测结果" -ForegroundColor Cyan
Write-Host "  ===================="
if ($PortOffset -ne 0) {
    Write-Host "  端口偏移: +$PortOffset" -ForegroundColor Yellow
}

if ($conflicts.Count -gt 0) {
    Write-Host "  [FAIL] 检测到端口冲突" -ForegroundColor Red
    $conflicts | ForEach-Object { Write-Host "    $_" -ForegroundColor Yellow }
    Write-Host ""
    Write-Host "  解决方案：" -ForegroundColor Red
    Write-Host "    1. 停止冲突进程"
    Write-Host "    2. 或使用 -PortOffset 参数偏移所有端口"
    Write-Host ""
    exit 1
} else {
    Write-Host "  [OK] 所有端口可用" -ForegroundColor Green
    foreach ($p in $Ports) {
        Write-Host "    [$($p.Port)] $($p.Name)" -ForegroundColor Gray
    }
    Write-Host ""
    exit 0
}
