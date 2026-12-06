(function () {
    'use strict';
    const questions = [
        ['对方自称平台客服，要求提供短信验证码才能退款。应当怎么做？', ['把验证码发给对方以完成退款','停止沟通，从平台官方入口核验订单','先发部分验证码确认身份'], 1, '验证码不能交给陌生人；从自己打开的官方渠道核实。'],
        ['熟人的账号突然催你马上转账，说无法接电话。你先做什么？', ['用已有联系方式独立确认是本人','只核对聊天头像','先转小额再核对'], 0, '熟人的聊天账号也可能被冒用，原对话不能独立验证身份。'],
        ['陌生链接提示必须下载软件共享屏幕，才能处理账号异常。怎么做？', ['仅共享一部分屏幕','打开链接验证页面是否正规','不装软件、不共享屏幕，从官方渠道核实'], 2, '先保护屏幕、密码和支付信息，不用对方提供的链接核实。'],
        ['所谓兼职要求先交押金，再返本金和佣金。怎么做？', ['不付款，核验招聘方与交易目的','先做一笔低额订单','问群友有没有收到过返款'], 0, '小额返款和群内说法都不能证明后续资金安全。'],
        ['收到陌生消息称“限时十分钟，不处理会冻结账户”。最合适的反应？', ['先按消息操作，过后再检查','停下来，用官方 App 或公开客服电话确认','点消息里的短链接看详情'], 1, '紧迫感不构成证据，换用独立渠道确认。'],
        ['发现自己可能误向陌生账户转账，下一步怎么做？', ['删除对话以免个人信息泄露','找陌生的付费追回服务','尽快联系银行或支付平台，保留凭据并报警'], 2, '及时降低进一步损失，保留聊天、交易等必要证据，避免二次受骗。']
    ];
    const byId = id => document.getElementById(id);
    const dialog = byId('ark-check-dialog');
    const form = byId('ark-check-form');
    const items = byId('ark-check-items');
    const result = byId('ark-check-result');
    const start = byId('ark-check-open');
    function refresh() {
        const s = ArkProgress.summary();
        byId('ark-profile-count').textContent = s.trainings;
        byId('ark-profile-coverage').textContent = s.coverage + '/4';
        byId('ark-profile-accuracy').textContent = s.accuracy === null ? '—' : s.accuracy + '%';
        byId('ark-profile-assessment').textContent = s.assessment ? s.assessment.correct + '/' + s.assessment.total : '—';
        byId('ark-profile-note').textContent = s.recent.length
            ? '最近一次：' + ArkProgress.activities[s.recent[0].kind] + ' · ' + new Date(s.recent[0].at).toLocaleDateString('zh-CN')
            : '这个浏览器还没有训练记录。';
    }
    questions.forEach(([prompt, choices], i) => {
        const field = document.createElement('fieldset');
        const title = document.createElement('legend');
        title.textContent = (i + 1) + '．' + prompt;
        field.append(title);
        choices.forEach((value, j) => {
            const label = document.createElement('label');
            const input = document.createElement('input');
            input.type = 'radio';
            input.name = 'q' + i;
            input.value = j;
            input.required = true;
            label.append(input, document.createTextNode(' ' + value));
            field.append(label);
        });
        items.append(field);
    });
    function startCheck() {
        form.reset();
        form.hidden = false;
        result.hidden = true;
        if (!dialog.open) dialog.showModal();
    }
    start.addEventListener('click', startCheck);
    byId('ark-check-close').addEventListener('click', () => dialog.close());
    byId('ark-check-retry').addEventListener('click', startCheck);
    form.addEventListener('submit', event => {
        event.preventDefault();
        const data = new FormData(form);
        if (questions.some((_, i) => data.get('q' + i) === null)) return;
        const wrong = questions.filter((q, i) => Number(data.get('q' + i)) !== q[2]);
        const correct = questions.length - wrong.length;
        const saved = ArkProgress.record('assessment', ArkProgress.sessionId(), {correct, total:questions.length});
        byId('ark-check-mark').textContent = '答对 ' + correct + ' / ' + questions.length + ' 题';
        const advice = byId('ark-check-advice');
        advice.replaceChildren(...(wrong.length ? wrong.map(q => q[3]) : ['本次题目全部答对，遇到新情形仍应独立核验。']).map(t => {
            const item = document.createElement('li'); item.textContent = t; return item;
        }));
        byId('ark-check-saved').textContent = saved ? '结果已记到本浏览器的个人档案。' : '浏览器不允许存储。本次结果没有保存。';
        result.hidden = false;
        form.hidden = true;
        byId('ark-check-mark').focus();
        refresh();
    });
    byId('ark-profile-clear').addEventListener('click', () => {
        if (!window.confirm('清除本浏览器的反诈方舟练习和自查记录？')) return;
        if (!ArkProgress.clear()) { byId('ark-profile-note').textContent = '浏览器没有允许清除记录。'; return; }
        refresh();
    });
    window.addEventListener('pageshow', refresh);
    window.addEventListener('storage', refresh);
    refresh();
})();
