(() => {
    'use strict';
    const gallery = document.querySelector('.photo-grid');
    const dialog = document.getElementById('lightbox');
    if (!gallery || !dialog || typeof dialog.showModal !== 'function') return;
    const photos = [...gallery.querySelectorAll('.photo-link')];
    if (!photos.length) return;
    const image = dialog.querySelector('img');
    const counter = document.getElementById('photo-counter');
    const status = document.getElementById('photo-status');
    const print = document.getElementById('photo-print');
    const announce = document.getElementById('photo-announce');   // absent des albums protégés plus anciens
    const close = dialog.querySelector('.lightbox-close');
    const concert = document.body.classList.contains('concerts-page');
    const stage = dialog.querySelector('.lightbox-stage');
    let position = 0, request = 0;
    let opener = null, touch = null;
    let resizeFrame = 0;
    // Une photo ouverte ajoute une étape à l'historique : le bouton « retour » du téléphone ferme la photo au lieu de
    // quitter l'album ; fermer la photo autrement (croix, Échap) retire cette étape.
    let historyStep = 0, goingBack = false;
    let reopened = false;   // photo ouverte par « avancer » ou par son adresse, pas par un clic
    window.addEventListener('popstate', () => {
        if (lively) history.scrollRestoration = 'auto';
        const wanted = linkable && photoFromAddress();
        if (goingBack) {   // la photo vient d'être fermée par la croix : l'album reste affiché
            goingBack = false;
            if (lively && reopened) holdSeen();
            if (wanted) try { history.replaceState(null, '', pageAddress); } catch (_) { /* l'adresse reste telle quelle */ }
            return;
        }
        // Bouton « avancer », ou adresse d'une photo collée dans la page déjà ouverte.
        if (wanted) { openPhoto(wanted, true); return; }
        if (historyStep && dialog.open && history.state?.lightbox !== historyStep) {
            historyStep = 0;
            dialog.close();
        }
    });
    // La dernière photo vue reste à l'écran, même si le navigateur remet après coup l'ancienne position de la page.
    function showSeen() {
        const box = photos[position].getBoundingClientRect();
        if (box.bottom < 120 || box.top > innerHeight - 60) photos[position].scrollIntoView({ block: 'center', behavior: 'instant' });
    }
    function holdSeen() {
        const root = document.documentElement;
        root.style.scrollBehavior = 'auto';
        const moves = ['wheel', 'touchstart', 'pointerdown', 'keydown'];   // dès que le visiteur bouge, il garde la main
        const release = () => {
            window.removeEventListener('scroll', showSeen);
            moves.forEach(move => window.removeEventListener(move, release));
            root.style.scrollBehavior = '';
        };
        window.addEventListener('scroll', showSeen);
        moves.forEach(move => window.addEventListener(move, release, { passive: true }));
        setTimeout(release, 300);
    }
    function viewerSizes(link) {
        if (!concert) return '(max-width: 760px) calc(100vw - 24px), calc(100vw - 160px)';
        const thumbnail = link.querySelector('img');
        const ratio = Number(thumbnail.getAttribute('width')) / Number(thumbnail.getAttribute('height'));
        const style = getComputedStyle(stage);
        const width = stage.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        const fittedWidth = Math.min(width, stage.clientHeight * ratio);
        const detail = matchMedia('(min-width: 761px)').matches ? Math.max(1, 2 / (devicePixelRatio || 1)) : 1;
        return `${Math.max(1, Math.ceil(fittedWidth * detail))}px`;
    }
    // Album protégé : les images sont déchiffrées par album-access.js avant d'être affichées.
    const secure = window.albumSecureImages;
    function secureWidth() {
        return Math.ceil(stage.clientWidth * Math.min(devicePixelRatio || 1, 2));
    }
    function preloadNeighbours() {
        const connection = navigator.connection;
        if (secure) {
            if (connection?.saveData) return;
            for (const offset of [-1, 1]) {
                const neighbour = photos[(position + offset + photos.length) % photos.length];
                secure.resolve(neighbour.dataset.viewerSrcset, neighbour.dataset.viewerSrc || neighbour.href, secureWidth()).catch(() => {});
            }
            return;
        }
        if (concert && (connection?.saveData || /(^|-)2g$/.test(connection?.effectiveType || ''))) return;
        for (const offset of concert ? [1] : [-1, 1]) {
            const next = new Image();
            const neighbour = photos[(position + offset + photos.length) % photos.length];
            next.sizes = viewerSizes(neighbour);
            if (concert) {
                const candidates = (neighbour.dataset.viewerSrcset || '').split(',').filter(candidate => {
                    const width = parseInt(candidate.trim().split(/\s+/)[1], 10);
                    return width <= 1600;
                });
                if (!candidates.length) continue;
                next.srcset = candidates.join(',');
                next.src = candidates[candidates.length - 1].trim().split(/\s+/)[0];
            } else {
                next.srcset = neighbour.dataset.viewerSrcset || '';
                next.src = neighbour.dataset.viewerSrc || neighbour.href;
            }
        }
    }
    // Hors mariage : la photo suit le doigt sur téléphone, et un clic l'agrandit sur ordinateur.
    const lively = !document.body.classList.contains('instants-de-vie-page');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    const mouse = matchMedia('(hover: hover) and (pointer: fine)');
    const pinched = () => (window.visualViewport?.scale || 1) > 1.05;
    let zoomed = false, leaving = false;
    dialog.classList.toggle('is-lively', lively);
    function rest() {
        image.style.transform = image.style.opacity = image.style.transition = image.style.transformOrigin = '';
        dialog.classList.remove('is-zoomed');
        zoomed = false;
    }
    function aim(e) {
        // offsetWidth ne tient pas compte de l'agrandissement : la photo ne tremble pas quand la souris bouge.
        const box = stage.getBoundingClientRect();
        const left = box.left + image.offsetLeft, top = box.top + image.offsetTop;
        const part = (value, start, size) => Math.min(100, Math.max(0, (value - start) / size * 100));
        image.style.transformOrigin = `${part(e.clientX, left, image.offsetWidth)}% ${part(e.clientY, top, image.offsetHeight)}%`;
    }
    function zoom(e) {
        if (zoomed) { rest(); return; }
        const widths = (photos[position].dataset.viewerSrcset || '').split(',').map(part => parseInt(part.trim().split(/\s+/)[1], 10) || 0);
        const scale = Math.min(3, Math.max(1.6, Math.max(...widths) / image.offsetWidth));
        zoomed = true;
        dialog.classList.add('is-zoomed');
        aim(e);
        image.style.transform = `scale(${scale})`;
        if (secure) return;
        // La version la plus détaillée, chargée à part : si elle n'arrive pas, la photo déjà affichée reste.
        const id = request, sharp = new Image();
        sharp.onload = () => { if (zoomed && id === request) image.sizes = sharp.sizes; };
        sharp.sizes = `${Math.ceil(image.offsetWidth * scale)}px`;
        sharp.srcset = image.srcset;
        sharp.src = image.src;
    }
    image.addEventListener('click', e => { if (lively && mouse.matches && e.detail < 2) zoom(e); });
    stage.addEventListener('mousemove', e => { if (zoomed) aim(e); });
    // Glissé terminé : la photo sort du côté du doigt, la suivante prend sa place.
    function leave(direction, dx) {
        if (!lively || still.matches || image.hidden || !image.animate) { rest(); show(position + direction); return; }
        leaving = true;
        const exit = image.animate([{ transform: `translateX(${dx}px)`, opacity: 1 },
            { transform: `translateX(${-direction * stage.clientWidth}px)`, opacity: .4 }], { duration: 150, easing: 'ease-in' });
        exit.onfinish = exit.oncancel = () => {
            if (!leaving) return;
            leaving = false;
            if (dialog.open) show(position + direction);
        };
    }
    function show(index) {
        rest();
        position = (index + photos.length) % photos.length;
        const link = photos[position];
        const id = ++request;
        counter.textContent = `${position + 1} / ${photos.length}`;
        if (linkable && historyStep) {
            try { history.replaceState(history.state, '', photoAddress()); } catch (_) { /* trop de changements d'un coup */ }
        }
        image.hidden = true;
        // La vignette, déjà là, tient la place de la photo le temps qu'elle arrive en grand.
        const thumbnail = link.querySelector('img');
        const ready = thumbnail.complete && thumbnail.naturalWidth > 0;
        stage.style.background = ready ? `url("${thumbnail.currentSrc || thumbnail.src}") center/contain no-repeat content-box` : '';
        status.textContent = ready ? '' : 'Chargement de la photo…';
        if (print) {
            print.hidden = !link.dataset.printReference;
            if (link.dataset.printReference) print.href = `../regards/tirages.html?photo=${encodeURIComponent(link.dataset.printReference)}#demande`;
            else print.removeAttribute('href');
        }
        image.alt = link.querySelector('img').alt;
        if (announce) announce.textContent = `Photo ${position + 1} sur ${photos.length} : ${image.alt}`;
        image.onload = () => {
            if (id !== request) return;
            image.hidden = false;
            stage.style.background = '';
            status.textContent = '';
            preloadNeighbours();
        };
        image.onerror = () => {
            if (id !== request) return;
            stage.style.background = '';
            status.textContent = 'Cette photo ne peut pas être chargée. Essayez la suivante.';
        };
        if (secure) {
            image.removeAttribute('srcset');
            secure.resolve(link.dataset.viewerSrcset, link.dataset.viewerSrc || link.href, secureWidth()).then(url => {
                if (id === request) image.src = url;
            }, () => {
                if (id === request) image.onerror();
            });
            return;
        }
        image.sizes = viewerSizes(link);
        image.srcset = link.dataset.viewerSrcset || '';
        image.src = link.dataset.viewerSrc || link.href;
    }
    // Chaque photo d'un album public a son adresse (…/co_mhr.html#photo-12) : on peut l'envoyer, elle s'ouvre directement.
    const linkable = lively && !secure;
    const share = document.getElementById('photo-share');
    const pageAddress = location.pathname + location.search;
    const photoAddress = () => `${pageAddress}#photo-${position + 1}`;
    if (linkable && share && (navigator.share || navigator.clipboard)) {
        share.hidden = false;
        let reset = 0;
        const say = text => {
            clearTimeout(reset);
            share.textContent = text;
            if (announce) announce.textContent = text;
            reset = setTimeout(() => { share.textContent = 'Partager'; }, 2500);
        };
        share.addEventListener('click', async () => {
            const url = location.origin + photoAddress();
            // Téléphone : la feuille de partage du système. Ordinateur : le lien est copié.
            if (navigator.share && !mouse.matches) {
                try { await navigator.share({ title: document.title, url }); return; }
                catch (error) { if (error.name === 'AbortError' || !navigator.clipboard) return; }
            }
            try { await navigator.clipboard.writeText(url); say('Lien copié'); }
            catch (_) { say('Lien non copié'); }
        });
    }
    // « here » : l'étape de l'historique existe déjà (rechargement, « avancer », adresse collée) ; ne pas en ajouter une autre.
    function openPhoto(link, here = false) {
        goingBack = false;
        opener = link;
        if (!dialog.open) {
            dialog.showModal();
            document.body.style.overflow = 'hidden';
        }
        try {
            // La page ne revient pas toute seule à la photo de départ : voir la fermeture.
            reopened = Boolean(here);
            if (lively && !here) history.scrollRestoration = 'manual';
            const step = Date.now();
            history[here ? 'replaceState' : 'pushState']({ ...(history.state || {}), lightbox: step }, '', linkable ? `${pageAddress}#photo-${photos.indexOf(link) + 1}` : undefined);
            historyStep = step;
        } catch (_) { historyStep = 0; }
        show(photos.indexOf(link));
        close.focus();
    }
    gallery.addEventListener('click', e => {
        const link = e.target.closest('.photo-link');
        if (!link || e.button !== 0) return;
        e.preventDefault();
        if (e.detail < 2) openPhoto(link);   // le second clic d'un double clic ne rouvre rien
    });
    // Adresse d'une photo reçue d'un ami : la page se place sur la photo et l'ouvre.
    const photoFromAddress = () => photos[Number(/^#photo-(\d+)$/.exec(location.hash)?.[1]) - 1];
    function openFromAddress() {
        const wanted = photoFromAddress();
        if (!linkable || !wanted || dialog.open) return;
        if (history.state?.lightbox) { openPhoto(wanted, true); return; }   // page rechargée, photo ouverte
        try { history.replaceState(history.state, '', pageAddress); } catch (_) { /* l'adresse reste telle quelle */ }
        wanted.scrollIntoView({ block: 'center', behavior: 'instant' });
        openPhoto(wanted);
    }
    if (document.readyState === 'complete') openFromAddress();
    else document.addEventListener('DOMContentLoaded', openFromAddress);
    gallery.addEventListener('auxclick', e => {
        if (e.target.closest('.photo-link')) e.preventDefault();
    });
    close.addEventListener('click', () => dialog.close());
    dialog.querySelector('.lightbox-prev').addEventListener('click', () => show(position - 1));
    dialog.querySelector('.lightbox-next').addEventListener('click', () => show(position + 1));
    dialog.addEventListener('keydown', e => {
        if (e.key === 'Tab') {
            const controls = [...dialog.querySelectorAll('button, a[href]')].filter(control => control.getClientRects().length);
            const first = controls[0];
            const last = controls[controls.length - 1];
            if (e.shiftKey && document.activeElement === first) {
                e.preventDefault();
                last.focus();
            } else if (!e.shiftKey && document.activeElement === last) {
                e.preventDefault();
                first.focus();
            }
        }
        if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !e.altKey && !e.ctrlKey && !e.metaKey) {
            e.preventDefault();
            show(position + (e.key === 'ArrowRight' ? 1 : -1));
        }
    });
    dialog.addEventListener('click', e => { if (e.detail < 2 && (e.target === dialog || e.target === stage)) dialog.close(); });
    dialog.addEventListener('close', () => {
        cancelAnimationFrame(resizeFrame);
        if (dialog.open) return;   // déjà rouverte
        rest();
        document.body.style.overflow = '';
        // Hors mariage : retour sur la dernière photo vue, ramenée à l'écran si besoin.
        const seen = lively ? photos[position] : opener;
        if (lively) showSeen();
        if (seen) seen.focus({ preventScroll: true });
        if (historyStep && history.state?.lightbox === historyStep) {
            historyStep = 0;
            goingBack = true;
            history.back();
        }
        historyStep = 0;
    });
    if (concert) window.addEventListener('resize', () => {
        cancelAnimationFrame(resizeFrame);
        resizeFrame = requestAnimationFrame(() => {
            if (dialog.open) image.sizes = viewerSizes(photos[position]);
        });
    }, { passive: true });
    // Le doigt peut glisser partout, pas seulement sur la photo ; vers le bas, il ferme.
    stage.addEventListener('touchstart', e => {
        if (touch?.axis && e.touches.length > 1) rest();   // deuxième doigt : la photo revient à sa place
        touch = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null;
    }, { passive: true });
    stage.addEventListener('touchmove', e => {
        if (!touch) return;
        // Deux doigts ou photo déjà agrandie : le geste sert à zoomer ou à déplacer, il ne change pas de photo.
        if (e.touches.length > 1 || pinched()) { touch = null; rest(); return; }
        if (!lively || leaving || still.matches) return;
        const dx = e.touches[0].clientX - touch.x, dy = e.touches[0].clientY - touch.y;
        if (!touch.axis && Math.hypot(dx, dy) > 10) touch.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
        if (touch.axis) image.style.transition = 'none';   // la photo colle au doigt
        if (touch.axis === 'x') image.style.transform = `translateX(${dx}px)`;
        else if (touch.axis === 'y' && dy > 0) {
            image.style.transform = `translateY(${dy}px)`;
            image.style.opacity = String(Math.max(.35, 1 - dy / 500));
        }
    }, { passive: true });
    stage.addEventListener('touchend', e => {
        if (!touch || !e.changedTouches.length || leaving) return;
        if (pinched()) { touch = null; rest(); return; }
        const dx = e.changedTouches[0].clientX - touch.x;
        const dy = e.changedTouches[0].clientY - touch.y;
        if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5) leave(dx < 0 ? 1 : -1, dx);
        else if (dy > 90 && dy > Math.abs(dx) * 1.5) dialog.close();
        else if (image.style.transform) {
            rest();
            image.style.transition = 'transform .2s ease-out,opacity .2s';
        }
        touch = null;
    }, { passive: true });
    stage.addEventListener('touchcancel', () => { touch = null; rest(); }, { passive: true });
})();
