@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo  Unity 翻译工具 - 打包脚本
echo  生成可分发的 client.exe（无需装 Python）
echo ============================================
echo.

REM 检查 Python
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先安装 Python 3.8+ 并加入 PATH
    echo 下载: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM 检查 client.spec
if not exist "client.spec" (
    echo [错误] 当前目录找不到 client.spec
    echo 请确保在项目根目录运行此脚本
    pause
    exit /b 1
)

REM 检查关键资源文件
echo --- 检查资源文件 ---
set MISSING=0
for %%f in (client.pyw translate_server.py install.py injector.py nwjs_hook.js ^
            BepInEx-IL2CPP.zip BepInEx-Mono.zip BepInEx-Mono-x64.zip ^
            XUAT-IL2CPP.zip XUAT-Mono.zip nw.exe version.dll) do (
    if not exist "%%f" (
        echo   [缺失] %%f
        set MISSING=1
    ) else (
        echo   [OK] %%f
    )
)
if not exist "Textractor" (
    echo   [缺失] Textractor\
    set MISSING=1
) else (
    echo   [OK] Textractor\
)
if "%MISSING%"=="1" (
    echo.
    echo [错误] 有资源文件缺失，无法打包
    pause
    exit /b 1
)
echo.

REM 安装打包依赖
echo --- 安装/更新打包依赖 ---
python -m pip install --upgrade pyinstaller tkinterdnd2
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络
    pause
    exit /b 1
)
echo.

REM 清理旧产物
echo --- 清理旧打包产物 ---
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
echo   已清理 build/ dist/
echo.

REM 执行打包
echo --- 开始打包（PyInstaller）---
echo 这可能需要几分钟，请耐心等待...
echo.
pyinstaller client.spec
if errorlevel 1 (
    echo.
    echo [错误] PyInstaller 打包失败
    pause
    exit /b 1
)
echo.
echo [OK] PyInstaller 打包完成
echo.

REM 检查产物
if not exist "dist\client\client.exe" (
    echo [错误] 打包后未找到 dist\client\client.exe
    pause
    exit /b 1
)
if not exist "dist\translate_server.exe" (
    echo [错误] 打包后未找到 dist\translate_server.exe
    pause
    exit /b 1
)

REM 把 translate_server.exe 拷到 client 目录（与 client.exe 同级）
echo --- 整理产物 ---
copy /Y "dist\translate_server.exe" "dist\client\translate_server.exe" >nul
if errorlevel 1 (
    echo [错误] 复制 translate_server.exe 失败
    pause
    exit /b 1
)
echo [OK] translate_server.exe 已拷到 dist\client\
echo.

REM 把 README 也拷进分发包
if exist "README.txt" (
    copy /Y "README.txt" "dist\client\README.txt" >nul
    echo [OK] README.txt 已拷到 dist\client\
)

REM 清理多余的 translate_server.exe（已拷走，根目录的不需要）
if exist "dist\translate_server.exe" del "dist\translate_server.exe"

echo ============================================
echo  打包成功！
echo ============================================
echo.
echo 分发包位置: dist\client\
echo.
echo 分发包内容:
dir /b "dist\client\" | findstr /v "^_internal$"
echo   + _internal\ （依赖与资源）
echo.
echo 分发方式:
echo   把整个 dist\client\ 文件夹打包成 zip 发给用户
echo   用户解压后双击 client.exe 即可使用
echo   无需安装 Python 或任何依赖
echo.
echo 首次使用提示:
echo   新用户首次启动会弹窗提示配置 DeepSeek API Key
echo   点右上角 ⚙ 按钮填入自己的 key 即可
echo.
pause
