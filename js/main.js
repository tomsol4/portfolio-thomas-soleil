(() => {
    'use strict';
    const photoSelector = 'main img, .lightbox img, .photo-link, .art-image-link';
    document.querySelectorAll(photoSelector).forEach(photo => {
        photo.setAttribute('draggable', 'false');
    });
    for (const eventName of ['contextmenu', 'dragstart']) {
        document.addEventListener(eventName, event => {
            if (event.target instanceof Element && event.target.closest(photoSelector)) event.preventDefault();
        });
    }
    // Email, adresse, téléphone : retournés et encodés dans la page pour les robots, remis en clair ici.
    document.querySelectorAll('[data-protected]').forEach(element => {
        const bytes = Uint8Array.from(atob(element.dataset.protected), character => character.charCodeAt(0));
        const value = [...new TextDecoder().decode(bytes)].reverse().join('');
        element.textContent = value;
        const link = element.dataset.link;
        if (link) element.href = link + (link === 'tel:' ? value.replace(/[^0-9+]/g, '') : value);
    });
    const nav = document.querySelector('.site-nav');
    const toggle = document.querySelector('.menu-toggle');
    const links = document.getElementById('navigation');
    const mobile = matchMedia('(max-width: 760px)');
    const year = document.getElementById('footer-year');
    if (year) year.textContent = new Date().getFullYear();
    function setupBackToTop() {
        const backToTop = document.querySelector('.back-to-top');
        if (!backToTop || backToTop.dataset.initialized) return;
        backToTop.dataset.initialized = 'true';
        // En bas de page, le bouton remonte au-dessus du pied de page pour ne pas cacher ses liens.
        const updateBackToTop = () => {
            backToTop.hidden = window.scrollY < 700 && document.activeElement !== backToTop;
            const footer = document.querySelector('.site-footer, .art-footer');
            const overlap = footer ? Math.max(0, window.innerHeight - footer.getBoundingClientRect().top) : 0;
            backToTop.style.setProperty('--footer-overlap', `${Math.round(overlap)}px`);
        };
        window.addEventListener('scroll', updateBackToTop, { passive: true });
        window.addEventListener('resize', updateBackToTop, { passive: true });
        backToTop.addEventListener('blur', updateBackToTop);
        // Remonte tout en haut, menu compris, sans ajouter « #contenu » à l'adresse.
        backToTop.addEventListener('click', event => {
            event.preventDefault();
            const content = document.getElementById('contenu');
            content.setAttribute('tabindex', '-1');
            content.focus({ preventScroll: true });
            window.scrollTo({ top: 0 });
        });
        updateBackToTop();
    }
    setupBackToTop();
    document.addEventListener('album:unlocked', setupBackToTop);
    if (!nav || !toggle || !links) return;
    document.documentElement.classList.add('js');
    if (document.body.classList.contains('concerts-page')) {
        const measureConcertNav = () => document.documentElement.style.setProperty(
            '--concert-nav-height', `${nav.getBoundingClientRect().height}px`);
        measureConcertNav();
        if ('ResizeObserver' in window) new ResizeObserver(measureConcertNav).observe(nav);
        window.addEventListener('resize', measureConcertNav, { passive: true });
        window.addEventListener('pageshow', measureConcertNav);
    }
    if (document.querySelector('.life-home, [data-theatre]')) {
        const updateNav = () => nav.classList.toggle('scrolled', window.scrollY > 50);
        window.addEventListener('scroll', updateNav, { passive: true });
        window.addEventListener('pageshow', updateNav);
        updateNav();
    }
    function setMenu(open, restore = false) {
        toggle.setAttribute('aria-expanded', String(open));
        toggle.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
        nav.classList.toggle('menu-open', open);
        links.inert = mobile.matches && !open;
        if (restore) toggle.focus();
    }
    toggle.addEventListener('click', () => setMenu(toggle.getAttribute('aria-expanded') !== 'true'));
    links.addEventListener('click', e => { if (e.target.closest('a')) setMenu(false); });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') setMenu(false, true);
    });
    // « pointerdown » : sur iPhone, toucher une zone vide n'envoie pas toujours de clic.
    document.addEventListener('pointerdown', e => { if (!nav.contains(e.target)) setMenu(false); });
    nav.addEventListener('focusout', () => {
        requestAnimationFrame(() => { if (!nav.contains(document.activeElement)) setMenu(false); });
    });
    mobile.addEventListener('change', () => setMenu(false));
    setMenu(false);
})();
