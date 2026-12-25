// L'interface : le cartel de la photo devant soi, le plan du musée, la visite guidée, la photo en grand ; et les
// gestes (souris, doigt, clavier).
import { calme } from './visite.js?v=29';
import { telephone } from './musee.js?v=29';

const $ = id => document.getElementById(id);
const IMG = '../../images/optimized/';

export class Interface {
  constructor(visite) {
    this.v = visite; this.plan = visite.plan; this.oeuvres = visite.musee.oeuvres;
    this.guide = null; this.ouverte = null; this.courante = null;
    this.dessinerPlan();
    visite.surSalle = id => this.salle(id);
    visite.surOeuvre = i => this.cartel(i);
    visite.surPose = () => this.point();
    visite.surArrivee = T => { if (this.guide && T.oeuvre != null) this.attendre(); };
    visite.surMarche = () => this.arreterGuide();
    this.boutons(); this.gestes(); this.clavier(); this.loupe();
  }

  // ---------- Salle, cartel ----------
  salle(id) {
    const s = this.plan.salles[id];
    $('room-title').textContent = s.titre;
    document.documentElement.dataset.salle = id;
    document.documentElement.classList.toggle('sombre', !!s.sombre);      // boutons sombres dans les salles sombres
    $('annonce').textContent = `Salle ${s.titre}, ${this.v.parSalle[id].length} photographies`;
    for (const g of $('carte').querySelectorAll('[data-salle]')) g.toggleAttribute('aria-current', g.dataset.salle === id);
    for (const b of $('salles').querySelectorAll('button')) b.toggleAttribute('aria-current', b.dataset.salle === id);
    this.numero();
    if (this.pret) {
      history.replaceState(history.state, '', id === 'hall' ? location.pathname + location.search : '#' + id);
      this.titre(id);
    }
  }
  titre(id) {          // le nom de la salle, un instant, quand on y entre
    const t = $('titre');
    t.textContent = this.plan.salles[id].titre;
    t.classList.add('visible');
    clearTimeout(this.minuteTitre);
    this.minuteTitre = setTimeout(() => t.classList.remove('visible'), 2600);
  }
  numero() {
    const liste = this.v.parSalle[this.v.salle] ?? [], k = liste.indexOf(this.courante);
    $('numero').textContent = k < 0 ? `${liste.length} photos` : `Photo ${k + 1} sur ${liste.length}`;
  }
  cartel(i) {
    const c = $('cartel');
    if (i !== null) this.quittee = i;
    this.courante = i;
    this.numero();
    $('commencer').hidden = i !== null;
    c.classList.toggle('visible', i !== null);
    c.inert = i === null;
    if (i === null) return;
    $('titre').classList.remove('visible');
    if (telephone && this.pret && !this.guide) this.conseillerBalayage(); else this.aider();
    const o = this.oeuvres[i], s = this.plan.salles[o.salle], [titre, detail] = this.legende(o);
    $('cartel-serie').textContent = titre;
    $('cartel-texte').textContent = detail;
    $('cartel-texte').hidden = !detail;
    c.classList.toggle('muet', titre === s.titre && !detail);      // rien de plus que le nom de la salle : sur un téléphone, on ne l'écrit pas deux fois
    $('cartel-description').textContent = o.description;      // pour les lecteurs d'écran : ce que montre la photo
    this.lien($('cartel-album'), s);
  }
  // le cartel : un titre, puis le lieu et la date (data/galerie-cartels.json)
  // le nom de la salle est déjà affiché à côté : on ne le répète que si l'on ne sait rien de la photo
  legende(o) {
    const c = o.cartel ?? {}, salle = this.plan.salles[o.salle].titre, l = [c.titre, c.lieu !== salle && c.lieu, c.date].filter(Boolean), grand = t => t.charAt(0).toUpperCase() + t.slice(1);
    return [grand(l[0] ?? salle), grand(l.slice(1).join(', '))];
  }
  lien(a, s) { a.hidden = !s.lien; if (s.lien) a.href = s.lien; }

  // ---------- Aller quelque part ----------
  fondu(action) {
    const f = $('fondu');
    f.classList.add('plein');
    clearTimeout(this.minuteFondu);
    this.minuteFondu = setTimeout(() => { action(); requestAnimationFrame(() => requestAnimationFrame(() => f.classList.remove('plein'))); }, calme ? 0 : 260);
  }
  allerSalle(id) {
    this.fermerPlan();
    const { x, z, cap, y, oeuvre = null } = this.v.arrivee(id);
    if (calme || this.v.longueurVers(x, z) > 13) this.fondu(() => { this.v.entrer(id); if (this.guide) this.attendre(1800); });
    else this.v.marcher(x, z, { cap, y, oeuvre, seuil: oeuvre === null });
  }
  allerPhoto(i) {
    const p = this.v.devantPhoto(i);
    if (calme || this.v.longueurVers(p.x, p.z) > 15) this.fondu(() => { this.v.placer(p); if (this.guide) this.attendre(); });
    else this.v.marcher(p.x, p.z, p);
  }
  // reculer pour voir la salle, et revenir à la photo que l'on regardait
  voirSalle() {
    const i = this.v.posee ?? this.courante;
    if (i === null || i === undefined) return;
    this.arreterGuide(); this.aider();
    const p = this.v.recul(i);
    if (calme) this.v.poser(p.x, p.z, p.cap, 0, p.y, true); else this.v.marcher(p.x, p.z, { ...p, seuil: true, reculer: true });
  }
  voirPhotos() { this.aider(); this.allerPhoto(this.derniereIci() ?? this.v.parSalle[this.v.salle][0]); }
  derniereIci() { return this.quittee !== undefined && this.oeuvres[this.quittee].salle === this.v.salle ? this.quittee : null; }
  voisine(sens) {
    const { ordre, parSalle, salle } = this.v, ici = this.v.trajet?.oeuvre ?? this.courante ?? this.derniereIci();
    if (ici === null || ici === undefined) { const l = parSalle[salle]; return sens > 0 ? l[0] : l.at(-1); }
    return ordre[(ordre.indexOf(ici) + sens + ordre.length) % ordre.length];
  }
  suivante(sens) { this.aider(); this.allerPhoto(this.voisine(sens)); }

  // ---------- Visite guidée ----------
  demarrerGuide() {
    this.guide = { minute: null };
    $('guide').setAttribute('aria-pressed', 'true');
    $('guide').querySelector('span').textContent = 'Arrêter';
    this.fermerPlan(); this.aider();
    if (this.courante !== null && !this.v.trajet) this.attendre(1500); else this.allerPhoto(this.voisine(1));
  }
  attendre(ms) {
    clearTimeout(this.guide.minute);
        this.guide.minute = setTimeout(() => { if (this.guide) this.allerPhoto(this.voisine(1)); }, ms ?? 6000);
  }
  arreterGuide() {
    if (!this.guide) return;
    clearTimeout(this.guide.minute);
    this.guide = null;
    $('guide').setAttribute('aria-pressed', 'false');
    $('guide').querySelector('span').textContent = 'Visite guidée';
  }

  // ---------- Plan du musée ----------
  dessinerPlan() {
    const svg = $('carte'), k = 10, pts = c => c.map(p => p.map(v => (v * k).toFixed(1)).join(',')).join(' ');
    let html = '', portes = '';
    for (const p of this.plan.passages) {      // l'ouverture seule, dans l'épaisseur du mur
      const [x0, x1, z0, z1] = p.rect, [a, b] = p.points[0][0] !== p.points[1][0] ? [0.64, 0] : [0, 0.64];
      portes += `<rect class="passage" x="${(x0 + a) * k}" y="${(z0 + b) * k}" width="${(x1 - x0 - 2 * a) * k}" height="${(z1 - z0 - 2 * b) * k}"/>`;
    }
    this.plan.visite.forEach((id, i) => {
      const s = this.plan.salles[id], xs = s.contour.map(p => p[0]), zs = s.contour.map(p => p[1]);
      const x = (Math.min(...xs) + Math.max(...xs)) / 2 * k, y = (Math.min(...zs) + Math.max(...zs)) / 2 * k;
      html += `<g data-salle="${id}"><polygon points="${pts(s.contour)}" fill="${s.teinte}"/><text x="${x}" y="${y + 7}">${i + 1}</text></g>`;
    });
    svg.innerHTML = html + portes + '<g id="moi"><path d="M0 0 L-17 -34 A38 38 0 0 1 17 -34 Z"/><circle r="6"/></g>';
    svg.addEventListener('click', e => { const g = e.target.closest('[data-salle]'); if (g) { this.arreterGuide(); this.allerSalle(g.dataset.salle); } });
    $('salles').innerHTML = this.plan.visite.map((id, i) => `<li><button type="button" data-salle="${id}"><i>${i + 1}</i>${this.plan.salles[id].titre}<span>${this.plan.oeuvres.filter(o => o.salle === id).length} photos</span></button></li>`).join('');
    $('salles').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { this.arreterGuide(); this.allerSalle(b.dataset.salle); this.v.canvas.focus(); } });
  }
  point() {
    if ($('plan').hidden) return;
    const { pos, cap } = this.v.pose;
    $('moi').setAttribute('transform', `translate(${(pos.x * 10).toFixed(1)} ${(pos.z * 10).toFixed(1)}) rotate(${(-cap * 180 / Math.PI).toFixed(1)})`);
  }
  ouvrirPlan() { $('plan').hidden = false; $('rooms').setAttribute('aria-expanded', 'true'); this.point(); this.aider(); }
  fermerPlan() { $('plan').hidden = true; $('rooms').setAttribute('aria-expanded', 'false'); }

  // la consigne : un geste à la fois, au moment où il sert
  conseiller(texte, ms) {
    clearTimeout(this.minuteConseil);
    $('hint').textContent = texte;
    $('hint').classList.remove('gone');
    this.minuteConseil = setTimeout(() => this.aider(), ms);
  }
  conseillerBalayage() {
    if (this.balayage) return this.balayage === 'su' && this.aider();
    this.balayage = 'dit';
    this.conseiller('Balayez pour changer de photo, touchez-la pour l’agrandir', 8000);
  }
  accueillir() {
    if (!telephone) this.conseiller('Glissez pour regarder, cliquez sur le sol ou une photo pour avancer', 20000);
    else if (this.courante !== null) this.conseillerBalayage();
    else this.conseiller('Touchez une photo pour vous en approcher', 20000);
  }
  aider(geste) {
    if (geste && !telephone && !this.regarde) { this.regarde = true; $('hint').textContent = 'Cliquez sur une photo pour vous en approcher'; return; }
    if (!geste) $('hint').classList.add('gone');
  }

  boutons() {
    $('prev').onclick = () => { this.arreterGuide(); this.suivante(-1); };
    $('next').onclick = () => { this.arreterGuide(); this.suivante(1); };
    $('rooms').onclick = () => $('plan').hidden ? this.ouvrirPlan() : this.fermerPlan();
    $('lieu').onclick = $('rooms').onclick;
    $('plan-fermer').onclick = () => { this.fermerPlan(); $('rooms').focus(); };
    $('guide').onclick = () => this.guide ? this.arreterGuide() : this.demarrerGuide();
    $('cartel-voir').onclick = () => this.ouvrir(this.courante);
    $('cartel-salle').onclick = () => this.voirSalle();
    $('commencer').onclick = () => this.voirPhotos();
    addEventListener('hashchange', () => { const id = location.hash.slice(1); if (this.plan.salles[id] && id !== this.v.salle) this.allerSalle(id); });
    addEventListener('contextmenu', e => { if (e.target.closest('canvas, #viewer')) e.preventDefault(); });
    addEventListener('dragstart', e => e.preventDefault());
  }

  // ---------- Souris et doigt ----------
  gestes() {
    const c = this.v.canvas, doigts = new Map();
    let prise = null, survol = 0, ecart = 0;
    const distance = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    const sensible = () => (this.v.camera.fov * Math.PI / 180) / innerHeight * (telephone ? 1.25 : 1.1);
    c.addEventListener('pointerdown', e => {
      if (e.button > 0) return;
      c.setPointerCapture(e.pointerId);
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      prise = doigts.size === 1 ? { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: performance.now(), glisse: false, vx: 0, tx: performance.now(),
        posee: e.pointerType !== 'mouse' && this.v.posee !== null } : null;      // au doigt, devant une photo : balayer change de photo
      if (doigts.size === 2) { ecart = distance(); this.v.pencher(0); }
      if (!$('plan').hidden) { this.fermerPlan(); prise && (prise.perdu = true); }
    });
    c.addEventListener('pointermove', e => {
      if (!doigts.has(e.pointerId)) {        // souris qui survole : repère au sol, main sur les photos
        if (e.pointerType === 'mouse' && performance.now() - survol > 30) {
          survol = performance.now();
          const q = this.v.trajet ? null : this.v.viser(e.clientX, e.clientY);
          c.classList.toggle('pointe', !!q && q.genre !== 'sol');
          this.v.montrerRepere(q?.genre === 'sol' ? q : null);
        }
        return;
      }
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      if (doigts.size === 2 && this.ouverte === null && this.courante !== null && distance() > ecart * 1.15 + 10) return this.ouvrir(this.courante);      // écarter deux doigts agrandit la photo
      if (!prise) return;
      if (!prise.glisse && Math.hypot(e.clientX - prise.x0, e.clientY - prise.y0) > (e.pointerType === 'mouse' ? 4 : 12)) {
        prise.glisse = true; prise.x = e.clientX; prise.y = e.clientY;
        c.classList.add('glisse'); this.v.montrerRepere(null); this.arreterGuide(); this.aider('regarder');
      }
      if (!prise.glisse) return;
      const s = sensible(), t = performance.now(), dx = e.clientX - prise.x;
      if (prise.posee) this.v.pencher((e.clientX - prise.x0) * s * 0.7);
      else this.v.regarder(dx * s * (telephone ? 1.3 : 1), (e.clientY - prise.y) * s * (telephone ? 0.6 : 1));
      prise.vx = prise.vx * 0.4 + dx / Math.max(4, t - prise.tx) * 0.6; prise.tx = t;
      prise.x = e.clientX; prise.y = e.clientY;
    });
    const fin = e => {
      doigts.delete(e.pointerId);
      c.classList.remove('glisse');
      const p = prise;
      prise = null;
      if (!p || p.perdu) return;
      const doigt = e.pointerType !== 'mouse';
      if (p.glisse) {
        const dx = e.clientX - p.x0, dy = e.clientY - p.y0;
        if (p.posee) {
          if (e.type === 'pointerup' && Math.abs(dx) > 36 && Math.abs(dx) > Math.abs(dy)) { this.balayage = 'su'; this.suivante(dx < 0 ? 1 : -1); }
          else this.v.pencher(0);
        } else if (telephone) {      // le regard finit sur son élan, et se remet droit s'il ne visait ni le plafond ni le sol
          const elan = performance.now() - p.tx < 60 ? Math.max(-0.9, Math.min(0.9, p.vx * sensible() * 200)) : 0, t = this.v.vise.tangage;
          this.v.regarder(elan, Math.abs(t) < 0.28 ? -t : 0);
        }
        return;
      }
      if (e.type !== 'pointerup' || performance.now() - p.t > (doigt ? 900 : 600)) return;
      const q = doigt ? this.v.viserDoigt(e.clientX, e.clientY) : this.v.viser(e.clientX, e.clientY);
      if (p.posee && !(q && q.genre !== 'sol')) return this.voirSalle();      // toucher à côté de la photo : on recule
      if (!q) return;
      this.arreterGuide(); this.aider(); this.v.montrerRepere(null);
      if (q.genre === 'oeuvre') { if (q.index === this.courante && !this.v.trajet) this.ouvrir(q.index); else this.allerPhoto(q.index); }
      else if (q.genre === 'salle') this.allerSalle(q.id);
      else if (calme) this.v.poser(q.x, q.z, this.v.pose.cap, this.v.pose.tangage);
      else { this.v.marcher(q.x, q.z); if (telephone) this.v.vise.tangage = 0; }
    };
    c.addEventListener('pointerup', fin);
    c.addEventListener('pointercancel', fin);
    c.addEventListener('pointerleave', () => this.v.montrerRepere(null));
    c.addEventListener('wheel', e => {
      e.preventDefault();
      if (e.ctrlKey) return;
      this.arreterGuide(); this.aider();
      this.v.envie.molette = Math.max(-4.5, Math.min(4.5, this.v.envie.molette - e.deltaY * (e.deltaMode ? 0.5 : 0.014)));
    }, { passive: false });
  }

  // ---------- Clavier ----------
  clavier() {
    const touches = new Set(), a = (...l) => l.some(k => touches.has(k)) ? 1 : 0;
    const suivre = () => Object.assign(this.v.envie, { avant: a('KeyW', 'ArrowUp') - a('KeyS', 'ArrowDown'), cote: a('KeyD') - a('KeyA'), tour: a('ArrowRight') - a('ArrowLeft'), vite: !!a('ShiftLeft', 'ShiftRight') });
    addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (this.ouverte !== null) {
        if (e.code === 'Escape') this.fermer();
        else if (e.code === 'ArrowLeft') this.glisser(-1);
        else if (e.code === 'ArrowRight') this.glisser(1);
        return;
      }
      if (e.code === 'Escape') { this.fermerPlan(); this.arreterGuide(); return; }
      if (/^(Key[WASD]|Arrow\w+|Shift\w+)$/.test(e.code)) {
        if (e.code.startsWith('Arrow')) e.preventDefault();
        touches.add(e.code); suivre(); this.aider();
        if (!e.code.startsWith('Shift')) this.arreterGuide();
      } else if (e.code === 'PageDown' || e.code === 'PageUp') { e.preventDefault(); this.arreterGuide(); this.suivante(e.code === 'PageDown' ? 1 : -1); }
      else if (e.code === 'Enter' && document.activeElement === this.v.canvas && this.courante !== null) this.ouvrir(this.courante);
    });
    addEventListener('keyup', e => { touches.delete(e.code); suivre(); });
    addEventListener('blur', () => { touches.clear(); suivre(); });
  }

  // ---------- La photo en grand ----------
  ouvrir(i) {
    if (i === null || i === undefined) return;
    if (this.ouverte === null) { history.pushState({ photo: true }, ''); this.retourA = document.activeElement; }
    this.arreterGuide();
    const v = $('viewer'), o = this.oeuvres[i], s = this.plan.salles[o.salle], liste = this.v.parSalle[o.salle], img = $('viewer-img');
    this.ouverte = i;
    const [titre, detail] = this.legende(o);
    $('viewer-title').textContent = titre;
    $('viewer-texte').textContent = detail;
    $('viewer-numero').textContent = `${liste.indexOf(i) + 1} / ${liste.length}`;
    this.lien($('viewer-album'), s);
    this.zoomer(1);
    // d'abord l'image déjà chargée dans la salle, puis la grande
    const grand = o.tailles.at(-1);
    img.classList.remove('nette');
    img.alt = o.description || `Photographie de la série ${s.titre}`;
    img.width = Math.round(o.w * 1000); img.height = Math.round(o.h * 1000);
    img.sizes = `min(100vw, ${Math.round(o.w / o.h * 100)}vh)`;
    img.style.backgroundImage = `url(${IMG}${o.photo}-${o.largeur || o.tailles[0]}.webp)`;
    img.srcset = o.tailles.map(t => `${IMG}${o.photo}-${t}.webp ${t}w`).join(', ');
    img.src = `${IMG}${o.photo}-${o.tailles.find(t => t >= 1600) ?? grand}.webp`;
    if (v.hidden) { v.hidden = false; v.offsetWidth; v.classList.add('open'); $('ui').inert = true; $('viewer-close').focus({ preventScroll: true }); this.v.actif = false; }
  }
  glisser(sens) {
    const l = this.v.parSalle[this.oeuvres[this.ouverte].salle];
    this.ouvrir(l[(l.indexOf(this.ouverte) + sens + l.length) % l.length]);
  }
  fermer(parRetour) {
    if (this.ouverte === null) return;
    const i = this.ouverte, v = $('viewer');
    this.ouverte = null;
    v.classList.remove('open');
    $('ui').inert = false;
    this.v.actif = true;
    if (i !== this.courante) { this.v.placer(this.v.devantPhoto(i)); }     // on se retrouve devant la dernière photo vue
    this.v.salir();
    setTimeout(() => { if (this.ouverte === null) v.hidden = true; }, parRetour || calme ? 0 : 300);
    (this.retourA?.isConnected ? this.retourA : this.v.canvas).focus({ preventScroll: true });
    if (!parRetour) history.back();
  }
  zoomer(k, x = innerWidth / 2, y = innerHeight / 2) {
    const z = this.zoom ??= { k: 1, x: 0, y: 0 }, img = $('viewer-img');
    k = Math.min(5, Math.max(1, k));
    if (k === 1) Object.assign(z, { k, x: 0, y: 0 });
    else {
      const r = img.parentElement.getBoundingClientRect(), cx = x - r.left - r.width / 2, cy = y - r.top - r.height / 2;
      z.x = cx - (cx - z.x) * k / z.k; z.y = cy - (cy - z.y) * k / z.k; z.k = k;
      const mx = img.clientWidth * (k - 1) / 2, my = img.clientHeight * (k - 1) / 2;
      z.x = Math.max(-mx, Math.min(mx, z.x)); z.y = Math.max(-my, Math.min(my, z.y));
    }
    img.style.transform = k === 1 ? '' : `translate(${z.x}px, ${z.y}px) scale(${z.k})`;
    $('viewer').classList.toggle('zoom', k > 1);
    if (k > 1) img.sizes = `${Math.round(img.clientWidth * k)}px`;
  }
  loupe() {
    const v = $('viewer'), cadre = v.querySelector('figure'), img = $('viewer-img'), doigts = new Map();
    let prise = null, ecart = 0;
    img.addEventListener('load', () => img.classList.add('nette'));
    $('viewer-close').onclick = () => this.fermer();
    $('viewer-prev').onclick = () => this.glisser(-1);
    $('viewer-next').onclick = () => this.glisser(1);
    addEventListener('popstate', () => { if (this.ouverte !== null) this.fermer(true); });
    // le clavier reste dans la fenêtre ouverte
    v.addEventListener('keydown', e => {
      if (e.key !== 'Tab') return;
      const l = [...v.querySelectorAll('button, a[href]')].filter(b => !b.hidden), i = l.indexOf(document.activeElement);
      e.preventDefault();
      l[(i + (e.shiftKey ? -1 : 1) + l.length) % l.length].focus();
    });
    const distance = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    cadre.addEventListener('pointerdown', e => {
      if (e.button > 0) return;
      cadre.setPointerCapture(e.pointerId);
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      if (doigts.size === 2) { ecart = distance(); if (prise) prise.bouge = true; } else prise = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, bouge: false, sur: e.target === img };
    });
    cadre.addEventListener('pointermove', e => {
      if (!doigts.has(e.pointerId)) return;
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      if (doigts.size === 2) {
        const d = distance(), [a, b] = [...doigts.values()];
        this.zoomer(this.zoom.k * d / ecart, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        ecart = d;
      } else if (prise) {
        if (Math.hypot(e.clientX - prise.x0, e.clientY - prise.y0) > 6) prise.bouge = true;
        if (this.zoom.k > 1) { this.zoom.x += e.clientX - prise.x; this.zoom.y += e.clientY - prise.y; this.zoomer(this.zoom.k); }
        prise.x = e.clientX; prise.y = e.clientY;
      }
    });
    const fin = e => {
      const seul = doigts.size === 1;
      doigts.delete(e.pointerId);
      const p = prise;
      if (!seul || !p) return;
      prise = null;
      if (e.type !== 'pointerup') return;
      const dx = e.clientX - p.x0, dy = e.clientY - p.y0;
      if (p.bouge && this.zoom.k === 1 && e.pointerType !== 'mouse' && dy > 70 && dy > Math.abs(dx) * 1.4) return this.fermer();      // tirer vers le bas referme
      if (p.bouge) { if (this.zoom.k === 1 && Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(e.clientY - p.y0) * 1.4) this.glisser(dx < 0 ? 1 : -1); return; }
      if (!p.sur) this.fermer();
      else this.zoomer(this.zoom.k > 1 ? 1 : 2.4, e.clientX, e.clientY);
    };
    cadre.addEventListener('pointerup', fin);
    cadre.addEventListener('pointercancel', fin);
    cadre.addEventListener('wheel', e => { e.preventDefault(); this.zoomer(this.zoom.k * Math.exp(-e.deltaY * 0.0016), e.clientX, e.clientY); }, { passive: false });
  }
}
