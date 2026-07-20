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

REM 检查 tkinterdnd2，缺失则自动安装
echo. >> "%LOGFILE%"
echo --- 检查 tkinterdnd2 --- >> "%LOGFILE%"
python -c "import tkinterdnd2" >> "%LOGFILE%" 2>&1
if not %errorlevel%==0 (
    echo [警告] tkinterdnd2 未安装，正在自动安装... >> "%LOGFILE%"
    echo. >> "%LOGFILE%"
    echo --- 开始安装 tkinterdnd2 --- >> "%LOGFILE%"
    python -m pip install tkinterdnd2 >> "%LOGFILE%" 2>&1
    set INSTALL_RC=%errorlevel%
    echo pip install 退出码: %INSTALL_RC% >> "%LOGFILE%"
    if not %INSTALL_RC%==0 (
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
    if not %errorlevel%==0 (
        echo [错误] 安装后仍无法 import tkinterdnd2 >> "%LOGFILE%"
        echo 可能装到了不同的 Python，请检查 PATH >> "%LOGFILE%"
        start notepad "%LOGFILE%"
        exit /b 1
    )
) else (
    echo [OK] tkinterdnd2 已安装 >> "%LOGFILE%"
)

REM 用 python 启动 client.pyw，捕获所有报错
echo. >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo --- 启动 client.pyw --- >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
python "client.pyw" >> "%LOGFILE%" 2>&1
echo. >> "%LOGFILE%"
echo client.pyw 退出码: %errorlevel% >> "%LOGFILE%"

REM 退出码非 0 才弹日志（GUI 正常关闭时退出码可能是 0，不需要看日志）
if not %errorlevel%==0 (
    start notepad "%LOGFILE%"
)
