// L'interface : la légende de ce que l'on a devant soi, le plan, la visite guidée, la photo en grand ; les gestes
// (souris, doigt, clavier) ; et le bouton « retour » du navigateur, qui recule d'un pas : photo, salle, cloître.
import { calme } from './visite.js?v=30';
import { telephone } from './musee.js?v=30';
import { Achat } from './achat.js?v=30';

const $ = id => document.getElementById(id);
const IMG = '../../images/optimized/';
const majuscule = t => t.charAt(0).toUpperCase() + t.slice(1);
// à quelle profondeur on est : cloître, salle, photo, puis photo en grand ou tirage chez soi
const rang = e => e.vue ? 3 : e.photo != null ? 2 : e.salle === 'hall' || e.salle === 'porche' ? 0 : 1;

export class Interface {
  constructor(visite) {
    Object.assign(this, { v: visite, plan: visite.plan, oeuvres: visite.musee.oeuvres, guide: null, ouverte: null, courante: null, quittee: null, pile: [0], etat: { salle: 'hall', photo: null } });
    this.achat = new Achat(this);
    this.dessinerPlan();
    visite.surSalle = id => this.salle(id);
    visite.surOeuvre = i => { this.cartel(i); this.eveil?.(); };
    visite.surPose = () => this.point();
    visite.surArrivee = T => { this.eveil?.(); this.consigne?.(); this.consigne = null; if (this.guide) this.attendre(T.oeuvre != null ? 6500 : 3200); };
    visite.surMarche = () => { this.arreterGuide(); this.aider(); this.aPied = true; };
    this.boutons(); this.gestes(); this.clavier(); this.loupe();
  }

  // ---------- Où l'on est, dans l'adresse et dans l'historique ----------
  lire(hash = location.hash) {      // #garde : une salle ; #garde-3 : sa troisième photo ; #tirage-garde_3 : cette photo, au mur du salon
    const i = this.oeuvres.findIndex(o => o.id === /^#?tirage-([a-z]+_\d+)$/.exec(hash)?.[1]);
    if (i >= 0) return { salle: this.oeuvres[i].salle, photo: i, achat: this.oeuvres[i].vente.length > 0 };
    const [, salle, n] = /^#?([a-z]+)(?:-(\d+))?$/.exec(hash) ?? [];
    return this.plan.salles[salle] ? { salle, photo: this.v.parSalle[salle]?.[n - 1] ?? null } : null;
  }
  adresse({ salle, photo }) {
    if (photo != null) return `#${this.oeuvres[photo].salle}-${this.v.parSalle[this.oeuvres[photo].salle].indexOf(photo) + 1}`;
    return rang({ salle }) ? '#' + salle : location.pathname + location.search;
  }
  noter(etat) {
    this.etat = etat; this.aPied = false;
    this.nommerRetour();
    if (!this.pret || this.enRetour) return;      // l'historique est déjà en train de reculer : on écrira en arrivant
    const p = this.pile, r = rang(etat);
    let k = 0;
    while (p.length - k > 1 && p[p.length - 1 - k] > r) k++;
    if (k) { this.enRetour = true; p.length -= k; history.go(-k); } else this.ecrire();
  }
  ecrire() {
    const p = this.pile, r = rang(this.etat), plus = r > p.at(-1);
    if (plus) p.push(r); else p[p.length - 1] = r;
    history[plus ? 'pushState' : 'replaceState']({ etat: this.etat, pile: [...p] }, '', this.adresse(this.etat));
  }
  ecouterRetour() {
    addEventListener('popstate', e => {
      if (this.enRetour) { this.enRetour = false; return this.ecrire(); }
      const etat = e.state?.etat ?? this.lire() ?? { salle: 'hall', photo: null }, avant = this.etat;
      this.pile = e.state?.pile ?? [...this.pile, rang(etat)];
      this.etat = etat; this.aPied = false;
      this.nommerRetour(); this.arreterGuide(); this.fermerPlan();
      if (etat.vue !== 'grand') this.cacherLoupe();
      if (etat.vue !== 'achat') this.achat.cacher();
      if (etat.vue === 'grand') this.montrerLoupe(etat.photo);
      else if (etat.vue === 'achat') this.achat.montrer(etat.photo);
      else if (etat.photo != null) { if (this.v.posee !== etat.photo) this.versPhoto(etat.photo); }
      else if (avant.photo != null && avant.salle === etat.salle) this.versRecul(avant.photo);
      else this.versSalle(etat.salle);
    });
  }
  // en haut à gauche : toujours un pas en arrière
  nommerRetour() {
    const { salle, photo, vue } = this.etat;
    $('retour-texte').textContent = vue === 'achat' ? 'Revenir à la photo' : photo != null ? this.plan.salles[salle].titre : rang(this.etat) ? 'Cloître' : 'Retour au site';
  }
  reculer() {
    this.arreterGuide(); this.fermerPlan(); this.aider();
    const { salle, photo, vue } = this.etat;
    if (vue === 'achat') this.achat.fermer();
    else if (photo != null) this.voirSalle();
    else if (rang(this.etat)) this.allerSalle('hall');
    else location.href = '../index.html';
  }

  // ---------- Salle, légende ----------
  salle(id) {
    const n = this.v.parSalle[id]?.length;
    $('annonce').textContent = n ? `${this.plan.salles[id].titre}, ${n} photographies` : this.plan.salles[id].titre;
    for (const b of $('carte').querySelectorAll('button')) b.toggleAttribute('aria-current', b.dataset.salle === id);
    if (this.aPied && this.pret) { this.noter({ salle: id, photo: null }); this.aPied = true; }
    if (this.courante === null) this.cartel(null);
    this.surLieu?.(id);
  }
  legende(o) {      // un titre ; puis le lieu et la date, s'ils disent autre chose que le nom de la salle
    const c = o.cartel ?? {}, salle = this.plan.salles[o.salle].titre, l = [c.titre, c.lieu !== salle && c.lieu, c.date].filter(Boolean);
    return [majuscule(l[0] ?? salle), majuscule(l.slice(1).join(', '))];
  }
  place(i) { const l = this.v.parSalle[this.oeuvres[i].salle]; return `${l.indexOf(i) + 1}\u00a0sur\u00a0${l.length}`; }
  // quand une partie des photos seulement est en vente, on dit lesquelles ne le sont pas
  refus(o) { this.enVente ??= this.oeuvres.some(q => q.vente.length); return this.enVente && !o.vente.length ? 'Pas en vente' : ''; }
  cartel(i) {
    const devant = i !== null, o = devant ? this.oeuvres[i] : null, id = o?.salle ?? this.v.salle, s = this.plan.salles[id], n = this.v.parSalle[id]?.length ?? 0;
    if (devant) this.quittee = i;
    this.courante = i;
    $('cartel').classList.toggle('salle', !devant);
    const [titre, detail] = devant ? this.legende(o) : [s.titre, [s.phrase, n && `${n}\u00a0photographies`].filter(Boolean).join(' ')];
    $('cartel-titre').textContent = titre;
    $('cartel-texte').textContent = devant ? [detail, `Photo\u00a0${this.place(i)}`, this.refus(o)].filter(Boolean).join(' · ') : detail;
    $('cartel-description').textContent = o?.description ?? '';
    this.lien($('cartel-album'), devant ? {} : s);
    $('acheter').hidden = !(devant ? o.vente.length : id === 'salon');
    $('acheter').firstChild.data = devant ? 'Acheter' : 'Choisir';
    $('voir').textContent = devant ? 'Voir en grand' : 'Voir les photos';
    for (const l of $('carte').querySelectorAll('.photo')) l.classList.toggle('ici', +l.dataset.photo === i);
    if (devant && this.pret && !this.guide && telephone) this.conseillerBalayage();
  }
  lien(a, s) { a.hidden = !s.lien; if (s.lien) { a.href = s.lien; a.textContent = 'Toute la série sur le site'; } }

  // ---------- Se déplacer (sans rien écrire dans l'historique) ----------
  fondu(action) {
    const f = $('fondu');
    f.classList.add('plein');
    clearTimeout(this.minuteFondu);
    this.minuteFondu = setTimeout(async () => { await action(); requestAnimationFrame(() => requestAnimationFrame(() => f.classList.remove('plein'))); }, calme ? 0 : 280);
  }
  versSalle(id) {
    const a = this.v.arrivee(id, this.v.salle);
    if (calme || this.v.salle === 'salon' || this.v.longueurVers(a.x, a.z) > 19) this.fondu(async () => { await this.v.musee.batir(id).catch(() => {}); this.v.entrer(id, a); if (this.guide) this.attendre(3200); });
    else this.v.marcher(a.x, a.z, { ...a, seuil: true, lent: this.guide ? 1.25 : 1 });
  }
  versPhoto(i) {
    const p = this.v.devantPhoto(i);
    if (calme || this.v.salle === 'salon' || this.v.longueurVers(p.x, p.z) > 22) this.fondu(async () => { await this.v.musee.batir(this.oeuvres[i].salle).catch(() => {}); this.v.placer(p); if (this.guide) this.attendre(6500); });
    else this.v.marcher(p.x, p.z, { ...p, lent: this.guide ? 1.3 : 1 });
  }
  versRecul(i) {
    const p = this.v.recul(i);
    if (calme) this.v.poser(p.x, p.z, p.cap, p.tangage, p.y, true); else this.v.marcher(p.x, p.z, { ...p, seuil: true });
  }
  // … et en l'écrivant
  allerSalle(id) { this.fermerPlan(); this.aider(); this.noter({ salle: id, photo: null }); this.versSalle(id); }
  allerPhoto(i) { this.fermerPlan(); this.noter({ salle: this.oeuvres[i].salle, photo: i }); this.versPhoto(i); }
  voirSalle() {      // reculer jusqu'à la belle vue de la salle
    const i = this.v.posee ?? this.etat.photo ?? this.courante;
    if (i === null || i === undefined) return;
    this.arreterGuide(); this.aider();
    this.noter({ salle: this.oeuvres[i].salle, photo: null });
    if (this.oeuvres[i].salle === this.v.salle) this.versRecul(i); else this.versSalle(this.oeuvres[i].salle);
  }
  voisine(sens) {
    const { ordre, parSalle, salle } = this.v, ici = this.v.trajet?.oeuvre ?? this.courante ?? (this.quittee !== null && this.oeuvres[this.quittee].salle === salle ? this.quittee : null);
    if (ici === null) { const l = parSalle[salle] ?? parSalle.hall; return sens > 0 ? l[0] : l.at(-1); }
    return ordre[(ordre.indexOf(ici) + sens + ordre.length) % ordre.length];
  }
  suivante(sens) { this.aider(); this.allerPhoto(this.voisine(sens)); }
  voirPhotos() { this.aider(); const l = this.v.parSalle[this.v.salle] ?? this.v.parSalle.hall; this.allerPhoto(this.quittee !== null && l.includes(this.quittee) ? this.quittee : l[0]); }

  // ---------- Visite guidée : une salle, ses photos, la salle suivante ----------
  demarrerGuide() {
    this.fermerPlan(); this.aider();
    this.guide = { minute: null };
    document.body.classList.add('guidee');
    $('guide').setAttribute('aria-pressed', 'true');
    $('guide').firstElementChild.textContent = 'Arrêter la visite guidée';
    this.conseiller(telephone ? 'Environ dix minutes. Touchez l’image pour vous arrêter.' : 'Environ dix minutes. Un clic dans l’image, et vous reprenez la main.', 7000);
    if (this.courante !== null && !this.v.trajet) this.attendre(1500); else if (!this.v.trajet) this.etape();
  }
  etape() {
    const { ordre } = this.v, ici = this.courante ?? null;
    if (ici === null) return this.allerPhoto(this.voisine(1));
    const suite = ordre[(ordre.indexOf(ici) + 1) % ordre.length];
    if (this.oeuvres[suite].salle === 'hall' && this.oeuvres[ici].salle !== 'hall') return this.finir();
    if (this.oeuvres[suite].salle !== this.oeuvres[ici].salle) { this.quittee = null; this.allerSalle(this.oeuvres[suite].salle); } else this.allerPhoto(suite);
  }
  finir() {      // la visite s'achève dans le cloître, à la nuit tombée, devant les bougies
    this.arreterGuide();
    this.quittee = null;
    this.heure(1);
    this.allerSalle('hall');
    this.consigne = () => this.conseiller('La visite s’achève ici, à la nuit tombée.', 9000);
  }
  attendre(ms) { clearTimeout(this.guide.minute); this.guide.minute = setTimeout(() => { if (this.guide) this.etape(); }, ms); }
  arreterGuide() {
    if (!this.guide) return;
    clearTimeout(this.guide.minute);
    this.guide = null;
    document.body.classList.remove('guidee');
    $('guide').setAttribute('aria-pressed', 'false');
    $('guide').firstElementChild.textContent = 'Visite guidée';
  }

  // ---------- Plan ----------
  dessinerPlan() {
    const k = 10, svg = $('carte').firstElementChild, { salles, passages, eau } = this.plan, r = v => (v * k).toFixed(1), pts = c => c.map(p => p.map(r).join()).join(' ');
    const [vx, vy, vw, vh] = svg.getAttribute('viewBox').split(' ').map(Number), pc = (v, t) => (v / t * 100).toFixed(2) + '%';
    let html = `<rect class="galerie" x="-106" y="-106" width="212" height="212" fill="${salles.hall.teinte}"/><rect x="-60" y="-60" width="120" height="120" fill="#b9c7a4" stroke="#15120f" stroke-width="1.6"/><rect x="${r(-eau.demi)}" y="${r(-eau.demi)}" width="${r(eau.demi * 2)}" height="${r(eau.demi * 2)}" fill="#7f9aa0"/><circle cx="${r(eau.arbre[0])}" cy="${r(eau.arbre[1])}" r="13" fill="#66794f"/>`;
    for (const id of ['porche', 'salon', ...this.plan.visite.slice(1)]) html += `<polygon points="${pts(salles[id].zones[0])}" fill="${salles[id].teinte}"/>`;
    for (const { salles: [a, b], axe, rect: [x0, x1, z0, z1] } of passages) if (a !== b) {
      const m = axe === 'x' ? [(x0 + x1) / 2 - 0.5, z0 + 0.1, 1, z1 - z0 - 0.2] : [x0 + 0.1, (z0 + z1) / 2 - 0.5, x1 - x0 - 0.2, 1];
      html += `<rect x="${r(m[0])}" y="${r(m[1])}" width="${r(m[2])}" height="${r(m[3])}" fill="#efe7d8"/>`;
    }
    for (const o of this.oeuvres) { const d = o.cadre[0] / 2, c = o.c.clone().addScaledVector(o.n, 0.25); html += `<path class="photo" data-photo="${o.index}" d="M${r(c.x - o.droite.x * d)} ${r(c.z - o.droite.z * d)}L${r(c.x + o.droite.x * d)} ${r(c.z + o.droite.z * d)}"/>`; }
    svg.innerHTML = html + '<g id="moi"><path d="M0 0 L-24 -46 A52 52 0 0 1 24 -46 Z"/><circle r="8"/></g>';
    for (const id of [...this.plan.visite, 'porche', 'salon']) {
      const p = id === 'hall' ? [[-10.6, -10.6], [10.6, 10.6]] : id === 'porche' ? [[-9.8, 11.2], [2.2, 16]] : salles[id].zones.flat(), xs = p.map(q => q[0] * k), zs = p.map(q => q[1] * k), b = document.createElement('button');
      Object.assign(b, { type: 'button', textContent: salles[id].titre, className: (salles[id].sombre ? 'sombre' : '') + (salles[id].annexe ? ' petit' : '') + (id === 'hall' ? ' cour' : id === 'porche' ? ' seuil' : '') });
      b.dataset.salle = id;
      Object.assign(b.style, { left: pc(Math.min(...xs) - vx, vw), top: pc(Math.min(...zs) - vy, vh), width: pc(Math.max(...xs) - Math.min(...xs), vw), height: pc(Math.max(...zs) - Math.min(...zs), vh) });
      b.onclick = () => { this.arreterGuide(); if (id === 'salon') { this.fermerPlan(); this.achat.ouvrir(this.achat.parDefaut()); } else this.allerSalle(id); this.v.canvas.focus({ preventScroll: true }); };
      $('carte').append(b);
    }
  }
  point() {
    if ($('plan').hidden) return;
    const { pos, cap } = this.v.pose;
    $('moi').setAttribute('transform', `translate(${(pos.x * 10).toFixed(1)} ${(pos.z * 10).toFixed(1)}) rotate(${(-cap * 180 / Math.PI).toFixed(1)})`);
  }
  ouvrirPlan() { $('plan').hidden = false; $('rooms').setAttribute('aria-expanded', 'true'); this.point(); this.aider(); }
  fermerPlan() { $('plan').hidden = true; $('rooms').setAttribute('aria-expanded', 'false'); }

  // ---------- Une consigne, au moment où elle sert ----------
  conseiller(texte, ms) {
    clearTimeout(this.minuteConseil);
    $('hint').textContent = texte;
    $('hint').classList.remove('gone');
    this.minuteConseil = setTimeout(() => this.aider(), ms);
  }
  conseillerBalayage() {
    if (this.balayage) return;
    this.balayage = true;
    this.conseiller('Balayez pour changer de photo, touchez-la pour l’agrandir', 7000);
  }
  aider() { this.consigne = null; $('hint').classList.add('gone'); }

  // l'écran se vide quand on ne touche plus à rien : il ne reste que la galerie. Le compte repart en arrivant devant une
  // photo, pour laisser lire son titre, et attend qu'une consigne affichée ait fini son temps
  reposer() {
    if (!matchMedia('(hover: hover)').matches) return;
    const ui = $('ui');
    this.eveil = () => {
      ui.classList.remove('repos');
      clearTimeout(this.sommeil);
      this.sommeil = setTimeout(() => {
        if (!$('hint').classList.contains('gone')) this.eveil();
        else if (!ui.querySelector(':focus-visible') && $('plan').hidden && !this.guide) ui.classList.add('repos');
      }, 6000);
    };
    for (const e of ['pointermove', 'pointerdown', 'keydown', 'wheel']) addEventListener(e, this.eveil, { passive: true });
    this.eveil();
  }

  boutons() {
    const agir = (id, f) => { $(id).onclick = () => { this.arreterGuide(); f(); }; };
    for (const [id, sens] of [['prev', -1], ['next', 1]]) $(id).onclick = () => {      // pendant la visite guidée, elle continue de là
      if (this.guide) { clearTimeout(this.guide.minute); this.aider(); this.allerPhoto(this.voisine(sens)); } else this.suivante(sens);
    };
    agir('voir', () => this.courante !== null ? this.ouvrir(this.courante) : this.voirPhotos());
    agir('acheter', () => this.achat.ouvrir(this.courante ?? this.achat.parDefaut()));
    $('retour').onclick = () => this.reculer();
    $('rooms').onclick = () => $('plan').hidden ? this.ouvrirPlan() : this.fermerPlan();
    $('plan-fermer').onclick = () => { this.fermerPlan(); $('rooms').focus(); };
    $('guide').onclick = $('plan-guide').onclick = () => this.guide ? this.arreterGuide() : this.demarrerGuide();
    $('heure').onclick = () => this.heure(this.v.nuitVoulue ? 0 : 1);
    addEventListener('contextmenu', e => { if (e.target.closest('canvas, #viewer')) e.preventDefault(); });
    addEventListener('dragstart', e => e.preventDefault());
  }

  heure(nuit) {
    const b = $('heure');
    this.v.nuitVoulue = nuit;
    b.setAttribute('aria-pressed', String(!!nuit));
    b.title = nuit ? 'Revenir au jour' : 'Voir la galerie de nuit';
    b.setAttribute('aria-label', b.title);
    b.lastElementChild.textContent = nuit ? 'Jour' : 'Nuit';
    this.v.salir();
    this.surHeure?.(nuit);
  }

  // ---------- Souris et doigt ----------
  bulle(q, x, y) {      // en passant la souris sur une porte : le nom de la salle
    const b = $('bulle'), texte = q?.genre === 'salle' ? this.plan.salles[q.id].titre : '';
    b.classList.toggle('la', !!texte);
    if (!texte) return;
    b.textContent = texte;
    b.style.transform = `translate(${Math.min(x + 18, innerWidth - b.offsetWidth - 10)}px, ${Math.max(8, y - 44)}px)`;
  }
  gestes() {
    const c = this.v.canvas, doigts = new Map();
    let prise = null, survol = 0, ecart = 0;
    const distance = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    const sensible = () => (this.v.camera.fov * Math.PI / 180) / innerHeight * (telephone ? 1.25 : 1.1);
    c.addEventListener('pointerdown', e => {
      if (e.button > 0) return;
      try { c.setPointerCapture(e.pointerId); } catch { /* doigt déjà levé */ }
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      this.bulle(null);
      prise = doigts.size === 1 ? { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: performance.now(), glisse: false, vx: 0, tx: performance.now(),
        posee: e.pointerType !== 'mouse' && this.v.posee !== null } : null;      // au doigt, devant une photo : balayer change de photo
      if (doigts.size === 2) { ecart = distance(); this.v.pencher(0); }
      if (!$('plan').hidden) { this.fermerPlan(); if (prise) prise.perdu = true; }
      if (this.guide) { this.arreterGuide(); if (prise) prise.perdu = true; }
    });
    c.addEventListener('pointermove', e => {
      if (!doigts.has(e.pointerId)) {        // souris qui survole : repère au sol, main sur les photos, nom des salles
        if (e.pointerType === 'mouse' && performance.now() - survol > 30) {
          survol = performance.now();
          const q = this.v.trajet || this.guide ? null : this.v.viser(e.clientX, e.clientY);
          c.classList.toggle('pointe', !!q && q.genre !== 'sol');
          this.v.montrerRepere(q?.genre === 'sol' ? q : null);
          this.bulle(q, e.clientX, e.clientY);
        }
        return;
      }
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      if (doigts.size === 2 && this.ouverte === null && this.courante !== null && distance() > ecart * 1.15 + 10) { doigts.clear(); return this.ouvrir(this.courante); }      // écarter deux doigts agrandit la photo
      if (!prise || prise.perdu) return;
      if (!prise.glisse && Math.hypot(e.clientX - prise.x0, e.clientY - prise.y0) > (e.pointerType === 'mouse' ? 4 : 12)) {
        prise.glisse = true; prise.x = e.clientX; prise.y = e.clientY;
        c.classList.add('glisse'); this.v.montrerRepere(null); this.aider();
      }
      if (!prise.glisse) return;
      const s = sensible(), t = performance.now(), dx = e.clientX - prise.x;
      if (prise.posee) this.v.pencher((e.clientX - prise.x0) * s * 0.7);
      else this.v.regarder(dx * s * (telephone ? 1.3 : 1), (e.clientY - prise.y) * s * (telephone ? 0.7 : 1));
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
          if (e.type === 'pointerup' && Math.abs(dx) > 36 && Math.abs(dx) > Math.abs(dy)) this.suivante(dx < 0 ? 1 : -1); else this.v.pencher(0);
        } else {      // le regard finit sur son élan ; au doigt, il se remet droit s'il ne visait ni le plafond ni le sol
          const elan = performance.now() - p.tx < 60 ? Math.max(-0.9, Math.min(0.9, p.vx * sensible() * (telephone ? 200 : 110))) : 0, t = this.v.vise.tangage;
          this.v.regarder(elan, telephone && Math.abs(t) < 0.2 ? -t : 0);
        }
        return;
      }
      if (e.type !== 'pointerup' || performance.now() - p.t > (doigt ? 900 : 600)) return;
      const q = doigt ? this.v.viserDoigt(e.clientX, e.clientY) : this.v.viser(e.clientX, e.clientY);
      if (p.posee && (!q || q.genre === 'sol')) return this.voirSalle();      // toucher à côté de la photo : on recule
      if (!q) return;
      this.aider(); this.v.montrerRepere(null);
      if (q.genre === 'oeuvre') { if (q.index === this.v.posee) this.ouvrir(q.index); else this.allerPhoto(q.index); }
      else if (q.genre === 'tirage') this.achat.ouvrir(this.achat.index ?? this.achat.parDefaut());
      else if (q.genre === 'salle') { if (q.id === 'salon') this.achat.ouvrir(this.achat.parDefaut()); else this.allerSalle(q.id); }
      else if (q.genre === 'eau') this.toucherEau(q);
      else { this.aPied = true; if (calme) this.v.poser(q.x, q.z, this.v.pose.cap, this.v.pose.tangage); else this.v.marcher(q.x, q.z, telephone ? { cap: this.v.regardVers(q.x, q.z) } : {}); }
    };
    c.addEventListener('pointerup', fin);
    c.addEventListener('pointercancel', fin);
    c.addEventListener('pointerleave', () => { this.v.montrerRepere(null); this.bulle(null); });
    c.addEventListener('wheel', e => {
      e.preventDefault();
      if (e.ctrlKey) return;
      this.arreterGuide(); this.aider();
      this.v.envie.molette = Math.max(-4.5, Math.min(4.5, this.v.envie.molette - e.deltaY * (e.deltaMode ? 0.5 : 0.014)));
    }, { passive: false });
  }
  toucherEau({ x, z }) { this.v.onde(x, z); this.surEau?.(x, z); }

  // ---------- Clavier ----------
  clavier() {
    const touches = new Set(), a = (...l) => l.some(k => touches.has(k)) ? 1 : 0;
    const suivre = () => Object.assign(this.v.envie, { avant: a('KeyW', 'ArrowUp') - a('KeyS', 'ArrowDown'), cote: a('KeyD') - a('KeyA'), tour: a('ArrowRight') - a('ArrowLeft'), vite: !!a('ShiftLeft', 'ShiftRight') });
    addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey || !this.pret) return;
      if (this.achat.ouvert) { if (e.code === 'Escape') this.achat.fermer(); return; }
      if (this.ouverte !== null) {
        if (e.code === 'Escape') this.fermer();
        else if (e.code === 'ArrowLeft') this.glisser(-1);
        else if (e.code === 'ArrowRight') this.glisser(1);
        return;
      }
      if (e.code === 'Escape') { if (this.guide) this.arreterGuide(); else if (!$('plan').hidden) { this.fermerPlan(); $('rooms').focus(); } else if (rang(this.etat)) this.reculer(); return; }
      if (/^(Key[WASD]|Arrow\w+|Shift\w+)$/.test(e.code)) {
        if (e.code.startsWith('Arrow')) e.preventDefault();
        touches.add(e.code); suivre();
        if (!e.code.startsWith('Shift')) { this.aider(); this.arreterGuide(); }
      } else if (e.code === 'PageDown' || e.code === 'PageUp') { e.preventDefault(); this.arreterGuide(); this.suivante(e.code === 'PageDown' ? 1 : -1); }
      else if (e.code === 'Enter' && document.activeElement === this.v.canvas && this.courante !== null) this.ouvrir(this.courante);
    });
    addEventListener('keyup', e => { touches.delete(e.code); suivre(); });
    addEventListener('blur', () => { touches.clear(); suivre(); });
  }

  // ---------- La photo en grand ----------
  ouvrir(i) { this.arreterGuide(); this.fermerPlan(); this.noter({ salle: this.oeuvres[i].salle, photo: i, vue: 'grand' }); this.montrerLoupe(i); }
  fermer() { const i = this.ouverte; if (i === null) return; this.cacherLoupe(); this.noter({ salle: this.oeuvres[i].salle, photo: i }); }
  montrerLoupe(i) {
    const v = $('viewer'), o = this.oeuvres[i], s = this.plan.salles[o.salle], img = $('viewer-img'), [titre, detail] = this.legende(o);
    if (this.ouverte === null) this.retourA = document.activeElement;
    this.ouverte = i;
    $('viewer-title').textContent = titre;
    $('viewer-texte').textContent = [detail || s.titre, this.refus(o)].filter(Boolean).join(' · ');
    $('viewer-numero').textContent = this.place(i);
    $('viewer-acheter').hidden = !o.vente.length;
    this.lien($('viewer-album'), s);
    v.classList.remove('doux');
    this.zoomer(1);
    // d'abord l'image déjà chargée dans la salle, puis la grande
    img.alt = o.description || `Photographie de la série ${s.titre}`;
    img.width = Math.round(o.w * 1000); img.height = Math.round(o.h * 1000);
    img.sizes = `min(100vw, ${Math.round(o.w / o.h * 100)}vh)`;
    img.style.backgroundImage = `url(${IMG}${o.photo}-${o.largeur || o.tailles[0]}.webp)`;
    img.srcset = o.tailles.map(t => `${IMG}${o.photo}-${t}.webp ${t}w`).join(', ');
    img.src = `${IMG}${o.photo}-${o.tailles.find(t => t >= 1600) ?? o.tailles.at(-1)}.webp`;
    if (!v.classList.contains('open')) { v.hidden = false; v.offsetWidth; v.classList.add('open'); $('ui').inert = true; $('viewer-close').focus({ preventScroll: true }); this.v.actif = false; }
    if (!this.agrandi) {      // une seule fois : comment s'approcher encore
      this.agrandi = true;
      $('viewer-aide').textContent = telephone ? 'Touchez, ou écartez deux doigts, pour agrandir' : 'Cliquez, ou tournez la molette, pour agrandir';
      $('viewer-aide').classList.remove('gone');
      setTimeout(() => $('viewer-aide').classList.add('gone'), 5000);
    }
  }
  cacherLoupe() {
    if (this.ouverte === null) return;
    const i = this.ouverte, v = $('viewer');
    this.ouverte = null;
    v.classList.remove('open');
    $('ui').inert = false;
    this.v.actif = true;
    if (i !== this.v.posee) this.v.placer(this.v.devantPhoto(i));      // on se retrouve devant la dernière photo vue
    this.v.salir();
    setTimeout(() => { if (this.ouverte === null) v.hidden = true; }, calme ? 0 : 300);
    (this.retourA?.isConnected ? this.retourA : this.v.canvas).focus({ preventScroll: true });
  }
  glisser(sens) {
    const l = this.v.parSalle[this.oeuvres[this.ouverte].salle], i = l[(l.indexOf(this.ouverte) + sens + l.length) % l.length];
    this.noter({ salle: this.oeuvres[i].salle, photo: i, vue: 'grand' });
    this.montrerLoupe(i);
  }
  zoomer(k, x = innerWidth / 2, y = innerHeight / 2) {
    const z = this.zoom ??= { k: 1, x: 0, y: 0 }, img = $('viewer-img');
    k = Math.min(5, Math.max(1, k));
    if (k === 1) Object.assign(z, { k, x: 0, y: 0 });
    else {
      const r = img.parentElement.getBoundingClientRect(), cx = x - r.left - r.width / 2, cy = y - r.top - r.height / 2;
      z.x = cx - (cx - z.x) * k / z.k; z.y = cy - (cy - z.y) * k / z.k; z.k = k;
      const mx = img.clientWidth * (k - 1) / 2, my = img.clientHeight * (k - 1) / 2;
      z.bord = Math.max(0, Math.abs(z.x) - mx) * Math.sign(z.x);
      z.x = Math.max(-mx, Math.min(mx, z.x)); z.y = Math.max(-my, Math.min(my, z.y));
    }
    img.style.transform = k === 1 ? '' : `translate(${z.x}px, ${z.y}px) scale(${z.k})`;
    $('viewer').classList.toggle('zoom', k > 1);
    if (k > 1) $('viewer-aide').classList.add('gone');
    if (k > 1) img.sizes = `${Math.round(img.clientWidth * k)}px`;
  }
  loupe() {
    const v = $('viewer'), cadre = v.querySelector('figure'), img = $('viewer-img'), doigts = new Map();
    let prise = null, ecart = 0;
    const doux = () => { v.classList.add('doux'); setTimeout(() => v.classList.remove('doux'), 300); };
    $('viewer-close').onclick = () => this.fermer();
    $('viewer-prev').onclick = () => this.glisser(-1);
    $('viewer-next').onclick = () => this.glisser(1);
    $('viewer-acheter').onclick = () => this.achat.ouvrir(this.ouverte);
    // le clavier reste dans la fenêtre ouverte
    v.addEventListener('keydown', e => {
      if (e.key !== 'Tab') return;
      const l = [...v.querySelectorAll('button, a[href]')].filter(b => !b.hidden), i = l.indexOf(document.activeElement);
      e.preventDefault();
      l[(i + (e.shiftKey ? -1 : 1) + l.length) % l.length].focus();
    });
    const distance = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    const prendre = (e, bouge = false) => ({ x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, bouge, sur: e.target === img, bord: 0 });
    cadre.addEventListener('pointerdown', e => {
      if (e.button > 0) return;
      try { cadre.setPointerCapture(e.pointerId); } catch { /* doigt déjà levé */ }
      doigts.set(e.pointerId, [e.clientX, e.clientY]);
      if (doigts.size === 2) { ecart = distance(); prise = null; } else if (doigts.size === 1) prise = prendre(e);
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
        if (this.zoom.k > 1) { this.zoom.x += e.clientX - prise.x; this.zoom.y += e.clientY - prise.y; this.zoomer(this.zoom.k); prise.bord += this.zoom.bord ?? 0; }
        prise.x = e.clientX; prise.y = e.clientY;
      }
    });
    const fin = e => {
      doigts.delete(e.pointerId);
      if (doigts.size === 1) {      // un doigt se lève après un pincement : l'autre continue ; presque revenu à la taille d'origine, on y est
        const [x, y] = [...doigts.values()][0];
        if (this.zoom.k < 1.15) { doux(); this.zoomer(1); }
        prise = { x, y, x0: x, y0: y, bouge: true, sur: true, bord: 0 };
        return;
      }
      const p = prise;
      prise = null;
      if (!p || e.type !== 'pointerup') return;
      const dx = e.clientX - p.x0, dy = e.clientY - p.y0, doigt = e.pointerType !== 'mouse';
      if (p.bouge) {
        if (this.zoom.k > 1) { if (Math.abs(p.bord) > 70) this.glisser(p.bord < 0 ? 1 : -1); return; }      // déjà au bord de la photo agrandie : la suivante
        if (doigt && dy > 70 && dy > Math.abs(dx) * 1.4) return this.fermer();      // tirer vers le bas referme
        if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.2) this.glisser(dx < 0 ? 1 : -1);
        return;
      }
      if (!p.sur) return this.fermer();
      doux();
      this.zoomer(this.zoom.k > 1 ? 1 : 2.4, e.clientX, e.clientY);
    };
    cadre.addEventListener('pointerup', fin);
    cadre.addEventListener('pointercancel', fin);
    cadre.addEventListener('wheel', e => { e.preventDefault(); this.zoomer(this.zoom.k * Math.exp(-e.deltaY * 0.0016), e.clientX, e.clientY); }, { passive: false });
  }
}
