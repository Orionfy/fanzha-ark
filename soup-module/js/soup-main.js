/* ============================================================
 * soup-main.js - 反诈海龟汤主逻辑
 * 视图切换（谜题列表 / 解谜 / 汤底揭晓）+ 问答流渲染 + 线索进度
 * ============================================================ */

(function () {
    'use strict';

    // ------------------ 状态 ------------------
    let puzzlesCache = [];
    let currentSession = null;      // 后端返回的会话数据（含 session_id）
    let isAsking = false;           // 防重复提交
    let isSelecting = false;        // 谜题卡片进入中的防抖标志
    let hintExhausted = false;      // 方向提示是否已全部用完（用尽后禁用提示按钮）

    // ------------------ DOM ------------------
    const dom = {};

    function cacheDom() {
        dom.puzzleGrid = document.getElementById('puzzleGrid');
        dom.navExitBtn = document.getElementById('navExitBtn');
        dom.qaBody = document.getElementById('qaBody');
        dom.askInput = document.getElementById('askInput');
        dom.askSendBtn = document.getElementById('askSendBtn');
        dom.hintBtn = document.getElementById('hintBtn');
        dom.revealBtn = document.getElementById('revealBtn');
        dom.surfaceCard = document.getElementById('surfaceCard');
        dom.surfaceTitle = document.getElementById('surfaceTitle');
        dom.surfaceText = document.getElementById('surfaceText');
        dom.surfaceToggle = document.getElementById('surfaceToggle');
        dom.clueNum = document.getElementById('clueNum');
        dom.clueTotal = document.getElementById('clueTotal');
        dom.clueFill = document.getElementById('clueFill');
        dom.askCountEl = document.getElementById('askCount');
        dom.hintCountEl = document.getElementById('hintCount');
        dom.resultCard = document.getElementById('resultCard');
        dom.connFailOverlay = document.getElementById('connFailOverlay');
        dom.retryConnBtn = document.getElementById('retryConnBtn');
        dom.toast = document.getElementById('toast');
    }

    function bindEvents() {
        dom.navExitBtn.addEventListener('click', handleExit);
        dom.askSendBtn.addEventListener('click', handleAsk);
        dom.askInput.addEventListener('keydown', e => {
            if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) handleAsk();
        });
        dom.hintBtn.addEventListener('click', handleHint);
        dom.solveBtn = document.getElementById('solveBtn');
        dom.solveBtn.addEventListener('click', () => handleReveal(true));
        dom.revealBtn.addEventListener('click', () => handleReveal(false));
        dom.surfaceToggle.addEventListener('click', () => {
            const collapsed = dom.surfaceText.classList.toggle('collapsed');
            dom.surfaceToggle.setAttribute('aria-expanded', String(!collapsed));
            dom.surfaceToggle.innerHTML = collapsed
                ? '<i class="bi bi-chevron-down"></i> 展开汤面'
                : '<i class="bi bi-chevron-up"></i> 收起汤面';
        });
        dom.retryConnBtn.addEventListener('click', handleRetryConn);
    }

    // ------------------ 视图切换 ------------------
    // 主页滚动位置记忆：离开列表页时记录，返回时恢复原浏览位置（不再强制跳回顶部）
    let homeScrollY = 0;

    function switchView(name) {
        ArkDesk.view(name);
        const homeView = document.getElementById('view-home');
        // 离开 home 视图前记录当前滚动位置
        if (homeView && homeView.classList.contains('active')) {
            homeScrollY = window.scrollY;
        }
        document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
        document.getElementById(`view-${name}`).classList.add('active');
        // 导航栏按钮：仅解谜视图显示退出
        dom.navExitBtn.classList.toggle('d-none', name !== 'game');
        if (name === 'home' && homeScrollY > 0) {
            // 恢复离开列表页时的滚动位置（rAF 等视图 display 生效后再恢复，避免被布局修正覆盖）
            requestAnimationFrame(() => window.scrollTo({ top: homeScrollY, behavior: 'auto' }));
        } else {
            // 其他视图：滚动到顶
            window.scrollTo({ top: 0, behavior: 'auto' });
        }
    }

    // ------------------ 谜题列表 ------------------
    async function loadPuzzles() {
        try {
            const puzzles = await SoupAPI.getPuzzles();
            puzzlesCache = puzzles;
            document.getElementById('statPuzzles').textContent = String(puzzles.length);
            const clues = puzzles.map(item => Number(item.total_clues));
            document.getElementById('statClues').textContent = clues.length && clues.every(Number.isFinite)
                ? String(clues.reduce((sum, total) => sum + total, 0)) : '—';
            ArkDesk.roster(puzzles, selectPuzzle, loadPuzzles);
        } catch (err) {
            if (err.isConnectionError && err.isConnectionError()) {
                showConnFail();
            } else {
                ArkDesk.listError(err, loadPuzzles);
            }
        }
    }

    // ------------------ 解谜流程 ------------------
    async function selectPuzzle(puzzle) {
        if (isSelecting) return;  // 双击防护：避免重复创建孤儿会话
        isSelecting = true;
        dom.puzzleGrid.setAttribute('aria-busy', 'true');
        document.getElementById('list-summary').textContent = '正在打开谜题…';
        try {
            const state = await SoupAPI.startPuzzle(puzzle.id);
            currentSession = state;
            isAsking = false;
            hintExhausted = false;
            enterGameView(state);
        } catch (err) {
            if (err.isConnectionError && err.isConnectionError()) {
                showConnFail();
            } else if (err.status === 404) {
                // 后端已连接但版本过旧（无 /api/soup 路由）
                showToast('这道谜题暂时无法打开，请尝试其他谜题。');
            } else {
                showToast(ArkDesk.message(err));
            }
        } finally {
            isSelecting = false;
            dom.puzzleGrid.removeAttribute('aria-busy');
            document.getElementById('list-summary').textContent = '';
        }
    }

    function enterGameView(state) {
        // 汤面
        dom.surfaceTitle.innerHTML = `<i class="bi bi-file-earmark-text"></i> 汤面 · ${escapeHtml(state.puzzle_name)}`;
        dom.surfaceText.innerHTML = state.soup_surface
            .map(p => `<p>${escapeHtml(p)}</p>`).join('');
        dom.surfaceText.classList.remove('collapsed');
        dom.surfaceToggle.setAttribute('aria-expanded','true');
        dom.surfaceToggle.innerHTML = '<i class="bi bi-chevron-up"></i> 收起汤面';

        // 清空问答区 + 开场白
        dom.qaBody.innerHTML = '';
        dom.qaBody.removeAttribute('aria-busy');
        dom.hintBtn.textContent = '提示（影响评级）';
        appendHostBubble(
            '从一个细节开始，问我能用“是”或“否”回答的问题。每次只问一件事，不要输入真实个人信息。',
            'hint', '侦探事务所'
        );

        // 线索进度与按钮复位
        updateProgress(state);
        setToolsEnabled(true);
        dom.askInput.value = '';
        dom.askInput.disabled = false;

        switchView('game');
        if (matchMedia('(pointer:fine)').matches) dom.askInput.focus();
    }

    // A previous session can return after the learner leaves. Check its identity
    // before changing the new conversation, hint quota, results or local progress.
    async function withSession(action, onError) {
        if (!currentSession || isAsking) return;
        const session = currentSession;
        isAsking = true;
        setToolsEnabled(false);
        dom.qaBody.setAttribute('aria-busy','true');
        try {
            await action(session.session_id, () => currentSession === session);
        } catch (err) {
            if (currentSession !== session) return;
            if (err.status === 404) { handleExpiredSession(); return; }
            onError?.();
            if (err.isConnectionError?.()) showConnFail();
            else showToast(ArkDesk.message(err));
        } finally {
            if (currentSession === session) {
                isAsking = false;
                setToolsEnabled(true);
                dom.hintBtn.disabled = hintExhausted;
                dom.qaBody.removeAttribute('aria-busy');
                if (matchMedia('(pointer:fine)').matches && dom.connFailOverlay.classList.contains('d-none')) {
                    dom.askInput.focus({preventScroll:true});
                }
            }
        }
    }

    function handleAsk() {
        if (isAsking || !currentSession) return;
        const text = dom.askInput.value.trim();
        if (!text) { showToast('请输入你的问题'); return; }
        dom.askInput.value = '';
        const row = appendPlayerBubble(text);
        row.classList.add('pending');
        return withSession(async (id, active) => {
            const result = await SoupAPI.askQuestion(id, text);
            if (!active()) return;
            row.classList.remove('pending');
            appendHostBubble(result.reply, result.answer, '主持人');
            updateProgress(result);
        }, () => {
            row.classList.remove('pending');
            row.classList.add('failed');
            if (!dom.askInput.value) dom.askInput.value = text;
        });
    }

    function handleHint() {
        if (hintExhausted) return;
        return withSession(async (id, active) => {
            const result = await SoupAPI.getHint(id);
            if (!active()) return;
            appendHostBubble(result.hint, 'hint', '侦探事务所');
            dom.hintCountEl.textContent = result.hints_used;
            hintExhausted = result.exhausted || Number(result.remaining) <= 0;
            dom.hintBtn.textContent = hintExhausted ? '提示已用完' : '提示（剩余 ' + result.remaining + ' 条）';
            showToast(hintExhausted ? '方向提示已全部使用完毕' : '已使用提示，会影响最终评级。');
        });
    }

    function handleReveal(submitted) {
        if (!currentSession || isAsking) return;
        let guess;
        if (submitted) {
            guess = window.prompt('你认为骗局的关键是什么？写下判断后对照复盘。文字不会上传或保存。');
            if (!guess?.trim()) return;
        } else if (!confirm('直接查看复盘将结束本局，不计入完成训练。继续吗？')) return;
        return withSession(async (id, active) => {
            const finalState = await SoupAPI.revealAnswer(id, submitted);
            if (!active()) return;
            if (!finalState.result) { showToast('还没拿到复盘，请稍后再试。'); return; }
            window.ArkProgress?.record(submitted ? 'soup' : 'soupReview', id);
            renderResult(finalState);
            if (submitted) {
                const note = document.createElement('p');
                note.className = 'result-section';
                note.textContent = '我的推理（仅本页显示） · ' + guess.trim();
                dom.resultCard.prepend(note);
            }
            switchView('result');
        });
    }

    // 会话已被服务端回收（TTL 过期/后端重启）：给出明确引导并退出到谜题列表
    function handleExpiredSession() {
        currentSession = null;
        switchView('home');
        showToast('这场解谜的会话已过期，请重新选择谜题开始');
        if (!puzzlesCache.length) loadPuzzles();
    }

    function handleExit() {
        if (!confirm('确定要退出当前解谜吗？进度将不会保存。')) return;
        // 先切视图给即时反馈，后端会话清理放后台执行，不阻塞 UI
        if (currentSession) {
            SoupAPI.exitSession(currentSession.session_id).catch(() => { /* 静默：退出时不再阻塞用户 */ });
            currentSession = null;
        }
        switchView('home');
        // 谜题列表数据未变化，卡片 DOM 仍在，无需重新拉取重渲染（仅在缓存为空时兜底）
        if (!puzzlesCache.length) loadPuzzles();
    }

    // ------------------ 渲染工具 ------------------
    function updateProgress(data) {
        const revealed = data.revealed_count ?? 0;
        const total = data.total_clues ?? 0;
        const pct = total > 0 ? Math.round((revealed / total) * 100) : 0;
        dom.clueNum.textContent = revealed;
        dom.clueTotal.textContent = total;
        dom.clueFill.style.width = pct + '%';
        if (dom.askCountEl) dom.askCountEl.textContent = data.ask_count ?? 0;
        // AskResult 不含 hints_used 时保持现值，防止提示计数被提问重置为 0
        if (dom.hintCountEl && data.hints_used !== undefined) {
            dom.hintCountEl.textContent = data.hints_used;
        }
    }

    function setToolsEnabled(enabled) {
        dom.askSendBtn.disabled = !enabled;
        dom.hintBtn.disabled = !enabled;
        dom.revealBtn.disabled = dom.solveBtn.disabled = !enabled;
    }

    const ANSWER_BADGES = {
        yes: '<span class="qa-answer-badge badge-yes"><i class="bi bi-check-lg"></i> 是</span>',
        no: '<span class="qa-answer-badge badge-no"><i class="bi bi-x-lg"></i> 否</span>',
        irrelevant: '<span class="qa-answer-badge badge-irrelevant"><i class="bi bi-slash-circle"></i> 无关</span>',
        repeat: '<span class="qa-answer-badge badge-repeat"><i class="bi bi-arrow-repeat"></i> 已问过</span>',
        hint: '<span class="qa-answer-badge badge-hint"><i class="bi bi-lightbulb"></i> 提示</span>',
    };

    function appendPlayerBubble(text) {
        const row = document.createElement('div');
        row.className = 'qa-row qa-player';
        row.innerHTML = `
            <div class="qa-avatar">${ArkDesk.icon("profile")}</div>
            <div class="qa-content">
                <span class="qa-name">你</span>
                <div class="qa-bubble">${escapeHtml(text)}</div>
            </div>`;
        dom.qaBody.appendChild(row);
        scrollToBottom();
        return row;
    }

    function appendHostBubble(text, answerType, name) {
        const row = document.createElement('div');
        row.className = 'qa-row qa-host' + (answerType === 'hint' ? ' qa-hint-tip' : '');
        const badge = ANSWER_BADGES[answerType] || '';
        row.innerHTML = `
            <div class="qa-avatar">${ArkDesk.icon("search")}</div>
            <div class="qa-content">
                <span class="qa-name">${escapeHtml(name || '主持人')}</span>
                <div class="qa-bubble">${escapeHtml(text)}</div>
                ${badge}
            </div>`;
        dom.qaBody.appendChild(row);
        scrollToBottom();
    }

    function scrollToBottom() {
        requestAnimationFrame(() => {
            dom.qaBody.scrollTop = dom.qaBody.scrollHeight;
        });
    }

    // ------------------ 汤底揭晓 ------------------
    function renderResult(state) {
        const res = state.result;
        if (!res) return;

        const missedHtml = (res.missed_clues || []).length > 0 ? `
            <div class="result-section">
                <h3><i class="bi bi-eyeglasses"></i> 你遗漏的线索</h3>
                <div class="missed-clue-list">
                    ${res.missed_clues.map(c => `
                        <div class="missed-clue-item">
                            <span class="missed-clue-answer ${safeAnswerClass(c.answer)}">${c.answer === 'yes' ? '是' : '否'}</span>${escapeHtml(c.answer_text)}
                        </div>`).join('')}
                </div>
            </div>` : '';

        const lessonsHtml = (res.lessons || []).map(l => `
            <div class="lesson-card">
                <div class="lesson-icon"><i class="bi bi-shield-check"></i></div>
                <div>
                    <h4>${escapeHtml(l.point)}</h4>
                    <p>${escapeHtml(l.rule)}</p>
                </div>
            </div>`).join('');

        dom.resultCard.innerHTML = `
            <div class="result-hero">
                <div class="rating-badge rating-${safeRatingClass(res.rating)}">${escapeHtml(res.rating)}</div>
                <h2>${escapeHtml(state.puzzle_name)} · 汤底揭晓</h2>
                <div class="rating-label">侦探评级：${escapeHtml(res.rating_label)}</div>
                <div class="result-stats">
                    <div class="result-stat"><div class="num">${res.score}</div><div class="label">推理得分</div></div>
                    <div class="result-stat"><div class="num">${res.revealed_count}/${res.total_clues}</div><div class="label">揭示线索</div></div>
                    <div class="result-stat"><div class="num">${res.ask_count}</div><div class="label">提问次数</div></div>
                    <div class="result-stat"><div class="num">${res.hints_used}</div><div class="label">使用提示</div></div>
                </div>
            </div>
            <div class="result-section">
                <h3><i class="bi bi-book-half"></i> 汤底 · 案件还原</h3>
                ${res.soup_bottom.map(p => `<p>${escapeHtml(p)}</p>`).join('')}
            </div>
            ${missedHtml}
            <div class="result-section">
                <h3><i class="bi bi-shield-fill-check"></i> 反诈要点</h3>
                ${lessonsHtml}
            </div>
            <div class="result-actions">
                ${ArkDesk.nextLesson(state.puzzle_id)}
                <button class="btn-play-again" id="playAgainBtn"><i class="bi bi-arrow-repeat"></i> 再来一局</button>
                <button id="backListBtn" class="btn-back-list" type="button">返回谜题列表</button>
            </div>`;

        document.getElementById('playAgainBtn').addEventListener('click', () => {
            const puzzle = puzzlesCache.find(item => item.id === state.puzzle_id);
            if (puzzle) selectPuzzle(puzzle);
            else switchView('home');
        });
        document.getElementById('backListBtn').addEventListener('click', () => {
            currentSession = null;
            switchView('home');
            if (!puzzlesCache.length) loadPuzzles();
        });
    }

    // ------------------ 通用工具 ------------------
    function escapeHtml(text) {
        if (text === null || text === undefined) return '';
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function safeIcon(value) {
        return /^bi-[a-z0-9-]+$/i.test(String(value || '')) ? String(value) : 'bi-journal-text';
    }

    function safeRatingClass(value) {
        return /^[SABCD]$/.test(String(value)) ? String(value) : 'NA';
    }

    function safeAnswerClass(value) {
        return value === 'yes' || value === 'no' ? String(value) : 'irrelevant';
    }

    function showConnFail() {
        dom.connFailOverlay.classList.remove('d-none');
    }

    async function handleRetryConn() {
        dom.retryConnBtn.disabled = true;
        dom.retryConnBtn.textContent = '重试中…';
        const alive = await SoupAPI.ping();
        dom.retryConnBtn.disabled = false;
        dom.retryConnBtn.textContent = '重试连接';
        if (alive) {
            dom.connFailOverlay.classList.add('d-none');
            if (!puzzlesCache.length) loadPuzzles();
            else showToast('已恢复连接，请重新确认上一步。');
        } else {
            showToast('仍然无法连接，请检查网络或稍后再试。');
        }
    }

    function showToast(message) {
        if (!dom.toast) return;
        const item = document.createElement('div');
        item.className = 'toast-item';
        item.innerHTML = `<i class="bi bi-info-circle"></i> ${escapeHtml(message)}`;
        dom.toast.appendChild(item);
        setTimeout(() => item.remove(), 3200);
    }

    // ------------------ 初始化 ------------------
    function init() {
        cacheDom();
        bindEvents();
        loadPuzzles();
    }

    document.addEventListener('DOMContentLoaded', init);
})();
