/* ============================================================
 * kb-main.js - 反诈知识库主逻辑
 * 视图切换（知识列表 / 主题详情 / 自测设置 / 答题 / 结果）
 * 搜索过滤 + 分类筛选 + 纯前端答题流 + API 判分
 * ============================================================ */

(function () {
    'use strict';

    // ------------------ 常量 ------------------
    const GROUP_ALL = 'all';
    const GROUP_HOT = 'hot';
    const GROUP_NEW = 'new';
    // 新型手段关键词：AI 换脸拟声 / 裸聊敲诈 / 杀猪盘等新形态骗局
    const NEW_TOPIC_PATTERN = /(AI|换脸|拟声|裸聊|杀猪盘)/;

    const RATING_CLASS_MAP = {
        '反诈专家': 'rating-expert',
        '反诈达人': 'rating-master',
        '初窥门径': 'rating-apprentice',
        '防诈新兵': 'rating-rookie'
    };

    const OPTION_LETTERS = ['A', 'B', 'C', 'D'];

    // ------------------ 状态 ------------------
    let topicsCache = [];
    let detailOrigin = 'home';
    let detailTrigger;
    let detailScroll = 0;
    let setupOrigin = 'home';
    let setupScroll = 0;
    let filters = { query: '', group: GROUP_ALL };
    let quizConfig = { count: 5, topicId: '' };
    let quizId = null;
    let quizQuestions = [];
    let quizAnswers = [];
    let quizIndex = 0;
    let isAnswering = false;   // 选项点击后的过渡期，禁重复点击
    let isBusy = false;        // 网络请求期间禁重复提交
    let answerTimer = null;        // chooseOption 的过渡定时器句柄
    let quizFlowToken = 0;         // 答题流程令牌：退出/重开自测时使在途定时器与判分失效
    let searchDebounceTimer = null; // 搜索框防抖句柄

    // ------------------ DOM ------------------
    const dom = {};

    function cacheDom() {
        dom.views = {
            home: document.getElementById('view-home'),
            detail: document.getElementById('view-detail'),
            quizSetup: document.getElementById('view-quiz-setup'),
            quizPlay: document.getElementById('view-quiz-play'),
            quizResult: document.getElementById('view-quiz-result')
        };
        dom.navExitBtn = document.getElementById('navExitBtn');
        dom.statTopicCount = document.getElementById('statTopicCount');
        dom.searchInput = document.getElementById('searchInput');
        dom.chipRow = document.getElementById('chipRow');
        dom.topicGrid = document.getElementById('topicGrid');
        dom.quizCtaBtn = document.getElementById('quizCtaBtn');
        dom.detailBody = document.getElementById('detailBody');
        dom.countChips = document.getElementById('countChips');
        dom.topicSelect = document.getElementById('topicSelect');
        dom.quizBackBtn = document.getElementById('quizBackBtn');
        dom.quizAvailability = document.getElementById('quizAvailability');
        dom.quizStartBtn = document.getElementById('quizStartBtn');
        dom.quizProgressLabel = document.getElementById('quizProgressLabel');
        dom.quizProgressFill = document.getElementById('quizProgressFill');
        dom.quizStage = document.getElementById('quizStage');
        dom.quizResultCard = document.getElementById('quizResultCard');
        dom.connFailOverlay = document.getElementById('connFailOverlay');
        dom.retryConnBtn = document.getElementById('retryConnBtn');
        dom.toast = document.getElementById('toast');
    }

    function bindEvents() {
        dom.navExitBtn.addEventListener('click', handleExitQuiz);
        dom.searchInput.addEventListener('input', () => {
            filters.query = dom.searchInput.value;
            clearTimeout(searchDebounceTimer);
            searchDebounceTimer = setTimeout(renderTopicGrid, 180);
        });
        dom.chipRow.addEventListener('click', event => {
            const chip = event.target.closest('.filter-chip');
            if (!chip) return;
            filters.group = chip.dataset.group || GROUP_ALL;
            dom.chipRow.querySelectorAll('.filter-chip').forEach(el => {
                el.classList.toggle('active', el === chip);
                el.setAttribute('aria-pressed', String(el === chip));
            });
            renderTopicGrid();
        });
        dom.topicGrid.addEventListener('click', event => {
            const resetBtn = event.target.closest('#resetFilterBtn');
            if (resetBtn) {
                filters.query = '';
                dom.searchInput.value = '';
                filters.group = GROUP_ALL;
                dom.chipRow.querySelectorAll('.filter-chip').forEach(el => {
                    el.classList.toggle('active', el.dataset.group === GROUP_ALL);
                    el.setAttribute('aria-pressed', String(el.dataset.group === GROUP_ALL));
                });
                renderTopicGrid();
                dom.searchInput.focus();
                return;
            }
            const card = event.target.closest('.topic-card');
            if (card) openTopic(card.dataset.id, card);
        });
        dom.quizCtaBtn.addEventListener('click', () => setupQuiz());
        dom.topicSelect.addEventListener('change', updateAvailability);
        dom.quizBackBtn.addEventListener('click', () => {
            switchView(setupOrigin);
            requestAnimationFrame(() => {
                window.scrollTo(0, setupScroll);
                const back = setupOrigin === 'detail' ? document.getElementById('topicQuizBtn') : dom.quizCtaBtn;
                back?.focus({preventScroll:true});
            });
        });
        dom.quizResultCard.addEventListener('click', event => {
            const review = event.target.closest('[data-review-topic]');
            if (review) openTopic(review.dataset.reviewTopic, review);
        });
        dom.detailBody.addEventListener('click', event => {
            const backBtn = event.target.closest('#detailBackBtn');
            if (backBtn) {
                switchView(detailOrigin);
                requestAnimationFrame(() => {
                    window.scrollTo(0,detailScroll);
                    detailTrigger?.focus({preventScroll:true});
                });
                return;
            }
            const quiz = event.target.closest('#topicQuizBtn');
            if (quiz) { setupQuiz(quiz.dataset.topicId); return; }
            const caseToggle = event.target.closest('.case-toggle');
            if (caseToggle) {
                const panel = caseToggle.closest('.case-panel');
                const open = panel.classList.toggle('open');
                caseToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
                return;
            }
            const related = event.target.closest('[data-related-id]');
            if (related) openTopic(related.dataset.relatedId);
        });
        dom.countChips.addEventListener('click', event => {
            const chip = event.target.closest('.count-chip');
            if (!chip) return;
            quizConfig.count = Number(chip.dataset.count) || 5;
            dom.countChips.querySelectorAll('.count-chip').forEach(el => {
                el.classList.toggle('active', el === chip);
                el.setAttribute('aria-pressed', String(el === chip));
            });
            updateAvailability();
        });
        dom.quizStartBtn.addEventListener('click', startQuiz);
        dom.quizStage.addEventListener('click', event => {
            const retry = event.target.closest('#retrySubmitBtn');
            if (retry) { finishQuiz(); return; }
            const option = event.target.closest('.quiz-option');
            if (option) chooseOption(Number(option.dataset.choice));
        });
        dom.retryConnBtn.addEventListener('click', handleRetryConn);
    }

    // ------------------ 视图切换 ------------------
    // 主页滚动位置记忆：离开列表页时记录，返回时恢复原浏览位置
    let homeScrollY = 0;

    function switchView(name) {
        ArkDesk.view(name);
        if (dom.views.home && dom.views.home.classList.contains('active')) {
            homeScrollY = window.scrollY;
        }
        Object.values(dom.views).forEach(view => view.classList.remove('active'));
        const target = dom.views[name];
        if (!target) return;
        target.classList.add('active');
        target.querySelectorAll('.animate-in').forEach(element => {
            element.classList.remove('visible');
            requestAnimationFrame(() => element.classList.add('visible'));
        });
        // 导航栏按钮：仅答题视图显示退出自测
        dom.navExitBtn.classList.toggle('d-none', name !== 'quizPlay');
        if (name === 'home' && homeScrollY > 0) {
            requestAnimationFrame(() => window.scrollTo({ top: homeScrollY, behavior: 'auto' }));
        } else {
            window.scrollTo({ top: 0, behavior: 'auto' });
        }
    }

    // ------------------ 知识列表 ------------------
    async function loadTopics() {
        try {
            topicsCache = await KnowledgeAPI.getTopics();
            dom.statTopicCount.textContent = String(topicsCache.length);
            dom.quizCtaBtn.disabled = !topicsCache.length;
            if (!topicsCache.length) { ArkDesk.listError(null,loadTopics); return; }
            populateTopicSelect();
            renderTopicGrid();
            ArkDesk.deepLink('topic',topicsCache,t => openTopic(t.id));
        } catch (err) {
            handleApiError(err, true);
        }
    }

    function populateTopicSelect() {
        dom.topicSelect.innerHTML = '<option value="">全部主题（混合出题）</option>' +
            topicsCache.map(t =>
                `<option value="${escapeHtml(String(t.id))}">${escapeHtml(t.name)}</option>`
            ).join('');
    }

    function resolveGroup(topic) {
        if (topic.group) return String(topic.group);
        return NEW_TOPIC_PATTERN.test(String(topic.name || '')) ? GROUP_NEW : GROUP_HOT;
    }

    function applyFilters() {
        const query = ArkDesk.normalize(filters.query);
        const aliases = {
            brushing_rebate:'兼职 垫付 返现', fake_customer_service:'快递 理赔 屏幕共享 退费',
            pig_butchering:'网恋 投资 交友', ai_face_voice:'变声 深度伪造 视频通话',
            impersonating_police:'公安 警察 安全账户', flight_ticket_change:'飞机 航班 延误'
        };
        return topicsCache.filter(topic => {
            if (filters.group !== GROUP_ALL && resolveGroup(topic) !== filters.group) return false;
            if (!query) return true;
            return [topic.name, topic.tagline, topic.summary, aliases[topic.id]]
                .some(field => ArkDesk.normalize(field).includes(query));
        });
    }

    function renderTopicGrid() {
        const list = applyFilters();
        document.getElementById('list-summary').textContent =
            list.length === topicsCache.length ? '' : '找到 ' + list.length + ' 个档案';

        if (!topicsCache.length) return; // 加载失败/未加载时保留原占位或错误态

        if (!list.length) {
            dom.topicGrid.innerHTML = `
                <div class="col-12 empty-state">

                    <p>没有找到与「${escapeHtml(filters.query.trim())}」相关的知识主题</p>
                    <button class="empty-reset-btn" id="resetFilterBtn" type="button">
                        清除筛选条件
                    </button>
                </div>`;
            return;
        }

        dom.topicGrid.innerHTML = list.map(topic => `
            <button class="topic-card" type="button" data-id="${escapeHtml(String(topic.id))}">
                <span class="topic-icon">${ArkDesk.glyph(topic.icon)}</span>
                <span class="topic-info">
                    <strong>${escapeHtml(topic.name)}</strong>
                    <span class="topic-tagline">${escapeHtml(topic.tagline || '')}</span>
                    <span class="topic-meta">${renderStars(topic.difficulty)}
                        ${Number.isInteger(topic.quiz_count) ? '<span>自测 ' + topic.quiz_count + ' 题</span>' : ''}
                    </span>
                </span>
                ${ArkDesk.icon('arrow')}
            </button>`).join('');
    }

    /** 难度展示：数字按 5 星渲染；含 ★/☆ 的字符串直接展示 */
    function renderStars(difficulty) {
        if (typeof difficulty === 'number' && Number.isFinite(difficulty)) {
            const level = Math.min(Math.max(Math.round(difficulty), 1), 5);
            return `<span class="stars" aria-label="难度 ${level} / 5">${'★'.repeat(level)}${'☆'.repeat(5-level)}</span>`;
        }
        const text = String(difficulty ?? '').trim();
        if (!text) return '';
        if (text.includes('★') || text.includes('☆')) {
            return `<span class="stars-text">${escapeHtml(text)}</span>`;
        }
        const parsed = parseInt(text, 10);
        if (!Number.isNaN(parsed)) return renderStars(parsed);
        return `<span class="stars-text">${escapeHtml(text)}</span>`;
    }

    // ------------------ 主题详情 ------------------
    async function openTopic(topicId, trigger) {
        if (!dom.views.detail.classList.contains('active')) {
            detailOrigin = dom.views.quizResult.classList.contains('active') ? 'quizResult' : 'home';
            detailScroll = window.scrollY;
            detailTrigger = trigger;
        }
        if (topicId === undefined || topicId === null || topicId === '') return;
        dom.detailBody.innerHTML = `
            <div class="detail-loading">
                <div class="spinner-border" role="status"><span class="visually-hidden">加载中</span></div>
                <p class="mt-3">正在调取档案...</p>
            </div>`;
        switchView('detail');
        try {
            const topic = await KnowledgeAPI.getTopic(topicId);
            renderDetail(topic);
            const title = dom.detailBody.querySelector('h2');
            title.tabIndex = -1;
            title.focus({preventScroll:true});
        } catch (err) {
            // 连接错误同样先渲染带出口的错误态（返回知识库 / 重新加载），
            // 再叠加断连遮罩；重连成功关闭遮罩后用户有页内出口
            const isConnFail = Boolean(err?.isConnectionError?.());
            dom.detailBody.innerHTML = `
                <button class="detail-back-btn" id="detailBackBtn" type="button">
                    ${ArkDesk.icon('back')} ${detailOrigin === 'home' ? '返回知识库' : '返回答题复盘'}
                </button>
                <div class="detail-error">

                    <p>${escapeHtml(ArkDesk.message(err))}</p>
                    <button class="btn-secondary-pill" id="detailRetryBtn" type="button">
                        重新加载
                    </button>
                </div>`;
            const retryBtn = document.getElementById('detailRetryBtn');
            if (retryBtn) retryBtn.addEventListener('click', () => openTopic(topicId));
            if (isConnFail) showConnFail();
        }
    }

    /** 兼容 tactics 元素为字符串或 {title/description} 对象的情况 */
    function stepText(step) {
        if (typeof step === 'string') return step;
        if (step && typeof step === 'object') {
            const title = step.title || step.name || '';
            const body = step.description || step.text || step.content || step.desc || '';
            if (title && body) return `${title}：${body}`;
            return title || body;
        }
        return String(step ?? '');
    }

    function renderDetail(topic) {
        const related = (topic.related_topic_ids || [])
            .map(id => topicsCache.find(t => String(t.id) === String(id)))
            .filter(Boolean);

        const tactics = (Array.isArray(topic.tactics) ? topic.tactics : []).map(stepText);
        const scripts = Array.isArray(topic.scripts) ? topic.scripts.map(stepText) : [];
        const signals = Array.isArray(topic.signals) ? topic.signals.map(stepText) : [];
        const rules = Array.isArray(topic.rules) ? topic.rules.map(stepText) : [];
        const caseStudy = topic.case_study || {};

        dom.detailBody.innerHTML = `
            <button class="detail-back-btn" id="detailBackBtn" type="button">
                ${ArkDesk.icon('back')} ${detailOrigin === 'home' ? '返回知识库' : '返回答题复盘'}
            </button>

            <header class="detail-header animate-in visible">
                <div class="detail-header-icon">${ArkDesk.glyph(topic.icon)}</div>
                <div class="detail-header-info">
                    <h2>${escapeHtml(topic.name)}</h2>
                    ${renderStars(topic.difficulty)}
                    <p class="detail-tagline">${escapeHtml(topic.tagline || '')}</p>
                </div>
                <button class="primary" type="button" id="topicQuizBtn" data-topic-id="${escapeHtml(String(topic.id))}">
                    ${ArkDesk.icon('quiz')}只练此主题
                </button>
            </header>

            ${topic.summary ? `<p class="detail-summary animate-in visible">${escapeHtml(topic.summary)}</p>` : ''}

            ${tactics.length ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">套路拆解</h3>
                <ol class="kb-timeline">
                    ${tactics.map((step, i) => `
                        <li class="timeline-step">
                            <span class="step-no">${i + 1}</span>
                            <div class="step-text">${escapeHtml(step)}</div>
                        </li>`).join('')}
                </ol>
            </section>` : ''}

            ${scripts.length ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">典型话术</h3>
                ${scripts.map(script => `
                    <blockquote class="script-quote">

                        <span>${escapeHtml(script)}</span>
                    </blockquote>`).join('')}
            </section>` : ''}

            ${signals.length ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">识别信号</h3>
                <ul class="signal-checklist">
                    ${signals.map(signal => `
                        <li class="signal-item">

                            <span>${escapeHtml(signal)}</span>
                        </li>`).join('')}
                </ul>
            </section>` : ''}

            ${rules.length ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">防骗法则</h3>
                <div class="rule-grid">
                    ${rules.map((rule, i) => `
                        <div class="rule-card">
                            <div class="rule-no">法则 ${String(i + 1).padStart(2, '0')}</div>
                            <p>${escapeHtml(rule)}</p>
                        </div>`).join('')}
                </div>
            </section>` : ''}

            ${(caseStudy.story || caseStudy.analysis) ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">案例剖析</h3>
                <div class="case-panel">
                    <button class="case-toggle" type="button" aria-expanded="false">
                        <span class="case-toggle-label">

                            ${escapeHtml(caseStudy.title || '展开案例')}
                        </span>
                        ${ArkDesk.icon('down')}
                    </button>
                    <div class="case-body">
                        ${caseStudy.story ? `<p class="case-story">${escapeHtml(caseStudy.story)}</p>` : ''}
                        ${caseStudy.analysis ? `
                        <div class="case-analysis">
                            <div class="case-analysis-label">
                                案例分析
                            </div>
                            <p>${escapeHtml(caseStudy.analysis)}</p>
                        </div>` : ''}
                    </div>
                </div>
            </section>` : ''}

            ${related.length ? `
            <section class="detail-section animate-in visible">
                <h3 class="detail-heading">相关推荐</h3>
                <div class="related-grid">
                    ${related.map(t => `
                        <button class="related-card" type="button" data-related-id="${escapeHtml(String(t.id))}">
                            ${ArkDesk.glyph(t.icon)}
                            <span>${escapeHtml(t.name)}</span>
                            ${ArkDesk.icon('arrow')}
                        </button>`).join('')}
                </div>
            </section>` : ''}
        `;
    }

    // ------------------ 自测：开始 ------------------
    function setupQuiz(id = '') {
        setupOrigin = id ? 'detail' : 'home';
        setupScroll = window.scrollY;
        dom.quizBackBtn.innerHTML = ArkDesk.icon('back') + (id ? '返回主题档案' : '返回知识库');
        dom.topicSelect.value = id;
        updateAvailability();
        switchView('quizSetup');
    }

    function updateAvailability() {
        // The API accepts the existing 5/10 counts, then caps the draw at the size of the pool.
        const topic = topicsCache.find(t => String(t.id) === dom.topicSelect.value);
        const limit = Number.isInteger(topic?.quiz_count) ? topic.quiz_count : null;
        const short = limit !== null && limit <= 5;
        dom.countChips.closest('.setup-field').hidden = short;
        dom.quizStartBtn.disabled = limit === 0 || isBusy;
        dom.quizAvailability.textContent = short
            ? '本主题共 ' + limit + ' 题，全部出题。'
            : '本次将随机抽取 ' + Math.min(quizConfig.count,limit ?? quizConfig.count) + ' 题，不重复出题。';
    }

    async function startQuiz() {
        if (isBusy) return;
        quizFlowToken += 1; // 使旧流程的在途定时器 / 判分回调失效
        quizConfig.topicId = dom.topicSelect.value || '';
        setStartBusy(true);
        try {
            const sheet = await KnowledgeAPI.getQuiz(quizConfig.count, quizConfig.topicId);
            quizId = sheet.quiz_id;
            quizQuestions = sheet.questions || [];
            if (!quizQuestions.length) {
                showToast('未获取到题目，请稍后再试', 'warning');
                return;
            }
            quizAnswers = [];
            quizIndex = 0;
            renderQuizQuestion();
            switchView('quizPlay');
        } catch (err) {
            handleApiError(err);
        } finally {
            setStartBusy(false);
        }
    }

    function setStartBusy(busy) {
        isBusy = busy;
        dom.quizBackBtn.disabled = dom.topicSelect.disabled = dom.quizStartBtn.disabled = busy;
        for (const choice of dom.countChips.children) choice.disabled = busy;
        dom.quizStartBtn.innerHTML = busy
            ? '<span class="spinner-border spinner-border-sm" aria-hidden="true"></span> 正在出题…'
            : '开始挑战';
    }

    // ------------------ 自测：答题（纯前端流转） ------------------
    function renderQuizQuestion() {
        const question = quizQuestions[quizIndex];
        const total = quizQuestions.length;
        dom.quizProgressLabel.innerHTML =
            `第 <strong>${quizIndex + 1}</strong> / ${total} 题`;
        dom.quizProgressFill.style.width = `${((quizIndex + 1) / total) * 100}%`;

        const topic = topicsCache.find(t => String(t.id) === String(question.topic_id));
        dom.quizStage.innerHTML = `
            <div class="quiz-question-card animate-in visible">
                ${topic ? `
                <div class="quiz-topic-tag">
                    ${ArkDesk.glyph(topic.icon)} ${escapeHtml(topic.name)}
                </div>` : ''}
                <h2 class="quiz-question">${escapeHtml(question.question)}</h2>
                <div class="quiz-options">
                    ${(question.options || []).map((opt, i) => `
                        <button class="quiz-option" type="button" data-choice="${i}">
                            <span class="option-letter">${OPTION_LETTERS[i] || i + 1}</span>
                            <span class="option-text">${escapeHtml(opt)}</span>
                        </button>`).join('')}
                </div>
            </div>`;
        const current = dom.quizStage.querySelector('h2');
        current.tabIndex = -1;
        current.focus({preventScroll:true});
        window.scrollTo(0,0);
    }

    function chooseOption(choiceIndex) {
        if (isAnswering) return;
        const question = quizQuestions[quizIndex];
        if (!question) return;

        isAnswering = true;
        quizAnswers.push({ qid: question.qid, choice: choiceIndex });

        // 高亮所选选项并锁定全部选项，短暂停留后进入下一题
        dom.quizStage.querySelectorAll('.quiz-option').forEach(btn => {
            btn.disabled = true;
        });
        const picked = dom.quizStage.querySelector(`.quiz-option[data-choice="${choiceIndex}"]`);
        if (picked) picked.classList.add('selected');

        const myToken = quizFlowToken;
        answerTimer = setTimeout(() => {
            if (myToken !== quizFlowToken) return; // 流程已被退出/重开，放弃本次流转
            isAnswering = false;
            quizIndex += 1;
            if (quizIndex < quizQuestions.length) {
                renderQuizQuestion();
            } else {
                finishQuiz();
            }
        }, prefersReducedMotion() ? 60 : 360);
    }

    // ------------------ 自测：交卷判分 ------------------
    async function finishQuiz() {
        if (!quizAnswers.length) return;
        const myToken = quizFlowToken;
        dom.quizProgressLabel.textContent = '正在判分…';
        dom.quizStage.innerHTML = `
            <div class="quiz-submitting">
                <div class="spinner-border" role="status"><span class="visually-hidden">判分中</span></div>
                <p>正在生成你的防诈成绩单…</p>
            </div>`;
        try {
            const result = await KnowledgeAPI.submitQuiz(quizAnswers, quizId);
            if (myToken !== quizFlowToken) return; // 判分期间流程已被退出/重开，放弃渲染
            if (result && Number.isInteger(result.correct_count) && Number.isInteger(result.total) && result.total > 0 && result.correct_count >= 0 && result.correct_count <= result.total && window.ArkProgress) {
                ArkProgress.record('knowledge', quizId || ArkProgress.sessionId(), {correct:result.correct_count,total:result.total});
            }
            quizId = null;
            renderQuizResult(result);
            switchView('quizResult');
        } catch (err) {
            if (myToken !== quizFlowToken) return;
            if (['QUIZ_EXPIRED','QUIZ_SUBMITTED'].includes(err.message) ||
                (err.status === 409 && err.message.includes('过期'))) {
                const expired = err.message !== 'QUIZ_SUBMITTED';
                dom.quizStage.innerHTML = '<div class="quiz-submit-error"><p>' +
                    (expired ? '测验已过期，请重新抽题。' : '本次已交卷，无法用不同的答案覆盖原成绩。') +
                    '</p><button class="btn-retry-submit" type="button">重新抽题</button></div>';
                dom.quizStage.querySelector('button').onclick = () => {
                    resetQuizState();
                    switchView('quizSetup');
                    updateAvailability();
                };
                return;
            }
            if (err?.isConnectionError?.()) showConnFail();
            dom.quizStage.innerHTML = `
                <div class="quiz-submit-error">

                    <p>${escapeHtml(ArkDesk.message(err))}</p>
                    <button class="btn-retry-submit" id="retrySubmitBtn" type="button">
                        重试交卷
                    </button>
                </div>`;
        }
    }

    function normalizeAccuracy(value) {
        const num = Number(value);
        if (!Number.isFinite(num)) return 0;
        const pct = num <= 1 ? num * 100 : num;
        return Math.min(Math.max(Math.round(pct), 0), 100);
    }

    function renderQuizResult(result) {
        const total = Number(result.total ?? quizAnswers.length);
        const correctCount = Number(result.correct_count ?? 0);
        const accuracyPct = normalizeAccuracy(result.accuracy);
        const ratingText = String(result.rating || '防诈新兵');
        const ratingClass = RATING_CLASS_MAP[ratingText] || 'rating-rookie';

        const RING_RADIUS = 52;
        const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

        const wrongCount = (result.review || []).filter(item => !item.correct).length;
        const reviewHtml = (result.review || []).map((item,index) => {
            const isCorrect = Boolean(item.correct);
            const yourChoice = Number(item.your_choice);
            const correctIndex = Number(item.correct_index);
            const topic = topicsCache.find(t => String(t.id) === String(item.topic_id));
            const optionsHtml = (item.options || []).map((opt, i) => {
                const classes = ['review-option'];
                if (i === correctIndex) classes.push('correct');
                if (i === yourChoice && !isCorrect) classes.push('wrong');
                let marker = '';
                if (i === yourChoice) marker = '<span class="review-marker yours">你的答案</span>';
                else if (i === correctIndex) marker = '<span class="review-marker correct-tag">正确答案</span>';
                return `
                    <li class="${classes.join(' ')}">
                        <span class="option-letter">${OPTION_LETTERS[i] || i + 1}</span>
                        <span class="option-text">${escapeHtml(opt)}</span>
                        ${marker}
                    </li>`;
            }).join('');
            return `
                <article class="review-item ${isCorrect ? 'right' : 'wrong'}">
                    <div class="review-head">
                        <span class="review-verdict ${isCorrect ? 'ok' : 'bad'}">
                            第 ${index + 1} 题 · ${isCorrect ? '回答正确' : '回答错误'}
                        </span>
                        ${topic ? `<button type="button" class="review-topic text-link" data-review-topic="${escapeHtml(String(topic.id))}">${escapeHtml(topic.name)} ${ArkDesk.icon('arrow')}</button>` : ''}
                    </div>
                    <h4>${escapeHtml(item.question)}</h4>
                    <ul class="review-options">${optionsHtml}</ul>
                    ${item.explanation ? `
                    <div class="review-explain">

                        <span>${escapeHtml(item.explanation)}</span>
                    </div>` : ''}
                </article>`;
        }).join('');

        dom.quizResultCard.innerHTML = `
            <div class="result-hero">
                <h2 class="quiz-rating-badge ${ratingClass}">${escapeHtml(ratingText)}</h2>
                <div class="accuracy-ring-wrap">
                    <svg class="accuracy-ring" viewBox="0 0 120 120" aria-hidden="true">
                        <defs>
                            <linearGradient id="kbRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#059669"/>
                                <stop offset="100%" stop-color="#34d399"/>
                            </linearGradient>
                        </defs>
                        <circle class="ring-bg" cx="60" cy="60" r="${RING_RADIUS}"></circle>
                        <circle class="ring-fill" cx="60" cy="60" r="${RING_RADIUS}"
                                stroke-dasharray="${RING_CIRCUMFERENCE.toFixed(1)}"
                                stroke-dashoffset="${RING_CIRCUMFERENCE.toFixed(1)}"></circle>
                    </svg>
                    <div class="accuracy-text">
                        <strong>${accuracyPct}%</strong>
                        <span>正确率</span>
                    </div>
                </div>
                <div class="result-stats">
                    <div class="result-stat"><div class="num">${total}</div><div class="label">题目总数</div></div>
                    <div class="result-stat"><div class="num">${correctCount}</div><div class="label">答对</div></div>
                    <div class="result-stat"><div class="num">${Math.max(total - correctCount, 0)}</div><div class="label">答错</div></div>
                </div>
            </div>
            <div class="result-review">
                <div class="review-heading">
                    <h3>逐题回顾</h3>
                    ${wrongCount ? `<button type="button" id="wrongOnly" aria-pressed="false" class="secondary">只看错题（${wrongCount}）</button>` : ''}
                </div>
                ${reviewHtml || '<p style="color:var(--gray-400);font-size:0.9rem;">暂无回顾数据</p>'}
            </div>
            <div class="result-actions">
                <button class="btn-primary-pill" id="quizAgainBtn" type="button">
                    再来一组
                </button>
                <button class="btn-secondary-pill" id="quizHomeBtn" type="button">
                    回知识库
                </button>
            </div>`;

        document.getElementById('wrongOnly')?.addEventListener('click', event => {
            const button = event.currentTarget;
            const wrongOnly = button.getAttribute('aria-pressed') !== 'true';
            button.setAttribute('aria-pressed',String(wrongOnly));
            button.textContent = wrongOnly ? '查看全部（' + total + '）' : '只看错题（' + wrongCount + '）';
            dom.quizResultCard.querySelectorAll('.review-item.right').forEach(item => item.hidden = wrongOnly);
        });
        document.getElementById('quizAgainBtn').addEventListener('click', () => {
            resetQuizState();
            setupOrigin = 'home';
            setupScroll = homeScrollY;
            dom.quizBackBtn.innerHTML = ArkDesk.icon('back') + '返回知识库';
            updateAvailability();
            switchView('quizSetup');
        });
        document.getElementById('quizHomeBtn').addEventListener('click', () => {
            resetQuizState();
            switchView('home');
        });

        // 正确率环形动画：先强制提交一次布局（初始 dashoffset），
        // 再写入目标值以触发过渡；后台标签页 rAF 被节流时同样生效
        const ring = dom.quizResultCard.querySelector('.ring-fill');
        if (ring) {
            const targetOffset = RING_CIRCUMFERENCE * (1 - accuracyPct / 100);
            void dom.quizResultCard.offsetWidth;
            ring.style.strokeDashoffset = String(targetOffset.toFixed(1));
        }
    }

    function resetQuizState() {
        if (quizId) void KnowledgeAPI.abortQuiz(quizId);
        quizId = null;
        quizFlowToken += 1; // 作废在途的答题定时器与判分回调
        if (answerTimer) {
            clearTimeout(answerTimer);
            answerTimer = null;
        }
        quizQuestions = [];
        quizAnswers = [];
        quizIndex = 0;
        isAnswering = false;
        dom.quizStage.innerHTML = '';
        dom.quizProgressFill.style.width = '0%';
        dom.quizProgressLabel.textContent = '';
    }

    function handleExitQuiz() {
        if (!window.confirm('确定要退出本次自测吗？当前答题进度将不会保存。')) return;
        resetQuizState();
        switchView('home');
    }

    // ------------------ 错误处理 & 通用工具 ------------------
    function handleApiError(error, loadingTopics = false) {
        if (error?.isConnectionError?.()) {
            showConnFail();
            return;
        }
        if (loadingTopics) ArkDesk.listError(error,loadTopics);
        else showToast(ArkDesk.message(error),'error');
    }

    function showConnFail() {
        dom.connFailOverlay.classList.remove('d-none');
    }

    async function handleRetryConn() {
        dom.retryConnBtn.disabled = true;
        dom.retryConnBtn.innerHTML = '<span class="spinner-border spinner-border-sm" aria-hidden="true"></span> 重试中…';
        const alive = await KnowledgeAPI.ping();
        dom.retryConnBtn.disabled = false;
        dom.retryConnBtn.innerHTML = '重试连接';
        if (!alive) {
            showToast('暂时无法连接，请检查网络后再试。', 'error');
            return;
        }
        dom.connFailOverlay.classList.add('d-none');
        if (!topicsCache.length) await loadTopics();
        showToast('服务已连接', 'success');
    }

    function showToast(message, type = 'info') {
        if (!dom.toast) return;
        const safeType = ['info', 'error', 'success', 'warning'].includes(type) ? type : 'info';
        const icons = {
            info: 'bi-info-circle',
            error: 'bi-x-octagon',
            success: 'bi-check-circle',
            warning: 'bi-exclamation-triangle'
        };
        const item = document.createElement('div');
        item.className = `toast-item toast-${safeType}`;
        item.innerHTML = `<i class="bi ${icons[safeType]}" aria-hidden="true"></i> ${escapeHtml(message)}`;
        dom.toast.appendChild(item);
        setTimeout(() => item.remove(), 3200);
    }

    function prefersReducedMotion() {
        return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }

    function escapeHtml(value) {
        if (value === null || value === undefined) return '';
        return String(value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    // ------------------ 初始化 ------------------
    function init() {
        cacheDom();
        bindEvents();
        loadTopics();
    }

    document.addEventListener('DOMContentLoaded', init);
})();
