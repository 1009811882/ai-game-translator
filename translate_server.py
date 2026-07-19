"""
DeepSeek Translation Proxy Server for XUnity Auto Translator
=============================================================
通用翻译代理 - 支持任意 Unity 游戏
启动后 XUAT 会通过 http://127.0.0.1:18888/translate 调用此代理

用法: python translate_server.py [--port 18888] [--model deepseek-chat] [--batch | --no-batch]

批量模式 (--batch): 将短时间内的多条翻译攒到一起，一次 API 调用处理多条
单条模式 (--no-batch): 每条文本单独请求 AI（默认）
"""

import json
import sys
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from collections import deque
import argparse
import os
import time
import threading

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

SYSTEM_PROMPT_SINGLE = """You are a professional game translator.
Translate the given Japanese text to {tgt_lang}.
CRITICAL RULES:
1. Output ONLY the translation, no other text.
2. Use TRADITIONAL CHINESE (繁體中文).
3. Keep all formatting tags unchanged (<color=...>, <size=...>, <i>, etc).
4. Keep numbers and variables unchanged ({{0}}, {{1}}, etc).
5. Use natural, colloquial language appropriate for game dialogue."""

SYSTEM_PROMPT_BATCH = """You are a professional game translator.
Translate EACH numbered Japanese text below to {tgt_lang}.
Output exactly one translation per line with the same number prefix.
CRITICAL RULES:
1. Output ONLY "N. translation" per line, no other text.
2. Use TRADITIONAL CHINESE (繁體中文).
3. Keep all formatting tags unchanged.
4. Keep numbers and variables unchanged ({{0}}, {{1}}, etc).
5. Use natural, colloquial language appropriate for game dialogue.
6. Translate ALL items, maintain exact order and numbering."""

# 最近翻译记录（供 GUI 拉取显示）
MAX_RECENT = 500
recent_translations = deque(maxlen=MAX_RECENT)


def has_japanese_kana(text):
    """检查文本是否包含日文假名（ひらがな/カタカナ）。纯汉字可能是中文，无需翻译。"""
    for ch in text:
        if '\u3040' <= ch <= '\u309f':   # ひらがな
            return True
        if '\u30a0' <= ch <= '\u30ff':   # カタカナ
            return True
    return False

# ===== 批量翻译引擎 =====

BATCH_TIMEOUT = 0.3      # 300ms 攒一批
BATCH_MAX_SIZE = 20      # 最多 20 条一批
BATCH_ENABLED = True


class BatchTranslator:
    """批量翻译引擎：攒多条文本，一次 API 调用批量翻译"""

    def __init__(self):
        self.lock = threading.RLock()
        self.queue = []           # [(text, from_lang, to_lang, event, result_holder), ...]
        self.timer = None

    def submit(self, text, from_lang, to_lang):
        """提交一条翻译请求，阻塞直到翻译完成，返回译文"""
        event = threading.Event()
        result_holder = [text]  # 默认返回原文
        
        do_flush = False
        with self.lock:
            self.queue.append((text, from_lang, to_lang, event, result_holder))
            if len(self.queue) == 1:
                # 第一条，启动定时器
                self.timer = threading.Timer(BATCH_TIMEOUT, self._flush)
                self.timer.daemon = True
                self.timer.start()
            elif len(self.queue) >= BATCH_MAX_SIZE:
                # 达到最大批次，取消定时器，锁外刷新
                if self.timer:
                    self.timer.cancel()
                    self.timer = None
                do_flush = True
        
        if do_flush:
            self._flush()
        
        # 等待翻译完成
        event.wait(timeout=30)
        return result_holder[0]

    def _flush(self):
        """取出队列中所有请求，批量调用 AI"""
        with self.lock:
            if not self.queue:
                return
            batch = list(self.queue)
            self.queue.clear()
            self.timer = None

        # 分组：相同语言对的放一起
        groups = {}
        for item in batch:
            key = (item[1], item[2])  # (from_lang, to_lang)
            groups.setdefault(key, []).append(item)

        for (from_lang, to_lang), items in groups.items():
            self._process_group(items, from_lang, to_lang)

    def _process_group(self, items, from_lang, to_lang):
        """处理同一语言对的批量翻译"""
        src = LANG_MAP.get(from_lang, from_lang)
        tgt = LANG_MAP.get(to_lang, to_lang)
        
        # 单条就走原 prompt，不走批量格式（避免 AI 多输出编号前缀）
        if len(items) == 1:
            text = items[0][0]
            translated = translate_single(text, from_lang, to_lang)
            event = items[0][3]
            items[0][4][0] = translated
            recent_translations.append({
                "time": time.strftime("%H:%M:%S"),
                "from": from_lang, "to": to_lang,
                "original": text, "translated": translated,
            })
            event.set()
            return
        
        # 多条：构建编号文本
        numbered = "
".join(f"{i+1}. {item[0]}" for i, item in enumerate(items))
        
        system_prompt = SYSTEM_PROMPT_BATCH.format(src_lang=src, tgt_lang=tgt)
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": numbered}
        ]
        
        body = json.dumps({
            "model": MODEL,
            "messages": messages,
            "temperature": 0.3,       # 批量翻译降低温度，让输出更格式稳定
            "max_tokens": 4096,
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
        
        translations = None
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                content = result['choices'][0]['message']['content'].strip()
            
            translations = self._parse_numbered(content, len(items))
            ok_count = sum(1 for t in translations if t)
            print(f"[批量] {len(items)}条 → {ok_count}条成功" + 
                  (f", {len(items)-ok_count}条失败将逐条重试" if ok_count < len(items) else ""),
                  flush=True)
            
        except Exception as e:
            print(f"[批量错误] {e}", file=sys.stderr, flush=True)
        
        # 分发结果：成功的直接返回，失败的逐条重试
        for i, item in enumerate(items):
            text, fl, tl, event, result_holder = item
            
            if translations and i < len(translations) and translations[i]:
                translated = translations[i]
            else:
                # 失败降级：逐条翻译
                translated = translate_single(text, fl, tl)
            
            result_holder[0] = translated
            recent_translations.append({
                "time": time.strftime("%H:%M:%S"),
                "from": fl, "to": tl,
                "original": text, "translated": translated,
            })
            event.set()

    def _parse_numbered(self, content, expected_count):
        """解析 AI 返回的编号翻译。兼容多种格式：'1. xxx' '1) xxx' '1、xxx' '1 xxx'"""
        import re
        results = [None] * expected_count
        found = 0
        
        for line in content.strip().split('
'):
            line = line.strip()
            if not line:
                continue
            # 匹配行首的数字编号: "1.", "1)", "1、", "1 ", "1:", "1．"
            m = re.match(r'^(\d{1,2})\s*[.)、:．]\s*', line)
            if not m:
                # 也尝试纯数字 + 空格: "1 text"
                m = re.match(r'^(\d{1,2})\s+(.*)', line)
                if m:
                    idx = int(m.group(1)) - 1
                    trans = m.group(2).strip()
                else:
                    continue
            else:
                idx = int(m.group(1)) - 1
                trans = line[m.end():].strip()
            
            if 0 <= idx < expected_count and trans and not results[idx]:
                results[idx] = trans
                found += 1
        
        return results


# 全局批处理器
batch_translator = BatchTranslator()


def translate_single(text, from_lang, to_lang):
    """单条翻译（非批量模式）"""
    src = LANG_MAP.get(from_lang, from_lang)
    tgt = LANG_MAP.get(to_lang, to_lang)
    
    system_prompt = SYSTEM_PROMPT_SINGLE.format(tgt_lang=tgt)
    messages = [
        {"role": "system", "content": system_prompt},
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


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    """多线程 HTTP 服务器"""
    daemon_threads = True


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
            
            # 不含假名的文本（纯汉字/符号）大概率已是中文，直接返回原文
            if not has_japanese_kana(text):
                print(f"[跳过] 非日文: {text[:60]}...", flush=True)
                recent_translations.append({
                    "time": time.strftime("%H:%M:%S"),
                    "from": from_lang, "to": to_lang,
                    "original": text, "translated": text,
                })
                self._respond(text)
                return
            
            print(f"[翻译] {from_lang}→{to_lang}: {text[:60]}...", flush=True)
            
            if BATCH_ENABLED:
                translated = batch_translator.submit(text, from_lang, to_lang)
            else:
                translated = translate_single(text, from_lang, to_lang)
                # 单条模式记录
                recent_translations.append({
                    "time": time.strftime("%H:%M:%S"),
                    "from": from_lang,
                    "to": to_lang,
                    "original": text,
                    "translated": translated,
                })
            
            print(f"[结果] → {translated[:60]}...", flush=True)
            self._respond(translated)
            
        elif parsed.path == '/health':
            self.send_response(200)
            self.end_headers()
            
        elif parsed.path == '/recent':
            since = int(params.get('since', ['0'])[0])
            items = list(recent_translations)[since:]
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            resp = json.dumps({"count": len(items), "total": len(recent_translations), "items": items}, ensure_ascii=False)
            self.wfile.write(resp.encode('utf-8'))
            
        elif parsed.path == '/stats':
            # 返回批量统计
            total = len(recent_translations)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            resp = json.dumps({"total_translations": total, "batch_mode": BATCH_ENABLED}, ensure_ascii=False)
            self.wfile.write(resp.encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()
    
    def _respond(self, text):
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.end_headers()
        self.wfile.write(text.encode('utf-8'))
    
    def log_message(self, format, *args):
        pass


def main():
    global LISTEN_PORT, MODEL, DEEPSEEK_API_KEY, DEEPSEEK_API_URL, BATCH_ENABLED
    
    parser = argparse.ArgumentParser(description='DeepSeek 翻译代理')
    parser.add_argument('--port', type=int, default=18888, help='监听端口')
    parser.add_argument('--model', default='deepseek-chat', help='DeepSeek 模型')
    parser.add_argument('--key', help='API Key (或设置环境变量 DEEPSEEK_API_KEY)')
    parser.add_argument('--url', help='API 地址 (默认 DeepSeek)')
    parser.add_argument('--batch', action='store_true', default=True, help='启用批量翻译（默认）')
    parser.add_argument('--no-batch', action='store_true', help='禁用批量翻译，逐条请求')
    parser.add_argument('--batch-timeout', type=float, default=0.3, help='批量等待时间(秒)，默认0.3')
    parser.add_argument('--batch-size', type=int, default=20, help='批量最大条数，默认20')
    args = parser.parse_args()
    
    LISTEN_PORT = args.port
    if args.key:
        DEEPSEEK_API_KEY = args.key
    if args.url:
        DEEPSEEK_API_URL = args.url
    MODEL = args.model
    
    if args.no_batch:
        BATCH_ENABLED = False
    else:
        BATCH_ENABLED = True
        global BATCH_TIMEOUT, BATCH_MAX_SIZE
        BATCH_TIMEOUT = args.batch_timeout
        BATCH_MAX_SIZE = args.batch_size
        # 更新 batch_translator 的默认值（重建）
        # 参数通过模块级变量传递
    
    server = ThreadingHTTPServer(('127.0.0.1', LISTEN_PORT), TranslationHandler)
    mode = f"批量(最多{BATCH_MAX_SIZE}条/{BATCH_TIMEOUT*1000:.0f}ms)" if BATCH_ENABLED else "逐条"
    print(f"[代理] http://127.0.0.1:{LISTEN_PORT}/translate", flush=True)
    print(f"[代理] 模型: {MODEL} | 模式: {mode}", flush=True)
    print(f"[代理] 等待请求... (Ctrl+C 停止)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("
[代理] 已停止", flush=True)


if __name__ == '__main__':
    main()
