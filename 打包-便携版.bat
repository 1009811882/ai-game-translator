@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ============================================
REM 把所有输出同时写到日志文件，防止窗口消失看不到错误
REM ============================================
set "LOGFILE=%~dp0打包-便携版-日志.txt"
echo ============================================ > "%LOGFILE%"
echo  便携版打包日志 %DATE% %TIME% >> "%LOGFILE%"
echo  当前目录: %CD% >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"

REM ===== config =====
set "PY_VER=3.11.9"
set "EMBED_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-embed-amd64.zip"
set "FULL_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-amd64.zip"
set "GETPIP_URL=https://bootstrap.pypa.io/get-pip.py"
set "DIST_DIR=dist\unity-auto-translator"
set "WORK_DIR=_build_portable"

echo --- 1. 检查项目源文件 --- >> "%LOGFILE%"
set MISSING=0
for %%f in (client.pyw translate_server.py install.py injector.py nwjs_hook.js ^
            BepInEx-IL2CPP.zip BepInEx-Mono.zip BepInEx-Mono-x64.zip ^
            XUAT-IL2CPP.zip XUAT-Mono.zip nw.exe version.dll) do (
    if not exist "%%f" (
        echo   [缺失] %%f >> "%LOGFILE%"
        set MISSING=1
    )
)
if not exist "Textractor" (
    echo   [缺失] Textractor\ >> "%LOGFILE%"
    set MISSING=1
)
if "%MISSING%"=="1" (
    echo [错误] 项目文件缺失，无法打包 >> "%LOGFILE%"
    type "%LOGFILE%"
    pause
    exit /b 1
)
echo   [OK] 项目文件齐全 >> "%LOGFILE%"

REM ===== check curl =====
where curl >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 curl >> "%LOGFILE%"
    type "%LOGFILE%"
    pause
    exit /b 1
)

REM ===== step 2: clean =====
echo --- 2. 清理旧产物 --- >> "%LOGFILE%"
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
if exist "%WORK_DIR%" rmdir /s /q "%WORK_DIR%"
mkdir "%WORK_DIR%"
mkdir "%WORK_DIR%\embed"
mkdir "%WORK_DIR%\full"
cd "%WORK_DIR%"
echo   [OK] 工作目录已创建: %CD% >> "%~dp0%LOGFILE%"

REM ===== step 3: download embed =====
echo --- 3. 下载 Python 嵌入式版 --- >> "%~dp0%LOGFILE%"
if exist "embed.zip" (
    echo   embed.zip 已存在，跳过下载 >> "%~dp0%LOGFILE%"
) else (
    curl -L -o embed.zip "%EMBED_URL%"
    if errorlevel 1 (
        echo [错误] 下载嵌入式版失败 >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] 嵌入式版下载完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 4: download full =====
echo --- 4. 下载 Python 完整版 --- >> "%~dp0%LOGFILE%"
if exist "full.zip" (
    echo   full.zip 已存在，跳过下载 >> "%~dp0%LOGFILE%"
) else (
    echo   下载完整版（约33MB），请耐心等待... >> "%~dp0%LOGFILE%"
    curl -L -o full.zip "%FULL_URL%"
    if errorlevel 1 (
        echo [错误] 下载完整版失败 >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] 完整版下载完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 5: extract embed =====
echo --- 5. 解压嵌入式版 --- >> "%~dp0%LOGFILE%"
if exist "embed\python.exe" (
    echo   embed 已解压，跳过 >> "%~dp0%LOGFILE%"
) else (
    powershell -Command "Expand-Archive -Path 'embed.zip' -DestinationPath 'embed' -Force"
    if errorlevel 1 (
        echo [错误] 解压嵌入式版失败 >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] 嵌入式版解压完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 6: extract full =====
echo --- 6. 解压完整版 --- >> "%~dp0%LOGFILE%"
if exist "full\DLLs" (
    echo   full 已解压，跳过 >> "%~dp0%LOGFILE%"
) else (
    powershell -Command "Expand-Archive -Path 'full.zip' -DestinationPath 'full' -Force"
    if errorlevel 1 (
        echo [错误] 解压完整版失败 >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] 完整版解压完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 7: integrate tkinter =====
echo --- 7. 集成 tkinter --- >> "%~dp0%LOGFILE%"

REM 7a. _tkinter.pyd + tcl/tk dll -> embed root
if not exist "embed\_tkinter.pyd" (
    if exist "full\DLLs\_tkinter.pyd" (
        copy /Y "full\DLLs\_tkinter.pyd" "embed\_tkinter.pyd" >> "%~dp0%LOGFILE%"
        echo   [OK] 复制 _tkinter.pyd >> "%~dp0%LOGFILE%"
    ) else (
        echo [错误] 找不到 full\DLLs\_tkinter.pyd >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
) else (
    echo   _tkinter.pyd 已存在，跳过 >> "%~dp0%LOGFILE%"
)

if not exist "embed\tcl86t.dll" (
    copy /Y "full\DLLs\tcl86t.dll" "embed\tcl86t.dll" >> "%~dp0%LOGFILE%"
    echo   [OK] 复制 tcl86t.dll >> "%~dp0%LOGFILE%"
) else (
    echo   tcl86t.dll 已存在，跳过 >> "%~dp0%LOGFILE%"
)

if not exist "embed\tk86t.dll" (
    copy /Y "full\DLLs\tk86t.dll" "embed\tk86t.dll" >> "%~dp0%LOGFILE%"
    echo   [OK] 复制 tk86t.dll >> "%~dp0%LOGFILE%"
) else (
    echo   tk86t.dll 已存在，跳过 >> "%~dp0%LOGFILE%"
)

REM 7b. Lib\tkinter\
if not exist "embed\Lib\tkinter\__init__.py" (
    xcopy /E /I /Y "full\Lib\tkinter" "embed\Lib\tkinter" >> "%~dp0%LOGFILE%" 2>&1
    echo   [OK] 复制 Lib\tkinter\ >> "%~dp0%LOGFILE%"
) else (
    echo   Lib\tkinter\ 已存在，跳过 >> "%~dp0%LOGFILE%"
)

REM 7c. tcl\
if not exist "embed\tcl\tcl8.6" (
    xcopy /E /I /Y "full\tcl" "embed\tcl" >> "%~dp0%LOGFILE%" 2>&1
    echo   [OK] 复制 tcl\ >> "%~dp0%LOGFILE%"
) else (
    echo   tcl\ 已存在，跳过 >> "%~dp0%LOGFILE%"
)

echo   [OK] tkinter 集成完成 >> "%~dp0%LOGFILE%"

REM ===== step 8: rewrite _pth =====
echo --- 8. 配置 python311._pth --- >> "%~dp0%LOGFILE%"
(
echo python311.zip
echo .
echo Lib
echo Lib\site-packages
echo.
echo # Uncomment to run site.main() (automatically imported by site)
echo import site
) > "embed\python311._pth"
echo   [OK] _pth 已配置 >> "%~dp0%LOGFILE%"

REM ===== step 9: install pip =====
echo --- 9. 安装 pip --- >> "%~dp0%LOGFILE%"
if exist "embed\Scripts\pip.exe" (
    echo   pip 已安装，跳过 >> "%~dp0%LOGFILE%"
) else (
    if not exist "get-pip.py" (
        curl -L -o get-pip.py "%GETPIP_URL%"
        if errorlevel 1 (
            echo [错误] 下载 get-pip.py 失败 >> "%~dp0%LOGFILE%"
            type "%~dp0%LOGFILE%"
            cd /d "%~dp0"
            pause
            exit /b 1
        )
    )
    pushd embed
    call python.exe ..\get-pip.py >> "%~dp0%LOGFILE%" 2>&1
    set PIP_RC=%errorlevel%
    popd
    if not "%PIP_RC%"=="0" (
        echo [错误] pip 安装失败，退出码 %PIP_RC% >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] pip 安装完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 10: install tkinterdnd2 =====
echo --- 10. 安装 tkinterdnd2 --- >> "%~dp0%LOGFILE%"
if exist "embed\Lib\site-packages\tkinterdnd2" (
    echo   tkinterdnd2 已安装，跳过 >> "%~dp0%LOGFILE%"
) else (
    pushd embed
    call python.exe -m pip install tkinterdnd2 >> "%~dp0%LOGFILE%" 2>&1
    set TKDND_RC=%errorlevel%
    popd
    if not "%TKDND_RC%"=="0" (
        echo [错误] tkinterdnd2 安装失败，退出码 %TKDND_RC% >> "%~dp0%LOGFILE%"
        type "%~dp0%LOGFILE%"
        cd /d "%~dp0"
        pause
        exit /b 1
    )
    echo   [OK] tkinterdnd2 安装完成 >> "%~dp0%LOGFILE%"
)

REM ===== step 11: verify =====
echo --- 11. 验证 tkinter + tkinterdnd2 --- >> "%~dp0%LOGFILE%"
pushd embed
call python.exe -c "import tkinter; print('tkinter', tkinter.TkVersion)" >> "%~dp0%LOGFILE%" 2>&1
set TK_RC=%errorlevel%
popd
if not "%TK_RC%"=="0" (
    echo [错误] tkinter 验证失败 >> "%~dp0%LOGFILE%"
    type "%~dp0%LOGFILE%"
    cd /d "%~dp0"
    pause
    exit /b 1
)
pushd embed
call python.exe -c "import tkinterdnd2; print('tkinterdnd2 OK')" >> "%~dp0%LOGFILE%" 2>&1
set DND_RC=%errorlevel%
popd
if not "%DND_RC%"=="0" (
    echo [错误] tkinterdnd2 验证失败 >> "%~dp0%LOGFILE%"
    type "%~dp0%LOGFILE%"
    cd /d "%~dp0"
    pause
    exit /b 1
)
echo   [OK] 验证通过 >> "%~dp0%LOGFILE%"

REM ===== step 12: assemble distribution =====
cd /d "%~dp0"
echo --- 12. 组装分发包 --- >> "%LOGFILE%"
mkdir "%DIST_DIR%"

echo   复制便携 Python... >> "%LOGFILE%"
xcopy /E /I /Y "%WORK_DIR%\embed" "%DIST_DIR%\python" >> "%LOGFILE%" 2>&1

echo   复制项目文件... >> "%LOGFILE%"
copy /Y "client.pyw" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "translate_server.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "install.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "injector.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "nwjs_hook.js" "%DIST_DIR%\" >> "%LOGFILE%"

echo   复制资源文件... >> "%LOGFILE%"
copy /Y "BepInEx-IL2CPP.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "BepInEx-Mono.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "BepInEx-Mono-x64.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "XUAT-IL2CPP.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "XUAT-Mono.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "nw.exe" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "version.dll" "%DIST_DIR%\" >> "%LOGFILE%"

echo   复制 Textractor... >> "%LOGFILE%"
xcopy /E /I /Y "Textractor" "%DIST_DIR%\Textractor" >> "%LOGFILE%" 2>&1

echo   复制启动器和文档... >> "%LOGFILE%"
copy /Y "启动翻译工具.bat" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "README.txt" "%DIST_DIR%\" >> "%LOGFILE%"
echo   [OK] 分发包组装完成 >> "%LOGFILE%"

REM ===== step 13: cleanup =====
echo --- 13. 清理临时文件 --- >> "%LOGFILE%"
rmdir /s /q "%WORK_DIR%"
echo   已清理 %WORK_DIR% >> "%LOGFILE%"

REM ===== step 14: size =====
echo --- 14. 分发包大小 --- >> "%LOGFILE%"
powershell -Command "$size = (Get-ChildItem -Recurse '%DIST_DIR%' | Measure-Object -Property Length -Sum).Sum; Write-Host ('  分发包总大小: ' + [math]::Round($size/1MB, 1) + ' MB')" >> "%LOGFILE%"

echo. >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo  打包成功！ >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo. >> "%LOGFILE%"
echo 分发包位置: %DIST_DIR%\ >> "%LOGFILE%"
echo 双击 %DIST_DIR%\启动翻译工具.bat 测试 >> "%LOGFILE%"

type "%LOGFILE%"
echo.
echo ============================================
echo  打包成功！双击 %DIST_DIR%\启动翻译工具.bat 测试
echo  完整日志见: 打包-便携版-日志.txt
echo ============================================
pause
