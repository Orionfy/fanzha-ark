/* Shared training desk. Navigation and filtering are local. No tracking, storage
   or backend choices: the module's existing API adapter remains authoritative. */
const ArkDesk = (() => {
    'use strict';
    const body = document.body;
    const moduleName = body.dataset.module;
    const byId = id => document.getElementById(id);
    const menu = byId('module-menu');
    const toggle = byId('module-menu-button');
    const overlay = byId('connFailOverlay');
    const retry = byId('retryConnBtn');
    const grid = document.querySelector('.roster-grid');
    const status = byId('list-summary');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const viewport = window.visualViewport;
    const startButton = byId('startGameBtn') || byId('startBattleBtn');
    let immediate = reduced.matches;
    let focusBeforeError;
    let lastSelection;
    let deepLinkChecked = false;
    let difficulty = 'all';
    let render = () => {};
    let animationFrame;
    const filter = byId('sceneSearch');
    const levels = byId('levelFilters');
    const labels = { theater: '剧本', battle: '对手', soup: '谜题', knowledge: '档案' };
    const glyphs = {
        'bi-cart-x':'money','bi-umbrella':'shield','bi-bag-check':'bag','bi-bag-x':'bag',
        'bi-shield-exclamation':'shield','bi-shield-fill-x':'shield','bi-shield-lock':'shield',
        'bi-ticket-perforated':'ticket','bi-headset':'phone','bi-person-video3':'video',
        'bi-heartbreak':'heart','bi-envelope-paper-heart':'letter','bi-people':'people',
        'bi-airplane':'plane','bi-cash-coin':'money','bi-joystick':'game','bi-controller':'game',
        'bi-eye-slash':'privacy'
    };
    function icon(name) {
        return '<svg class="icon" aria-hidden="true"><use href="assets/ark-icons.svg#' + name + '"/></svg>';
    }
    function glyph(value) {
        return icon(Object.hasOwn(glyphs, value) ? glyphs[value] : 'compass');
    }
    function escape(value) {
        const element = document.createElement('span');
        element.textContent = String(value ?? '');
        return element.innerHTML.replace(/"/g,'&quot;').replace(/'/g,'&#39;');
    }
    function normalize(value) {
        return String(value ?? '').normalize('NFKC').toLowerCase().replace(/\s+/g, '');
    }
    function setMenu(open) {
        toggle.setAttribute('aria-expanded',String(open));
        menu.hidden = !open;
        if (open) menu.querySelector('a').focus({preventScroll:true});
    }
    toggle.addEventListener('click', () => setMenu(menu.hidden));
    document.addEventListener('click', event => {
        if (!toggle.contains(event.target)) setMenu(false);
        if (event.target.closest('.nav-back-link') && body.classList.contains('round-active')
            && !confirm('返回首页会离开当前训练，未完成的进度不会保存。确定返回吗？')) event.preventDefault();
    });
    document.addEventListener('focusin', event => {
        if (!menu.contains(event.target) && !toggle.contains(event.target)) setMenu(false);
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && !menu.hidden) {
            setMenu(false);
            toggle.focus();
        }
        if (event.key === 'Tab' && !overlay.classList.contains('d-none')) {
            const options = [...overlay.querySelectorAll('button:enabled,a')];
            if (event.shiftKey && document.activeElement === options[0]) {
                event.preventDefault(); options.at(-1).focus();
            } else if (!event.shiftKey && document.activeElement === options.at(-1)) {
                event.preventDefault(); options[0].focus();
            }
        }
    });

    function syncConnection() {
        const hidden = overlay.classList.contains('d-none');
        for (const node of document.querySelectorAll('body > .masthead,body > main,body > details,body > .skip')) node.inert = !hidden;
        if (!hidden) {
            if (!overlay.contains(document.activeElement)) focusBeforeError = document.activeElement;
            retry.focus();
        } else {
            focusBeforeError?.focus({preventScroll:true});
            focusBeforeError = null;
        }
    }
    new MutationObserver(syncConnection).observe(overlay, {attributes:true, attributeFilter:['class']});
    const slow = setTimeout(() => {
        const label = grid.querySelector('.loading-state p');
        if (label) label.textContent = '训练服务正在启动，请稍候…';
    }, 2700);

    function message(error) {
        if (error?.status === 429) return '请求较多，请稍等片刻再试。';
        if (error?.status === 404) return '没有找到这项内容，可能已更新或过期。';
        if (error?.status === 409) return '上一步仍在处理中，请稍后再试。';
        if (error?.status >= 500 || error?.status < 0 || Number(error?.status) === 0) return '训练服务暂时不可用，请稍后重试。';
        const detail = String(error?.message || '');
        return /[\u4e00-\u9fff]/.test(detail) && !detail.includes('后端') ? detail : '本次请求没有完成，请稍后重试。';
    }
    function listError(error, reload) {
        clearTimeout(slow);
        grid.innerHTML = '<div class="empty-state" role="alert"><p></p><button type="button" class="secondary">重新加载</button></div>';
        grid.querySelector('p').textContent = error ? message(error) : '暂时没有可用的' + labels[moduleName] + '。';
        grid.querySelector('button').addEventListener('click', async event => {
            const button = event.currentTarget;
            button.disabled = true;
            button.textContent = '正在加载…';
            try { await reload(); }
            finally { button.disabled = false; button.textContent = '重新加载'; }
        });
    }

    // View focus follows navigation but never opens the mobile keyboard on its own.
    function syncSize() {
        if (viewport && viewport.scale === 1) {
            body.style.setProperty('--visible-vh', Math.round(viewport.height) + 'px');
        } else {
            body.style.removeProperty('--visible-vh');
        }
    }
    viewport?.addEventListener('resize', syncSize);
    syncSize();
    function view(name) {
        byId('toast')?.replaceChildren();
        const active = ['battle','game','quizPlay'].includes(name);
        body.classList.toggle('round-active', active);
        body.classList.toggle('chat-active', name === 'battle' || name === 'game');
        setMenu(false);
        cancelAnimationFrame(animationFrame);
        animationFrame = requestAnimationFrame(() => {
            const section = document.querySelector('.view.active');
            if (!section) return;
            if (name === 'home' && lastSelection?.isConnected) {
                lastSelection.focus({preventScroll:true});
                return;
            }
            if (section.contains(document.activeElement)) return;
            const title = section.querySelector('h2,.game-scenario-info,.scammer-name-line,.surface-card-title') || section;
            title.tabIndex = -1;
            title.focus({preventScroll:true});
        });
    }
    function speed() {
        const button = byId('instantBtn');
        if (!button) return;
        button.textContent = immediate ? '恢复逐字' : '快进';
        button.setAttribute('aria-pressed', String(immediate));
        button.setAttribute('title', immediate ? '当前直接显示整段对话' : '直接显示整段对话');
    }
    byId('instantBtn')?.addEventListener('click', () => { immediate = !immediate; speed(); });
    speed();
    const aliasButton = document.querySelector('[data-alias]');
    const aliases = ['小枫','小禾','阿川','小舟','小北','小夏'];
    aliasButton?.addEventListener('click', () => {
        const field = byId('inputName');
        field.value = aliases[(aliases.indexOf(field.value) + 1) % aliases.length];
        field.dispatchEvent(new Event('input',{bubbles:true}));
        field.focus();
    });
    byId('inputName')?.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) startButton.click();
    });

    function deepLink(key, records, onSelect) {
        if (deepLinkChecked) return;
        deepLinkChecked = true;
        const id = new URLSearchParams(location.search).get(key);
        if (!id) return;
        const record = records.find(item => String(item.id) === id);
        if (!record) { status.textContent = '对应内容已更新，请重新选择。'; return; }
        lastSelection = [...grid.querySelectorAll('[data-id]')].find(el => el.dataset.id === id);
        lastSelection = lastSelection?.querySelector('button') || lastSelection;
        onSelect(record);
    }
    filter?.addEventListener('input', () => render());
    levels?.addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button) return;
        difficulty = button.dataset.group;
        render();
    });
    function roster(records, choose, reload) {
        clearTimeout(slow);
        const type = moduleName === 'theater' ? 'scenario' : moduleName === 'battle' ? 'script' : 'puzzle';
        const action = {theater:'进入剧场',battle:'进入实战',soup:'开始推理'}[moduleName];
        const level = item => (String(item.difficulty).match(/★/g) || []).length;
        const unique = [...new Set(records.map(level))].filter(Boolean).sort((a,b) => a-b);
        levels.innerHTML = '<button type="button" class="filter-chip" data-group="all">全部</button>' +
            unique.map(n => '<button type="button" class="filter-chip" data-group="' + n + '">' + n + ' 星</button>').join('');
        if (!records.length) { listError(null,reload); return; }
        const select = record => {
            const picked = [...grid.querySelectorAll('[data-id]')].find(el => el.dataset.id === String(record.id));
            lastSelection = picked?.querySelector('button');
            choose(record);
        };
        render = () => {
            const query = normalize(filter.value);
            for (const chip of levels.children) chip.setAttribute('aria-pressed',String(difficulty === chip.dataset.group));
            const list = records.filter(item =>
                (difficulty === 'all' || String(level(item)) === difficulty) &&
                [item.name, item.description, item.fraud_type, ...(item.tags || [])].some(value => normalize(value).includes(query))
            );
            status.textContent = list.length === records.length ? '' : '找到 ' + list.length + ' 个' + labels[moduleName];
            if (!list.length) {
                grid.innerHTML = '<div class="empty-state"><p>没有符合条件的' + labels[moduleName] + '，换个关键词试试。</p><button type="button" class="secondary">清除筛选条件</button></div>';
                grid.querySelector('button').addEventListener('click', () => {
                    difficulty = 'all'; filter.value = ''; render(); filter.focus();
                });
                return;
            }
            grid.innerHTML = list.map(item => {
                const tags = (item.tags || []).map(escape).join(' · ');
                const tips = Array.isArray(item.tips) ? item.tips.join(' · ') : item.tips;
                const badge = item.rounds ? ' · ' + escape(item.rounds) + ' 回合' : '';
                const id = escape(item.id);
                return '<article class="exercise ' + type + '-card" data-id="' + id + '">' +
                    '<div class="exercise-symbol">' + glyph(item.icon) + '</div>' +
                    '<div class="exercise-copy"><div class="exercise-meta">' +
                    '<span>' + (type === 'puzzle' ? '案件 ' : 'NO. ') + id.padStart(2, '0') + badge +
                    '</span><span aria-label="难度 ' + level(item) + ' 星">' + escape(item.difficulty) + '</span></div>' +
                    '<h3>' + escape(item.name) + '</h3><p>' + escape(item.description) + '</p>' +
                    '<div class="exercise-tail"><span>' + tags + '</span>' +
                    '<button type="button" class="' + type + '-enter-btn" aria-label="' + action + '：' + escape(item.name) + '">' +
                    action + icon('arrow') + '</button></div></div>' +
                    (tips ? '<details class="exercise-tip"><summary>应对提示</summary><p>' + escape(tips) + '</p></details>' : '') +
                    '</article>';
            }).join('');
            grid.querySelectorAll('[data-id]').forEach(card => {
                card.addEventListener('click', event => {
                    if (event.target.closest('details')) return;
                    const item = records.find(record => String(record.id) === card.dataset.id);
                    if (item) select(item);
                });
            });
        };
        render();
        deepLink('scene', records, select);
    }
    // A topic is suggested only when the original training content covers it.
    // Unmapped cases stay on the general archive rather than pointing to the wrong lesson.
    const topics = {
        theater: {1:'fake_customer_service',2:'sextortion',5:'pig_butchering',6:'brushing_rebate',7:'impersonating_police',8:'ai_face_voice',9:'game_account_trade'},
        battle: {1:'brushing_rebate',2:'fake_customer_service',3:'pig_butchering',4:'impersonating_police',5:'sextortion'},
        soup: {1:'fake_customer_service',2:'ai_face_voice',3:'prize_tax',4:'brushing_rebate',5:'flight_ticket_change',6:'pig_butchering'}
    };
    function nextLesson(id) {
        const topic = topics[moduleName]?.[id];
        return '<a class="review-next" href="knowledge.html' + (topic ? '?topic=' + topic : '') + '">' +
               (topic ? '查看同类骗局与自测' : '去知识库查阅更多骗局') + icon('arrow') + '</a>';
    }
    return {roster, view, glyph, icon, listError, message, normalize, deepLink, nextLesson, get immediate() { return immediate; }};
})();

// The theater and battle keep their original starlight in the introduction.
// No animation work while the player is reading a dialogue, or with reduced motion.
(() => {
    const sky = document.getElementById('starCanvas');
    if (!sky) return;
    const ctx = sky.getContext('2d');
    if (!ctx) return;
    const quiet = matchMedia('(prefers-reduced-motion: reduce)');
    let stars = [], frame = 0, visible = true, last = -100;
    function draw(now) {
        frame = 0;
        if (!visible || document.hidden) return;
        if (now - last >= 50 || quiet.matches) {
            ctx.clearRect(0, 0, sky.width, sky.height);
            for (const s of stars) {
                ctx.globalAlpha = .52 + .36 * Math.sin(now / 1400 + s.phase);
                ctx.fillStyle = '#d3e8ff';
                ctx.beginPath();
                ctx.arc(s.x,s.y,s.r,0,Math.PI * 2);
                ctx.fill();
            }
            last = now;
        }
        if (!quiet.matches) frame = requestAnimationFrame(draw);
    }
    function refresh() {
        cancelAnimationFrame(frame);
        last = -100;
        draw(performance.now());
    }
    function resize() {
        sky.width = sky.clientWidth;
        sky.height = sky.clientHeight;
        stars = Array.from({length: Math.floor(sky.width * sky.height / 4200)}, () => ({
            x: Math.random() * sky.width, y: Math.random() * sky.height,
            r: .4 + Math.random() * 1.1, phase: Math.random() * Math.PI * 2
        }));
        refresh();
    }
    if ('ResizeObserver' in window) new ResizeObserver(resize).observe(sky);
    else window.addEventListener('resize', resize);
    if ('IntersectionObserver' in window) {
        new IntersectionObserver(entries => { visible = entries[0].isIntersecting; refresh(); }).observe(sky);
    }
    document.addEventListener('visibilitychange', refresh);
    quiet.addEventListener('change', refresh);
    resize();
})();
