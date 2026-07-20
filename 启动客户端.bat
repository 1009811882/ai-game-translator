@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM 优先用 pythonw（无控制台窗口），回退到 python，都没有则提示安装
where pythonw >nul 2>&1 && (
    start "" pythonw "client.pyw"
    exit /b
)
where python >nul 2>&1 && (
    start "" python "client.pyw"
    exit /b
)

echo [错误] 未找到 Python，请先安装 Python 3.8 或更高版本并加入 PATH。
echo 下载地址: https://www.python.org/downloads/
echo.
pause
