(() => {
    const avatar = document.getElementById('ark-profile-open');
    const menu = document.getElementById('ark-user-menu');
    if (!avatar || !menu) return;
    function setMenu(visible, restore = false) {
        menu.hidden = !visible;
        avatar.setAttribute('aria-expanded', String(visible));
        if (restore) avatar.focus({preventScroll: true});
    }
    avatar.addEventListener('click', () => setMenu(menu.hidden));
    document.addEventListener('click', e => {
        if (!menu.hidden && !avatar.contains(e.target) && !menu.contains(e.target)) setMenu(false);
    });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && !menu.hidden) {
            e.preventDefault();
            setMenu(false, true);
        }
    });
    for (const trigger of menu.querySelectorAll('[data-ark-dialog]')) {
        const dialog = document.getElementById(trigger.dataset.arkDialog);
        if (!dialog) continue;
        trigger.addEventListener('click', () => {
            setMenu(false);
            if (!dialog.open) dialog.showModal();
        });
        dialog.addEventListener('click', e => {
            if (e.target !== dialog) return;
            const box = dialog.getBoundingClientRect();
            if (e.clientX < box.left || e.clientX > box.right ||
                e.clientY < box.top || e.clientY > box.bottom) dialog.close();
        });
        dialog.addEventListener('close', () => avatar.focus({preventScroll: true}));
    }
})();
