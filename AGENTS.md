# UnityAutoTranslator — Agent Instructions

## Purpose

A multi-engine game Japanese→Traditional Chinese AI translation toolkit. Supports:
- **Unity IL2CPP** (BepInEx 6)
- **Unity Mono** x86/x64 (BepInEx 5)
- **NW.js / RPG Maker MV/MZ** (JS hook injection)

Provides a GUI (drag-and-drop) and CLI to install translation frameworks, then routes in-game text through a local proxy to the DeepSeek AI API.

## Architecture

```
Game → XUnity Auto Translator / JS Hook → local proxy :18888 → DeepSeek API
         (BepInEx plugin / nwjs_hook.js)   (translate_server.py)
```

### Key Files

| File | Role |
|------|------|
| `client.pyw` | GUI (tkinter + tkinterdnd2). Drag-drop install, game list, translation log display. |
| `install.py` | CLI installer for all game types. |
| `translate_server.py` | HTTP proxy on `:18888`. Batch translate mode, kana pre-filter, `/recent` endpoint. |
| `nwjs_hook.js` | Injected into NW.js games. Hooks `Bitmap.drawText/measureTextWidth`, sends to proxy. |
| `nw.exe` | Generic NW.js launcher (v0.72.0, for bypassing MTool-patched Game.exe). |
| `games.json` | `{gameDir: {name, exe, dir, il2cpp, mono, x64, engine, launcher}}` - stored in `%APPDATA%\unity-auto-translator\` |
| `settings.json` | User settings (api_key, model, proxy_port). GUI saves. Stored in `%APPDATA%\unity-auto-translator\` |
| `BepInEx-*-*.zip` | Framework archives (IL2CPP, Mono x86, Mono x64). |
| `XUAT-*.zip` | XUnity Auto Translator plugins (IL2CPP, Mono). |
| `打包-便携版.bat` | Packaging script: builds a portable distribution with bundled Python (no install required for end users). |
| `启动翻译工具.bat` | Launcher in the distribution: starts `client.pyw` with the bundled portable Python. |
| `启动客户端.bat` | Launcher for source/dev mode: starts `client.pyw` with system Python (auto-installs tkinterdnd2 if missing). |

## Game Detection Flow

```
drag .exe → is_nwjs_game() → has_mtool() / is_encrypted?
          → is_unity_game() → get_game_info() → IL2CPP / Mono / x64?
```

### NW.js Detection
- `nw.dll` or `nw_elf.dll` + `package.json` + `www/` directory

### Encryption Detection (RPG Maker)
- Has `.rpgmvo`/`.rpgmvm` files AND `www/data/` missing → encrypted → **must use MTool**
- Plain NW.js → install `nwjs_hook.js` + generate `index.html`

### Architecture Detection (Unity)
- `_Data/il2cpp_data/` → IL2CPP (BepInEx 6)
- `_Data/Managed/` without il2cpp_data → Mono (BepInEx 5)
- `UnityCrashHandler64.exe` → x64

## Translation Proxy (`translate_server.py`)

### Batch Mode (default)
Gathers texts arriving within 300ms into one API call (max 20 items).
- Single items skip batch format, use direct prompt
- Failed items fall back to single translation
- Parse numbered responses with regex: `N. translation`

### Kana Pre-filter
Text without hiragana/katakana (pure kanji/hanzi) → returned as-is, zero API cost.

### Endpoints
| Path | Description |
|------|-------------|
| `/translate?from=ja&to=zh-TW&text=...` | Translate text |
| `/health` | Health check (200) |
| `/recent?since=N` | Recent translations JSON (for GUI display) |

## Installation Logic

### Unity IL2CPP
1. Extract `BepInEx-IL2CPP.zip` (includes dotnet runtime + winhttp.dll)
2. Extract `XUAT-IL2CPP.zip`
3. Write `BepInEx.cfg` (with `[Il2Cpp] HarmonySupport=true`)
4. Write `AutoTranslatorConfig.ini` (`InitializeHarmonyDetourBridge=True`)

### Unity Mono (x86/x64)
1. Download matching BepInEx 5 zip if missing
2. Auto-clean ReiPatcher residue:
   - Rename `ReiPatcher/` → `.bak/`, `AutoTranslator/` → `.bak/`
   - Remove injected DLLs from `Managed/` → `.dll.bak`
   - Restore original `UnityEngine.CoreModule.dll` from backup
3. Extract BepInEx 5 + XUAT Mono
4. Write config (no `[Il2Cpp]` section)

### NW.js
1. Copy `nwjs_hook.js` → `www/`
2. Copy matching `nw.exe` as `启动翻译.exe` (from another installed game or bundled)
3. If `www/index.html` exists → inject `<script src="nwjs_hook.js"></script>` before `</head>`
4. If not → generate standard RPG Maker index.html (scripts in `<body>`)
5. Update `package.json` with `node-remote` + `chromium-args`

### MTool Detection
- Has `与工具一同启动.bat` or `winmm.dll` or `MTool_Game.exe`
- If encrypted → force MTool launch, no choice
- If not encrypted → offer 3-way choice (remove / keep / cancel)

## Key Constraints / Gotchas

- **Default proxy port: 18888.** Hardcoded in XUAT config and NW.js hook.
- **API key NOT hardcoded** (was in 3 places, now cleared). New users must configure their own DeepSeek API key via the ⚙ settings dialog on first launch. Code reads `DEEPSEEK_API_KEY` env var as fallback.
- **Translation direction:** ja -> zh-TW (Traditional Chinese).
- **Windows only.** Uses `taskkill`, `netstat`, batch scripts.
- **Path separation (重要):** `BUNDLE_DIR` (read-only resources: zips, dlls, Textractor) is separate from `USER_DATA_DIR` (writable: settings.json, games.json, proxy.pid). In packaged mode `BUNDLE_DIR = sys._MEIPASS` (or script dir), `USER_DATA_DIR = %APPDATA%\unity-auto-translator\`. Old users' data auto-migrated from BUNDLE_DIR to USER_DATA_DIR on first launch.
- **NW.js exe version matching:** `nw.exe` and `nw.dll` must match. Tool copies from compatible installed game or uses bundled v0.72.0.
- **Batch mode timer:** 300ms hold per batch. Single items skip batching for immediate response.
- **XUAT hotkey:** `ALT+T` toggles original/translated in-game.
- **ReiPatcher conflict:** Auto-cleaned during Mono install. `CoreModule.dll` restored from timestamped backup.
- **Generated index.html:** Must have scripts in `<body>` (not `<head>`) for RPG Maker compatibility.
- **Encrypted RPG Maker:** Cannot replace MTool. Detected by `.rpgmvo` files + missing `www/data/`.
- **Startup checks:** `preflight_checks()` in `client.pyw` validates Python version (3.8+), tkinterdnd2 availability (source mode only), and prompts for API key if empty.

## Distribution / Packaging

Two ways to run:

### Source mode (dev / users with Python)
- Run `启动客户端.bat` (auto-detects `python`/`pythonw`, auto-installs `tkinterdnd2` if missing).
- Requires Python 3.8+ installed and in PATH.

### Portable mode (new users, no install)
- Run `打包-便携版.bat` to build `dist\unity-auto-translator\` with a bundled portable Python.
- The portable Python is the official embeddable zip (3.11.9) + tkinter extracted from the full installer + pip-installed tkinterdnd2.
- End users double-click `启动翻译工具.bat` which uses `python\pythonw.exe` - no Python install needed.
- **Why not PyInstaller?** PyInstaller's bootloader enables Control Flow Guard (CFG) by default, which causes `python311.dll` to fail to load (`Failed to load Python DLL ... FormatMessageW failed`, issue #9352). Reproduced on Windows Server 2022 and Windows 11. Rebuilding the bootloader with `--no-cfg` requires Visual Studio Build Tools, so the portable-Python approach was chosen instead.

### Subprocess launching (packaging-aware)
- `translate_server.py` is launched as a separate process: source mode uses `sys.executable + translate_server.py`, packaged mode would use a sibling `translate_server.exe` (PyInstaller plan, now uses portable `python.exe`).
- `injector.py` is imported and run in a daemon thread (not subprocess) to avoid `sys.executable` pointing to the wrong binary in packaged mode.

## Dependencies

### Source mode
- Python 3.8+ + `tkinterdnd2` (`pip install tkinterdnd2`). `启动客户端.bat` auto-installs it if missing.
- `translate_server.py`: stdlib only.
- `nwjs_hook.js`: vanilla JS, no dependencies.

### Portable mode (for distribution)
- Bundled Python 3.11.9 embeddable + tkinter (extracted from full installer) + tkinterdnd2 (pip-installed during packaging).
- End users need nothing installed - just double-click `启动翻译工具.bat`.

## Build / Packaging

- `打包-便携版.bat`: one-click packaging script. Downloads Python embeddable + full zip, extracts tkinter, installs pip + tkinterdnd2, assembles `dist\unity-auto-translator\`.
- Supports resume (skips already-downloaded/extracted/installed steps).
- All output logged to `打包-便携版-日志.txt`.
- Verify with `python client.pyw` (source mode) or `启动翻译工具.bat` (portable mode).
