@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "LOGFILE=%~dp0启动日志.txt"
echo ============================================ > "%LOGFILE%"
echo  启动时间: %DATE% %TIME% >> "%LOGFILE%"
echo  当前目录: %CD% >> "%LOGFILE%"
echo  bat 路径: %~dp0 >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo. >> "%LOGFILE%"

REM ===== check client.pyw =====
if not exist "client.pyw" (
    echo [错误] 当前目录找不到 client.pyw >> "%LOGFILE%"
    echo 当前目录: %CD% >> "%LOGFILE%"
    echo 请确保 .bat 和 client.pyw 在同一目录 >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)
echo [OK] client.pyw 存在 >> "%LOGFILE%"

REM ===== check python (must use python, not pythonw, to capture errors) =====
echo. >> "%LOGFILE%"
echo --- 检查 python --- >> "%LOGFILE%"
where python >> "%LOGFILE%" 2>&1
if errorlevel 1 (
    echo. >> "%LOGFILE%"
    echo [错误] 未找到 python >> "%LOGFILE%"
    echo. >> "%LOGFILE%"
    echo 请安装 Python 3.8+: https://www.python.org/downloads/ >> "%LOGFILE%"
    echo 安装时务必勾选 "Add Python to PATH" >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)

REM ===== check python version =====
echo. >> "%LOGFILE%"
echo --- Python 版本 --- >> "%LOGFILE%"
python --version >> "%LOGFILE%" 2>&1

REM ===== check tkinterdnd2, auto-install if missing =====
echo. >> "%LOGFILE%"
echo --- 检查 tkinterdnd2 --- >> "%LOGFILE%"
python -c "import tkinterdnd2" >> "%LOGFILE%" 2>&1
if errorlevel 1 goto :install_tkdnd
echo [OK] tkinterdnd2 已安装 >> "%LOGFILE%"
goto :start_client

:install_tkdnd
echo [警告] tkinterdnd2 未安装，正在自动安装... >> "%LOGFILE%"
echo. >> "%LOGFILE%"
echo --- 开始安装 tkinterdnd2 --- >> "%LOGFILE%"
python -m pip install tkinterdnd2 >> "%LOGFILE%" 2>&1
if errorlevel 1 (
    echo. >> "%LOGFILE%"
    echo [错误] tkinterdnd2 自动安装失败 >> "%LOGFILE%"
    echo 请手动执行: python -m pip install tkinterdnd2 >> "%LOGFILE%"
    echo 或检查网络连接 >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)
echo. >> "%LOGFILE%"
echo --- 再次验证 tkinterdnd2 --- >> "%LOGFILE%"
python -c "import tkinterdnd2; print('tkinterdnd2 OK')" >> "%LOGFILE%" 2>&1
if errorlevel 1 (
    echo [错误] 安装后仍无法 import tkinterdnd2 >> "%LOGFILE%"
    echo 可能装到了不同的 Python，请检查 PATH >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)

:start_client
REM ===== launch client.pyw with python to capture errors =====
echo. >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo --- 启动 client.pyw --- >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
python "client.pyw" >> "%LOGFILE%" 2>&1
set CLIENT_RC=%errorlevel%
echo. >> "%LOGFILE%"
echo client.pyw 退出码: %CLIENT_RC% >> "%LOGFILE%"

REM ===== only show log if client exited with error =====
if not "%CLIENT_RC%"=="0" (
    start notepad "%LOGFILE%"
)

exit /b %CLIENT_RC%
