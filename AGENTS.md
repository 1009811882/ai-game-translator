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
| `games.json` | `{gameDir: {name, exe, dir, il2cpp, mono, x64, engine, launcher}}` |
| `settings.json` | User settings (api_key, model, proxy_port). GUI saves. |
| `BepInEx-*-*.zip` | Framework archives (IL2CPP, Mono x86, Mono x64). |
| `XUAT-*.zip` | XUnity Auto Translator plugins (IL2CPP, Mono). |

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
- **API key hardcoded** in 3 places. GUI settings dialog overrides.
- **Translation direction:** ja → zh-TW (Traditional Chinese).
- **Windows only.** Uses `taskkill`, `netstat`, `pythonw`, batch scripts.
- **NW.js exe version matching:** `nw.exe` and `nw.dll` must match. Tool copies from compatible installed game or uses bundled v0.72.0.
- **Batch mode timer:** 300ms hold per batch. Single items skip batching for immediate response.
- **XUAT hotkey:** `ALT+T` toggles original/translated in-game.
- **ReiPatcher conflict:** Auto-cleaned during Mono install. `CoreModule.dll` restored from timestamped backup.
- **Generated index.html:** Must have scripts in `<body>` (not `<head>`) for RPG Maker compatibility.
- **Encrypted RPG Maker:** Cannot replace MTool. Detected by `.rpgmvo` files + missing `www/data/`.

## Dependencies

- Python 3.x + `tkinterdnd2` (`pip install tkinterdnd2`) for GUI.
- `translate_server.py`: stdlib only.
- `nwjs_hook.js`: vanilla JS, no dependencies.

## No Build System

Pure Python scripts. Verify with `python client.pyw` or `python install.py <game_dir>`.
