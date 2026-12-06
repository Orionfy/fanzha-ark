/* A-group preview: read development profile results, never submit research data. */
(function (root) {
    'use strict';

    const modules = ['theater', 'battle', 'soup', 'knowledge'];
    const count = value => Number.isSafeInteger(value) && value >= 0;
    const validScore = value => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100;

    function summarize(profile) {
        if (!profile || profile.dataset !== 'development' || !profile.modules) throw new Error('UNSUPPORTED_DATASET');
        const completed = modules.map(name => profile.modules[name]?.completed);
        const knowledge = profile.modules.knowledge;
        if (!completed.every(count) || !count(profile.training_count) ||
            completed.reduce((a, b) => a + b, 0) !== profile.training_count ||
            !count(knowledge.correct) || !count(knowledge.total) || knowledge.correct > knowledge.total) {
            throw new Error('INVALID_PROFILE');
        }
        const score = profile.latest_assessment?.score ?? null;
        if (score !== null && !validScore(score)) throw new Error('INVALID_PROFILE');
        return {
            training: profile.training_count, coverage: completed.filter(n => n > 0).length,
            accuracy: knowledge.total ? Math.round(100 * knowledge.correct / knowledge.total) : null,
            score
        };
    }

    async function read(client) {
        const status = await client.status();
        if (status?.accepted !== true || !client.headers()['X-Anonymous-ID']) return null;
        const data = await client.profile();
        // Withdrawal may have happened while the network request was pending.
        if (!client.headers()['X-Anonymous-ID']) return null;
        return summarize(data);
    }

    function mount(win) {
        const doc = win.document;
        const panel = doc.getElementById('ark-research-profile');
        const client = win.ArkResearch;
        const local = ['127.0.0.1', 'localhost', '[::1]'].includes(win.location.hostname);
        if (!panel || !local || win.ArkApiBase !== 'http://127.0.0.1:8000' ||
            !['status', 'headers', 'profile'].every(k => typeof client?.[k] === 'function')) return;

        const button = doc.getElementById('ark-research-profile-load');
        const output = doc.getElementById('ark-research-profile-result');
        let revision = 0;
        const clear = () => { revision++; button.disabled = false; output.textContent = ''; };
        panel.hidden = false;
        win.addEventListener('pagehide', clear);
        doc.addEventListener('visibilitychange', () => { if (doc.hidden) clear(); });
        win.addEventListener('storage', event => {
            if (event.key === null || event.key === 'ark.research.withdraw.pending.v1' ||
                event.key === 'ark.research.uuid.v1') clear();
        });
        // Clear prior results before a same-tab action outside this panel, including withdrawal.
        for (const type of ['click', 'focusin']) {
            doc.addEventListener(type, event => { if (!panel.contains(event.target)) clear(); }, true);
        }
        button.addEventListener('click', async () => {
            const current = ++revision;
            button.disabled = true;
            output.textContent = '正在读取服务器测试档案……';
            try {
                const s = await read(client);
                if (current !== revision) return;
                output.textContent = s
                    ? s.training + ' 次训练；已完成模块 ' + s.coverage + '/4；知识自测正确率 ' +
                      (s.accuracy === null ? '暂无' : s.accuracy + '%') + '；最近自查 ' +
                      (s.score === null ? '暂无' : s.score + '/100') + '。'
                    : '尚未同意或已撤回。上方本机练习不受影响。';
            } catch (_) {
                if (current === revision) output.textContent = '服务器测试档案暂不可用。上方本机记录仍可查看。';
            } finally {
                if (current === revision) button.disabled = false;
            }
        });
    }

    if (typeof module === 'object' && module.exports) module.exports = {summarize, read};
    else if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', () => mount(root));
    else mount(root);
})(globalThis);
