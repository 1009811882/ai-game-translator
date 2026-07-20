@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM 把所有输出同时写到日志文件，方便排查闪退问题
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

REM 检查 Python
echo. >> "%LOGFILE%"
echo --- 检查 pythonw --- >> "%LOGFILE%"
where pythonw >> "%LOGFILE%" 2>&1
set PYTHONW_FOUND=%errorlevel%

echo. >> "%LOGFILE%"
echo --- 检查 python --- >> "%LOGFILE%"
where python >> "%LOGFILE%" 2>&1
set PYTHON_FOUND=%errorlevel%

echo. >> "%LOGFILE%"
echo pythonw errorlevel: %PYTHONW_FOUND% >> "%LOGFILE%"
echo python  errorlevel: %PYTHON_FOUND% >> "%LOGFILE%"

REM 优先用 pythonw
if %PYTHONW_FOUND%==0 (
    echo. >> "%LOGFILE%"
    echo [启动] 使用 pythonw 启动 client.pyw >> "%LOGFILE%"
    pythonw "client.pyw" >> "%LOGFILE%" 2>&1
    echo pythonw 退出码: %errorlevel% >> "%LOGFILE%"
    if not %errorlevel%==0 (
        echo. >> "%LOGFILE%"
        echo [警告] pythonw 启动失败，尝试用 python 看具体错误 >> "%LOGFILE%"
        echo. >> "%LOGFILE%"
        echo --- 直接用 python 跑 client.pyw 看报错 --- >> "%LOGFILE%"
        python "client.pyw" >> "%LOGFILE%" 2>&1
        echo python 退出码: %errorlevel% >> "%LOGFILE%"
    )
    start notepad "%LOGFILE%"
    exit /b 0
)

REM 回退到 python
if %PYTHON_FOUND%==0 (
    echo. >> "%LOGFILE%"
    echo [启动] 使用 python 启动 client.pyw >> "%LOGFILE%"
    python "client.pyw" >> "%LOGFILE%" 2>&1
    echo python 退出码: %errorlevel% >> "%LOGFILE%"
    start notepad "%LOGFILE%"
    exit /b 0
)

REM 两个都没找到
echo. >> "%LOGFILE%"
echo [错误] 未找到 Python >> "%LOGFILE%"
echo. >> "%LOGFILE%"
echo 请安装 Python 3.8+: https://www.python.org/downloads/ >> "%LOGFILE%"
echo 安装时务必勾选 "Add Python to PATH" >> "%LOGFILE%"
start notepad "%LOGFILE%"
exit /b 1
