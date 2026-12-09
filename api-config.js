/* ============================================================
 * api-config.js —— 全站唯一的后端 API 地址配置（B组维护）
 *
 * 前端页面在加载各模块 api.js 之前先加载本文件，api.js 从这里读取 baseUrl，
 * 因此「后端地址」只存在这一个文件里，不再散落硬编码在业务代码中。
 *
 * 地址解析优先级：
 *   1. URL 查询参数 ?api=https://xxx        （临时联调/演示切换，不落盘）
 *   2. localStorage 键 ARK_API_BASE         （在某台机器上临时固定的地址）
 *   3. 本机访问（localhost / 127.0.0.1）→ 本机后端 http://127.0.0.1:8000
 *   4. 其它情况（GitHub Pages 等）→ 下方 DEPLOYED_API_BASE（公网部署地址）
 *
 * 公网后端地址变更时：只修改 DEPLOYED_API_BASE 一处并提交；
 * 临时验证无需改代码：打开页面加 ?api=https://新地址 即可。
 * ============================================================ */

(function () {
    'use strict';

    // ===== 公网部署的后端 API 地址（部署平台/隧道地址变更时只改这一行）=====
    // 当前部署方式：FastAPI + Uvicorn 本机运行，经 Cloudflare 快速隧道提供公网 HTTPS。
    // 详细部署与重启步骤见 docs/DEPLOYMENT.md。
    var DEPLOYED_API_BASE = 'https://resumes-counting-surrounding-barriers.trycloudflare.com';

    var LOCAL_API_BASE = 'http://127.0.0.1:8000';
    var LOOPBACK_HOSTS = { 'localhost': 1, '127.0.0.1': 1, '0.0.0.0': 1, '::1': 1 };

    function normalize(base) {
        return String(base || '').trim().replace(/\/+$/, '');
    }

    var fromQuery = null;
    try {
        var params = new URLSearchParams(window.location.search);
        fromQuery = params.get('api') || params.get('api_base');
    } catch (err) { /* 极老浏览器不支持 URLSearchParams 时忽略 */ }

    var fromStorage = null;
    try {
        fromStorage = window.localStorage.getItem('ARK_API_BASE');
    } catch (err) { /* 隐私模式下 localStorage 可能不可用 */ }

    var host = String(window.location.hostname || '').toLowerCase();
    var isLocalDev = LOOPBACK_HOSTS[host] === 1;
    var source = fromQuery ? 'query'
        : fromStorage ? 'localStorage'
        : (isLocalDev ? 'local-dev' : 'deployed');
    var baseUrl = normalize(
        fromQuery || fromStorage || (isLocalDev ? LOCAL_API_BASE : DEPLOYED_API_BASE)
    );

    window.ARK_API_CONFIG = {
        baseUrl: baseUrl,
        deployedApiBase: normalize(DEPLOYED_API_BASE),
        localApiBase: LOCAL_API_BASE,
        isLocalDev: isLocalDev,
        source: source,
        /** 在浏览器控制台调用可临时切换后端：ARK_API_CONFIG.setBaseUrl('https://x') 后刷新 */
        setBaseUrl: function (url) {
            var next = normalize(url);
            try {
                window.localStorage.setItem('ARK_API_BASE', next);
            } catch (err) { /* ignore */ }
            window.ArkApiBase = next;
            window.ARK_API_BASE_URL = next;
        }
    };

    // 跨组兼容别名：与 C 组《跨组统一接口协议》约定的全局变量名保持一致，
    // A 组/C 组统一接线时读取任意一个都能拿到同一个公网后端地址。
    window.ArkApiBase = baseUrl;
    window.ARK_API_BASE_URL = baseUrl;

    console.info('[反诈方舟] API base =', baseUrl, '(来源: ' + source + ')');
})();
