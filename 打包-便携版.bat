@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo  Unity 翻译工具 - 便携版打包脚本
echo  生成免安装 Python 的分发包
echo ============================================
echo.
echo 原理: 把 Python 嵌入式版 + tkinter + tkinterdnd2 + 项目文件
echo       组装成一个文件夹，用户双击 启动翻译工具.bat 即可使用
echo.

REM ===== config =====
set "PY_VER=3.11.9"
set "EMBED_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-embed-amd64.zip"
set "FULL_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-amd64.zip"
set "GETPIP_URL=https://bootstrap.pypa.io/get-pip.py"
set "DIST_DIR=dist\unity-auto-translator"
set "WORK_DIR=_build_portable"

REM ===== check source files =====
echo --- 1. 检查项目源文件 ---
set MISSING=0
for %%f in (client.pyw translate_server.py install.py injector.py nwjs_hook.js ^
            BepInEx-IL2CPP.zip BepInEx-Mono.zip BepInEx-Mono-x64.zip ^
            XUAT-IL2CPP.zip XUAT-Mono.zip nw.exe version.dll) do (
    if not exist "%%f" (
        echo   [缺失] %%f
        set MISSING=1
    )
)
if not exist "Textractor" (
    echo   [缺失] Textractor\
    set MISSING=1
)
if "%MISSING%"=="1" (
    echo.
    echo [错误] 项目文件缺失，无法打包
    pause
    exit /b 1
)
echo   [OK] 项目文件齐全
echo.

REM ===== check curl available =====
where curl >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 curl，请用 Windows 10+ 或安装 curl
    pause
    exit /b 1
)

REM ===== check powershell Expand-Archive =====
where powershell >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 powershell
    pause
    exit /b 1
)

REM ===== clean old build =====
echo --- 2. 清理旧产物 ---
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
if exist "%WORK_DIR%" rmdir /s /q "%WORK_DIR%"
echo   已清理
echo.

REM ===== prepare work dir =====
mkdir "%WORK_DIR%"
mkdir "%WORK_DIR%\embed"
mkdir "%WORK_DIR%\full"
cd "%WORK_DIR%"

REM ===== download python embeddable =====
echo --- 3. 下载 Python %PY_VER% 嵌入式版 ---
echo 下载地址: %EMBED_URL%
curl -L -o embed.zip "%EMBED_URL%"
if errorlevel 1 (
    echo [错误] 下载嵌入式版失败
    pause
    exit /b 1
)
echo   [OK] 下载完成
echo.

REM ===== download full python (for tkinter) =====
echo --- 4. 下载 Python %PY_VER% 完整版（提取 tkinter 用）---
echo 下载地址: %FULL_URL%
echo 文件较大（约 33MB），请耐心等待...
curl -L -o full.zip "%FULL_URL%"
if errorlevel 1 (
    echo [错误] 下载完整版失败
    pause
    exit /b 1
)
echo   [OK] 下载完成
echo.

REM ===== extract embeddable to dist\python =====
echo --- 5. 解压嵌入式版 ---
powershell -Command "Expand-Archive -Path 'embed.zip' -DestinationPath 'embed' -Force"
if errorlevel 1 (
    echo [错误] 解压嵌入式版失败
    pause
    exit /b 1
)
echo   [OK] 解压完成
dir /b embed
echo.

REM ===== extract full python =====
echo --- 6. 解压完整版（用于提取 tkinter）---
powershell -Command "Expand-Archive -Path 'full.zip' -DestinationPath 'full' -Force"
if errorlevel 1 (
    echo [错误] 解压完整版失败
    pause
    exit /b 1
)
echo   [OK] 解压完成
echo.

REM ===== copy tkinter files from full to embed =====
echo --- 7. 集成 tkinter ---

REM 7a. _tkinter.pyd + tcl/tk dll -> embed root (flat)
echo   复制 _tkinter.pyd, tcl86t.dll, tk86t.dll 到 python 根目录
copy /Y "full\DLLs\_tkinter.pyd" "embed\_tkinter.pyd" >nul
copy /Y "full\DLLs\tcl86t.dll" "embed\tcl86t.dll" >nul
copy /Y "full\DLLs\tk86t.dll" "embed\tk86t.dll" >nul
if errorlevel 1 (
    echo [错误] 复制 tkinter 二进制失败
    pause
    exit /b 1
)

REM 7b. Lib\tkinter\ -> embed\Lib\tkinter\
echo   复制 Lib\tkinter\ 纯 Python 包
xcopy /E /I /Y "full\Lib\tkinter" "embed\Lib\tkinter" >nul
if errorlevel 1 (
    echo [错误] 复制 tkinter 包失败
    pause
    exit /b 1
)

REM 7c. tcl\ -> embed\tcl\
echo   复制 tcl\ 脚本库
xcopy /E /I /Y "full\tcl" "embed\tcl" >nul
if errorlevel 1 (
    echo [错误] 复制 tcl 目录失败
    pause
    exit /b 1
)
echo   [OK] tkinter 集成完成
echo.

REM ===== rewrite python311._pth =====
echo --- 8. 配置 python311._pth ---
(
echo python311.zip
echo .
echo Lib
echo Lib\site-packages
echo.
echo # Uncomment to run site.main() (automatically imported by site)
echo import site
) > "embed\python311._pth"
echo   [OK] _pth 已配置
type embed\python311._pth
echo.

REM ===== install pip =====
echo --- 9. 安装 pip ---
curl -L -o get-pip.py "%GETPIP_URL%"
if errorlevel 1 (
    echo [错误] 下载 get-pip.py 失败
    pause
    exit /b 1
)
pushd embed
..\embed\python.exe ..\get-pip.py
if errorlevel 1 (
    echo [错误] pip 安装失败
    popd
    pause
    exit /b 1
)
popd
echo   [OK] pip 安装完成
echo.

REM ===== install tkinterdnd2 =====
echo --- 10. 安装 tkinterdnd2 ---
pushd embed
..\embed\python.exe -m pip install tkinterdnd2
if errorlevel 1 (
    echo [错误] tkinterdnd2 安装失败
    popd
    pause
    exit /b 1
)
popd
echo   [OK] tkinterdnd2 安装完成
echo.

REM ===== verify tkinter and tkinterdnd2 =====
echo --- 11. 验证 tkinter + tkinterdnd2 ---
pushd embed
..\embed\python.exe -c "import tkinter; print('tkinter', tkinter.TkVersion)"
if errorlevel 1 (
    echo [错误] tkinter 验证失败
    popd
    pause
    exit /b 1
)
..\embed\python.exe -c "import tkinterdnd2; print('tkinterdnd2 OK')"
if errorlevel 1 (
    echo [错误] tkinterdnd2 验证失败
    popd
    pause
    exit /b 1
)
popd
echo   [OK] 验证通过
echo.

REM ===== assemble distribution =====
cd /d "%~dp0"
echo --- 12. 组装分发包 ---
mkdir "%DIST_DIR%"

REM 12a. python 目录
echo   复制便携 Python...
xcopy /E /I /Y "%WORK_DIR%\embed" "%DIST_DIR%\python" >nul

REM 12b. 项目源码
echo   复制项目文件...
copy /Y "client.pyw" "%DIST_DIR%\" >nul
copy /Y "translate_server.py" "%DIST_DIR%\" >nul
copy /Y "install.py" "%DIST_DIR%\" >nul
copy /Y "injector.py" "%DIST_DIR%\" >nul
copy /Y "nwjs_hook.js" "%DIST_DIR%\" >nul

REM 12c. 资源文件
echo   复制资源文件...
copy /Y "BepInEx-IL2CPP.zip" "%DIST_DIR%\" >nul
copy /Y "BepInEx-Mono.zip" "%DIST_DIR%\" >nul
copy /Y "BepInEx-Mono-x64.zip" "%DIST_DIR%\" >nul
copy /Y "XUAT-IL2CPP.zip" "%DIST_DIR%\" >nul
copy /Y "XUAT-Mono.zip" "%DIST_DIR%\" >nul
copy /Y "nw.exe" "%DIST_DIR%\" >nul
copy /Y "version.dll" "%DIST_DIR%\" >nul

REM 12d. Textractor
echo   复制 Textractor...
xcopy /E /I /Y "Textractor" "%DIST_DIR%\Textractor" >nul

REM 12e. 启动器 + README
echo   复制启动器和文档...
copy /Y "启动翻译工具.bat" "%DIST_DIR%\" >nul
copy /Y "README.txt" "%DIST_DIR%\" >nul
echo   [OK] 分发包组装完成
echo.

REM ===== cleanup work dir =====
echo --- 13. 清理临时文件 ---
rmdir /s /q "%WORK_DIR%"
echo   已清理 %WORK_DIR%
echo.

REM ===== final size =====
echo --- 14. 分发包大小 ---
powershell -Command "$size = (Get-ChildItem -Recurse '%DIST_DIR%' | Measure-Object -Property Length -Sum).Sum; Write-Host ('  分发包总大小: ' + [math]::Round($size/1MB, 1) + ' MB')"
echo.

echo ============================================
echo  打包成功！
echo ============================================
echo.
echo 分发包位置: %DIST_DIR%\
echo.
echo 分发包结构:
echo   unity-auto-translator\
echo     启动翻译工具.bat   ← 用户双击这个
echo     client.pyw         ← 主程序
echo     python\            ← 便携 Python（含 tkinter + tkinterdnd2）
echo     *.zip / nw.exe     ← 翻译框架资源
echo     Textractor\        ← VN 文字钩子
echo     README.txt
echo.
echo 分发方式:
echo   把 dist\unity-auto-translator\ 整个文件夹打包成 zip 发给用户
echo   用户解压后双击 启动翻译工具.bat 即可使用
echo   无需安装 Python 或任何依赖
echo.
echo 验证:
echo   双击 %DIST_DIR%\启动翻译工具.bat 应弹出 GUI 窗口
echo.
pause
