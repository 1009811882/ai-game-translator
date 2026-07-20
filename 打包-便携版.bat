@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ============================================
REM 便携版打包脚本（支持断点续传 + 完整日志）
REM ============================================

REM ===== config =====
set "PY_VER=3.11.9"
set "EMBED_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-embed-amd64.zip"
set "FULL_URL=https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-amd64.zip"
set "GETPIP_URL=https://bootstrap.pypa.io/get-pip.py"
set "DIST_DIR=dist\unity-auto-translator"
set "WORK_DIR=_build_portable"
REM LOGFILE 用绝对路径，不拼接 %~dp0
set "LOGFILE=%CD%\打包-便携版-日志.txt"

REM ===== init log =====
echo ============================================ > "%LOGFILE%"
echo  便携版打包日志 %DATE% %TIME% >> "%LOGFILE%"
echo  当前目录: %CD% >> "%LOGFILE%"
echo  日志文件: %LOGFILE% >> "%LOGFILE%"
echo ============================================ >> "%LOGFILE%"
echo.

REM ===== helper: log to both console and file =====
REM 用法: call :log "消息内容"
goto :main

:log
echo %~1
echo %~1 >> "%LOGFILE%"
goto :eof

:main
call :log "--- 1. 检查项目源文件 ---"
set MISSING=0
for %%f in (client.pyw translate_server.py install.py injector.py nwjs_hook.js ^
            BepInEx-IL2CPP.zip BepInEx-Mono.zip BepInEx-Mono-x64.zip ^
            XUAT-IL2CPP.zip XUAT-Mono.zip nw.exe version.dll) do (
    if not exist "%%f" (
        call :log "  [缺失] %%f"
        set MISSING=1
    )
)
if not exist "Textractor" (
    call :log "  [缺失] Textractor\"
    set MISSING=1
)
if "%MISSING%"=="1" (
    call :log "[错误] 项目文件缺失，无法打包"
    pause
    exit /b 1
)
call :log "  [OK] 项目文件齐全"

REM ===== check curl =====
where curl >nul 2>nul
if errorlevel 1 (
    call :log "[错误] 未找到 curl"
    pause
    exit /b 1
)

REM ===== step 2: prepare work dir (不删已有的，支持断点续传) =====
call :log "--- 2. 准备工作目录 ---"
if not exist "%WORK_DIR%" mkdir "%WORK_DIR%"
if not exist "%WORK_DIR%\embed" mkdir "%WORK_DIR%\embed"
if not exist "%WORK_DIR%\full" mkdir "%WORK_DIR%\full"
call :log "  [OK] 工作目录: %CD%\%WORK_DIR%"

REM ===== step 3: download embed =====
call :log "--- 3. 下载 Python 嵌入式版 ---"
if exist "%WORK_DIR%\embed.zip" (
    call :log "  embed.zip 已存在，跳过下载"
) else (
    call :log "  开始下载（约11MB）..."
    curl -L --show-error -o "%WORK_DIR%\embed.zip" "%EMBED_URL%" 2>&1 | findstr /v "^[#*]" >> "%LOGFILE%"
    if not exist "%WORK_DIR%\embed.zip" (
        call :log "[错误] 下载嵌入式版失败"
        pause
        exit /b 1
    )
    call :log "  [OK] 嵌入式版下载完成"
)

REM ===== step 4: download full =====
call :log "--- 4. 下载 Python 完整版 ---"
if exist "%WORK_DIR%\full.zip" (
    call :log "  full.zip 已存在，跳过下载"
) else (
    call :log "  开始下载完整版（约33MB），请耐心等待..."
    curl -L --show-error -o "%WORK_DIR%\full.zip" "%FULL_URL%" 2>&1 | findstr /v "^[#*]" >> "%LOGFILE%"
    if not exist "%WORK_DIR%\full.zip" (
        call :log "[错误] 下载完整版失败"
        pause
        exit /b 1
    )
    call :log "  [OK] 完整版下载完成"
)

REM ===== step 5: extract embed =====
call :log "--- 5. 解压嵌入式版 ---"
if exist "%WORK_DIR%\embed\python.exe" (
    call :log "  embed 已解压，跳过"
) else (
    powershell -Command "Expand-Archive -Path '%WORK_DIR%\embed.zip' -DestinationPath '%WORK_DIR%\embed' -Force" >> "%LOGFILE%" 2>&1
    if not exist "%WORK_DIR%\embed\python.exe" (
        call :log "[错误] 解压嵌入式版失败"
        pause
        exit /b 1
    )
    call :log "  [OK] 嵌入式版解压完成"
)

REM ===== step 6: extract full =====
call :log "--- 6. 解压完整版 ---"
if exist "%WORK_DIR%\full\DLLs" (
    call :log "  full 已解压，跳过"
) else (
    powershell -Command "Expand-Archive -Path '%WORK_DIR%\full.zip' -DestinationPath '%WORK_DIR%\full' -Force" >> "%LOGFILE%" 2>&1
    if not exist "%WORK_DIR%\full\DLLs" (
        call :log "[错误] 解压完整版失败"
        pause
        exit /b 1
    )
    call :log "  [OK] 完整版解压完成"
)

REM ===== step 7: integrate tkinter =====
call :log "--- 7. 集成 tkinter ---"

REM 7a. _tkinter.pyd
if not exist "%WORK_DIR%\embed\_tkinter.pyd" (
    if exist "%WORK_DIR%\full\DLLs\_tkinter.pyd" (
        copy /Y "%WORK_DIR%\full\DLLs\_tkinter.pyd" "%WORK_DIR%\embed\_tkinter.pyd" >> "%LOGFILE%" 2>&1
        call :log "  [OK] 复制 _tkinter.pyd"
    ) else (
        call :log "[错误] 找不到 full\DLLs\_tkinter.pyd"
        pause
        exit /b 1
    )
) else (
    call :log "  _tkinter.pyd 已存在，跳过"
)

REM 7b. tcl86t.dll
if not exist "%WORK_DIR%\embed\tcl86t.dll" (
    copy /Y "%WORK_DIR%\full\DLLs\tcl86t.dll" "%WORK_DIR%\embed\tcl86t.dll" >> "%LOGFILE%" 2>&1
    call :log "  [OK] 复制 tcl86t.dll"
) else (
    call :log "  tcl86t.dll 已存在，跳过"
)

REM 7c. tk86t.dll
if not exist "%WORK_DIR%\embed\tk86t.dll" (
    copy /Y "%WORK_DIR%\full\DLLs\tk86t.dll" "%WORK_DIR%\embed\tk86t.dll" >> "%LOGFILE%" 2>&1
    call :log "  [OK] 复制 tk86t.dll"
) else (
    call :log "  tk86t.dll 已存在，跳过"
)

REM 7d. Lib\tkinter\
if not exist "%WORK_DIR%\embed\Lib\tkinter\__init__.py" (
    xcopy /E /I /Y "%WORK_DIR%\full\Lib\tkinter" "%WORK_DIR%\embed\Lib\tkinter" >> "%LOGFILE%" 2>&1
    call :log "  [OK] 复制 Lib\tkinter\"
) else (
    call :log "  Lib\tkinter\ 已存在，跳过"
)

REM 7e. tcl\
if not exist "%WORK_DIR%\embed\tcl\tcl8.6" (
    xcopy /E /I /Y "%WORK_DIR%\full\tcl" "%WORK_DIR%\embed\tcl" >> "%LOGFILE%" 2>&1
    call :log "  [OK] 复制 tcl\"
) else (
    call :log "  tcl\ 已存在，跳过"
)
call :log "  [OK] tkinter 集成完成"

REM ===== step 8: rewrite _pth =====
call :log "--- 8. 配置 python311._pth ---"
echo python311.zip> "%WORK_DIR%\embed\python311._pth"
echo .>> "%WORK_DIR%\embed\python311._pth"
echo Lib>> "%WORK_DIR%\embed\python311._pth"
echo Lib\site-packages>> "%WORK_DIR%\embed\python311._pth"
echo.>> "%WORK_DIR%\embed\python311._pth"
echo # Uncomment to run site.main() (automatically imported by site)>> "%WORK_DIR%\embed\python311._pth"
echo import site>> "%WORK_DIR%\embed\python311._pth"
call :log "  [OK] _pth 已配置"
call :log "  _pth 内容:"
type "%WORK_DIR%\embed\python311._pth" >> "%LOGFILE%"

REM ===== step 9: install pip =====
call :log "--- 9. 安装 pip ---"
if exist "%WORK_DIR%\embed\Scripts\pip.exe" (
    call :log "  pip 已安装，跳过"
    goto :pip_done
)
if not exist "%WORK_DIR%\get-pip.py" (
    call :log "  下载 get-pip.py..."
    curl -L --show-error -o "%WORK_DIR%\get-pip.py" "%GETPIP_URL%" >> "%LOGFILE%" 2>&1
    if not exist "%WORK_DIR%\get-pip.py" (
        call :log "[错误] 下载 get-pip.py 失败"
        pause
        exit /b 1
    )
)
call :log "  运行 get-pip.py（用便携版 python）..."
pushd "%WORK_DIR%\embed"
"%WORK_DIR%\embed\python.exe" "..\get-pip.py" >> "%LOGFILE%" 2>&1
popd
if not exist "%WORK_DIR%\embed\Scripts\pip.exe" (
    call :log "[错误] pip 安装失败（Scripts\pip.exe 未生成）"
    call :log "  查看 打包-便携版-日志.txt 里 get-pip.py 的输出"
    pause
    exit /b 1
)
call :log "  [OK] pip 安装完成"
:pip_done

REM ===== step 10: install tkinterdnd2 =====
call :log "--- 10. 安装 tkinterdnd2 ---"
if exist "%WORK_DIR%\embed\Lib\site-packages\tkinterdnd2" (
    call :log "  tkinterdnd2 已安装，跳过"
    goto :tkdnd_done
)
pushd "%WORK_DIR%\embed"
"%WORK_DIR%\embed\python.exe" -m pip install tkinterdnd2 >> "%LOGFILE%" 2>&1
popd
if not exist "%WORK_DIR%\embed\Lib\site-packages\tkinterdnd2" (
    call :log "[错误] tkinterdnd2 安装失败（site-packages\tkinterdnd2 未生成）"
    call :log "  查看 打包-便携版-日志.txt 里 pip 的输出"
    pause
    exit /b 1
)
call :log "  [OK] tkinterdnd2 安装完成"
:tkdnd_done

REM ===== step 11: verify =====
call :log "--- 11. 验证 tkinter + tkinterdnd2 ---"
"%WORK_DIR%\embed\python.exe" -c "import tkinter; print('tkinter', tkinter.TkVersion)" >> "%LOGFILE%" 2>&1
if not exist "%WORK_DIR%\embed\Lib\tkinter\__init__.py" (
    call :log "[警告] tkinter 包路径异常，验证可能失败"
)
"%WORK_DIR%\embed\python.exe" -c "import sys; print('tkinter test:', sys.modules.get('tkinter','not imported'))" >> "%LOGFILE%" 2>&1

REM 用文件标记验证结果，避开 errorlevel 陷阱
"%WORK_DIR%\embed\python.exe" -c "import tkinter, tkinterdnd2; open('_verify_ok.tmp','w').close()" >> "%LOGFILE%" 2>&1
if not exist "%WORK_DIR%\embed\_verify_ok.tmp" (
    call :log "[错误] tkinter/tkinterdnd2 验证失败"
    call :log "  查看 打包-便携版-日志.txt 里 python 的输出"
    pause
    exit /b 1
)
del "%WORK_DIR%\embed\_verify_ok.tmp"
call :log "  [OK] 验证通过"

REM ===== step 12: assemble distribution =====
call :log "--- 12. 组装分发包 ---"
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
mkdir "%DIST_DIR%"

call :log "  复制便携 Python..."
xcopy /E /I /Y "%WORK_DIR%\embed" "%DIST_DIR%\python" >> "%LOGFILE%" 2>&1

call :log "  复制项目文件..."
copy /Y "client.pyw" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "translate_server.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "install.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "injector.py" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "nwjs_hook.js" "%DIST_DIR%\" >> "%LOGFILE%"

call :log "  复制资源文件..."
copy /Y "BepInEx-IL2CPP.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "BepInEx-Mono.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "BepInEx-Mono-x64.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "XUAT-IL2CPP.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "XUAT-Mono.zip" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "nw.exe" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "version.dll" "%DIST_DIR%\" >> "%LOGFILE%"

call :log "  复制 Textractor..."
xcopy /E /I /Y "Textractor" "%DIST_DIR%\Textractor" >> "%LOGFILE%" 2>&1

call :log "  复制启动器和文档..."
copy /Y "启动翻译工具.bat" "%DIST_DIR%\" >> "%LOGFILE%"
copy /Y "README.txt" "%DIST_DIR%\" >> "%LOGFILE%"
call :log "  [OK] 分发包组装完成"

REM ===== step 13: cleanup =====
call :log "--- 13. 清理临时文件 ---"
rmdir /s /q "%WORK_DIR%"
call :log "  已清理 %WORK_DIR%"

REM ===== step 14: size =====
call :log "--- 14. 分发包大小 ---"
powershell -Command "$size = (Get-ChildItem -Recurse '%DIST_DIR%' | Measure-Object -Property Length -Sum).Sum; Write-Host ('  分发包总大小: ' + [math]::Round($size/1MB, 1) + ' MB')" >> "%LOGFILE%"

call :log "============================================"
call :log " 打包成功！"
call :log "============================================"
call :log "分发包位置: %DIST_DIR%\"
call :log "双击 %DIST_DIR%\启动翻译工具.bat 测试"

echo.
echo ============================================
echo  打包成功！双击 %DIST_DIR%\启动翻译工具.bat 测试
echo  完整日志见: 打包-便携版-日志.txt
echo ============================================
pause
