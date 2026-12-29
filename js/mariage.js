/* Accueil mariage : les tirages, une photo à la fois. Sans ce script, les photos se font défiler à la main. */
(() => {
    'use strict';
    const stage = document.querySelector('.scene-photos');
    if (!stage) return;
    const photos = [...stage.children];
    let current = 0;
    let start = null;
    function show(index) {
        photos[current].hidden = true;
        current = (index + photos.length) % photos.length;
        photos[current].hidden = false;
        // La photo d'après se charge d'avance.
        photos[(current + 1) % photos.length].querySelector('img').loading = 'eager';
    }
    photos.forEach((photo, index) => { photo.hidden = index !== 0; });
    stage.closest('.scene').classList.add('is-ready');
    document.querySelectorAll('[data-pas]').forEach(button => {
        button.addEventListener('click', () => show(current + Number(button.dataset.pas)));
    });
    stage.addEventListener('touchstart', event => {
        start = event.touches.length === 1 ? event.touches[0] : null;
    }, { passive: true });
    stage.addEventListener('touchend', event => {
        if (!start) return;
        const end = event.changedTouches[0];
        const x = end.clientX - start.clientX;
        if (Math.abs(x) > 45 && Math.abs(x) > Math.abs(end.clientY - start.clientY)) show(current + (x < 0 ? 1 : -1));
        start = null;
    }, { passive: true });
})();