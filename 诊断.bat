@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo  client.exe 启动失败诊断
echo ============================================
echo.

REM ===== check python311.dll exists and size =====
echo --- 1. 检查 python311.dll ---
set "DLL=dist\client\_internal\python311.dll"
if not exist "%DLL%" (
    echo   [错误] %DLL% 不存在
    goto :check_vc
)
for %%A in ("%DLL%") do echo   [OK] 文件存在，大小: %%~zA 字节
echo.

REM ===== check dll architecture (32 vs 64 bit) =====
echo --- 2. 检查 dll 架构 (32/64位) ---
REM use findstr to detect PE32+ (64-bit) vs PE32 (32-bit) signature
python -c "import struct; f=open(r'%DLL%','rb'); f.seek(0x3c); pe=struct.unpack('<I',f.read(4))[0]; f.seek(pe+4); mach=struct.unpack('<H',f.read(2))[0]; print('   机器类型代码:', hex(mach), '->', '64-bit' if mach==0x8664 else '32-bit' if mach==0x14c else 'unknown')" 2>nul
if errorlevel 1 echo   [警告] 无法检测架构（需要 python）
echo.

REM ===== check VC++ redistributable =====
:check_vc
echo --- 3. 检查 VC++ 运行时 ---
echo 查找 vcruntime140.dll:
where vcruntime140.dll 2>nul
if errorlevel 1 (
    echo   系统未找到 vcruntime140.dll
    echo   python311.dll 依赖它
)
echo.
echo 查找 vcruntime140_1.dll:
where vcruntime140_1.dll 2>nul
if errorlevel 1 echo   系统未找到 vcruntime140_1.dll
echo.

REM check if vcruntime is in _internal (pyinstaller should bundle it)
echo 检查 _internal 里有没有 vcruntime:
dir /b "dist\client\_internal\vcruntime*.dll" 2>nul
if errorlevel 1 echo   _internal\ 里没有 vcruntime*.dll
echo.

REM ===== check Windows Defender quarantine =====
echo --- 4. 检查 Windows Defender 是否拦截 ---
powershell -Command "Get-MpThreatDetection | Where-Object {$_.Resources -match 'unity|python|client'} | Select-Object DetectionID,Resources,InitialDetectionTime" 2>nul
echo.

REM ===== try loading the dll directly to see actual error =====
echo --- 5. 直接尝试加载 python311.dll 看具体错误 ---
python -c "import ctypes; h=ctypes.WinDLL(r'dist\client\_internal\python311.dll'); print('   [OK] 加载成功')" 2>&1
if errorlevel 1 (
    echo   [失败] Python 也无法加载这个 dll
    echo   这说明 dll 本身有问题，不是 client.exe 的问题
)
echo.

REM ===== check system info =====
echo --- 6. 系统信息 ---
echo 操作系统:
ver
echo.
echo 系统类型:
wmic os get osarchitecture /value 2>nul | findstr "="
echo.

REM ===== list all dlls in _internal for reference =====
echo --- 7. _internal 目录下的 dll 文件列表 ---
dir /b "dist\client\_internal\*.dll" 2>nul
echo.

echo ============================================
echo  诊断完成，请把以上全部输出复制给我
echo ============================================
pause
