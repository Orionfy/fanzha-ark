/* B 组部署可用后填入真实的 HTTPS origin，无结尾路径，不在此处保存密钥。 */
(function (root) {
    'use strict';
    const productionOrigin = '';
    const local = ['127.0.0.1', 'localhost', '[::1]'].includes(root.location.hostname);
    root.ArkApiBase = local && root.location.protocol === 'http:' ? 'http://127.0.0.1:8000' : productionOrigin;
})(window);
