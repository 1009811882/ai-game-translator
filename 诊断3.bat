@echo off
chcp 65001 >nul
cd /d "D:\unity-auto-translator\dist\client"

echo ============================================
echo  python311.dll 加载失败深度诊断
echo ============================================
echo.

REM ===== check 1: file hash (verify not corrupted) =====
echo --- 1. 文件 MD5 校验（对比是否损坏）---
certutil -hashfile "_internal\python311.dll" MD5
echo.
echo 文件大小:
for %%A in ("_internal\python311.dll") do echo   %%~zA 字节
echo.

REM ===== check 2: compare with original python311.dll =====
echo --- 2. 对比原始 Python 的 python311.dll ---
echo 原始 Python 311 dll:
dir "C:\Program Files\JumpServer\applications\Python\python311.dll" 2>nul
echo.
echo 原始 dll MD5:
certutil -hashfile "C:\Program Files\JumpServer\applications\Python\python311.dll" MD5 2>nul
echo.

REM ===== check 3: LoadLibrary with GetLastError via PowerShell =====
echo --- 3. PowerShell LoadLibrary 获取真实错误码 ---
powershell -Command "$sig = @'\n[DllImport(\"kernel32.dll\", SetLastError=true, CharSet=CharSet.Unicode)]\npublic static extern System.IntPtr LoadLibrary(string lpLibFileName);\n[DllImport(\"kernel32.dll\", SetLastError=true)]\npublic static extern uint GetLastError();\n'@; $k = Add-Type -MemberDefinition $sig -Name 'Win32' -Namespace 'Kernel32' -PassThru; $h = $k::LoadLibrary('D:\unity-auto-translator\dist\client\_internal\python311.dll'); $err = $k::GetLastError(); if ($h -ne [System.IntPtr]::Zero) { Write-Host '   [OK] LoadLibrary 成功, handle:' $h; $k::FreeLibrary($h) | Out-Null } else { Write-Host '   [失败] LoadLibrary 返回 NULL'; Write-Host '   GetLastError 错误码:' $err; Write-Host '   错误码 hex:' ('0x{0:X}' -f $err) }"
echo.

REM ===== check 4: try loading from original location =====
echo --- 4. 尝试加载原始位置的 python311.dll ---
powershell -Command "$sig = @'\n[DllImport(\"kernel32.dll\", SetLastError=true, CharSet=CharSet.Unicode)]\npublic static extern System.IntPtr LoadLibrary(string lpLibFileName);\n[DllImport(\"kernel32.dll\", SetLastError=true)]\npublic static extern uint GetLastError();\n'@; $k = Add-Type -MemberDefinition $sig -Name 'Win32b' -Namespace 'Kernel32b' -PassThru; $h = $k::LoadLibrary('C:\Program Files\JumpServer\applications\Python\python311.dll'); $err = $k::GetLastError(); if ($h -ne [System.IntPtr]::Zero) { Write-Host '   [OK] 原始 dll 加载成功' } else { Write-Host '   [失败] 原始 dll 也加载失败, 错误码:' $err }"
echo.

REM ===== check 5: check digital signature =====
echo --- 5. 检查 dll 数字签名 ---
powershell -Command "Get-AuthenticodeSignature 'D:\unity-auto-translator\dist\client\_internal\python311.dll' | Select-Object Status,StatusMessage,SignerCertificate"
echo.

REM ===== check 6: PE header check =====
echo --- 6. PE 头检查 ---
python -c "import struct; f=open(r'_internal\python311.dll','rb'); data=f.read(1024); f.seek(0x3c); pe_off=struct.unpack('<I',data[0x3c:0x3c+4])[0]; print('   PE 头偏移:', hex(pe_off)); f.seek(pe_off); sig=f.read(4); print('   PE 签名:', sig); f.seek(pe_off+4); mach=struct.unpack('<H',f.read(2))[0]; print('   机器类型:', hex(mach)); f.seek(pe_off+24); magic=struct.unpack('<H',f.read(2))[0]; print('   Optional Header Magic:', hex(magic), '(0x20b=PE32+, 0x10b=PE32)')" 2>nul
echo.

REM ===== check 7: check if upx was actually disabled =====
echo --- 7. 检查 dll 是否还被 UPX 压缩 ---
findstr /c:"UPX0" "_internal\python311.dll" >nul && echo   [警告] dll 含 UPX0 标记，仍被 UPX 压缩! || echo   [OK] 未检测到 UPX 标记
echo.

REM ===== check 8: try copy python311.dll from original python =====
echo --- 8. 尝试用原始 Python 的 python311.dll 覆盖 ---
echo 备份当前 dll:
ren "_internal\python311.dll" "python311.dll.bak"
echo 复制原始 dll:
copy "C:\Program Files\JumpServer\applications\Python\python311.dll" "_internal\python311.dll"
echo 再次测试 client.exe:
client.exe
echo 退出码: %errorlevel%
echo.
echo 如果上面成功启动，说明是打包时的 dll 损坏
echo.

echo ============================================
echo  诊断完成，请把以上全部输出复制给我
echo ============================================
pause
