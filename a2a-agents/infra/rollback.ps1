# ============================================================
#  infra/rollback.ps1 — 一键回滚到阶段 -1 之前的状态
# ============================================================
#  用法：
#     powershell -ExecutionPolicy Bypass -File infra/rollback.ps1
#     powershell -ExecutionPolicy Bypass -File infra/rollback.ps1 -ToTag pre-opencode-poc
#     powershell -ExecutionPolicy Bypass -File infra/rollback.ps1 -ToCommit 7bd3d20
# ============================================================
#
#  阶段 -1 之前的状态用 git tag 标记：
#    - pre-stage-minus-1    阶段 -1 改造之前
#    - pre-stage-0-poc     阶段 0 PoC 之前
#    - pre-stage-3-switch  阶段 3 全量切换之前
#
#  回滚策略（按破坏性递增）：
#    1. 代码回滚：  git checkout <tag> -- .
#    2. 依赖回滚：  pip install -r requirements.txt
#    3. 配置回滚：  cp .env.example .env （覆盖）
#    4. 服务重启：  infra/stop-all.ps1 + python app.py
# ============================================================

param(
    [string]$ToTag = "pre-stage-0-poc",
    [string]$ToCommit = "",
    [switch]$Force = $false,
    [switch]$DryRun = $false
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir

# 切换到项目根
Push-Location $ProjectDir
try {
    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host "  A2A Agents 一键回滚" -ForegroundColor Cyan
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host ""

    # 1. 校验 git 仓库
    if (-not (Test-Path ".git")) {
        Write-Host "[ERROR] 当前目录不是 git 仓库：$ProjectDir" -ForegroundColor Red
        exit 1
    }

    # 2. 列出所有可用 tag
    $tags = git tag --list | Sort-Object
    if ($tags.Count -gt 0) {
        Write-Host "可用 tag：" -ForegroundColor Cyan
        $tags | ForEach-Object { Write-Host "  - $_" -ForegroundColor Gray }
        Write-Host ""
    } else {
        Write-Host "[WARN] 没有 tag 可用。回滚将依赖 commit 哈希。" -ForegroundColor Yellow
    }

    # 3. 确定回滚目标
    $targetRef = ""
    if ($ToCommit -ne "") {
        $targetRef = $ToCommit
        Write-Host "[Target] 回到 commit: $targetRef" -ForegroundColor Yellow
    } elseif ($ToTag -ne "") {
        if ($tags -contains $ToTag) {
            $targetRef = $ToTag
            Write-Host "[Target] 回到 tag: $targetRef" -ForegroundColor Yellow
        } else {
            Write-Host "[WARN] Tag '$ToTag' 不存在。可用 tag：$($tags -join ', ')" -ForegroundColor Yellow
            $confirm = Read-Host "是否仍要继续？回滚到 HEAD (输入 y 继续，其它退出)"
            if ($confirm -ne "y") { exit 1 }
            $targetRef = "HEAD"
        }
    } else {
        $targetRef = "HEAD"
    }

    # 4. 检查未提交变更
    $gitStatus = git status --porcelain
    if ($gitStatus) {
        Write-Host "[WARN] 当前工作区有未提交变更：" -ForegroundColor Yellow
        $gitStatus | Select-Object -First 10 | ForEach-Object { Write-Host "    $_" -ForegroundColor Gray }
        if ($gitStatus.Count -gt 10) {
            Write-Host "    ...（共 $($gitStatus.Count) 个变更）" -ForegroundColor Gray
        }
        if (-not $Force) {
            Write-Host ""
            Write-Host "建议先 stash 或 commit 当前变更再回滚，否则可能丢失。" -ForegroundColor Yellow
            $action = Read-Host "请选择：[s]tash / [c]ommit / [r]ollback 强制 / [q]uit"
            switch ($action) {
                "s" {
                    git stash push -m "rollback-pre-stash-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
                    Write-Host "[OK] 已 stash" -ForegroundColor Green
                }
                "c" {
                    git add -A
                    git commit -m "chore: pre-rollback snapshot $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
                    Write-Host "[OK] 已 commit" -ForegroundColor Green
                }
                "r" {
                    Write-Host "[WARN] 强制回滚，未提交变更将被覆盖" -ForegroundColor Red
                }
                default {
                    Write-Host "[ABORT] 用户取消" -ForegroundColor Red
                    exit 1
                }
            }
        }
    }

    # 5. 执行回滚
    if ($DryRun) {
        Write-Host ""
        Write-Host "[Dry-Run] 将执行：git checkout $targetRef -- ." -ForegroundColor Cyan
        exit 0
    }

    Write-Host ""
    Write-Host "[Step 1/4] 停止所有服务..." -ForegroundColor Cyan
    & powershell -ExecutionPolicy Bypass -File "$ScriptDir\stop-all.ps1" 2>$null
    Start-Sleep -Seconds 2

    Write-Host "[Step 2/4] 代码回滚：git checkout $targetRef -- ." -ForegroundColor Cyan
    git checkout $targetRef -- .
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] git checkout 失败" -ForegroundColor Red
        exit 1
    }

    Write-Host "[Step 3/4] 依赖回滚：pip install -r requirements.txt" -ForegroundColor Cyan
    pip install -r requirements.txt 2>&1 | Select-Object -Last 5
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] 依赖回滚失败，请手动执行" -ForegroundColor Yellow
    }

    Write-Host "[Step 4/4] 恢复 .env 模板（如不存在）..." -ForegroundColor Cyan
    if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
        Copy-Item ".env.example" ".env"
        Write-Host "  [OK] 已从 .env.example 复制" -ForegroundColor Green
    } else {
        Write-Host "  [SKIP] .env 已存在或 .env.example 不存在" -ForegroundColor Gray
    }

    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Green
    Write-Host "  回滚完成" -ForegroundColor Green
    Write-Host "==========================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  当前状态："
    git log --oneline -1
    Write-Host ""
    Write-Host "  验证："
    Write-Host "    python -m pytest tests/ -v          # 跑测试"
    Write-Host "    python -m py_compile app.py         # 编译验证"
    Write-Host "    powershell -ExecutionPolicy Bypass -File infra\status.ps1   # 服务状态"
    Write-Host ""
}
finally {
    Pop-Location
}
