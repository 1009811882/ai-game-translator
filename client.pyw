"""
AI 游戏日→中翻译客户端
=================================
拖拽游戏.exe → 自动安装翻译框架 → 一键启动游戏

支持: Unity IL2CPP + Mono / NW.js / RPG Maker / VN

需要: pip install tkinterdnd2
"""

import os
import sys
import json
import zipfile
import shutil
import urllib.request
import urllib.parse
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path
from tkinterdnd2 import TkinterDnD, DND_FILES

# ===== 配置 =====
# 只读资源根目录：打包态指向 PyInstaller 解压目录，源码态指向脚本目录
if getattr(sys, 'frozen', False):
    BUNDLE_DIR = Path(sys._MEIPASS)
else:
    BUNDLE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))

# 可写用户数据目录：Windows 用 %APPDATA%，其他平台用 ~/.ai-game-translator
# 分离出来的原因：打包后 BUNDLE_DIR（尤其装到 Program Files）可能是只读的
if sys.platform == 'win32':
    USER_DATA_DIR = Path(os.environ.get('APPDATA', str(Path.home()))) / 'ai-game-translator'
else:
    USER_DATA_DIR = Path.home() / '.ai-game-translator'
USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

GAMES_JSON = USER_DATA_DIR / "games.json"
SETTINGS_JSON = USER_DATA_DIR / "settings.json"
BEPINEX_ZIP = BUNDLE_DIR / "BepInEx-IL2CPP.zip"
XUAT_ZIP = BUNDLE_DIR / "XUAT-IL2CPP.zip"
BEPINEX_MONO_ZIP = BUNDLE_DIR / "BepInEx-Mono.zip"
XUAT_MONO_ZIP = BUNDLE_DIR / "XUAT-Mono.zip"
BEPINEX_MONO_X64_ZIP = BUNDLE_DIR / "BepInEx-Mono-x64.zip"
PROXY_SCRIPT = BUNDLE_DIR / "translate_server.py"
NWJS_HOOK_JS = BUNDLE_DIR / "nwjs_hook.js"
VN_DLL = BUNDLE_DIR / "version.dll"
NW_EXE = BUNDLE_DIR / "nw.exe"
TEXTRACTOR_EXE = BUNDLE_DIR / "Textractor" / "Textractor" / "x64" / "Textractor.exe"

# Mono 依赖包下载地址
BEPINEX_MONO_URL = "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/BepInEx_win_x86_5.4.23.5.zip"
BEPINEX_MONO_X64_URL = "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/BepInEx_win_x64_5.4.23.5.zip"
XUAT_MONO_URL = "https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.4.1/XUnity.AutoTranslator-BepInEx-5.4.1.zip"

# 默认设置（api_key 留空，新用户首次启动需自行填入）
DEFAULT_SETTINGS = {
    "api_key": "",
    "model": "deepseek-chat",
    "api_url": "https://api.deepseek.com/v1/chat/completions",
    "proxy_port": 18888
}

def _migrate_user_data(filename):
    """老用户迁移：若 USER_DATA_DIR 中没有该文件但 BUNDLE_DIR 有（旧版残留），复制过去"""
    dst = USER_DATA_DIR / filename
    if dst.exists():
        return
    src = BUNDLE_DIR / filename
    if src.exists():
        try:
            shutil.copy2(str(src), str(dst))
        except Exception:
            pass

def load_settings():
    _migrate_user_data("settings.json")
    if SETTINGS_JSON.exists():
        with open(SETTINGS_JSON, 'r', encoding='utf-8') as f:
            return json.load(f)
    return DEFAULT_SETTINGS.copy()

def save_settings(s):
    with open(SETTINGS_JSON, 'w', encoding='utf-8') as f:
        json.dump(s, f, ensure_ascii=False, indent=2)

SETTINGS = load_settings()

# ===== 颜色主题 =====
BG_DARK = "#1a1a2e"
BG_CARD = "#16213e"
BG_INPUT = "#0f3460"
ACCENT = "#e94560"
ACCENT2 = "#533483"
TEXT_PRIMARY = "#eee"
TEXT_SECONDARY = "#a0a0b0"
GREEN = "#00c853"
YELLOW = "#ffd600"
RED = "#ff1744"

FONT_TITLE = ("Microsoft YaHei UI", 16, "bold")
FONT_NORMAL = ("Microsoft YaHei UI", 11)
FONT_SMALL = ("Microsoft YaHei UI", 9)
FONT_BIG = ("Microsoft YaHei UI", 24, "bold")
FONT_MONO = ("Consolas", 10)

# ===== 工具函数 =====

def load_games():
    _migrate_user_data("games.json")
    if GAMES_JSON.exists():
        with open(GAMES_JSON, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_games(games):
    with open(GAMES_JSON, 'w', encoding='utf-8') as f:
        json.dump(games, f, ensure_ascii=False, indent=2)

def is_unity_game(exe_path):
    exe_path = Path(exe_path)
    data_dir = exe_path.parent / (exe_path.stem + "_Data")
    if not data_dir.exists():
        return False
    # Check for Unity signatures
    boot_config = data_dir / "boot.config"
    global_meta = data_dir / "il2cpp_data" / "Metadata" / "global-metadata.dat"
    return boot_config.exists() or global_meta.exists()


def is_nwjs_game(exe_path):
    """检测是否为 NW.js 游戏 (RPG Maker MV/MZ 等)"""
    exe_dir = Path(exe_path).parent
    has_nw = (exe_dir / "nw.dll").exists() or (exe_dir / "nw_elf.dll").exists()
    has_pkg = (exe_dir / "package.json").exists()
    has_www = (exe_dir / "www").is_dir()
    return has_nw and has_pkg and has_www


def has_mtool(game_dir):
    """检测游戏目录是否已被 MTool 注入"""
    gd = Path(game_dir)
    return (gd / "与工具一同启动.bat").exists() or \
           (gd / "winmm.dll").exists() or \
           (gd / "MTool_Game.exe").exists()


def remove_mtool(game_dir, log_callback=None):
    """自动运行 MTool 卸载"""
    gd = Path(game_dir)
    removal_bat = gd / "从游戏中移除工具文件.bat"
    if removal_bat.exists():
        if log_callback:
            log_callback("正在卸载 MTool...")
        try:
            subprocess.run(
                ['cmd', '/c', 'echo y | "' + str(removal_bat) + '"'],
                cwd=str(gd), timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,
                capture_output=True)
        except Exception:
            pass
    # 手动清理残留
    for f in ['winmm.dll', 'version.dll', 'injectPath', 'LocaleEmulator.dll',
              'LELoaderDll.dll', '与工具一同启动.bat', 'StartWithTool.bat',
              'MTool_Game.exe', 'MTool_Config.exe', 'lastLoadedTrsFile']:
        fp = gd / f
        if fp.exists():
            try:
                fp.unlink()
            except Exception:
                pass
    if log_callback:
        log_callback("MTool 已卸载")

def get_game_info(exe_path):
    exe_path = Path(exe_path)
    data_dir = exe_path.parent / (exe_path.stem + "_Data")
    is_il2cpp = (data_dir / "il2cpp_data").exists()
    is_mono = (data_dir / "Managed").exists() and not is_il2cpp
    
    # Detect 64-bit (UnityCrashHandler64.exe present, or no 32-bit crash handler)
    is_64bit = (exe_path.parent / "UnityCrashHandler64.exe").exists()
    
    # Read app.info for game name
    app_info = data_dir / "app.info"
    game_name = exe_path.stem
    if app_info.exists():
        lines = app_info.read_text(encoding='utf-8').strip().split('\n')
        if len(lines) >= 2:
            game_name = lines[1].strip() or game_name
    
    return {
        "name": game_name,
        "exe": str(exe_path),
        "dir": str(exe_path.parent),
        "il2cpp": is_il2cpp,
        "mono": is_mono,
        "x64": is_64bit,
    }

def check_proxy_running():
    port = SETTINGS.get("proxy_port", 18888)
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
        urllib.request.urlopen(req, timeout=2)
        return True
    except:
        return False

def start_proxy():
    # Kill any existing proxy first (even orphans from previous sessions)
    stop_proxy()
    time.sleep(0.3)
    # Also kill anything else on our port
    port = SETTINGS.get("proxy_port", 18888)
    os.system(f'for /f "tokens=5" %a in (\'netstat -ano ^| findstr :{port} ^| findstr LISTENING\') do taskkill /F /PID %a >nul 2>&1')
    time.sleep(0.3)
    
    # 定位 translate_server 可执行文件：
    # 打包态 -> 同级目录的 translate_server.exe；源码态 -> python + translate_server.py
    if getattr(sys, 'frozen', False):
        proxy_exe = Path(sys.executable).parent / "translate_server.exe"
        cmd = [str(proxy_exe), "--port", str(port),
               "--model", SETTINGS.get("model", "deepseek-chat"),
               "--key", SETTINGS.get("api_key", ""),
               "--url", SETTINGS.get("api_url", "https://api.deepseek.com/v1/chat/completions")]
    else:
        cmd = [sys.executable, str(PROXY_SCRIPT), "--port", str(port),
               "--model", SETTINGS.get("model", "deepseek-chat"),
               "--key", SETTINGS.get("api_key", ""),
               "--url", SETTINGS.get("api_url", "https://api.deepseek.com/v1/chat/completions")]
    proc = subprocess.Popen(
        cmd,
        creationflags=subprocess.CREATE_NO_WINDOW,
        cwd=str(BUNDLE_DIR)
    )
    (USER_DATA_DIR / "proxy.pid").write_text(str(proc.pid))
    for _ in range(10):
        time.sleep(0.5)
        if check_proxy_running():
            return True
    return False

def stop_proxy():
    pid_file = USER_DATA_DIR / "proxy.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text().strip())
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], 
                         capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except:
            pass
        pid_file.unlink(missing_ok=True)
    # Also try by window title as fallback
    os.system('taskkill /FI "WINDOWTITLE eq DeepSeek-Translator" /F >nul 2>&1')

def install_framework(game_dir):
    """安装 BepInEx + XUAT 到游戏目录"""
    game_dir = Path(game_dir)
    
    # Extract BepInEx
    with zipfile.ZipFile(BEPINEX_ZIP, 'r') as zf:
        zf.extractall(str(game_dir))
    
    # Extract XUAT
    with zipfile.ZipFile(XUAT_ZIP, 'r') as zf:
        zf.extractall(str(game_dir))
    
    # Create config
    config_dir = game_dir / "BepInEx" / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    
    # BepInEx.cfg
    bepin_cfg = """[Logging]
LogLevels = Fatal, Error, Warning, Message, Info
WriteToDisk = true
UnityLogListening = false

[Preloader]
DumpAssemblies = false

[Il2Cpp]
HarmonySupport = true
"""
    (config_dir / "BepInEx.cfg").write_text(bepin_cfg, encoding='utf-8')
    
    # AutoTranslatorConfig.ini
    xuat_cfg = f"""﻿[General]
Language=zh-TW
FromLanguage=ja
ToLanguage=zh-TW
MaxCharactersPerTranslation=2000
IgnoreTextStartingWith=\\u180e;
Enable=true
EnableTranslationCache=true
EnablePrintTranslatedTextToConsole=false

[Files]
Directory=BepInEx\\Translation\\Text
OutputFile=BepInEx\\Translation\\{{lang}}\\_AutoGeneratedTranslations.txt
InputFile=BepInEx\\Translation\\{{lang}}\\_ManualTranslations.txt

[TextFrameworks]
EnableTextMeshPro=true
EnableUGUI=true
EnableNGUI=false
EnableTextMesh=false

[Behaviour]
OnUntranslated=Original
MaxConcurrentTranslations=5
MaxQueuedTranslations=50
MinTranslationDelay=0.5
EnableUIResizing=True
EnableBatching=True
UseStaticTranslations=True
HandleRichText=True
EnableSilentMode=True
InitializeHarmonyDetourBridge=True

[Service]
Endpoint=CustomTranslate

[Custom]
Url=http://127.0.0.1:{SETTINGS.get("proxy_port", 18888)}/translate

[Http]
UserAgent=Mozilla/5.0
DisableCertificateValidation=True

[Debug]
EnableLogging=false
"""
    (config_dir / "AutoTranslatorConfig.ini").write_text(xuat_cfg, encoding='utf-8')


def download_file(url, dest, log_callback=None):
    """下载文件，支持镜像回退。返回 True/False"""
    urls = [url]
    # 如果主 URL 是 GitHub，添加镜像
    if "github.com" in url and "ghproxy.net" not in url:
        urls.append("https://ghproxy.net/" + url)
    
    for attempt_url in urls:
        try:
            if log_callback:
                log_callback(f"⬇ 下载 {Path(dest).name} ...")
            req = urllib.request.Request(attempt_url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
            })
            with urllib.request.urlopen(req, timeout=120) as resp:
                total = int(resp.headers.get('Content-Length', 0))
                downloaded = 0
                with open(dest, 'wb') as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total > 0 and log_callback:
                            pct = downloaded * 100 // total
                            if pct % 20 == 0:
                                log_callback(f"   {pct}% ({downloaded // 1024 // 1024}MB)")
            if log_callback:
                log_callback(f"✅ {Path(dest).name} 下载完成")
            return True
        except Exception as e:
            if log_callback:
                log_callback(f"⚠ 下载失败 ({attempt_url[:50]}...): {e}")
            continue
    return False


def ensure_mono_zips(x64=False, log_callback=None):
    """确保 Mono 依赖 zip 存在，缺失则自动下载"""
    bepin_zip = BEPINEX_MONO_X64_ZIP if x64 else BEPINEX_MONO_ZIP
    bepin_url = BEPINEX_MONO_X64_URL if x64 else BEPINEX_MONO_URL
    missing = []
    if not bepin_zip.exists():
        missing.append((f"BepInEx Mono {'x64' if x64 else 'x86'}", bepin_url, bepin_zip))
    if not XUAT_MONO_ZIP.exists():
        missing.append(("XUAT Mono", XUAT_MONO_URL, XUAT_MONO_ZIP))
    
    if not missing:
        return True
    
    for name, url, dest in missing:
        if log_callback:
            log_callback(f"📦 缺少 {name}，开始下载...")
        if not download_file(url, dest, log_callback):
            if log_callback:
                log_callback(f"❌ {name} 下载失败！")
                log_callback(f"   请手动下载并放到: {BUNDLE_DIR}")
                log_callback(f"   下载地址: {url}")
            return False
    return True


def install_framework_mono(game_dir, x64=False, log_callback=None):
    """安装 BepInEx 5 (Mono) + XUAT Mono 到游戏目录"""
    game_dir = Path(game_dir)
    
    bepin_zip = BEPINEX_MONO_X64_ZIP if x64 else BEPINEX_MONO_ZIP
    
    # Ensure Mono zips are available
    if not bepin_zip.exists() or not XUAT_MONO_ZIP.exists():
        raise FileNotFoundError(
            f"缺少 Mono 依赖包。请将 {bepin_zip.name} 和 XUAT-Mono.zip 放到:\n"
            f"{BUNDLE_DIR}\n\n"
            f"下载地址:\n"
            f"BepInEx: {BEPINEX_MONO_X64_URL if x64 else BEPINEX_MONO_URL}\n"
            f"XUAT:    {XUAT_MONO_URL}"
        )
    
    # 自动清理 ReiPatcher 残留
    cleanup_reipatcher(game_dir, log_callback)
    
    # Extract BepInEx 5 Mono (x86 or x64)
    with zipfile.ZipFile(bepin_zip, 'r') as zf:
        zf.extractall(str(game_dir))
    
    # Extract XUAT Mono
    with zipfile.ZipFile(XUAT_MONO_ZIP, 'r') as zf:
        zf.extractall(str(game_dir))
    
    # Create config
    config_dir = game_dir / "BepInEx" / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    
    # BepInEx.cfg (Mono 版，不需要 [Il2Cpp] 段)
    bepin_cfg = """[Logging]
LogLevels = Fatal, Error, Warning, Message, Info
WriteToDisk = true
UnityLogListening = false

[Preloader]
DumpAssemblies = false
"""
    (config_dir / "BepInEx.cfg").write_text(bepin_cfg, encoding='utf-8')
    
    # AutoTranslatorConfig.ini (与 IL2CPP 相同)
    xuat_cfg = f"""﻿[General]
Language=zh-TW
FromLanguage=ja
ToLanguage=zh-TW
MaxCharactersPerTranslation=2000
IgnoreTextStartingWith=\\u180e;
Enable=true
EnableTranslationCache=true
EnablePrintTranslatedTextToConsole=false

[Files]
Directory=BepInEx\\Translation\\Text
OutputFile=BepInEx\\Translation\\{{lang}}\\_AutoGeneratedTranslations.txt
InputFile=BepInEx\\Translation\\{{lang}}\\_ManualTranslations.txt

[TextFrameworks]
EnableTextMeshPro=true
EnableUGUI=true
EnableNGUI=false
EnableTextMesh=false

[Behaviour]
OnUntranslated=Original
MaxConcurrentTranslations=5
MaxQueuedTranslations=50
MinTranslationDelay=0.5
EnableUIResizing=True
EnableBatching=True
UseStaticTranslations=True
HandleRichText=True
EnableSilentMode=True
InitializeHarmonyDetourBridge=True

[Service]
Endpoint=CustomTranslate

[Custom]
Url=http://127.0.0.1:{SETTINGS.get("proxy_port", 18888)}/translate

[Http]
UserAgent=Mozilla/5.0
DisableCertificateValidation=True

[Debug]
EnableLogging=false
"""
    (config_dir / "AutoTranslatorConfig.ini").write_text(xuat_cfg, encoding='utf-8')


# ReiPatcher 注入到 Managed 的 DLL 列表（需要清理）
REIPATCHER_MANAGED_DLLS = [
    "0Harmony.dll",
    "ExIni.dll",
    "Mono.Cecil.dll", "Mono.Cecil.Mdb.dll", "Mono.Cecil.Pdb.dll", "Mono.Cecil.Rocks.dll",
    "MonoMod.RuntimeDetour.dll", "MonoMod.Utils.dll",
    "ReiPatcher.exe",
]


def check_reipatcher_conflict(game_dir):
    """检测游戏目录中是否存在 ReiPatcher 翻译框架"""
    game_dir = Path(game_dir)
    indicators = []
    if (game_dir / "ReiPatcher").exists():
        indicators.append("ReiPatcher/ 文件夹")
    if (game_dir / "AutoTranslator").exists():
        indicators.append("AutoTranslator/ 文件夹")
    # 也检查 Managed 里是否有 ReiPatcher 注入的 DLL
    managed = game_dir / (game_dir.name + "_Data") / "Managed"
    if managed.exists():
        injected = [d for d in REIPATCHER_MANAGED_DLLS if (managed / d).exists()]
        if injected:
            indicators.append(f"Managed/ 中 {len(injected)} 个冲突 DLL")
    return indicators


def cleanup_reipatcher(game_dir, log_callback=None):
    """清理 ReiPatcher 残留：备份文件夹，移除 Managed 中冲突 DLL"""
    game_dir = Path(game_dir)
    exe_name = next((f for f in os.listdir(game_dir) if f.endswith('.exe') and 'UnityCrashHandler' not in f), None)
    data_name = exe_name.replace('.exe', '_Data') if exe_name else None
    managed_dir = game_dir / data_name / "Managed" if data_name else None
    
    cleaned = []
    
    # 1. 重命名 ReiPatcher/ 和 AutoTranslator/ 文件夹
    for folder in ["ReiPatcher", "AutoTranslator"]:
        src = game_dir / folder
        if src.exists():
            bak = game_dir / (folder + ".bak")
            # 如果 .bak 已存在，先删旧的
            if bak.exists():
                shutil.rmtree(bak, ignore_errors=True)
            shutil.move(str(src), str(bak))
            cleaned.append(f"{folder}/ → {folder}.bak/")
    
    # 2. 移除 Managed/ 中 ReiPatcher 注入的 DLL
    if managed_dir and managed_dir.exists():
        for dll in REIPATCHER_MANAGED_DLLS:
            dll_path = managed_dir / dll
            if dll_path.exists():
                bak_path = managed_dir / (dll + ".bak")
                if bak_path.exists():
                    bak_path.unlink()
                shutil.move(str(dll_path), str(bak_path))
                cleaned.append(f"Managed/{dll} → {dll}.bak")
        
        # 3. 恢复被 ReiPatcher 修改的 UnityEngine.CoreModule.dll
        core_module = managed_dir / "UnityEngine.CoreModule.dll"
        # 查找备份文件（ReiPatcher 格式: .dll.YYYY-MM-DD_HH-MM-SS.bak）
        backups = sorted(managed_dir.glob("UnityEngine.CoreModule.dll.*.bak"), reverse=True)
        if backups and core_module.exists():
            orig_backup = backups[0]
            if core_module.stat().st_size != orig_backup.stat().st_size:
                # 当前文件被修改过，恢复原始
                shutil.move(str(core_module), str(core_module) + ".reipatcher_patched.bak")
                shutil.copy2(str(orig_backup), str(core_module))
                cleaned.append(f"Managed/UnityEngine.CoreModule.dll → 已还原原始版本")
    
    if cleaned and log_callback:
        log_callback("🧹 已清理 ReiPatcher 残留:")
        for item in cleaned:
            log_callback(f"   {item}")
    
    return len(cleaned) > 0



# ===== NW.js 翻译注入 =====


def install_nwjs_hook(game_dir, log_callback=None):
    """为 NW.js 游戏安装翻译钩子"""
    game_dir = Path(game_dir)
    www_dir = game_dir / "www"
    index_html = www_dir / "index.html"
    pkg_json = game_dir / "package.json"
    
    # 1. 复制钩子脚本到 www/
    hook_dest = www_dir / "nwjs_hook.js"
    shutil.copy2(str(NWJS_HOOK_JS), str(hook_dest))
    if log_callback:
        log_callback(f"已复制翻译钩子: www/nwjs_hook.js")
    
    # 1.5 复制通用 NW.js 启动器（绕过被 MTool 修改的 Game.exe）
    nw_exe_dest = game_dir / "启动翻译.exe"
    nw_exe_src = None
    
    # 优先找同版本干净 exe：检查已安装的其他 NW.js 游戏
    for gd_str, ginfo in load_games().items():
        if ginfo.get('engine') == 'nwjs' and gd_str != str(game_dir):
            candidate = Path(gd_str) / (Path(ginfo.get('exe', '')).name if ginfo.get('exe') else '')
            # 找该游戏目录下的原始 Game.exe（不是 启动翻译.exe）
            for f in Path(gd_str).glob('*.exe'):
                if f.name not in ('启动翻译.exe',) and 'UnityCrashHandler' not in f.name:
                    # 验证同版本：nw.dll 大小一致
                    their_nw = Path(gd_str) / 'nw.dll'
                    our_nw = game_dir / 'nw.dll'
                    if their_nw.exists() and our_nw.exists() and \
                       their_nw.stat().st_size == our_nw.stat().st_size:
                        nw_exe_src = f
                        break
            if nw_exe_src:
                break
    
    # 没有同版本干净 exe，用工具目录下的通用 nw.exe
    if not nw_exe_src:
        bundled = NW_EXE
        if bundled.exists():
            nw_exe_src = bundled
    
    if nw_exe_src and nw_exe_src.exists():
        if not nw_exe_dest.exists() or nw_exe_src.stat().st_size != nw_exe_dest.stat().st_size:
            try:
                shutil.copy2(str(nw_exe_src), str(nw_exe_dest))
                if log_callback:
                    log_callback(f"已复制通用启动器: 启动翻译.exe")
            except PermissionError:
                if log_callback:
                    log_callback(f"跳过启动器复制 (文件被占用)")
    
    # 2. 处理 index.html
    if index_html.exists():
        # 已有 index.html → 注入脚本
        html = index_html.read_text(encoding='utf-8', errors='ignore')
        if 'nwjs_hook.js' not in html:
            bak = www_dir / "index.html.bak"
            if not bak.exists():
                shutil.copy2(str(index_html), str(bak))
            if '</head>' in html:
                html = html.replace('</head>', '<script src="nwjs_hook.js"></script>\n</head>')
            elif '</HEAD>' in html:
                html = html.replace('</HEAD>', '<script src="nwjs_hook.js"></script>\n</HEAD>')
            else:
                html = '<script src="nwjs_hook.js"></script>\n' + html
            index_html.write_text(html, encoding='utf-8')
            if log_callback:
                log_callback(f"已注入钩子到 www/index.html (备份: index.html.bak)")
        else:
            if log_callback:
                log_callback(f"钩子已存在，跳过注入")
    else:
        # 没有 index.html → 生成标准 RPG Maker MV/MZ 的 index.html
        js_libs = www_dir / "js" / "libs"
        lib_scripts = ""
        if js_libs.exists():
            for lib in sorted(js_libs.iterdir()):
                if lib.suffix == '.js':
                    lib_scripts += f'    <script type="text/javascript" src="js/libs/{lib.name}"></script>\n'
        
        index_html.write_text(f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Game</title>
    <link rel="icon" href="icon/icon.png" type="image/png">
    <link rel="stylesheet" type="text/css" href="fonts/gamefont.css">
</head>
<body style="background-color: black">
    <script type="text/javascript" src="js/libs/pixi.js"></script>
    <script type="text/javascript" src="js/libs/pixi-tilemap.js"></script>
    <script type="text/javascript" src="js/libs/pixi-picture.js"></script>
    <script type="text/javascript" src="js/libs/fpsmeter.js"></script>
    <script type="text/javascript" src="js/libs/lz-string.js"></script>
    <script type="text/javascript" src="js/libs/iphone-inline-video.browser.js"></script>
{lib_scripts}    <script type="text/javascript" src="js/rpg_core.js"></script>
    <script type="text/javascript" src="js/rpg_managers.js"></script>
    <script type="text/javascript" src="js/rpg_objects.js"></script>
    <script type="text/javascript" src="js/rpg_scenes.js"></script>
    <script type="text/javascript" src="js/rpg_sprites.js"></script>
    <script type="text/javascript" src="js/rpg_windows.js"></script>
    <script type="text/javascript" src="js/plugins.js"></script>
    <script type="text/javascript" src="js/main.js"></script>
    <script src="nwjs_hook.js"></script>
</body>
</html>""", encoding='utf-8')
        if log_callback:
            log_callback(f"已生成 www/index.html (含翻译钩子)")
    
    # 3. 确保 package.json 允许本地网络请求
    if pkg_json.exists():
        try:
            pkg = json.loads(pkg_json.read_text(encoding='utf-8'))
            changed = False
            if 'node-remote' not in pkg:
                pkg['node-remote'] = 'http://127.0.0.1:*'
                changed = True
            if 'chromium-args' not in pkg or 'disable-web-security' not in str(pkg.get('chromium-args', '')):
                pkg['chromium-args'] = (pkg.get('chromium-args', '') + ' --disable-web-security').strip()
                changed = True
            if changed:
                bak = game_dir / "package.json.bak"
                if not bak.exists():
                    shutil.copy2(str(pkg_json), str(bak))
                pkg_json.write_text(json.dumps(pkg, indent=4, ensure_ascii=False), encoding='utf-8')
                if log_callback:
                    log_callback(f"已更新 package.json (备份: package.json.bak)")
        except Exception as e:
            if log_callback:
                log_callback(f"package.json 更新失败: {e}")

class GameTranslatorApp:
    def __init__(self):
        self.root = TkinterDnD.Tk()
        self.root.title("AI 游戏日→中翻译工具")
        self.root.geometry("880x680")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(False, False)
        
        # Drop target
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind('<<Drop>>', self.on_drop)
        
        self.games = load_games()
        self.proxy_status = False
        
        self.build_ui()
        # Auto-start proxy on launch
        self.root.after(500, self.auto_start_proxy)
    
    def build_ui(self):
        # Top bar
        top = tk.Frame(self.root, bg=BG_CARD, height=50)
        top.pack(fill=tk.X)
        top.pack_propagate(False)
        
        tk.Label(top, text="🎮 AI 游戏日→中翻译工具",
                font=FONT_TITLE, bg=BG_CARD, fg=TEXT_PRIMARY).pack(side=tk.LEFT, padx=20, pady=10)
        
        # Proxy indicator
        self.proxy_frame = tk.Frame(top, bg=BG_CARD)
        self.proxy_frame.pack(side=tk.RIGHT, padx=20)
        
        self.proxy_dot = tk.Label(self.proxy_frame, text="●", font=("", 14),
                                   bg=BG_CARD, fg=RED)
        self.proxy_dot.pack(side=tk.LEFT)
        
        self.proxy_label = tk.Label(self.proxy_frame, text="代理: 检查中...",
                                     font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY)
        self.proxy_label.pack(side=tk.LEFT, padx=(5, 15))
        
        self.proxy_btn = tk.Button(self.proxy_frame, text="启动代理", font=FONT_SMALL,
                                    bg=ACCENT2, fg=TEXT_PRIMARY, relief=tk.FLAT,
                                    command=self.toggle_proxy, cursor="hand2",
                                    padx=10, pady=2)
        self.proxy_btn.pack(side=tk.LEFT)
        
        self.settings_btn = tk.Button(self.proxy_frame, text="⚙", font=FONT_NORMAL,
                                       bg=BG_CARD, fg=TEXT_SECONDARY, relief=tk.FLAT,
                                       command=self.open_settings, cursor="hand2",
                                       padx=4, pady=0)
        self.settings_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        # Main content
        main = tk.Frame(self.root, bg=BG_DARK)
        main.pack(fill=tk.BOTH, expand=True, padx=20, pady=15)
        
        # Left: Drop zone
        left = tk.Frame(main, bg=BG_CARD, width=340)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        left.pack_propagate(False)
        
        tk.Label(left, text="📥 拖拽游戏 .exe 到这里",
                font=FONT_TITLE, bg=BG_CARD, fg=TEXT_PRIMARY).pack(pady=(30, 5))
        
        self.drop_zone = tk.Label(left,
            text="╔══════════════════╗\n║                                        ║\n║        🎯  松开鼠标             ║\n║                                        ║\n╚══════════════════╝",
            font=FONT_MONO, bg=BG_INPUT, fg=TEXT_SECONDARY,
            justify=tk.CENTER, padx=20, pady=20)
        self.drop_zone.pack(pady=10)
        
        tk.Label(left, text="或点击下方按钮选择",
                font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY).pack()
        
        tk.Button(left, text="📁 浏览选择游戏...", font=FONT_NORMAL,
                  bg=ACCENT2, fg=TEXT_PRIMARY, relief=tk.FLAT,
                  command=self.browse_game, cursor="hand2",
                  padx=20, pady=8).pack(pady=10)
        
        # Separator
        ttk.Separator(left, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=20, pady=15)
        
        tk.Label(left, text="📋 状态日志", font=FONT_NORMAL,
                bg=BG_CARD, fg=TEXT_SECONDARY).pack(anchor=tk.W, padx=20)
        
        self.log_area = scrolledtext.ScrolledText(left, height=8, font=FONT_MONO,
            bg=BG_DARK, fg=GREEN, insertbackground=TEXT_PRIMARY,
            relief=tk.FLAT, state=tk.DISABLED)
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=20, pady=(5, 20))
        
        # Right: Tabbed panel (Game list + Translation log)
        right = tk.Frame(main, bg=BG_CARD, width=460)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Tab 1: Game list
        game_tab = tk.Frame(self.notebook, bg=BG_CARD)
        self.notebook.add(game_tab, text="  🎯 已安装游戏  ")
        
        tk.Label(game_tab, text="已安装翻译的游戏", font=FONT_TITLE,
                bg=BG_CARD, fg=TEXT_PRIMARY).pack(anchor=tk.W, padx=15, pady=(10, 5))
        
        list_frame = tk.Frame(game_tab, bg=BG_CARD)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))
        
        self.game_canvas = tk.Canvas(list_frame, bg=BG_CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.game_canvas.yview)
        self.game_inner = tk.Frame(self.game_canvas, bg=BG_CARD)
        
        self.game_inner.bind("<Configure>",
            lambda e: self.game_canvas.configure(scrollregion=self.game_canvas.bbox("all")))
        self.game_canvas.create_window((0, 0), window=self.game_inner, anchor=tk.NW, 
                                        width=430)
        self.game_canvas.configure(yscrollcommand=scrollbar.set)
        
        self.game_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.no_games_label = tk.Label(self.game_inner,
            text="还没有安装任何游戏\n拖拽 .exe 文件到左侧开始",
            font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY, justify=tk.CENTER)
        self.no_games_label.pack(pady=40)
        
        # Tab 2: Translation log
        trans_tab = tk.Frame(self.notebook, bg=BG_CARD)
        self.notebook.add(trans_tab, text="  📝 翻译记录  ")
        
        # Toolbar
        trans_toolbar = tk.Frame(trans_tab, bg=BG_CARD)
        trans_toolbar.pack(fill=tk.X, padx=15, pady=(10, 2))
        tk.Label(trans_toolbar, text="实时翻译记录", font=FONT_TITLE,
                bg=BG_CARD, fg=TEXT_PRIMARY).pack(side=tk.LEFT)
        self.trans_count_label = tk.Label(trans_toolbar, text="", font=FONT_SMALL,
                bg=BG_CARD, fg=TEXT_SECONDARY)
        self.trans_count_label.pack(side=tk.LEFT, padx=10)
        tk.Button(trans_toolbar, text="清空", font=FONT_SMALL,
                 bg="#555", fg=TEXT_PRIMARY, relief=tk.FLAT,
                 command=self.clear_trans_log, cursor="hand2",
                 padx=10, pady=2).pack(side=tk.RIGHT)
        
        # Translation list (canvas + scroll)
        trans_list_frame = tk.Frame(trans_tab, bg=BG_CARD)
        trans_list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=(0, 5))
        
        self.trans_canvas = tk.Canvas(trans_list_frame, bg=BG_CARD, highlightthickness=0)
        trans_scrollbar = ttk.Scrollbar(trans_list_frame, orient=tk.VERTICAL, command=self.trans_canvas.yview)
        self.trans_inner = tk.Frame(self.trans_canvas, bg=BG_CARD)
        
        self.trans_inner.bind("<Configure>",
            lambda e: self.trans_canvas.configure(scrollregion=self.trans_canvas.bbox("all")))
        self.trans_canvas.create_window((0, 0), window=self.trans_inner, anchor=tk.NW,
                                        width=430)
        self.trans_canvas.configure(yscrollcommand=trans_scrollbar.set)
        
        self.trans_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        trans_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.trans_placeholder = tk.Label(self.trans_inner,
            text="启动游戏后，翻译记录将在这里显示\n原文 → 译文",
            font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY, justify=tk.CENTER)
        self.trans_placeholder.pack(pady=40)
        
        self._trans_since = 0  # 已拉取的翻译条数
        self._trans_items = []  # 本地缓存
        
        # Bottom bar
        bottom = tk.Frame(self.root, bg=BG_CARD, height=40)
        bottom.pack(fill=tk.X)
        bottom.pack_propagate(False)
        tk.Label(bottom, text="翻译引擎: DeepSeek AI | 日文→繁體中文 | ALT+T 切换原文/译文 | 支持 Unity + NW.js + VN",
                font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY).pack(side=tk.LEFT, padx=20)
        
        self.refresh_game_list()
    
    # ===== Drop / Browse =====
    
    def on_drop(self, event):
        files = self.root.splitlist(event.data)
        for f in files:
            f = f.strip('{}')
            if f.lower().endswith('.exe'):
                self.process_game(f)
                return
        self.log("❌ 请拖入 .exe 文件")
    
    def browse_game(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="选择游戏 .exe 文件",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")]
        )
        if path:
            self.process_game(path)
    
    def process_game(self, exe_path):
        # Check NW.js first
        if is_nwjs_game(exe_path):
            game_dir = str(Path(exe_path).parent)
            info = {
                "name": Path(exe_path).stem,
                "exe": str(exe_path),
                "dir": game_dir,
                "engine": "nwjs",
                "launcher": str(Path(game_dir) / "启动翻译.exe")
            }
            self.log(f"✅ 识别到 NW.js 游戏: {info['name']}")
            if game_dir in self.games:
                self.log("ℹ️ 已安装，直接启动...")
                self.launch_game(game_dir)
                return
            
            # 检测 MTool 冲突
            if has_mtool(game_dir):
                # Check if game is encrypted (must use MTool)
                www = Path(game_dir) / "www"
                has_encrypted = any(www.rglob("*.rpgmvo")) or any(www.rglob("*.rpgmvm"))
                has_data = (www / "data").is_dir()
                is_encrypted_game = has_encrypted and not has_data
                
                if is_encrypted_game:
                    messagebox.showinfo("加密游戏",
                        "此游戏数据已被加密，只能通过 MTool 启动。\n\n"
                        "将使用 MTool 启动游戏并注册到列表中。")
                    self.games[game_dir] = info
                    save_games(self.games)
                    self.log("ℹ️ 加密游戏，使用 MTool 启动")
                    self.refresh_game_list()
                    if messagebox.askyesno("MTool 启动", "是否立即通过 MTool 启动游戏?"):
                        self.launch_game(game_dir)
                    return
                
                choice = messagebox.askyesnocancel("检测到 MTool",
                    "此游戏已安装 MTool 翻译工具。\n\n"
                    "「是」= 卸载 MTool，安装 DeepSeek AI 翻译\n"
                    "「否」= 保留 MTool，通过 MTool 启动\n"
                    "「取消」= 不做任何操作")
                if choice is None:
                    self.log("🚫 已取消")
                    return
                elif choice:
                    remove_mtool(game_dir, self.log)
                else:
                    self.games[game_dir] = info
                    save_games(self.games)
                    self.log("ℹ️ 保留 MTool，使用 MTool 启动")
                    self.refresh_game_list()
                    if messagebox.askyesno("保留 MTool", "将使用 MTool 启动游戏。\n\n是否立即启动?"):
                        self.launch_game(game_dir)
                    return
            
            self.log("📦 安装翻译钩子...")
            self.root.config(cursor="watch")
            self.root.update()
            try:
                install_nwjs_hook(game_dir, self.log)
                self.games[game_dir] = info
                save_games(self.games)
                self.log("✅ 翻译钩子已安装!")
                self.refresh_game_list()
            except Exception as e:
                self.log(f"❌ 安装失败: {e}")
            finally:
                self.root.config(cursor="")
            if messagebox.askyesno("安装完成", f"翻译钩子已安装到:\n{game_dir}\n\n是否立即启动游戏?"):
                self.launch_game(game_dir)
            return
        
        if not is_unity_game(exe_path):
            # 不是 Unity，也不是 NW.js → 尝试 VN 通用 DLL 注入
            exe_path_obj = Path(exe_path)
            if exe_path_obj.suffix.lower() == '.exe':
                game_dir = str(exe_path_obj.parent)
                info = {
                    "name": exe_path_obj.stem,
                    "exe": str(exe_path_obj),
                    "dir": game_dir,
                    "engine": "vn"
                }
                self.log(f"✅ 识别到 VN/其他游戏: {info['name']}")
                if game_dir in self.games:
                    self.log("ℹ️ 已安装，直接启动...")
                    self.launch_game(game_dir)
                    return
                
                self.log("📦 安装通用翻译 DLL...")
                self.root.config(cursor="watch")
                self.root.update()
                try:
                    vn_dll_src = VN_DLL
                    vn_dll_dest = Path(game_dir) / "version.dll"
                    if vn_dll_src.exists():
                        shutil.copy2(str(vn_dll_src), str(vn_dll_dest))
                        self.log("已安装 version.dll 翻译钩子")
                    self.games[game_dir] = info
                    save_games(self.games)
                    self.log("✅ 安装完成!")
                    self.refresh_game_list()
                except Exception as e:
                    self.log(f"❌ 安装失败: {e}")
                finally:
                    self.root.config(cursor="")
                
                if messagebox.askyesno("安装完成", f"翻译 DLL 已安装到:\n{game_dir}\n\n启动游戏后自动生效\n是否立即启动?"):
                    self.launch_game(game_dir)
                return
            
            self.log(f"❌ 不是 Unity 游戏: {exe_path_obj.name}")
            messagebox.showwarning("无法识别", "选择的文件不是 Unity、NW.js 或可执行文件。")
            return
        
        info = get_game_info(exe_path)
        arch = "IL2CPP" if info['il2cpp'] else "Mono"
        if info.get('x64'):
            arch += " x64"
        self.log(f"✅ 识别到 Unity 游戏: {info['name']}")
        self.log(f"   架构: {arch}")
        
        # Check if already installed
        if info['dir'] in self.games:
            self.log("ℹ️ 已安装，直接启动...")
            self.launch_game(info['dir'])
            return
        
        # Check for ReiPatcher conflict (Mono games only) — auto-clean during install
        if info.get('mono'):
            cleanup_reipatcher(info['dir'], self.log)
        
        # Ensure Mono zips exist before installing
        if info.get('mono'):
            if not ensure_mono_zips(x64=info.get('x64', False), log_callback=self.log):
                messagebox.showerror(
                    "缺少依赖",
                    f"Mono 依赖包下载失败。\n\n请手动下载并放到:\n{BUNDLE_DIR}\n\n"
                    f"1. BepInEx 5:\n{BEPINEX_MONO_URL}\n\n"
                    f"2. XUAT Mono:\n{XUAT_MONO_URL}"
                )
                return
        
        # Install
        self.log("📦 安装翻译框架...")
        self.root.config(cursor="watch")
        self.root.update()
        
        try:
            if info.get('mono'):
                install_framework_mono(info['dir'], x64=info.get('x64', False), log_callback=self.log)
            else:
                install_framework(info['dir'])
            self.games[info['dir']] = info
            save_games(self.games)
            self.log("✅ 安装完成!")
            self.refresh_game_list()
        except Exception as e:
            self.log(f"❌ 安装失败: {e}")
        finally:
            self.root.config(cursor="")
        
        # Ask to launch
        if messagebox.askyesno("安装完成", f"翻译框架已安装到:\n{info['dir']}\n\n是否立即启动游戏?"):
            self.launch_game(info['dir'])
    
    # ===== Game List =====
    
    def refresh_game_list(self):
        for w in self.game_inner.winfo_children():
            w.destroy()
        
        if not self.games:
            self.no_games_label = tk.Label(self.game_inner,
                text="还没有安装任何游戏\n拖拽 .exe 文件到左侧开始",
                font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY, justify=tk.CENTER)
            self.no_games_label.pack(pady=40)
            return
        
        for game_dir, info in self.games.items():
            if not Path(game_dir).exists():
                continue
            
            card = tk.Frame(self.game_inner, bg=BG_INPUT, padx=10, pady=6)
            card.pack(fill=tk.X, padx=8, pady=2)
            
            # Top row: name + tag + buttons
            top_row = tk.Frame(card, bg=BG_INPUT)
            top_row.pack(fill=tk.X)
            
            arch_tag = "IL2CPP" if info.get('il2cpp') else ("Mono" if info.get('mono') else ("NW.js" if info.get('engine') == 'nwjs' else "VN"))
            if info.get('x64'):
                arch_tag += " x64"
            arch_color = "#00bcd4" if info.get('il2cpp') else ("#ff9800" if info.get('mono') else ("#9c27b0" if info.get('engine') == 'nwjs' else "#607d8b"))
            
            # Name + tag (left)
            name_part = tk.Frame(top_row, bg=BG_INPUT)
            name_part.pack(side=tk.LEFT)
            tk.Label(name_part, text=f"🎮 {info['name']}", font=FONT_NORMAL,
                    bg=BG_INPUT, fg=TEXT_PRIMARY).pack(side=tk.LEFT)
            tk.Label(name_part, text=f" {arch_tag} ", font=("", 7),
                    bg=arch_color, fg="#fff").pack(side=tk.LEFT, padx=4)
            
            # Buttons (right, always visible)
            btn_frame = tk.Frame(top_row, bg=BG_INPUT)
            btn_frame.pack(side=tk.RIGHT)
            tk.Button(btn_frame, text="✕ 移除", font=FONT_SMALL,
                     bg="#555", fg=TEXT_PRIMARY, relief=tk.FLAT,
                     command=lambda d=game_dir: self.remove_game(d),
                     cursor="hand2", padx=8, pady=2).pack(side=tk.RIGHT, padx=1)
            tk.Button(btn_frame, text="▶ 启动", font=FONT_SMALL,
                     bg=GREEN, fg="#000", relief=tk.FLAT,
                     command=lambda d=game_dir: self.launch_game(d),
                     cursor="hand2", padx=12, pady=2).pack(side=tk.RIGHT, padx=1)
            
            # Bottom row: path (truncated)
            path_str = info.get('dir', '')
            if len(path_str) > 55:
                path_str = '...' + path_str[-52:]
            tk.Label(card, text=path_str, font=("", 7),
                    bg=BG_INPUT, fg=TEXT_SECONDARY, anchor=tk.W).pack(fill=tk.X, anchor=tk.W)
    
    def launch_game(self, game_dir):
        info = self.games.get(game_dir, {})
        exe = info.get('exe', '')

        # VN 游戏：注入 DLL + 自动打开 Textractor GUI
        if info.get('engine') == 'vn':
            self.log(f"🚀 启动游戏 + Textractor: {info['name']}")
            dll = str(Path(game_dir) / "version.dll")
            # injector 改为 import + 线程调用，避免 PyInstaller 打包后
            # sys.executable 指向 client.exe 自身导致重启主程序的 bug
            try:
                from injector import launch_and_inject
                threading.Thread(
                    target=launch_and_inject,
                    args=(exe, dll),
                    daemon=True
                ).start()
            except Exception as e:
                self.log(f"❌ DLL 注入失败: {e}")
            # 自动打开 Textractor GUI
            if TEXTRACTOR_EXE.exists():
                subprocess.Popen([str(TEXTRACTOR_EXE)])
                self.log("📋 Textractor 已启动，请在窗口中 Attach 游戏进程")
            self._start_overlay()  # VN 模式：启动翻译浮窗 + 剪贴板监听
            self.update_proxy_status()
            return
        
        # 对 NW.js 游戏，优先用通用启动器（绕过被改过的 Game.exe）
        if info.get('engine') == 'nwjs':
            # 检查是否有 MTool 启动器
            mtool_bat = Path(game_dir) / "与工具一同启动.bat"
            if mtool_bat.exists():
                self.log("🚀 通过 MTool 启动游戏...")
                subprocess.Popen(['cmd', '/c', 'start', str(mtool_bat)], 
                               cwd=str(game_dir))
                self.update_proxy_status()
                return
            
            launcher = info.get('launcher', '')
            if launcher and Path(launcher).exists():
                exe = launcher
            elif not Path(exe).exists():
                exe = str(Path(game_dir) / "启动翻译.exe")
        
        if not exe or not Path(exe).exists():
            self.log("❌ 找不到游戏 exe")
            return
        
        # Ensure proxy is running
        if not check_proxy_running():
            self.log("🔌 启动翻译代理...")
            if not start_proxy():
                self.log("❌ 代理启动失败")
                messagebox.showerror("错误", "无法启动翻译代理服务器。\n请确认 Python 已安装且 translate_server.py 存在。")
                return
            self.log("✅ 代理已启动")
        
        self.log(f"🚀 启动游戏: {info.get('name', Path(exe).stem)}")
        # 启动游戏时清空翻译记录，本局只显示当前游戏的翻译
        self.clear_trans_log()
        subprocess.Popen([exe], cwd=str(Path(exe).parent))
        self.update_proxy_status()
    
    def remove_game(self, game_dir):
        if messagebox.askyesno("确认", "确定要移除此游戏吗？\n（不会删除游戏文件，只移除翻译框架记录）"):
            del self.games[game_dir]
            save_games(self.games)
            self.refresh_game_list()
            self.log("🗑️ 已移除")
    
    # ===== Proxy =====
    
    def auto_start_proxy(self):
        """Auto-start proxy when client launches"""
        if not check_proxy_running():
            self.log("🔌 自动启动代理...")
            start_proxy()
        self.update_proxy_status()
        # 开始拉取翻译记录
        self.poll_translations()
    
    def update_proxy_status(self):
        running = check_proxy_running()
        self.proxy_status = running
        if running:
            self.proxy_dot.config(fg=GREEN)
            self.proxy_label.config(text="代理: 运行中")
            self.proxy_btn.config(text="停止代理", bg=RED)
        else:
            self.proxy_dot.config(fg=RED)
            self.proxy_label.config(text="代理: 已停止")
            self.proxy_btn.config(text="启动代理", bg=ACCENT2)
        
        self.root.after(10000, self.update_proxy_status)
    
    def toggle_proxy(self):
        if self.proxy_status:
            stop_proxy()
            time.sleep(0.5)
            self.log("🔌 代理已停止")
        else:
            if start_proxy():
                self.log("✅ 代理已启动")
            else:
                self.log("❌ 代理启动失败")
        self.update_proxy_status()
    
    # ===== Settings =====
    
    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("⚙️ AI 翻译设置")
        win.geometry("460x320")
        win.configure(bg=BG_CARD)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        
        win.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 460) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 320) // 2
        win.geometry(f"+{x}+{y}")
        
        pad = {"padx": 20, "pady": (10, 2)}
        
        tk.Label(win, text="⚙️ AI 翻译设置", font=FONT_TITLE,
                bg=BG_CARD, fg=TEXT_PRIMARY).pack(**pad, anchor=tk.W)
        
        tk.Label(win, text="API Key", font=FONT_SMALL,
                bg=BG_CARD, fg=TEXT_SECONDARY).pack(**pad, anchor=tk.W)
        key_var = tk.StringVar(value=SETTINGS.get("api_key", ""))
        key_entry = tk.Entry(win, textvariable=key_var, font=FONT_NORMAL,
                            bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
                            relief=tk.FLAT, show="•")
        key_entry.pack(fill=tk.X, padx=20, pady=(0, 8))
        
        tk.Label(win, text="模型名称", font=FONT_SMALL,
                bg=BG_CARD, fg=TEXT_SECONDARY).pack(**pad, anchor=tk.W)
        model_var = tk.StringVar(value=SETTINGS.get("model", "deepseek-chat"))
        model_combo = ttk.Combobox(win, textvariable=model_var, font=FONT_NORMAL,
            values=["deepseek-chat", "deepseek-v4-flash", "deepseek-reasoner"],
            state="readonly")
        model_combo.pack(fill=tk.X, padx=20, pady=(0, 8))
        
        tk.Label(win, text="API 地址", font=FONT_SMALL,
                bg=BG_CARD, fg=TEXT_SECONDARY).pack(**pad, anchor=tk.W)
        url_var = tk.StringVar(value=SETTINGS.get("api_url", "https://api.deepseek.com/v1/chat/completions"))
        url_entry = tk.Entry(win, textvariable=url_var, font=FONT_NORMAL,
                            bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
                            relief=tk.FLAT)
        url_entry.pack(fill=tk.X, padx=20, pady=(0, 8))
        
        tk.Label(win, text="代理端口", font=FONT_SMALL,
                bg=BG_CARD, fg=TEXT_SECONDARY).pack(**pad, anchor=tk.W)
        port_var = tk.StringVar(value=str(SETTINGS.get("proxy_port", 18888)))
        port_entry = tk.Entry(win, textvariable=port_var, font=FONT_NORMAL,
                             bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
                             relief=tk.FLAT, width=8)
        port_entry.pack(fill=tk.X, padx=20, pady=(0, 8))
        
        btn_frame = tk.Frame(win, bg=BG_CARD)
        btn_frame.pack(fill=tk.X, padx=20, pady=15)
        
        def save():
            SETTINGS["api_key"] = key_var.get()
            SETTINGS["model"] = model_var.get()
            SETTINGS["api_url"] = url_var.get()
            SETTINGS["proxy_port"] = int(port_var.get())
            save_settings(SETTINGS)
            self.log("⚙️ 设置已保存，重启代理后生效")
            win.destroy()
        
        tk.Button(btn_frame, text="💾 保存", font=FONT_NORMAL,
                 bg=ACCENT2, fg=TEXT_PRIMARY, relief=tk.FLAT,
                 command=save, cursor="hand2", padx=20, pady=5).pack(side=tk.RIGHT, padx=5)
        
        tk.Button(btn_frame, text="取消", font=FONT_NORMAL,
                 bg="#555", fg=TEXT_PRIMARY, relief=tk.FLAT,
                 command=win.destroy, cursor="hand2", padx=20, pady=5).pack(side=tk.RIGHT, padx=5)
    
    # ===== Logging =====
    
    def log(self, msg):
        self.log_area.config(state=tk.NORMAL)
        self.log_area.insert(tk.END, msg + "\n")
        self.log_area.see(tk.END)
        self.log_area.config(state=tk.DISABLED)
    
    # ===== 翻译记录显示 =====
    
    def poll_translations(self):
        """定时拉取翻译记录"""
        port = SETTINGS.get("proxy_port", 18888)
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/recent?since={self._trans_since}"
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                items = data.get("items", [])
                if items:
                    for item in items:
                        self._add_trans_item(item)
                    self._trans_since = data.get("total", self._trans_since + len(items))
        except Exception:
            pass  # 代理未运行或网络问题，静默跳过
        self.root.after(1500, self.poll_translations)
    
    def _add_trans_item(self, item):
        """添加一条翻译记录到显示面板"""
        # 移除占位符
        if self.trans_placeholder:
            self.trans_placeholder.destroy()
            self.trans_placeholder = None
        
        orig = item.get("original", "")
        trans = item.get("translated", "")
        tm = item.get("time", "")
        
        card = tk.Frame(self.trans_inner, bg=BG_INPUT, padx=10, pady=6)
        card.pack(fill=tk.X, padx=8, pady=2)
        
        # 时间戳
        time_frame = tk.Frame(card, bg=BG_INPUT)
        time_frame.pack(fill=tk.X)
        tk.Label(time_frame, text=f"🕐 {tm}", font=("", 7),
                bg=BG_INPUT, fg=TEXT_SECONDARY).pack(side=tk.RIGHT)
        
        # 原文（日文）
        orig_frame = tk.Frame(card, bg=BG_INPUT)
        orig_frame.pack(fill=tk.X, anchor=tk.W)
        tk.Label(orig_frame, text="🇯🇵 ", font=FONT_SMALL,
                bg=BG_INPUT, fg="#ff9800").pack(side=tk.LEFT)
        tk.Label(orig_frame, text=orig, font=FONT_NORMAL,
                bg=BG_INPUT, fg=TEXT_PRIMARY, wraplength=380, justify=tk.LEFT).pack(side=tk.LEFT)
        
        # 箭头
        tk.Label(card, text="  ⬇  ", font=("", 8),
                bg=BG_INPUT, fg=TEXT_SECONDARY).pack(anchor=tk.W, padx=(15, 0))
        
        # 译文（繁体中文）
        trans_frame = tk.Frame(card, bg=BG_INPUT)
        trans_frame.pack(fill=tk.X, anchor=tk.W)
        tk.Label(trans_frame, text="🇹🇼 ", font=FONT_SMALL,
                bg=BG_INPUT, fg=GREEN).pack(side=tk.LEFT)
        tk.Label(trans_frame, text=trans, font=FONT_NORMAL,
                bg=BG_INPUT, fg=GREEN, wraplength=380, justify=tk.LEFT).pack(side=tk.LEFT)
        
        self._trans_items.append(card)
        
        # 限制显示条数
        if len(self._trans_items) > 200:
            old = self._trans_items.pop(0)
            old.destroy()
        
        # 滚动到底部
        self.trans_canvas.yview_moveto(1.0)
        
        # 更新计数
        self.trans_count_label.config(text=f"({len(self._trans_items)} 条)")
    
    def clear_trans_log(self):
        """清空翻译记录（跳过代理中已有记录，只显示新翻译）"""
        for w in self._trans_items:
            w.destroy()
        self._trans_items.clear()
        # 将 since 设为代理当前 total，跳过已有记录
        port = SETTINGS.get("proxy_port", 18888)
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/recent")
            with urllib.request.urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                self._trans_since = data.get("total", 0)
        except Exception:
            self._trans_since = 0
        self.trans_count_label.config(text="(0 条)")
        # 显示占位符
        if not self.trans_placeholder:
            self.trans_placeholder = tk.Label(self.trans_inner,
                text="已清空，等待新的翻译...",
                font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY, justify=tk.CENTER)
            self.trans_placeholder.pack(pady=40)
        else:
            self.trans_placeholder.config(text="已清空，等待新的翻译...")
    
    def poll_clipboard(self):
        """监听剪贴板：配合 Textractor 等外部文字钩子工具"""
        if not getattr(self, '_clipboard_running', True):
            return
        try:
            text = self.root.clipboard_get()
            if text and len(text) > 1 and text != getattr(self, '_clipboard_last', ''):
                self._clipboard_last = text
                # 检查是否含日文假名
                if any('\u3040' <= c <= '\u30ff' for c in text):
                    # 发送到代理翻译
                    port = SETTINGS.get("proxy_port", 18888)
                    url = f"http://127.0.0.1:{port}/translate?from=ja&to=zh-TW&text="
                    import urllib.request
                    try:
                        req = urllib.request.Request(url + urllib.parse.quote(text, safe=''))
                        with urllib.request.urlopen(req, timeout=5) as resp:
                            translated = resp.read().decode('utf-8')
                        # 显示到翻译面板
                        item = {"time": time.strftime("%H:%M:%S"), "from": "ja",
                                "to": "zh-TW", "original": text, "translated": translated}
                        self._add_trans_item(item)
                        self._update_overlay(text, translated)
                    except Exception:
                        pass
        except Exception:
            pass
        self.root.after(500, self.poll_clipboard)
    

    def _ensure_overlay(self):
        if hasattr(self, "_overlay") and self._overlay.winfo_exists():
            return
        self._overlay = tk.Toplevel(self.root)
        self._overlay.title("翻译浮窗")
        self._overlay.geometry("420x140+100+100")
        self._overlay.attributes("-topmost", True)
        self._overlay.overrideredirect(True)
        self._overlay.configure(bg=BG_DARK)
        close = tk.Button(self._overlay, text="✕", font=("", 8), bg=RED, fg="#fff",
                         relief=tk.FLAT, command=self._overlay_hide, cursor="hand2", padx=4, pady=0)
        close.place(relx=1.0, x=-2, y=2, anchor=tk.NE)
        self._ov_orig = tk.Label(self._overlay, text="", font=FONT_SMALL,
                                  bg=BG_DARK, fg="#ff9800", wraplength=380, justify=tk.LEFT)
        self._ov_orig.pack(padx=12, pady=(10, 0), anchor=tk.W)
        self._ov_trans = tk.Label(self._overlay, text="等待翻译...", font=FONT_NORMAL,
                                   bg=BG_DARK, fg=GREEN, wraplength=380, justify=tk.LEFT)
        self._ov_trans.pack(padx=12, pady=(4, 10), anchor=tk.W)
        self._dx = self._dy = 0
        def drag_start(e):
            self._dx, self._dy = e.x, e.y
        def drag_move(e):
            x = self._overlay.winfo_x() + e.x - self._dx
            y = self._overlay.winfo_y() + e.y - self._dy
            self._overlay.geometry(f"+{x}+{y}")
        self._overlay.bind("<Button-1>", drag_start)
        self._overlay.bind("<B1-Motion>", drag_move)

    def _update_overlay(self, orig, translated):
        self._ensure_overlay()
        self._ov_orig.config(text=orig[:200])
        self._ov_trans.config(text=translated[:300])

    def _overlay_hide(self):
        if hasattr(self, "_overlay"):
            self._overlay.destroy()
        self._clipboard_running = False

    def _start_overlay(self):
        """确认使用翻译方案后，启动浮窗和剪贴板监听"""
        if not getattr(self, '_clipboard_running', False):
            self._clipboard_running = True
            self._ensure_overlay()
            self.poll_clipboard()

    def run(self):
        self._clipboard_last = ""
        self.root.mainloop()


# ===== 入口 =====

def check_dependencies():
    issues = []
    if not BEPINEX_ZIP.exists():
        issues.append(f"缺少 {BEPINEX_ZIP.name} (IL2CPP)")
    if not XUAT_ZIP.exists():
        issues.append(f"缺少 {XUAT_ZIP.name} (IL2CPP)")
    if not PROXY_SCRIPT.exists():
        issues.append(f"缺少 {PROXY_SCRIPT.name}")
        # Mono zips are optional — will be auto-downloaded when needed
        mono_missing = []
        if not BEPINEX_MONO_ZIP.exists():
            mono_missing.append(BEPINEX_MONO_ZIP.name)
        if not BEPINEX_MONO_X64_ZIP.exists():
            mono_missing.append(BEPINEX_MONO_X64_ZIP.name)
        if not XUAT_MONO_ZIP.exists():
            mono_missing.append(XUAT_MONO_ZIP.name)
        if mono_missing and not issues:
            # Only warn about Mono zips if everything else is OK
            print(f"ℹ️  Mono 依赖包待下载: {', '.join(mono_missing)}")
            print(f"   首次安装 Mono 游戏时将自动下载")
    return issues

def preflight_checks():
    """启动前环境检查。返回 (ok, message)；ok=False 时 message 非空，应弹窗后退出。"""
    frozen = getattr(sys, 'frozen', False)

    # 1. Python 版本检查（仅源码态，打包态用内置解释器无需检查）
    if not frozen and sys.version_info < (3, 8):
        return (False, "需要 Python 3.8 或更高版本。\n"
                       "当前版本: %s\n"
                       "请到 https://www.python.org/downloads/ 下载安装。" % sys.version.split()[0])

    # 2. tkinterdnd2 缺失友好提示（仅源码态需要检查，打包态 collect_all 已内置）
    if not frozen:
        try:
            import tkinterdnd2  # noqa: F401
        except ImportError:
            return (False, "未安装依赖 tkinterdnd2。\n\n"
                           "请运行以下命令安装:\n"
                           "    pip install tkinterdnd2\n\n"
                           "或使用打包好的 client.exe 无需安装任何依赖。")

    return (True, "")


if __name__ == '__main__':
    # 启动前环境检查
    ok, errmsg = preflight_checks()
    if not ok:
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("无法启动", errmsg)
            root.destroy()
        except Exception:
            print(errmsg)
        sys.exit(1)

    # 资源文件检查
    deps = check_dependencies()
    if deps:
        msg = "缺少以下文件，请确保它们与客户端在同一目录:\n\n" + "\n".join(f"  • {d}" for d in deps)
        # Try tk messagebox
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showwarning("缺少依赖", msg)
            root.destroy()
        except:
            print(msg)
        sys.exit(1)

    app = GameTranslatorApp()

    # API key 空值检查：弹窗提示但不退出，让用户进 GUI 后去设置里填
    if not SETTINGS.get('api_key'):
        app.root.after(800, lambda: messagebox.showwarning(
            "需要配置 API Key",
            "尚未配置 DeepSeek API Key。\n\n"
            "请点击主界面右上角 ⚙ 按钮填入你自己的 key。\n\n"
            "申请地址: https://platform.deepseek.com/"
        ))

    app.run()
