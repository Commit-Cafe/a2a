@echo off
chcp 65001 >nul 2>&1
title A2A Multi-Agent System - 停止所有服务

echo ============================================================
echo   A2A Multi-Agent System - 停止所有服务
echo ============================================================
echo.

echo [1/2] 关闭所有服务窗口...
taskkill /FI "WINDOWTITLE eq opencode-glm" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq opencode-deepseek" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq opencode-minimax" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq oc-a2a-glm" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq oc-a2a-deepseek" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq oc-a2a-minimax" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq web-ui" /F >nul 2>&1

echo [2/2] 清理残留端口进程...
for %%p in (4096 4097 4098 11001 11002 11003 7860) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%%p " ^| findstr "LISTENING" 2^>nul') do (
        taskkill /PID %%a /F >nul 2>&1
    )
)

echo.
echo 所有服务已停止。
pause
