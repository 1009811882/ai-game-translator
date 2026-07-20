@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM 把所有输出同时写到日志文件，方便排查闪退问题
REM 重要：必须用 python（不是 pythonw），否则无法捕获报错
set "LOGFILE=%~dp0启动日志.txt"
echo ============================================ > "%LOGFILE%"
echo  启动时间: %DATE% %TIME% >> "%LOGFILE%"
echo  当前目录: %CD% >> "%LOGFILE%"
echo  bat 路径: %~dp0 >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo. >> "%LOGFILE%"

REM 检查 client.pyw
if not exist "client.pyw" (
    echo [错误] 当前目录找不到 client.pyw >> "%LOGFILE%"
    echo 当前目录: %CD% >> "%LOGFILE%"
    echo 请确保 .bat 和 client.pyw 在同一目录 >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)
echo [OK] client.pyw 存在 >> "%LOGFILE%"

REM 检查 Python（必须用 python，不能用 pythonw，否则抓不到报错）
echo. >> "%LOGFILE%"
echo --- 检查 python --- >> "%LOGFILE%"
where python >> "%LOGFILE%" 2>&1
set PYTHON_FOUND=%errorlevel%
echo python errorlevel: %PYTHON_FOUND% >> "%LOGFILE%"

if not %PYTHON_FOUND%==0 (
    echo. >> "%LOGFILE%"
    echo [错误] 未找到 python >> "%LOGFILE%"
    echo. >> "%LOGFILE%"
    echo 请安装 Python 3.8+: https://www.python.org/downloads/ >> "%LOGFILE%"
    echo 安装时务必勾选 "Add Python to PATH" >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 1
)

REM 检查 Python 版本
echo. >> "%LOGFILE%"
echo --- Python 版本 --- >> "%LOGFILE%"
python --version >> "%LOGFILE%" 2>&1

REM 检查 tkinterdnd2
echo. >> "%LOGFILE%"
echo --- 检查 tkinterdnd2 --- >> "%LOGFILE%"
python -c "import tkinterdnd2; print('tkinterdnd2 OK:', tkinterdnd2.__file__)" >> "%LOGFILE%" 2>&1

REM 用 python 启动 client.pyw，捕获所有报错
echo. >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo --- 启动 client.pyw --- >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
python "client.pyw" >> "%LOGFILE%" 2>&1
echo. >> "%LOGFILE%"
echo client.pyw 退出码: %errorlevel% >> "%LOGFILE%"

REM 自动打开日志
start notepad "%LOGFILE%"
