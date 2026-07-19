# UnityAutoTranslator — Agent Instructions

## Purpose
A Unity game Japanese→Traditional Chinese AI translation toolkit. Supports **IL2CPP** (BepInEx 6) and **Mono** (BepInEx 5) Unity games. Provides a GUI (drag-and-drop) and CLI to install the BepInEx mod framework + XUnity Auto Translator into Unity games, then routes in-game text through a local proxy to the DeepSeek AI API for translation.

## Architecture

```
Game (IL2CPP/Mono) → XUnity Auto Translator → local proxy :18888 → DeepSeek API
                       (BepInEx plugin)          (translate_server.py)   (deepseek-chat)
```

- **`client.pyw`** — GUI client (tkinter, drag-and-drop). Installs frameworks, manages games, launches proxy + game.
- **`translate_server.py`** — HTTP proxy (`http://127.0.0.1:18888/translate`). Converts XUAT GET requests into DeepSeek Chat Completions API calls.
- **`install.py`** — CLI installer. Same logic as the GUI but headless.
- **`games.json`** — Registry of installed games (`{gameDir: {name, exe, dir, il2cpp, mono, x64}}`).
- **`settings.json`** — User settings (api_key, model, api_url, proxy_port). Created on first GUI save.
- **`BepInEx-IL2CPP.zip`** / **`XUAT-IL2CPP.zip`** — Framework archives for IL2CPP games (BepInEx 6 + .NET runtime).
- **`BepInEx-Mono.zip`** / **`XUAT-Mono.zip`** — Framework archives for Mono games (BepInEx 5, no runtime needed). Auto-downloaded from GitHub on first Mono install if missing.
- **`启动客户端.bat`** — Launches `client.pyw` with `pythonw` (no console window).

## Architecture Detection

| Feature | IL2CPP | Mono |
|---------|--------|------|
| Key indicator | `_Data/il2cpp_data/` | `_Data/Managed/` |
| BepInEx version | 6 (with dotnet runtime) | 5 (uses game's Mono runtime) |
| Zip files | `BepInEx-IL2CPP.zip` + `XUAT-IL2CPP.zip` | `BepInEx-Mono.zip` + `XUAT-Mono.zip` |
| BepInEx.cfg | Has `[Il2Cpp]` section | No `[Il2Cpp]` section |
| Plugin entry | `*-BepInEx-IL2CPP.dll` | `*-BepInEx.dll` (or `*-BepInEx-Mono.dll`) |

Detection logic in `get_game_info()`: checks `_Data/il2cpp_data/` for IL2CPP, `_Data/Managed/` (without il2cpp_data) for Mono. Also detects x64 via `UnityCrashHandler64.exe`.

## Key Constraints / Gotchas

- **Mono zips are auto-downloaded** on first use from GitHub (with `ghproxy.net` mirror fallback for China). URLs are hardcoded in source.
- **Default proxy port: 18888.** XUAT config hardcodes `http://127.0.0.1:18888/translate`. Changing the port requires regenerating `AutoTranslatorConfig.ini`.
- **API key is hardcoded** in `install.py` (line 24), `client.pyw` (`DEFAULT_SETTINGS`), and `translate_server.py` (line 19) as fallback. GUI settings dialog can override.
- **Translation direction:** Japanese → Traditional Chinese (zh-TW). The system prompt in `translate_server.py` enforces Traditional Chinese output.
- **XUAT hotkey:** `ALT+T` toggles original/translated text in-game.
- **Windows only.** Uses `taskkill`, `netstat`, batch scripts, `pythonw`.
- **ReiPatcher conflict detection:** For Mono games, if `ReiPatcher/` or `AutoTranslator/` folders exist in the game directory, a warning is shown (BepInEx may conflict with existing ReiPatcher setups).

## Dependencies

- Python 3.x with `tkinter` (bundled) and `tkinterdnd2` (`pip install tkinterdnd2`) for the GUI.
- `translate_server.py` uses only stdlib (`http.server`, `urllib`).

## How Installation Works

### IL2CPP
1. Extract `BepInEx-IL2CPP.zip` → game root (includes `dotnet/` runtime + `winhttp.dll`).
2. Extract `XUAT-IL2CPP.zip` → game root (plugins land in `BepInEx/plugins/`).
3. Write `BepInEx/config/BepInEx.cfg` (with `[Il2Cpp] HarmonySupport=true`).
4. Write `BepInEx/config/AutoTranslatorConfig.ini` (XUAT → local proxy).

### Mono
1. Ensure `BepInEx-Mono.zip` and `XUAT-Mono.zip` exist (auto-download if missing).
2. Extract `BepInEx-Mono.zip` → game root (BepInEx 5 core + `winhttp.dll`).
3. Extract `XUAT-Mono.zip` → game root (plugins in `BepInEx/plugins/`).
4. Write `BepInEx/config/BepInEx.cfg` (without `[Il2Cpp]` section).
5. Write `BepInEx/config/AutoTranslatorConfig.ini` (same as IL2CPP).

Removing a game from the GUI only removes the JSON record — it does NOT delete files from the game directory.

## No Build System

This is a pure Python script project. No compilation, no tests, no linting configured. To verify changes, run `python client.pyw` or `python translate_server.py --port 18888`.
