/* ============================================================
 * shared/ark-api-config.js —— A 组页面兼容层（集成分支）
 *
 * 统一方案：后端地址唯一来源 = 仓库根目录 api-config.js
 * （window.ARK_API_CONFIG.baseUrl），本文件只做别名同步，
 * 不再保存 productionOrigin 或任何密钥。
 *
 * 兼容性：若页面未加载根目录 api-config.js（例如 A 组既有单测、
 * 独立片段），保留原行为：本机 http 回退 127.0.0.1:8000，
 * 其它情况为空字符串（模块 api.js 会给出“服务未配置”提示）。
 * ============================================================ */

(function (root) {
    'use strict';
    var config = root.ARK_API_CONFIG;
    if (config && config.baseUrl) {
        root.ArkApiBase = config.baseUrl;
        root.ARK_API_BASE_URL = config.baseUrl;
        return;
    }
    var location = root.location || {};
    var host = String(location.hostname || '');
    var isLocal = ['127.0.0.1', 'localhost', '[::1]'].indexOf(host) !== -1;
    var base = isLocal && location.protocol === 'http:' ? 'http://127.0.0.1:8000' : '';
    root.ArkApiBase = base;
    root.ARK_API_BASE_URL = base;
})(window);
