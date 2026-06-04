@echo off
REM ============================================================
REM  opencode-a2a GLM Agent PoC 启动脚本
REM  - Runtime: opencode serve on 127.0.0.1:4096
REM  - A2A Adapter: opencode-a2a serve on 127.0.0.1:11001
REM  - Provider: zai-coding-plan/glm-5.1 (GLM-5.1)
REM  - Fix: 通过 OPENCODE_CONFIG 指定 provider 配置（含 model 字段）
REM ============================================================

REM 把 uv tool 安装路径加入 PATH（解决 Start-Process PATH 丢失）
set "PATH=%USERPROFILE%\.local\bin;C:\Users\42151\AppData\Roaming\npm;%PATH%"

REM --- 先启动 opencode serve（带显式模型参数）---
echo ============================================================
echo  Starting opencode serve (GLM) on port 4096 ...
echo  Model: zai-coding-plan/glm-5.1
echo ============================================================
echo.

set OPENCODE_CONFIG=%~dp0..\opencode\config-glm.jsonc
start /b opencode serve --hostname 127.0.0.1 --port 4096

REM 等待 opencode 启动就绪
timeout /t 5 /nobreak >nul

REM --- 再启动 opencode-a2a adapter ---
set OPENCODE_BASE_URL=http://127.0.0.1:4096
set A2A_HOST=127.0.0.1
set A2A_PORT=11001
set A2A_PUBLIC_URL=http://127.0.0.1:11001
set A2A_TITLE=GLM-Agent
set A2A_BEARER_TOKEN=dev-poc-token-001
set A2A_STATIC_AUTH_CREDENTIALS=[{"scheme":"bearer","token":"dev-poc-token-001","principal":"automation"}]
set OPENCODE_WORKSPACE_ROOT=D:\trae_Dproject3\shared-workspace
set A2A_TASK_STORE_DATABASE_URL=sqlite+aiosqlite:///./opencode-a2a-glm.db
set A2A_STREAM_SSE_PING_SECONDS=15

cd /d D:\trae_Dproject3\a2a-project\a2a-agents

echo ============================================================
echo  Starting opencode-a2a (GLM Agent) on port 11001
echo  OPENCODE_BASE_URL=%OPENCODE_BASE_URL%
echo  Workspace: %OPENCODE_WORKSPACE_ROOT%
echo  Token: %A2A_BEARER_TOKEN%
echo ============================================================
echo.

opencode-a2a serve
