Unity 游戏日->中翻译工具
========================

【首次使用】
1. 双击 启动翻译工具.bat 启动程序
2. 首次启动会弹窗提示配置 API Key
3. 点击主界面右上角 ⚙ 按钮
4. 填入你自己的 DeepSeek API Key
   申请地址: https://platform.deepseek.com/
5. 点击"保存"，重启程序即可使用

【使用方法】
1. 把游戏 .exe 拖到左侧"拖拽游戏 .exe 到这里"框里
   （或点击"浏览选择游戏..."按钮）
2. 程序会自动识别游戏类型并安装翻译框架
3. 安装完成后点击右侧游戏卡片上的"▶ 启动"
4. 游戏运行时翻译自动生效
5. 游戏内按 ALT+T 切换原文/译文显示

【支持的游戏类型】
- Unity IL2CPP（BepInEx 6）
- Unity Mono x86/x64（BepInEx 5）
- NW.js / RPG Maker MV/MZ
- VN 游戏（通过 Textractor 文字钩子）

【常见问题】

Q: 启动后右上角代理灯是红色？
A: 翻译代理未运行。点击"启动代理"按钮，或检查端口 18888 是否被占用
   （可在 ⚙ 设置里改端口）。

Q: 杀毒软件报毒？
A: 本工具使用 DLL 注入和 BepInEx 框架，容易被 Windows Defender / 360 误报。
   请将整个文件夹加入杀毒软件白名单/信任区。

Q: 翻译不生效？
A: 请依次检查：
   1) 右上角代理灯是否绿色（运行中）
   2) ⚙ 设置里 API Key 是否已填
   3) 网络是否能访问 api.deepseek.com

Q: 双击 启动翻译工具.bat 没反应？
A: 可能被杀毒软件拦截。检查 Windows Defender 隔离区，
   或右键"以管理员身份运行"。
   注意：本程序自带 Python 运行时（python\ 目录），无需另外安装 Python。

Q: 端口 18888 被占用？
A: 点击 ⚙ 按钮修改代理端口，保存后重启程序。

Q: 想清除已安装游戏的翻译记录？
A: 右侧游戏卡片上的"✕ 移除"按钮只移除记录，
   不删除游戏文件里的翻译框架。

【数据存储位置】
你的设置和游戏列表保存在：
  %APPDATA%\unity-auto-translator\
  - settings.json  （API Key 等设置）
  - games.json      （已安装游戏列表）

【系统要求】
- Windows 10 或更高
- 需要联网（调用 DeepSeek AI 翻译 API）
- 不需要安装 Python（已内置便携版）

【关于】
翻译引擎: DeepSeek AI
翻译方向: 日文 -> 繁體中文
