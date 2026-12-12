/* Night harbor entrance and native campus navigation. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const sky = byId('welcomeScreen');
  const bar = byId('mainNavbar');
  const links = byId('navbarNav');
  const toggle = bar.querySelector('.navbar-toggler');
  const launch = byId('enterArk');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const mobile = matchMedia('(max-width: 991px)');
  const sections = ['home', 'training', 'treehole', 'about'].map(byId);
  const targets = new Set([...sections.map(section => section.id), 'assessment', 'self-check', 'emergency']);
  const focus = el => el.focus({preventScroll: true});
  const behavior = instant => instant || reduced.matches ? 'instant' : 'smooth';
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';

  function menu(open, restoreFocus = false) {
    links.classList.toggle('show', open);
    toggle.setAttribute('aria-expanded', String(open));
    if (restoreFocus) focus(toggle);
  }
  toggle.addEventListener('click', event => {
    const open = !links.classList.contains('show');
    menu(open);
    if (open && !event.detail) focus(links.querySelector('a'));
  });
  for (const event of ['click', 'focusin']) {
    document.addEventListener(event, e => {
      if (!toggle.contains(e.target) && !links.contains(e.target)) menu(false);
    });
  }
  mobile.addEventListener('change', () => menu(false));

  const navItems = Array.from(links.querySelectorAll('.nav-link:not(.nav-cta-btn)'));
  let activeSection;
  function updateNav() {
    const offset = bar.offsetHeight + 50;
    const last = scrollY + innerHeight >= document.documentElement.scrollHeight - 3;
    const current = last ? 'about' : sections.reduce((id, section) =>
      section.getBoundingClientRect().top <= offset ? section.id : id, 'home');
    if (current === activeSection) return;
    activeSection = current;
    navItems.forEach(a => {
      const active = a.hash === '#' + current;
      a.classList.toggle('active', active);
      if (active) a.setAttribute('aria-current', 'location');
      else a.removeAttribute('aria-current');
    });
  }

  // The entrance is a scene, not a distance in the document. While it is
  // visible the page never moves: input charges the little orbit instead.
  const root = document.documentElement;
  const veil = byId('transOverlay');
  const wheelThreshold = 120;
  const touchThreshold = 84;
  const disperseMs = 410, revealMs = 245;
  let inSky = null, crossing = null, touch = null;
  let wheelTotal = 0, resetTimer, tailTimer, tailStart, lastWheel = -Infinity;

  // Sample only our own live wordmark, not a screenshot or a bundled font.
  // Its strokes become individual points that drift through the scene cut.
  const wake = byId('starWake');
  let wakeFrame;
  function clearWake() {
    cancelAnimationFrame(wakeFrame);
    if (wake.hidden) return;
    wake.hidden = true;
    wake.width = wake.height = 1;
  }
  function scatterTitle() {
    const ctx = wake.getContext('2d');
    if (!ctx) return;
    const title = sky.querySelector('.brand-text');
    const box = title.getBoundingClientRect();
    const style = getComputedStyle(title);
    const glyphs = Array.from(title.textContent.trim());
    const mask = document.createElement('canvas');
    mask.width = Math.ceil(box.width);
    mask.height = Math.ceil(box.height);
    const ink = mask.getContext('2d');
    if (!ink || !mask.width || !mask.height) return;
    ink.font = style.fontWeight + ' ' + style.fontSize + ' ' + style.fontFamily;
    ink.textAlign = 'center';
    ink.textBaseline = 'middle';
    glyphs.forEach((ch,i) => ink.fillText(ch, (i + .5) * box.width / glyphs.length, box.height / 2));
    const alpha = ink.getImageData(0, 0, mask.width, mask.height).data;
    const width = innerWidth, height = innerHeight;
    const scale = Math.min(devicePixelRatio || 1, 1.6, Math.sqrt(2000000 / (width * height)));
    wake.width = Math.round(width * scale);
    wake.height = Math.round(height * scale);
    ctx.setTransform(scale,0,0,scale,0,0);
    const particles = [], reach = Math.hypot(width, height);
    const palette = ['#c9edff', '#92f8ff', '#b4beff', '#fff1cc', '#ffffff'];
    function emit(x,y,origin,angle) {
      const speed = (.12 + Math.random() * .48) * reach;
      particles.push({
        x, y, vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed,
        curl: (Math.random() - .5) * 90, lag: Math.random() * .16,
        r: .62 + Math.random() ** 3 * 1.6, color: palette[Math.floor(Math.random()*palette.length)],
        origin
      });
    }
    const step = Math.max(2, Math.round(box.height / 28));
    for (let y = 0; y < mask.height; y += step) {
      for (let x = 0; x < mask.width; x += step) {
        if (alpha[(y * mask.width + x) * 4 + 3] < 96) continue;
        const dir = Math.atan2(y - box.height / 2, (x - box.width / 2) * .56);
        emit(box.left + x, box.top + y, true, dir + (Math.random() - .5) * 1.5);
      }
    }
    // Reuse the small glyph buffer for a soft halo; do not allocate gradients per star.
    mask.width = mask.height = 36;
    const halo = ink.createRadialGradient(18,18,0,18,18,18);
    halo.addColorStop(0, '#d6f8ffbe');
    halo.addColorStop(.32, '#8cd8ff63');
    halo.addColorStop(1, '#81b4ff00');
    ink.fillStyle = halo;
    ink.fillRect(0,0,36,36);
    // A second, sparse wake rises from the sail and reflection.
    for (let n = 0; n < (width < 600 ? 108 : 204); n++) {
      const dir = Math.random() * Math.PI * 2;
      const distance = Math.random() ** 2;
      emit(width * (.5 + Math.cos(dir) * .36 * distance),
           height * (.69 + Math.sin(dir) * .09 * distance), false, dir);
    }
    wake.hidden = false;
    const start = performance.now();
    function draw(now) {
      const t = Math.max(0, (now - start) / (disperseMs + revealMs));
      if (t >= 1) { clearWake(); return; }
      ctx.clearRect(0, 0, width, height);
      for (const star of particles) {
        const p = Math.max(0, (t - star.lag) / (1 - star.lag));
        const d = p * p * (2 - p);
        const x = star.x + star.vx * d;
        const y = star.y + star.vy * d + star.curl * p * (1 - p);
        const strength = Math.min(1, t * (star.origin ? 10 : 5), (1 - p) * 2.4);
        ctx.fillStyle = star.color;
        if (star.r > 1.45) {
          const radius = star.r * 4;
          ctx.globalAlpha = strength * .65;
          ctx.drawImage(mask, x - radius, y - radius, radius * 2, radius * 2);
        }
        ctx.globalAlpha = strength * .92;
        ctx.beginPath(); ctx.arc(x,y,star.r * (1 - p * .54),0,Math.PI*2); ctx.fill();
      }
      wakeFrame = requestAnimationFrame(draw);
    }
    wakeFrame = requestAnimationFrame(draw);
  }

  function charge(amount) {
    sky.style.setProperty('--charge', Math.min(1, Math.max(0, amount)));
  }
  function resetGesture() {
    clearTimeout(resetTimer);
    wheelTotal = 0;
    touch = null;
    charge(0);
  }
  function switchScene(showSky) {
    if (inSky === showSky) return;
    inSky = showSky;
    root.classList.toggle('ark-sky-open', showSky);
    root.classList.toggle('ark-at-top', !showSky && scrollY <= 0);
    document.body.classList.toggle('main-entered', !showSky);
    sky.hidden = !showSky;
    window.setUniverseRunning?.(showSky);
    if (showSky) {
      stopTail();
      lastWheel = -Infinity;
    }
  }
  function stopTail() {
    clearTimeout(tailTimer);
    window.removeEventListener('wheel', takeTail);
  }
  // A trackpad can still be coasting when the veil clears. Only swallow
  // that same short burst; the rest of the site never intercepts scrolling.
  function takeTail(e) {
    const now = performance.now();
    if (e.ctrlKey || e.deltaY <= 0 || now - lastWheel > 120 || now - tailStart > 350) {
      stopTail();
      return;
    }
    if (e.cancelable) e.preventDefault();
    lastWheel = now;
    clearTimeout(tailTimer);
    tailTimer = setTimeout(stopTail, 125);
  }
  function guardTail() {
    if (performance.now() - lastWheel >= 120) return;
    tailStart = performance.now();
    window.addEventListener('wheel', takeTail, {passive: false});
    tailTimer = setTimeout(stopTail, 125);
  }
  function finishCrossing() {
    if (crossing) crossing.cancel();
    clearWake();
    crossing = null;
    veil.hidden = true;
    root.classList.remove('ark-crossing');
    sky.classList.remove('is-departing');
    resetGesture();
  }
  function enter() {
    if (!inSky || crossing) return;
    clearTimeout(resetTimer);
    charge(1);
    savedPlace = null;
    recordEntry(0);
    // At the cut BOTH frames are fully covered by the same mist. Never
    // dissolve the campus photo into the sky, and never scroll past a seam.
    if (reduced.matches || !veil.animate) {
      go('home', true);
      guardTail();
      return;
    }
    // Pause the far field while the foreground particles are animating.
    window.setUniverseRunning?.(false);
    scatterTitle();
    sky.classList.add('is-departing');
    root.classList.add('ark-crossing');
    veil.hidden = false;
    crossing = veil.animate([{opacity: 0}, {opacity: .10, offset: .32}, {opacity: 1}],
      {duration: disperseMs, easing: 'ease-in', fill: 'forwards'});
    crossing.onfinish = () => {
      switchScene(false);
      window.scrollTo({top: 0, behavior: 'instant'});
      updatePosition();
      crossing.cancel();
      crossing = veil.animate([{opacity: 1}, {opacity: 0}],
        {duration: revealMs, easing: 'ease-out', fill: 'both'});
      crossing.onfinish = () => {
        finishCrossing();
        guardTail();
        focusSection(byId('home'));
      };
    };
  }

  const wheelPixels = e => e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? innerHeight : 1);
  function onWheel(e) {
    if (e.ctrlKey || Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return;
    if (e.cancelable) e.preventDefault();
    lastWheel = performance.now();
    if (crossing || touch) return;
    if (e.deltaY < 0) { resetGesture(); return; }
    wheelTotal += wheelPixels(e);
    charge(wheelTotal / wheelThreshold);
    clearTimeout(resetTimer);
    if (wheelTotal >= wheelThreshold) enter();
    else resetTimer = setTimeout(resetGesture, 260);
  }
  [sky, veil].forEach(el => el.addEventListener('wheel', onWheel, {passive: false}));
  sky.addEventListener('touchstart', e => {
    if (crossing) return;
    resetGesture();
    if (e.touches.length === 1) touch = e.touches[0];
  }, {passive: true});
  sky.addEventListener('touchmove', e => {
    if (!touch || crossing || e.touches.length !== 1) return;
    const here = e.touches[0];
    const dy = touch.clientY - here.clientY;
    if (Math.abs(here.clientX - touch.clientX) > Math.abs(dy)) {
      charge(0);
      return;
    }
    if (e.cancelable) e.preventDefault();
    charge(dy / touchThreshold);
    if (dy >= touchThreshold) enter();
  }, {passive: false});
  for (const type of ['touchend', 'touchcancel']) {
    sky.addEventListener(type, () => { if (!crossing) resetGesture(); }, {passive: true});
  }
  // Only a new gesture starting at the top can return to the sky. A wheel
  // burst that began down the page (including its inertial tail) stays native.
  function atEntrance(e) {
    return !inSky && !crossing && scrollY <= 0 && !e.defaultPrevented &&
      !(window.visualViewport?.scale > 1.01) && !links.classList.contains('show') &&
      byId('ark-user-menu').hidden && !document.querySelector('dialog[open]') &&
      !e.target.closest?.('input,textarea,select,[contenteditable],dialog');
  }
  let upPixels = 0, lastUp = -Infinity, reading = false;
  window.addEventListener('wheel', e => {
    if (inSky || crossing || e.target.closest?.('#welcomeScreen,#transOverlay')) return;
    const now = performance.now();
    if (now - lastUp > 180) { reading = false; upPixels = 0; }
    lastUp = now;
    if (reading) return;
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.deltaY >= 0 ||
        Math.abs(e.deltaX) >= -e.deltaY || !atEntrance(e)) {
      reading = true;
      return;
    }
    upPixels -= wheelPixels(e);
    // One wheel notch, or a short but deliberate trackpad stroke.
    if (upPixels >= 24 || e.deltaMode !== 0) {
      reading = true;
      welcome(document.activeElement);
    }
  }, {passive: true});

  let pull = null;
  function stopPull() {
    pull = null;
    window.removeEventListener('touchmove', onPull);
  }
  function onPull(e) {
    if (!pull || e.touches.length !== 1 || !atEntrance(e)) return stopPull();
    const pt = e.touches[0];
    const dy = pt.clientY - pull.clientY;
    const dx = Math.abs(pt.clientX - pull.clientX);
    if (dy < 0 || dx >= Math.max(6, dy)) return stopPull();
    if (e.cancelable) e.preventDefault();
    if (dy >= 48) {
      stopPull();
      welcome(document.activeElement);
    }
  }
  window.addEventListener('touchstart', e => {
    stopPull();
    if (e.touches.length !== 1 || !atEntrance(e)) return;
    pull = e.touches[0];
    // Only this one pull needs a cancelable listener. Normal reading,
    // horizontal swipes, zoom gestures and nested dialogs are untouched.
    window.addEventListener('touchmove', onPull, {passive: false});
  }, {passive: true});
  for (const type of ['touchend','touchcancel']) window.addEventListener(type, stopPull, {passive: true});

  window.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    if (e.key === 'Escape' && !crossing && !e.repeat) {
      if (inSky && savedPlace) {
        e.preventDefault();
        recordEntry(savedPlace.top);
        restorePlace(savedPlace.top);
      } else if (atEntrance(e)) {
        e.preventDefault();
        welcome(document.activeElement);
      }
      return;
    }
    if (!inSky && !crossing) return;
    if (['ArrowDown','PageDown','End',' ','Enter'].includes(e.key)) {
      e.preventDefault();
      if (!e.repeat) enter();
    }
  });
  function updatePosition() {
    if (inSky) return;
    root.classList.toggle('ark-at-top', scrollY <= 0);
    updateNav();
  }
  window.addEventListener('scroll', updatePosition, {passive: true});
  window.addEventListener('resize', updatePosition, {passive: true});
  reduced.addEventListener('change', () => {
    if (crossing) go('home', true);
    else resetGesture();
  });
  // One history step between the sky and the site. A visit to the sky
  // from midway down a page can also resume at the same place and control.
  let savedPlace = null;
  function recordEntry(y) {
    history.pushState({...history.state, arkCampus: true, arkFromSky: true, arkHomeY: y}, '', location.href);
  }
  function showSky() {
    // Browser Back can also arrive while an inert modal is on the top layer.
    document.querySelectorAll('dialog[open]').forEach(dialog => dialog.close());
    if (!byId('ark-user-menu').hidden) byId('ark-profile-open').click();
    menu(false);
    finishCrossing();
    if (inSky) window.setUniverseRunning?.(true);
    switchScene(true);
    window.scrollTo({top: 0, behavior: 'instant'});
    focus(sky);
  }
  function rememberPlace(el) {
    const dialog = el?.closest('dialog');
    if (dialog) el = byId(dialog.id === 'ark-check-dialog' ? 'ark-check-open' : 'ark-profile-open');
    const target = mobile.matches && links.contains(el) ? toggle : el;
    savedPlace = {top: scrollY, target};
  }
  function welcome(source) {
    if (inSky || crossing || savedPlace) return;
    rememberPlace(source);
    if (history.state?.arkFromSky) history.back();
    else {
      history.replaceState({...history.state, arkCampus: false}, '', location.href);
      showSky();
    }
  }
  function restorePlace(y) {
    finishCrossing();
    switchScene(false);
    window.scrollTo({top: y, behavior: 'instant'});
    updatePosition();
    const target = savedPlace?.target;
    savedPlace = null;
    if (target?.isConnected && target !== document.body && target.getClientRects().length) focus(target);
    else focusSection(byId(activeSection || 'home'));
  }
  window.addEventListener('popstate', e => {
    if (targets.has(location.hash.slice(1))) return;
    if (e.state?.arkCampus === false) {
      if (!inSky && !savedPlace) rememberPlace(document.activeElement);
      showSky();
    } else if (e.state?.arkCampus === true) {
      restorePlace(savedPlace?.top ?? e.state.arkHomeY ?? 0);
    }
  });
  function focusSection(section) {
    section.setAttribute('tabindex', '-1');
    focus(section);
  }
  function go(id, instant = false) {
    if (!targets.has(id)) return;
    finishCrossing();
    switchScene(false);
    menu(false);
    const section = byId(id === 'self-check' ? 'assessment' : id === 'emergency' ? 'home' : id);
    const top = section.id === 'home' ? 0 :
      section.getBoundingClientRect().top + scrollY - bar.offsetHeight - (id === 'assessment' || id === 'self-check' ? 16 : 0);
    window.scrollTo({top, behavior: behavior(instant)});
    focusSection(section);
    updatePosition();
    if (id === 'self-check') byId('ark-check-open').click();
    if (id === 'emergency' && !byId('ark-tools-dialog').open) byId('ark-tools-dialog').showModal();
  }
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && links.classList.contains('show')) {
      e.preventDefault();
      menu(false, true);
    }
  });
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    a.addEventListener('click', e => {
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      const id = a.hash.slice(1);
      if (id && id !== 'welcomeScreen' && !targets.has(id)) return;
      e.preventDefault();
      if (a === launch) enter();
      else if (id && id !== 'welcomeScreen') go(id);
      else welcome(a);
    });
  });

  // A deep link skips the entrance. Remember the scene as well as the scroll
  // position: the first campus viewport and the sky now both have scrollY=0.
  function readDestination() {
    const id = location.hash.slice(1);
    if (!targets.has(id)) return false;
    history.replaceState({...history.state, arkCampus: true, arkFromSky: false}, '', location.pathname + location.search);
    go(id, true);
    return true;
  }
  window.addEventListener('hashchange', readDestination);
  window.addEventListener('pagehide', () => {
    stopTail();
    history.replaceState({...history.state, arkCampus: !inSky, arkHomeY: scrollY}, '', location.href);
  });
  window.addEventListener('pageshow', e => { if (e.persisted) updatePosition(); });
  if (!readDestination()) {
    const returning = performance.getEntriesByType('navigation')[0]?.type === 'back_forward';
    const restore = returning && history.state?.arkCampus;
    if (!restore) history.replaceState({...history.state, arkCampus: false, arkFromSky: false}, '', location.href);
    switchScene(!restore);
    const top = restore && Number.isFinite(history.state?.arkHomeY) ? history.state.arkHomeY : 0;
    window.scrollTo({top, behavior: 'instant'});
    updatePosition();
  }

  const animated = document.querySelectorAll('.animate-in');
  if ('IntersectionObserver' in window && !reduced.matches) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    }, {rootMargin: '0px 0px 75px 0px'});
    animated.forEach(el => observer.observe(el));
  } else {
    animated.forEach(el => el.classList.add('visible'));
  }

  const check = byId('ark-check-dialog');
  for (const id of ['ark-check-open', 'ark-check-retry']) {
    byId(id).addEventListener('click', () => {
      check.scrollTop = 0;
      focus(byId('ark-check-close'));
    });
  }
  check.addEventListener('close', () => focus(byId('ark-check-open')));
  document.querySelectorAll('dialog').forEach(dialog => {
    dialog.addEventListener('close', () => { dialog.scrollTop = 0; });
  });
})();
