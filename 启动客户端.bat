@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo  Unity 游戏日-中翻译工具 启动器
echo ============================================
echo.

REM 检查 client.pyw 是否存在
if not exist "client.pyw" (
    echo [错误] 当前目录找不到 client.pyw
    echo 请确保这个 .bat 文件和 client.pyw 在同一目录
    echo 当前目录: %CD%
    echo.
    pause
    exit /b 1
)

REM 优先用 pythonw（无控制台窗口）
where pythonw >nul 2>nul
if %errorlevel%==0 (
    echo [启动] 使用 pythonw 启动...
    start "" pythonw "client.pyw"
    exit /b 0
)

REM 回退到 python
where python >nul 2>nul
if %errorlevel%==0 (
    echo [启动] 使用 python 启动...
    start "" python "client.pyw"
    exit /b 0
)

echo.
echo [错误] 未找到 Python！
echo.
echo 本程序需要 Python 3.8 或更高版本。
echo.
echo 请按以下步骤安装：
echo   1. 访问 https://www.python.org/downloads/
echo   2. 下载 Python 3.10 或 3.11
echo   3. 安装时务必勾选 "Add Python to PATH"
echo   4. 安装后重新双击本启动器
echo.
echo 或者使用打包好的 client.exe（无需安装 Python）。
echo.
pause
exit /b 1
