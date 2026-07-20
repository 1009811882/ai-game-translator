# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 打包配置
====================
在 Windows 上执行打包：
    pip install pyinstaller tkinterdnd2
    pyinstaller client.spec

产物：
    dist/client/client.exe            主程序（用户双击这个）
    dist/translate_server.exe         翻译代理（client.exe 自动调用）

打包后需把 dist/translate_server.exe 拷到 dist/client/ 目录下，
与 client.exe 同级，然后整个 dist/client/ 文件夹即可分发给新用户。
"""
import os
from PyInstaller.utils.hooks import collect_all

# tkinterdnd2 的 native 库（.dll/.tcl）必须用 collect_all 收集
# 仅用 --add-data 手动加容易漏 hiddenimports 或 tcl 脚本
tkdnd_datas, tkdnd_binaries, tkdnd_hidden = collect_all('tkinterdnd2')

# 随包分发的资源文件（完全离线，含 Mono 依赖包）
resource_files = [
    'BepInEx-IL2CPP.zip',
    'BepInEx-Mono.zip',
    'BepInEx-Mono-x64.zip',
    'XUAT-IL2CPP.zip',
    'XUAT-Mono.zip',
    'nw.exe',
    'version.dll',
    'nwjs_hook.js',
    'injector.py',
    'translate_server.py',
]

# 过滤掉不存在的文件（避免 spec 在缺文件时崩溃）
datas = [(f, '.') for f in resource_files if os.path.exists(f)]
# Textractor 整个目录
if os.path.isdir('Textractor'):
    datas.append(('Textractor', 'Textractor'))
# 合并 tkinterdnd2 的数据
datas += tkdnd_datas


# ===== 主程序 client.exe（GUI，无控制台）=====
a = Analysis(
    ['client.pyw'],
    pathex=[],
    binaries=tkdnd_binaries,
    datas=datas,
    hiddenimports=[
        'tkinterdnd2',
        'tkinterdnd2.TkinterDnD',
        'injector',
    ] + tkdnd_hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

client_exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='client',
    console=False,
    icon=None,
)

client_coll = COLLECT(
    client_exe,
    a.binaries,
    a.datas,
    name='client',
    strip=False,
    upx=True,
    upx_exclude=[],
)


# ===== 翻译代理 translate_server.exe（独立进程，有控制台便于看日志）=====
# 复用主 Analysis 的依赖（binaries/datas），只换入口脚本
a2 = Analysis(
    ['translate_server.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz2 = PYZ(a2.pure)

ts_exe = EXE(
    pyz2,
    a2.scripts,
    a2.binaries,
    name='translate_server',
    console=True,
)
