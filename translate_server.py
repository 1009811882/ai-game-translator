"""
DeepSeek Translation Proxy Server for XUnity Auto Translator
=============================================================
通用翻译代理 - 支持任意 Unity 游戏
启动后 XUAT 会通过 http://127.0.0.1:18888/translate 调用此代理

用法: python translate_server.py [--port 18888] [--model deepseek-chat]
"""

import json
import sys
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
import argparse
import os

# ===== 配置 - 可通过命令行参数覆盖 =====
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "YOUR_DEEPSEEK_API_KEY")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL = "deepseek-chat"
LISTEN_PORT = 18888
# =====================================

# 语言映射
LANG_MAP = {
    'ja': 'Japanese',
    'zh-TW': 'Traditional Chinese',
    'zh-CN': 'Traditional Chinese (use only characters in Japanese fonts)',
    'zh': 'Traditional Chinese',
    'en': 'English',
    'ko': 'Korean',
    'zh-Hant': 'Traditional Chinese',
    'zh-Hans': 'Traditional Chinese',
}

SYSTEM_PROMPT = """You are a professional game translator.
Translate the text to {tgt_lang}.
CRITICAL RULES:
1. Output ONLY the translation, nothing else.
2. Use TRADITIONAL CHINESE (繁體中文) when target is Chinese.
3. Use only characters that exist in Japanese fonts when possible.
4. Keep formatting tags unchanged (<color=...>, <size=...>, etc).
5. Keep numbers and variables unchanged ({0}, {1}, etc).
6. Use natural, colloquial language appropriate for game dialogue."""


class TranslationHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        
        if parsed.path == '/translate':
            from_lang = params.get('from', ['ja'])[0]
            to_lang = params.get('to', ['zh-TW'])[0]
            text = params.get('text', [''])[0]
            
            if not text:
                self._respond('')
                return
            
            print(f"[翻译] {from_lang}→{to_lang}: {text[:60]}...", flush=True)
            translated = self._translate(text, from_lang, to_lang)
            print(f"[结果] → {translated[:60]}...", flush=True)
            
            self._respond(translated)
        elif parsed.path == '/health':
            self.send_response(200)
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()
    
    def _respond(self, text):
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.end_headers()
        self.wfile.write(text.encode('utf-8'))
    
    def _translate(self, text, from_lang, to_lang):
        src = LANG_MAP.get(from_lang, from_lang)
        tgt = LANG_MAP.get(to_lang, to_lang)
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(tgt_lang=tgt)},
            {"role": "user", "content": text}
        ]
        
        body = json.dumps({
            "model": MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 2048,
            "stream": False
        }).encode('utf-8')
        
        req = urllib.request.Request(
            DEEPSEEK_API_URL,
            data=body,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {DEEPSEEK_API_KEY}',
            }
        )
        
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"[错误] {e}", file=sys.stderr, flush=True)
            return text
    
    def log_message(self, format, *args):
        pass


def main():
    global LISTEN_PORT, MODEL, DEEPSEEK_API_KEY, DEEPSEEK_API_URL
    
    parser = argparse.ArgumentParser(description='DeepSeek 翻译代理')
    parser.add_argument('--port', type=int, default=18888, help='监听端口')
    parser.add_argument('--model', default='deepseek-chat', help='DeepSeek 模型')
    parser.add_argument('--key', help='API Key (或设置环境变量 DEEPSEEK_API_KEY)')
    parser.add_argument('--url', help='API 地址 (默认 DeepSeek)')
    args = parser.parse_args()
    
    LISTEN_PORT = args.port
    if args.key:
        DEEPSEEK_API_KEY = args.key
    if args.url:
        DEEPSEEK_API_URL = args.url
    MODEL = args.model
    
    server = HTTPServer(('127.0.0.1', LISTEN_PORT), TranslationHandler)
    print(f"[代理] http://127.0.0.1:{LISTEN_PORT}/translate", flush=True)
    print(f"[代理] 模型: {MODEL}", flush=True)
    print(f"[代理] 等待请求... (Ctrl+C 停止)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("
[代理] 已停止", flush=True)


if __name__ == '__main__':
    main()
