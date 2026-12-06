/* ============================================================
 * shared/ark-api-config.js —— A 组页面兼容层（集成分支）
 *
 * 背景：A 组原实现中本文件保存 productionOrigin，B 组统一方案改为
 * “后端地址唯一来源 = 仓库根目录 api-config.js”。
 * 本文件因此只做别名同步，不再保存任何地址或密钥；
 * window.ArkApiBase / window.ARK_API_BASE_URL 始终与
 * window.ARK_API_CONFIG.baseUrl 保持一致。
 * ============================================================ */

(function (root) {
    'use strict';
    var config = root.ARK_API_CONFIG;
    if (config && config.baseUrl) {
        root.ArkApiBase = config.baseUrl;
        root.ARK_API_BASE_URL = config.baseUrl;
    }
})(window);
