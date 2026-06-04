@echo off
chcp 65001 >nul 2>&1

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

:: 加载 .env
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
        if not "%%a"=="" if not "%%a:~0,1%"=="#" (
            set "%%a=%%b"
        )
    )
)

echo [1/3] 启动 3 个 opencode...
start "opencode-glm" /MIN cmd /c "set OPENCODE_CONFIG=%PROJECT_DIR%infra\opencode\config-glm.jsonc && opencode serve --port 4096 --hostname 127.0.0.1 --print-logs"
start "opencode-deepseek" /MIN cmd /c "set OPENCODE_CONFIG=%PROJECT_DIR%infra\opencode\config-deepseek.jsonc && opencode serve --port 4097 --hostname 127.0.0.1 --print-logs"
start "opencode-minimax" /MIN cmd /c "set OPENCODE_CONFIG=%PROJECT_DIR%infra\opencode\config-minimax.jsonc && set MINIMAX_API_KEY=%MINIMAX_API_KEY% && opencode serve --port 4098 --hostname 127.0.0.1 --print-logs"

echo [2/3] 等待 opencode 就绪 (5 秒)...
timeout /t 5 /nobreak >nul

echo [3/3] 启动 3 个 opencode-a2a（独立 bat 文件）...
start "oc-a2a-glm" /MIN "%PROJECT_DIR%start-oc-a2a-glm.bat"
start "oc-a2a-deepseek" /MIN "%PROJECT_DIR%start-oc-a2a-deepseek.bat"
start "oc-a2a-minimax" /MIN "%PROJECT_DIR%start-oc-a2a-minimax.bat"

timeout /t 10 /nobreak >nul

echo [4/4] 启动 Flask Web UI...
start "web-ui" /MIN cmd /c "C:\Users\42151\AppData\Local\Programs\Python\Python312\python.exe app.py"

timeout /t 5 /nobreak >nul

echo.
echo --- 端口检查 ---
powershell -Command "foreach ($p in @(4096,4097,4098,11001,11002,11003,7860)) { $l = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue; if ($l) { Write-Host '[OK] port' $p -ForegroundColor Green } else { Write-Host '[FAIL] port' $p -ForegroundColor Red } }"
echo.
echo 启动完成！Web UI: http://localhost:7860
pause
