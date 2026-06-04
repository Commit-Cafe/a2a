# ============================================================
#  infra/status.ps1
#  健康检查：检测所有关键端口 + A2A Agent Card 是否可访问
#  阶段 1 架构（7 端口）：
#    4096  opencode-glm       |  4097  opencode-deepseek  |  4098  opencode-minimax
#    11001 oc-a2a-glm         |  11002 oc-a2a-deepseek    |  11003 oc-a2a-minimax
#    7860  Flask Web UI
# ============================================================

$ErrorActionPreference = "Stop"

$Ports = @(
    @{ Port = 4096;  Name = "opencode-glm";       Type = "opencode" },
    @{ Port = 4097;  Name = "opencode-deepseek";   Type = "opencode" },
    @{ Port = 4098;  Name = "opencode-minimax";    Type = "opencode" },
    @{ Port = 11001; Name = "oc-a2a-glm";          Type = "a2a"     },
    @{ Port = 11002; Name = "oc-a2a-deepseek";     Type = "a2a"     },
    @{ Port = 11003; Name = "oc-a2a-minimax";      Type = "a2a"     },
    @{ Port = 7860;  Name = "Flask Web UI";        Type = "flask"   }
)

Write-Host ""
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host "  A2A Multi-Agent 健康检查 - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan
Write-Host ""

$okCount = 0
$failureCount = 0
$opencodeOk = 0
$a2aOk = 0

foreach ($p in $Ports) {
    $port = $p.Port
    $name = $p.Name
    try {
        $tcp = New-Object System.Net.Sockets.TcpClient
        $conn = $tcp.BeginConnect("127.0.0.1", $port, $null, $null)
        $connected = $conn.AsyncWaitHandle.WaitOne(2000)
        $tcp.Close()

        if ($connected) {
            $tag = switch ($p.Type) {
                "opencode" { "[OC]  " }
                "a2a"      { "[A2A] " }
                "flask"    { "[WEB] " }
                default    { "[???] " }
            }
            Write-Host "  [OK]    $tag $name (:$port)" -ForegroundColor Green
            $okCount++
            if ($p.Type -eq "opencode") { $opencodeOk++ }
            if ($p.Type -eq "a2a") { $a2aOk++ }
        } else {
            Write-Host "  [DOWN]  $name (:$port)" -ForegroundColor Red
            $failureCount++
        }
    } catch {
        Write-Host "  [ERROR] $name (:$port) - $_" -ForegroundColor Red
        $failureCount++
    }
}

Write-Host ""
Write-Host "  汇总: $okCount OK / $failureCount 失败  |  opencode: $opencodeOk/3  |  oc-a2a: $a2aOk/3" -ForegroundColor $(if ($failureCount -eq 0) { "Green" } else { "Yellow" })
Write-Host ""

# 检查 A2A Agent Card（仅对 a2a 类型的端口）
Write-Host "--- A2A Agent Card 检查 ---" -ForegroundColor Cyan
$agents = @(
    @{ Port = 11001; Name = "GLM";      Token = "dev-poc-token-001" },
    @{ Port = 11002; Name = "DeepSeek"; Token = "dev-poc-token-002" },
    @{ Port = 11003; Name = "MiniMax";  Token = "dev-poc-token-003" }
)
foreach ($a in $agents) {
    $url = "http://127.0.0.1:$($a.Port)/.well-known/agent-card.json"
    try {
        $headers = @{ "Authorization" = "Bearer $($a.Token)" }
        $resp = Invoke-WebRequest -Uri $url -Method Get -Headers $headers -TimeoutSec 3 -ErrorAction Stop
        $data = $resp.Content | ConvertFrom-Json
        $cardName = $data.name
        $cardVer = $data.version
        Write-Host "  [OK]    $($a.Name) Agent Card ($url) - $cardName v$cardVer" -ForegroundColor Green
    } catch {
        if ($_.Exception.Response.StatusCode -eq 401) {
            Write-Host "  [AUTH]  $($a.Name) Agent Card 需鉴权 ($url)" -ForegroundColor Yellow
        } else {
            Write-Host "  [FAIL]  $($a.Name) Agent Card 不可访问 ($url)" -ForegroundColor Red
        }
    }
}
Write-Host ""

if ($failureCount -gt 0) { exit 1 } else { exit 0 }
