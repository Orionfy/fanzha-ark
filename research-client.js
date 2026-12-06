/* Shared anonymous data client. No dialogue, role name, or answer text is sent. */
(function () {
    'use strict';
    const key = 'ark.research.uuid.v1';
    const valid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
    let id = null, accepted = false, version = null;
    // 统一地址来源：根目录 api-config.js（B 组维护）；兼容 A 组 ArkApiBase 与 C 组协议别名
    const base = (window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl) || window.ArkApiBase || window.ARK_API_BASE_URL || (['localhost', '127.0.0.1'].includes(location.hostname) ? 'http://127.0.0.1:8000' : null);
    const denyKey = 'ark.research.withdraw.pending.v1';
    let changing = false;
    const withdrawalState = () => { try { return localStorage.getItem(denyKey); } catch (_) { return 'pending'; } };
    const denied = () => Boolean(withdrawalState());
    const uuid = () => crypto.randomUUID();
    try {
        id = localStorage.getItem(key);
        if (!valid.test(id || '')) {
            id = uuid();
            localStorage.setItem(key, id);
        }
    } catch (_) { id = null; }
    async function request(path, method = 'GET', body) {
        if (!id || !base) throw new Error('匿名数据服务尚不可用');
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 5000);
        try {
            const res = await fetch(base.replace(/\/$/, '') + '/api/research' + path, {
                method, signal: controller.signal, cache: 'no-store',
                headers: {'X-Anonymous-ID': id, ...(body ? {'Content-Type':'application/json'} : {})},
                ...(body ? {body: JSON.stringify(body)} : {})
            });
            if (!res.ok) throw new Error('数据服务请求失败 (' + res.status + ')');
            return await res.json();
        } finally { clearTimeout(timer); }
    }
    async function status() {
        const result = await request('/consent');
        if (!changing) accepted = result.accepted && !denied();
        version = result.version;
        return {...result, accepted};
    }
    async function consent(value) {
        if (changing) throw new Error('正在处理同意状态');
        changing = true;
        if (!value) {
            accepted = false;
            try { localStorage.setItem(denyKey, 'pending'); } catch (_) {}
        }
        try {
            const result = await request('/consent', 'PUT', {accepted: value, version});
            if (value) localStorage.removeItem(denyKey);
            else localStorage.setItem(denyKey, 'denied');
            accepted = result.accepted && !denied();
            return {...result, accepted};
        } finally { changing = false; }
    }
    // The backend records only real training endpoint transitions. No client event submission.
    function headers() {
        return accepted && !changing && !denied() && id && base ? {'X-Anonymous-ID': id} : {};
    }
    async function assessment(answers, attemptId = uuid()) {
        if (!accepted || changing || denied()) return {recorded:false};
        return request('/assessment', 'POST', {instrument:'ark-self-check-v1', attempt_id:attemptId, answers});
    }
    window.ArkResearch = {status, consent, headers, assessment, profile: () => request('/profile')};
    // Compact non-modal control; refusal never blocks training. D4 can replace notice copy.
    function mount() {
        const panel = document.createElement('details');
        panel.style.cssText = 'position:fixed;bottom:12px;right:12px;z-index:10001;max-width:min(340px,90vw);max-height:65vh;overflow:auto;padding:10px;background:#172338;color:white;border:1px solid #64748b;border-radius:8px;font:14px/1.5 sans-serif';
        const title = document.createElement('summary');
        title.textContent = '研究数据与隐私（自愿）';
        panel.append(title);
        const description = document.createElement('p');
        description.textContent = '未同意前不采集研究学习记录。拒绝不影响训练。';
        panel.append(description);
        const message = document.createElement('p');
        message.setAttribute('role','status');
        const yes = document.createElement('button'), no = document.createElement('button');
        yes.type = no.type = 'button';
        yes.textContent = '同意参与'; no.textContent = '拒绝 / 撤回并删除';
        yes.disabled = no.disabled = true;
        panel.append(yes, no, message);
        document.body.append(panel);
        async function refresh() {
            try {
                const notice = await request('/notice');
                description.textContent = notice.text + (notice.dataset === 'development' ? ' 当前为开发测试环境。' : '');
                await status();
                yes.disabled = no.disabled = false;
                message.textContent = accepted ? '已同意，可随时撤回。' : withdrawalState() === 'pending' ? '撤回尚未确认，已暂停采集；请重试删除。' : '未同意，不记录研究数据。';
            } catch (_) { accepted = false; message.textContent = '研究服务不可用；可正常学习。'; }
        }
        async function change(value) {
            yes.disabled = no.disabled = true;
            try {
                await consent(value);
                message.textContent = value ? '已同意，可随时撤回。' : '已停止并删除服务器记录。';
            } catch (_) { accepted = false; message.textContent = '未确认操作成功，请联网重试；本页已暂停采集。'; }
            finally { yes.disabled = no.disabled = false; }
        }
        yes.addEventListener('click', () => change(true));
        no.addEventListener('click', () => change(false));
        refresh();
        window.addEventListener('focus', refresh);
        window.addEventListener('storage', event => { if (event.key === denyKey) refresh(); });
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
    else mount();
})();
