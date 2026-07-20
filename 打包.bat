@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo  Unity 翻译工具 - 打包脚本
echo  生成可分发的 client.exe（无需装 Python）
echo ============================================
echo.

REM ===== check python =====
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先安装 Python 3.8+ 并加入 PATH
    echo 下载: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM ===== diagnose python env (avoid dual-python dll mismatch) =====
echo --- Python 环境诊断 ---
python -c "import sys; print('Python 路径:', sys.executable); print('Python 版本:', sys.version)"
echo.
echo PATH 中的 python:
where python
echo.

REM ===== check client.spec =====
if not exist "client.spec" (
    echo [错误] 当前目录找不到 client.spec
    echo 请确保在项目根目录运行此脚本
    pause
    exit /b 1
)

REM ===== check resource files =====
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

REM ===== install build deps (use current python's pip to avoid wrong python) =====
echo --- 安装/更新打包依赖 ---
python -m pip install --upgrade pyinstaller tkinterdnd2
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络
    pause
    exit /b 1
)

REM ===== verify pyinstaller is on current python =====
echo.
echo --- 验证 PyInstaller 归属 ---
python -c "import PyInstaller; print('PyInstaller 版本:', PyInstaller.__version__); print('安装位置:', PyInstaller.__file__)"
if errorlevel 1 (
    echo [错误] 当前 python 找不到 PyInstaller，可能装到了别的 Python
    echo 请检查系统里的多个 Python，建议卸载多余的，只保留一个
    pause
    exit /b 1
)
echo.

REM ===== clean old artifacts and pyinstaller cache =====
echo --- 清理旧产物和缓存 ---
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
echo   已清理 build/ dist/
rmdir /s /q "%LOCALAPPDATA%\pyinstaller" 2>nul
rmdir /s /q "%APPDATA%\pyinstaller" 2>nul
echo   已清理 PyInstaller 缓存
echo.

REM ===== run pyinstaller with --clean to avoid cache pollution =====
echo --- 开始打包（PyInstaller）---
echo 这可能需要几分钟，请耐心等待...
echo.
python -m PyInstaller --clean --noconfirm client.spec
if errorlevel 1 (
    echo.
    echo [错误] PyInstaller 打包失败
    pause
    exit /b 1
)
echo.
echo [OK] PyInstaller 打包完成
echo.

REM ===== check outputs =====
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

REM ===== verify python3xx.dll is in _internal =====
echo --- 验证 Python DLL ---
set DLL_OK=0
for %%v in (311 312 313 310 39 38) do (
    if exist "dist\client\_internal\python%%v.dll" (
        echo   [OK] 找到 python%%v.dll
        set DLL_OK=1
    )
)
if not "%DLL_OK%"=="1" (
    echo   [警告] _internal\ 下没找到任何 python3xx.dll
    echo   这会导致 client.exe 启动时报 "Failed to load Python DLL"
    echo   dist\client\_internal\ 内容:
    dir /b "dist\client\_internal\*.dll" 2>nul
    pause
    exit /b 1
)
echo.

REM ===== copy translate_server.exe into client folder =====
echo --- 整理产物 ---
copy /Y "dist\translate_server.exe" "dist\client\translate_server.exe" >nul
if errorlevel 1 (
    echo [错误] 复制 translate_server.exe 失败
    pause
    exit /b 1
)
echo [OK] translate_server.exe 已拷到 dist\client\
echo.

REM ===== copy README into distribution =====
if exist "README.txt" (
    copy /Y "README.txt" "dist\client\README.txt" >nul
    echo [OK] README.txt 已拷到 dist\client\
)

REM ===== remove redundant translate_server.exe in dist root =====
if exist "dist\translate_server.exe" del "dist\translate_server.exe"

echo ============================================
echo  打包成功！
echo ============================================
echo.
echo 分发包位置: dist\client\
echo.
echo 分发包内容:
dir /b "dist\client\" | findstr /v "^_internal$"
echo   + _internal\ （依赖与资源，含 python3xx.dll）
echo.
echo 验证分发包:
echo   1. 双击 dist\client\client.exe 应弹出 GUI 窗口
echo   2. 首次启动会提示配置 API Key
echo   3. 如果报 "Failed to load Python DLL"，说明环境仍有问题
echo.
echo 分发方式:
echo   把整个 dist\client\ 文件夹打包成 zip 发给用户
echo   用户解压后双击 client.exe 即可使用
echo   无需安装 Python 或任何依赖
echo.
pause
