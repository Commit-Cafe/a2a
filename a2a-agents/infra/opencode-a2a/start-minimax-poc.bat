@echo off
REM ============================================================
REM  opencode-a2a MiniMax Agent PoC 启动脚本
REM  - Runtime: opencode serve on 127.0.0.1:4098
REM  - A2A Adapter: opencode-a2a serve on 127.0.0.1:11003
REM  - Provider: minimax/MiniMax-M3
REM ============================================================

REM 把 uv tool / npm 安装路径加入 PATH
set "PATH=%USERPROFILE%\.local\bin;C:\Users\42151\AppData\Roaming\npm;%PATH%"

REM --- 先启动 opencode serve（带显式模型参数）---
echo ============================================================
echo  Starting opencode serve (MiniMax) on port 4098 ...
echo  Model: minimax/MiniMax-M3
echo ============================================================
echo.

set OPENCODE_CONFIG=%~dp0..\opencode\config-minimax.jsonc
start /b opencode serve --hostname 127.0.0.1 --port 4098

REM 等待 opencode 启动就绪
timeout /t 5 /nobreak >nul

REM --- 再启动 opencode-a2a adapter ---
set OPENCODE_BASE_URL=http://127.0.0.1:4098
set A2A_HOST=127.0.0.1
set A2A_PORT=11003
set A2A_PUBLIC_URL=http://127.0.0.1:11003
set A2A_TITLE=MiniMax-Agent
set A2A_BEARER_TOKEN=dev-poc-token-003
set A2A_STATIC_AUTH_CREDENTIALS=[{"scheme":"bearer","token":"dev-poc-token-003","principal":"minimax-agent"}]
set OPENCODE_WORKSPACE_ROOT=D:\trae_Dproject3\shared-workspace
set A2A_TASK_STORE_DATABASE_URL=sqlite+aiosqlite:///./opencode-a2a-minimax.db
set A2A_STREAM_SSE_PING_SECONDS=15

cd /d D:\trae_Dproject3\a2a-project\a2a-agents

echo ============================================================
echo  Starting opencode-a2a (MiniMax Agent) on port 11003
echo  OPENCODE_BASE_URL=%OPENCODE_BASE_URL%
echo  Workspace: %OPENCODE_WORKSPACE_ROOT%
echo  Token: %A2A_BEARER_TOKEN%
echo ============================================================
echo.

opencode-a2a serve
