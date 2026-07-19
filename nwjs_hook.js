/**
 * NW.js 翻译注入脚本 — RPG Maker MV/MZ 专用
 * =============================================
 * 钩住 Bitmap.drawText / measureTextWidth，将日文文本发给翻译代理，
 * 用回传的中文替换后再绘制到 Canvas 上。
 *
 * 用法: 在 www/index.html 的 <head> 中加一行:
 *   <script src="nwjs_hook.js"></script>
 * 并确保翻译代理已启动 (默认 http://127.0.0.1:18888)
 */

(function() {
    'use strict';

    var PROXY_URL = 'http://127.0.0.1:18888/translate';
    var FROM_LANG = 'ja';
    var TO_LANG = 'zh-TW';

    // 翻译缓存: {原文: 译文}
    var cache = {};
    // 正在翻译中的文本 (防重复请求)
    var pending = {};
    // 已加载的静态翻译
    var staticTrans = {};

    console.log('[翻译钩子] 初始化中...');

    // ===== 通信：通过 HTTP 调用翻译代理 =====

    function requestTranslation(text, callback) {
        if (cache[text]) {
            callback(cache[text]);
            return;
        }
        if (pending[text]) {
            // 正在翻译中，等结果
            pending[text].push(callback);
            return;
        }
        pending[text] = [callback];

        var url = PROXY_URL + '?from=' + FROM_LANG + '&to=' + TO_LANG +
                  '&text=' + encodeURIComponent(text);
        var xhr = new XMLHttpRequest();
        xhr.open('GET', url, true);
        xhr.timeout = 5000;
        xhr.onload = function() {
            var translated = xhr.responseText || text;
            cache[text] = translated;
            var cbs = pending[text] || [];
            delete pending[text];
            for (var i = 0; i < cbs.length; i++) {
                cbs[i](translated);
            }
        };
        xhr.onerror = function() {
            var cbs = pending[text] || [];
            delete pending[text];
            for (var i = 0; i < cbs.length; i++) {
                cbs[i](text); // 失败返回原文
            }
        };
        xhr.send();
    }

    // ===== 钩住 Bitmap =====

    function installHooks() {
        // RPG Maker 可能在启动后才定义 Bitmap，轮询等待
        if (typeof Bitmap === 'undefined' || !Bitmap.prototype.drawText) {
            setTimeout(installHooks, 200);
            return;
        }

        console.log('[翻译钩子] Bitmap 已就绪，安装钩子...');

        var _drawText = Bitmap.prototype.drawText;
        var _measureTextWidth = Bitmap.prototype.measureTextWidth;

        // 钩住 drawText — 实际渲染时替换文字
        Bitmap.prototype.drawText = function(text, x, y, maxWidth, lineHeight, align) {
            if (!text || typeof text !== 'string' || text.trim() === '') {
                return _drawText.apply(this, arguments);
            }

            var self = this;
            var args = arguments;

            if (cache[text]) {
                // 已有缓存翻译，直接用
                args[0] = cache[text];
                return _drawText.apply(self, args);
            }

            // 首次遇到：先用原文渲染，后台请求翻译
            // 下次渲染时会用缓存
            if (!pending[text]) {
                requestTranslation(text, function(translated) {
                    // 翻译回来后不需要立即重绘，下次渲染自动生效
                });
            }

            return _drawText.apply(self, args);
        };

        // 钩住 measureTextWidth — 用翻译后的文本测量宽度
        Bitmap.prototype.measureTextWidth = function(text) {
            if (text && typeof text === 'string' && cache[text]) {
                return _measureTextWidth.call(this, cache[text]);
            }
            return _measureTextWidth.apply(this, arguments);
        };

        console.log('[翻译钩子] 已安装！等待翻译代理: ' + PROXY_URL);
    }

    // ===== 启动 =====
    // 等待页面加载完成后安装钩子
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            setTimeout(installHooks, 500);
        });
    } else {
        setTimeout(installHooks, 500);
    }

})();
