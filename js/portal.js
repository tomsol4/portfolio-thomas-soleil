// Accueil, les quatre portes.
// - Souris ou clavier : la porte survolée (ou choisie au clavier) s'ouvre et reste ouverte quand on la quitte.
// - Écran tactile (pas de survol) : la porte ouverte passe toute seule à la suivante, toutes les 3,5 s, tant que les
//   portes sont à l'écran ; jamais si « réduire les animations » est demandé.
(() => {
    'use strict';
    const stage = document.querySelector('.home-doors');
    const doors = [...document.querySelectorAll('.home-door')];
    if (!stage || !doors.length) return;
    const DELAY = 3500;
    const touch = matchMedia('(hover: none)');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    let onScreen = true;
    let timer = 0;

    const open = door => doors.forEach(item => item.classList.toggle('is-open', item === door));

    doors.forEach(door => {
        door.addEventListener('pointerenter', event => {
            if (event.pointerType === 'mouse') open(door);
        });
        door.addEventListener('focus', () => open(door));
    });

    function next() {
        const current = doors.findIndex(door => door.classList.contains('is-open'));
        open(doors[(current + 1) % doors.length]);
    }

    function cycle() {
        clearInterval(timer);
        timer = 0;
        if (touch.matches && !still.matches && onScreen && !document.hidden) timer = setInterval(next, DELAY);
    }

    if ('IntersectionObserver' in window) {
        new IntersectionObserver(([entry]) => {
            onScreen = entry.isIntersecting;
            cycle();
        }).observe(stage);
    }
    document.addEventListener('visibilitychange', cycle);
    touch.addEventListener('change', cycle);
    still.addEventListener('change', cycle);
    cycle();
})();
