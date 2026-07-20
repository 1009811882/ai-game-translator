@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ============================================
REM  Unity 翻译工具启动器（便携版）
REM  用内置的便携 Python 启动 client.pyw
REM ============================================

REM ===== check portable python exists =====
if not exist "python\python.exe" (
    echo [错误] 找不到便携 Python: python\python.exe
    echo 请确保分发包完整，python\ 目录存在
    pause
    exit /b 1
)

REM ===== check client.pyw exists =====
if not exist "client.pyw" (
    echo [错误] 找不到 client.pyw
    echo 请确保分发包完整
    pause
    exit /b 1
)

REM ===== launch with portable pythonw (no console window) =====
REM 用 pythonw.exe 避免黑色 cmd 窗口跟着 GUI
if exist "python\pythonw.exe" (
    start "" "python\pythonw.exe" "client.pyw"
    exit /b 0
)

REM ===== fallback to python.exe =====
start "" "python\python.exe" "client.pyw"
exit /b 0
