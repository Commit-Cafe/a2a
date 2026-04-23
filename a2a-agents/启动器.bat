@echo off
chcp 65001 >nul
echo ========================================
echo   A2A Multi-Agent System
echo   前端版本对比启动器
echo ========================================
echo.
echo 请选择要启动的版本：
echo.
echo [1] 原版 Web UI (web_ui.py)
echo     - 简单朴素的界面
echo     - 基础功能
echo.
echo [2] 增强版 Web UI (web_ui_enhanced.py) ⭐ 推荐
echo     - 渐变色设计
echo     - 动画效果
echo     - 历史记录
echo     - 错误处理
echo.
echo [3] 一键启动（增强版 + Agent）
echo.
set /p choice="请输入选项 (1/2/3): "

if "%choice%"=="1" (
    echo.
    echo [启动] 原版 Web UI...
    python web_ui.py
) else if "%choice%"=="2" (
    echo.
    echo [启动] 增强版 Web UI...
    python web_ui_enhanced.py
) else if "%choice%"=="3" (
    echo.
    echo [启动] 完整系统（Agent + 增强版 Web UI）...
    python run.py web
) else (
    echo.
    echo [错误] 无效的选项！
    pause
)
