/* ============================================================
 * theater-main.js - 入口编排
 * 视图切换、表单校验、场景卡绑定、结局渲染、错误遮罩
 * ============================================================ */

(function () {
    // ------------------ DOM 引用 ------------------
    const dom = {
        // 视图
        views: {
            home: document.getElementById('view-home'),
            setup: document.getElementById('view-setup'),
            game: document.getElementById('view-game'),
            ending: document.getElementById('view-ending')
        },
        // 导航
        navRestartBtn: document.getElementById('navRestartBtn'),
        // 首页
        scenarioGrid: document.getElementById('scenarioGrid'),
        statScenariosNum: document.getElementById('statScenarios'),
        // 角色设定
        setupScenarioIcon: document.getElementById('setupScenarioIcon'),
        setupScenarioName: document.getElementById('setupScenarioName'),
        setupScenarioDesc: document.getElementById('setupScenarioDesc'),
        setupScenarioTags: document.getElementById('setupScenarioTags'),
        inputName: document.getElementById('inputName'),
        nameFeedback: document.getElementById('nameFeedback'),
        setupBackBtn: document.getElementById('setupBackBtn'),
        startGameBtn: document.getElementById('startGameBtn'),
        // 游戏
        gameScenarioName: document.getElementById('gameScenarioName'),
        chatBody: document.getElementById('chatBody'),
        choiceBar: document.getElementById('choiceBar'),
        alertBtn: document.getElementById('alertBtn'),
        exitGameBtn: document.getElementById('exitGameBtn'),
        autoHint: document.getElementById('autoHint'),
        // 结局
        endingCard: document.getElementById('endingCard'),
        // 错误遮罩
        connFailOverlay: document.getElementById('connFailOverlay'),
        retryConnBtn: document.getElementById('retryConnBtn'),
        // Toast
        toast: document.getElementById('toast')
    };

    // 当前选中的场景
    let currentScenario = null;


    // 结局分类中文标签
    const ENDING_LABELS = {
        bad: '糟糕结局',
        tragic: '悲剧结局',
        normal: '普通结局',
        perfect: '完美结局',
        hidden: '隐藏结局',
        special: '特殊结局',
        accident: '意外结局',
        redemption: '救赎结局'
    };

    // 结局图标
    const ENDING_ICONS = {
        bad: 'bi-emoji-frown',
        tragic: 'bi-emoji-dizzy',
        normal: 'bi-emoji-neutral',
        perfect: 'bi-emoji-star-eyes',
        hidden: 'bi-gem',
        special: 'bi-award',
        accident: 'bi-emoji-surprised',
        redemption: 'bi-shield-check'
    };

    // ------------------ 初始化 ------------------
    document.addEventListener('DOMContentLoaded', init);

    async function init() {
        bindEvents();
        GameState.init({
            chatBody: dom.chatBody,
            choiceBar: dom.choiceBar,
            alertBtn: dom.alertBtn,
            autoHint: dom.autoHint,
            gameScenarioName: dom.gameScenarioName
        });

        // 注册 GameState 回调
        GameState.onEnding = renderEnding;
        GameState.onError = err => {
            if (err?.status === 404) {
                handleExitGame();
                showToast('本局已过期，请重新选择剧本。', 'warning');
            } else showToast(ArkDesk.message(err), 'error');
        };
        GameState.onConnectionLost = () => showConnFail();

        // 加载场景列表
        await loadScenarios();
    }

    function bindEvents() {
        dom.setupBackBtn.addEventListener('click', () => switchView('home'));
        dom.startGameBtn.addEventListener('click', handleStartGame);
        dom.alertBtn.addEventListener('click', handleAlert);
        dom.exitGameBtn.addEventListener('click', () => dom.navRestartBtn.click());
        dom.navRestartBtn.addEventListener('click', () => {
            if (confirm('确定要退出当前游戏，重新选择场景吗？')) {
                handleExitGame();
            }
        });
        dom.retryConnBtn.addEventListener('click', handleRetryConn);
        dom.inputName.addEventListener('input', validateName);
    }

    // ------------------ 场景加载 ------------------
    async function loadScenarios() {
        try {
            const scenarios = await TheaterAPI.getScenarios();
            ArkDesk.roster(scenarios, selectScenario, loadScenarios);
            // 宣传数字以实际接口返回为准（避免静态文案失实）
            if (dom.statScenariosNum) {
                dom.statScenariosNum.textContent = String(scenarios.length);
            }
        } catch (err) {
            if (err.isConnectionError && err.isConnectionError()) {
                showConnFail();
            } else {
                ArkDesk.listError(err, loadScenarios);
            }
        }
    }

    function selectScenario(scenario) {
        currentScenario = scenario;
        // 填充角色设定视图
        dom.setupScenarioIcon.innerHTML = ArkDesk.glyph(scenario.icon);
        dom.setupScenarioName.textContent = scenario.name;
        dom.setupScenarioDesc.textContent = scenario.description;
        dom.setupScenarioTags.innerHTML = (scenario.tags || [])
            .map(t => `<span class="scenario-tag">${escapeHtml(t)}</span>`).join('');
        // 重置表单
        dom.inputName.value = '';
        dom.inputName.classList.remove('is-invalid');
        dom.inputName.removeAttribute('aria-invalid');
        dom.nameFeedback.textContent = '';
        // 默认选第一个
        document.querySelector('input[name="gender"][value="1"]').checked = true;
        document.querySelector('input[name="identity"][value="1"]').checked = true;

        switchView('setup');
    }

    // ------------------ 表单校验 ------------------
    function validateName() {
        const val = dom.inputName.value.trim();
        // 2-4 位汉字
        const re = /^[\u4e00-\u9fa5]{2,4}$/;
        if (!val) {
            dom.inputName.classList.remove('is-invalid');
            dom.inputName.removeAttribute('aria-invalid');
            dom.nameFeedback.textContent = '';
            return false;
        }
        if (!re.test(val)) {
            dom.inputName.classList.add('is-invalid');
            dom.inputName.setAttribute('aria-invalid','true');
            dom.nameFeedback.textContent = '角色名需为 2 至 4 个汉字';
            return false;
        }
        dom.inputName.classList.remove('is-invalid');
        dom.inputName.removeAttribute('aria-invalid');
        dom.nameFeedback.textContent = '';
        return true;
    }

    // ------------------ 启动游戏 ------------------
    async function handleStartGame() {
        if (!currentScenario) {
            showToast('请先选择场景', 'warning');
            return;
        }
        if (!validateName()) {
            if (!dom.inputName.value.trim()) {
                dom.inputName.classList.add('is-invalid');
                dom.inputName.setAttribute('aria-invalid','true');
                dom.nameFeedback.textContent = '请选择或输入一个虚构角色名。';
            }
            dom.inputName.focus();
            return;
        }
        const userInfo = {
            name: dom.inputName.value.trim(),
            gender: document.querySelector('input[name="gender"]:checked').value,
            identity: document.querySelector('input[name="identity"]:checked').value,
            scenario_id: currentScenario.id
        };

        dom.startGameBtn.disabled = true;
        dom.startGameBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> 加载中...';

        try {
            switchView('game');
            document.body.classList.add('in-game');
            dom.navRestartBtn.classList.remove('d-none');
            await GameState.start(userInfo, currentScenario.name);
        } catch (err) {
            if (!dom.views.game.classList.contains('active')) return;
            switchView('setup');
            document.body.classList.remove('in-game');
            dom.navRestartBtn.classList.add('d-none');
            if (err.isConnectionError && err.isConnectionError()) {
                showConnFail();
            } else {
                showToast(ArkDesk.message(err), 'error');
            }
        } finally {
            dom.startGameBtn.disabled = false;
            dom.startGameBtn.innerHTML = '<i class="bi bi-play-fill"></i> 开始剧情';
        }
    }

    // ------------------ 报警 ------------------
    async function handleAlert() {
        if (!confirm('在剧情中模拟报警？这不会拨打真实电话。')) return;
        // 不在此处隐藏按钮：请求失败时由 GameState.submitAlert 按
        // currentNode.allow_alert 恢复显隐，成功则由新节点渲染接管
        showToast('已选择模拟报警。', 'success');
        await GameState.submitAlert();
    }

    // ------------------ 退出游戏 ------------------
    function handleExitGame() {
        // 先切视图给即时反馈，后端会话清理放后台执行，不阻塞 UI
        GameState.exit().catch(() => { /* 静默：退出时不再阻塞用户 */ });
        document.body.classList.remove('in-game');
        dom.navRestartBtn.classList.add('d-none');
        switchView('home');
    }

    // ------------------ 结局渲染 ------------------
    function renderEnding(ending) {
        if (GameState.state.gameId) window.ArkProgress?.record('theater', GameState.state.gameId);
        const cat = ending.category || 'normal';
        const label = ENDING_LABELS[cat] || '结局';
        const icon = ENDING_ICONS[cat] || 'bi-flag';

        const paragraphs = (ending.paragraphs || [])
            .map(p => `<p class="ending-paragraph">${escapeHtml(p)}</p>`)
            .join('');

        dom.endingCard.className = `ending-card cat-${cat} animate-in visible`;
        dom.endingCard.innerHTML = `
            <div class="ending-header">
                <div class="ending-icon"><i class="bi ${icon}"></i></div>
                <span class="ending-category-badge">${label}</span>
                <h2 class="ending-title">${escapeHtml(ending.title || '剧情结束')}</h2>
            </div>
            <div class="ending-body">
                ${paragraphs}
                ${ending.achievement ? `
                <div class="ending-achievement">
                    <div class="achievement-icon"><i class="bi bi-trophy-fill"></i></div>
                    <div class="achievement-label">解锁成就</div>
                    <div class="achievement-name">${escapeHtml(ending.achievement)}</div>
                </div>` : ''}
            </div>
            <div class="ending-actions">
                ${ArkDesk.nextLesson(currentScenario?.id)}
                <button class="ending-btn ending-btn-replay" id="endingReplayBtn">
                    <i class="bi bi-arrow-repeat"></i> 再次挑战
                </button>
                <button class="ending-btn" id="endingChangeBtn" type="button">换个剧本</button>
                <a href="index.html#training" class="ending-btn ending-btn-home">
                    <i class="bi bi-house"></i> 返回首页
                </a>
            </div>`;

        document.body.classList.remove('in-game');
        dom.navRestartBtn.classList.add('d-none');
        switchView('ending');

        document.getElementById('endingChangeBtn').addEventListener('click', handleExitGame);
        // 绑定"再次挑战"
        document.getElementById('endingReplayBtn').addEventListener('click', () => {
            GameState.exit().catch(() => {});
            selectScenario(currentScenario);
        });
    }

    // ------------------ 视图切换 ------------------
    // 主页滚动位置记忆：离开列表页时记录，返回时恢复原浏览位置（不再强制跳回顶部）
    let homeScrollY = 0;

    function switchView(name) {
        ArkDesk.view(name);
        // 离开 home 视图前记录当前滚动位置
        if (dom.views.home && dom.views.home.classList.contains('active')) {
            homeScrollY = window.scrollY;
        }
        Object.values(dom.views).forEach(v => v.classList.remove('active'));
        const target = dom.views[name];
        if (target) {
            target.classList.add('active');
            // 重新触发 animate-in
            target.querySelectorAll('.animate-in').forEach(el => {
                el.classList.remove('visible');
                requestAnimationFrame(() => el.classList.add('visible'));
            });
            if (name === 'home' && homeScrollY > 0) {
                // 恢复离开列表页时的滚动位置（rAF 等视图 display 生效后再恢复，避免被布局修正覆盖）
                requestAnimationFrame(() => window.scrollTo({ top: homeScrollY, behavior: 'auto' }));
            } else {
                // 其他视图：瞬时滚动到顶（切换瞬间已有大量入场动画，平滑滚动会逐帧强制 layout 造成卡顿）
                window.scrollTo({ top: 0, behavior: 'auto' });
            }
        }

        // 非游戏视图下移除 in-game 类
        if (name !== 'game') {
            document.body.classList.remove('in-game');
        } else {
            document.body.classList.add('in-game');
        }

        // 仅在游戏视图显示"重选场景"按钮
        if (name === 'home' || name === 'setup') {
            dom.navRestartBtn.classList.add('d-none');
        } else if (name === 'game') {
            dom.navRestartBtn.classList.remove('d-none');
        }
    }

    // ------------------ 连接失败遮罩 ------------------
    function showConnFail() {
        dom.connFailOverlay.classList.remove('d-none');
    }

    function hideConnFail() {
        dom.connFailOverlay.classList.add('d-none');
    }

    async function handleRetryConn() {
        dom.retryConnBtn.disabled = true;
        dom.retryConnBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> 重试中...';
        const ok = await TheaterAPI.ping();
        dom.retryConnBtn.disabled = false;
        dom.retryConnBtn.innerHTML = '<i class="bi bi-arrow-clockwise"></i> 重试连接';
        if (!ok) {
            showToast('仍然无法连接，请检查网络或稍后再试。', 'error');
            return;
        }
        hideConnFail();
        showToast('连接成功', 'success');

        // 存活会话优先续接当前节点，而不是强制回首页丢弃进度
        const st = GameState.state;
        if (st.gameId && !st.isEnded) {
            const priorId = st.gameId;
            try {
                const node = await TheaterAPI.getNode(st.gameId);
                if (node.game_id !== st.gameId || !st.gameId) return;
                switchView('game');
                await GameState.resume(node);
                return;
            } catch (error) {
                if (priorId !== st.gameId) return;
                if (error?.status !== 404) {
                    showConnFail();
                    showToast(ArkDesk.message(error), 'warning');
                    return;
                }
                // 会话已失效（如后端重启丢失内存会话）：清理残留状态后回首页
                GameState.exit().catch(() => {});
            }
        }
        if (dom.views.setup.classList.contains('active')) return;
        switchView('home');
        await loadScenarios();
    }

    // ------------------ Toast ------------------
    function showToast(message, type = 'info') {
        const item = document.createElement('div');
        item.className = `toast-item toast-${type}`;
        item.textContent = message;
        dom.toast.appendChild(item);
        setTimeout(() => {
            item.classList.add('toast-out');
            setTimeout(() => item.remove(), 300);
        }, 3000);
    }

    // ------------------ HTML 转义 ------------------
    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, c => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[c]));
    }

})();
