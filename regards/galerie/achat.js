// Acheter un tirage : la photo s'accroche au-dessus d'un canapé, à la taille et dans le cadre choisis, et l'on tourne autour ;
// puis une demande part par le même formulaire que le reste du site. Tailles, prix et liens de paiement : data/tirages.json.
import { calme } from './visite.js?v=43';
import { doigt } from './musee.js?v=43';

const $ = id => document.getElementById(id);
// en arrivant, on regarde le mur de loin, au téléobjectif : de près, le canapé (il avance vers nous) paraîtrait un tiers trop
// grand à côté du tirage
const LOIN = 5.9, OEIL = 1.38;
// de combien on tourne autour : plus à gauche, une branche passerait devant le tirage
const ANGLES = [-0.87, 1.05];

export class Achat {
  constructor(ui) {
    Object.assign(this, { ui, v: ui.v, plan: ui.plan, index: null, ouvert: false, choix: { format: null, finition: ui.plan.tirages.finitions[0].id } });
    for (const [champ, id] of [['format', 'achat-formats'], ['finition', 'achat-finitions']]) $(id).addEventListener('change', e => { this.choix[champ] = e.target.value; if (champ === 'format') this.voulu = this.format.taille[1]; this.changer(); });
    const suivre = () => { if (this.visible) this.placer(); };      // la fenêtre ou le panneau change de taille : le mur suit
    addEventListener('resize', suivre);
    new ResizeObserver(suivre).observe($('achat'));
    for (const id of ['nom', 'email']) $(`achat-${id}`).addEventListener('input', () => this.manque(id, ''));
    this.bande();
    this.v.surImage = () => this.coter();
    $('achat-geste').textContent = doigt ? 'Glissez pour tourner, pincez pour approcher' : 'Glissez pour tourner autour du tirage, molette pour vous approcher';
    $('achat-face').onclick = () => { this.plier(false); this.v.cibler(0, LOIN); this.v.canvas.focus({ preventScroll: true }); };
    $('achat-plier').onclick = () => { this.plier(!this.plie); if (!this.plie) this.v.cibler(this.v.orbite.va, LOIN); };
    $('achat-suite').onclick = () => this.etape('coordonnees');
    $('achat-modifier').onclick = () => { this.etape('choix'); $('achat-suite').focus({ preventScroll: true }); };
    $('achat-fermer').onclick = $('achat-continuer').onclick = () => this.fermer();
    $('achat-croix').onclick = () => this.sortir();
    $('achat-form').addEventListener('submit', e => { e.preventDefault(); this.envoyer(); });
  }

  get oeuvre() { return this.ui.oeuvres[this.index]; }
  get visible() { return this.ouvert && !$('achat').hidden; }
  // dans la pièce, le tirage qui est au mur ; d'ailleurs, la dernière photo regardée, si elle est en vente ; sinon la plus grande
  parDefaut() {
    const { oeuvres, quittee } = this.ui, { salle, musee: { tiree } } = this.v, bon = i => i != null && oeuvres[i].vente.length;
    if (salle === 'salon' && tiree) return this.index;
    if (bon(quittee)) return quittee;
    if (bon(this.index)) return this.index;
    return oeuvres.filter(o => o.vente.length).sort((a, b) => b.w * b.h - a.w * a.h)[0]?.index;
  }
  dimensions(o, format) { const [petit, grand] = format.taille; return o.w > o.h ? [grand, petit] : [petit, grand]; }      // du papier, en centimètres : largeur × hauteur

  ouvrir(i) { if (i == null || !this.ui.oeuvres[i]?.vente.length) return; this.ui.noter({ salle: this.ui.oeuvres[i].salle, photo: i, vue: 'achat' }); this.ui.cacherLoupe(); this.montrer(i); }
  montrer(i, reprise = null) {      // reprise : la page vient d'être actualisée, on retrouve son choix, vu du même endroit
    const { v } = this;
    this.ui.aider(); this.ui.fermerPlan();
    this.ouvert = true;
    if (!reprise && i === this.index && v.salle === 'salon' && v.musee.tiree && !v.fige) {      // la fenêtre se rouvre : les choix sont là, la vue revient au tirage sans coupure
      if (this.ou === 'merci') this.etape('choix');
      return this.etaler(true);
    }
    if (reprise) this.reprendre(reprise);
    this.preparer(i);
    const installer = async () => {
      if (!await this.remettre() || !this.ouvert) return;
      v.orbite = null;
      this.etaler(false, reprise);
    };
    return reprise ? installer() : this.ui.fondu(installer);
  }
  // le panneau et les cotes ; ici : on est déjà dans la pièce
  etaler(ici, reprise) {
    const { v } = this, panneau = $('achat');
    clearTimeout(this.sortie);
    v.montrerRepere(null); this.ui.bulle(null); v.canvas.classList.remove('pointe', 'glisse');
    $('ui').inert = true; $('ui').hidden = true;
    panneau.classList.remove('part'); panneau.inert = false;
    panneau.hidden = $('mur').hidden = false;
    this.plier(!!reprise?.plie);
    if (reprise?.ou === 'coordonnees') this.etape('coordonnees');
    this.montrerChoisie(false);
    this.placer(ici);
    if (reprise?.r) v.cibler(reprise.a, reprise.r, 1e9);
    this.expliquer();
    panneau.scrollTop = 0;
    panneau.focus({ preventScroll: true });
  }
  reprendre({ voulu, finition }) { this.voulu = voulu ?? this.voulu; if (this.plan.tirages.finitions.some(f => f.id === finition)) this.choix.finition = finition; }
  // le tirage choisi au mur du salon ; la photo déjà nette, si elle vient vite
  async remettre() {
    const { musee } = this.v;
    await musee.batir('salon').catch(() => {});
    if (!this.ouvert && this.ui.etat.vue !== 'piece') return false;
    await this.accrocher();
    await Promise.race([musee.tiree?.image.nette, new Promise(r => setTimeout(r, 700))]);
    return true;
  }
  // La croix : la fenêtre se ferme, et l'on reste dans la pièce, libre d'y marcher. Le tirage ne quitte pas le mur, ni les choix
  // leur place : on la rouvre quand on veut
  sortir() {
    const { v, ui } = this, panneau = $('achat');
    if (!this.visible || v.fige) return;
    this.ouvert = false;
    ui.noter({ salle: this.oeuvre.salle, photo: this.index, vue: 'piece' });
    v.liberer();
    panneau.classList.add('part'); panneau.inert = true;
    this.sortie = setTimeout(() => { panneau.hidden = true; panneau.classList.remove('part'); }, calme ? 0 : 340);
    $('mur').hidden = true;
    $('ui').hidden = false; $('ui').offsetWidth; $('ui').inert = false;
    ui.cartel(null); ui.eveil?.();
    if (!this.sorti) { this.sorti = true; ui.conseiller(doigt ? 'Touchez le sol pour avancer, glissez pour regarder' : 'Cliquez au sol pour avancer, glissez pour regarder autour', 9000); }      // une seule fois
    v.canvas.focus({ preventScroll: true });
  }
  // ce qu'il faut retenir pour revenir au même point
  get choisi() { const o = this.v.orbite; return { voulu: this.format?.taille[1], finition: this.choix.finition, ou: this.ou, plie: this.plie, a: o?.va, r: o?.vr }; }

  // Toutes les photos en vente, en petit : on en touche une, elle s'accroche au mur. À la souris, la bande se tire ou défile à
  // la molette ; au clavier, les flèches passent d'une photo à l'autre
  bande() {
    const b = $('achat-photos');
    let prise = null, tiree = false;
    for (const o of this.ui.oeuvres) if (o.vente.length) {
      const [x, y, w, h] = o.apercu, p = document.createElement('button');
      p.type = 'button';
      p.tabIndex = -1;
      p.dataset.photo = o.index;
      p.setAttribute('aria-label', `Essayer cette photo : ${o.description}`);
      p.style.cssText = `aspect-ratio:${(o.w / o.h).toFixed(3)};background-size:${100 / w}% ${100 / h}%;background-position:${x / (1 - w) * 100}% ${y / (1 - h) * 100}%`;
      p.onclick = () => { if (!tiree) this.essayer(o.index); };
      b.append(p);
    }
    b.addEventListener('wheel', e => {
      if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      const avant = b.scrollLeft;
      b.scrollLeft += e.deltaY * (e.deltaMode ? 30 : 1);
      if (b.scrollLeft !== avant) e.preventDefault();      // au bout de la bande, c'est le panneau qui défile
    }, { passive: false });
    b.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse' && !e.button) prise = { x: e.clientX, gauche: b.scrollLeft, bouge: false }; });
    addEventListener('pointermove', e => {
      if (prise && !(e.buttons & 1)) prise = null;      // lâchée hors de la fenêtre
      if (!prise) return;
      if (Math.abs(e.clientX - prise.x) > 4) prise.bouge = true;
      if (prise.bouge) b.scrollLeft = prise.gauche + prise.x - e.clientX;
    });
    addEventListener('pointerup', () => { if (prise?.bouge) { tiree = true; setTimeout(() => { tiree = false; }); } prise = null; });
    b.addEventListener('keydown', e => {
      const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key], l = [...b.children];
      if (!d) return;
      e.preventDefault();
      const p = l[(l.findIndex(q => +q.dataset.photo === this.index) + d + l.length) % l.length];
      this.essayer(+p.dataset.photo);
      p.focus({ preventScroll: true });
    });
  }
  essayer(i) {
    if (i === this.index) return;
    this.ui.noter({ salle: this.ui.oeuvres[i].salle, photo: i, vue: 'achat' });
    this.preparer(i);
    this.accrocher();
  }
  montrerChoisie(doucement) {
    const b = $('achat-photos');
    for (const p of b.children) {
      const ici = +p.dataset.photo === this.index;
      p.tabIndex = ici ? 0 : -1;
      if (!ici) { p.removeAttribute('aria-current'); continue; }
      p.setAttribute('aria-current', 'true');
      b.scrollTo({ left: p.offsetLeft - (b.clientWidth - p.offsetWidth) / 2, behavior: doucement && !calme ? 'smooth' : 'instant' });
    }
  }

  // ---------- Le mur ----------
  // la place que laisse le panneau : à sa gauche, ou au-dessus de lui
  get zone() { const { offsetWidth: l, offsetHeight: h } = $('achat'), dessous = l >= innerWidth - 1; return { l: dessous ? innerWidth : innerWidth - l, h: dessous ? innerHeight - h : innerHeight, dessous }; }
  pixels({ l, h, dessous }) { return dessous ? Math.min(h / 2.14, l / 2.9) : Math.min(h / 3.7, l / 3.2); }      // par mètre, sur le mur, vu de face
  // Le tirage au milieu de cette place, et l'on tourne autour (visite.js). Un grand cadre garde sa cote à l'écran : l'image
  // descend s'il le faut
  placer(ici) {
    if (this.plie) this.plier(true);      // l'écran a pu tourner
    const { centre: [x, y, z], normale } = this.plan.tirage, t = this.v.musee.tiree, { l, h, dessous } = this.zone, H = innerHeight, c = this.v.pose.pos.clone();
    const e = this.echelle = this.pixels({ l, h, dessous });
    const horizon = Math.max(dessous ? h / 2 : h * 0.415, t ? 42 + (t.coins[0].y + t.cadre - OEIL) * e : 0);
    this.v.ouverture = 2 * Math.atan(H / e / 2 / LOIN) * 180 / Math.PI;
    this.v.entourer({ c: c.set(x, t ? (t.coins[0].y + t.coins[2].y) / 2 : y, z), n: c.clone().set(...normale), loin: LOIN, fond: 6.05, large: 2.2, angles: ANGLES, oeil: OEIL, gauche: (innerWidth - l) / 2, haut: H / 2 - horizon, milieu: (H - h) / 2, pres: t ? this.pres : 1 }, ici);
    $('mur').style.cssText = `--x:${l / 2}px;--y:${h}px`;
    this.aCoter = true;
  }
  // un clic sur le tirage : on s'en approche, bien en face ; un autre : on recule. Quand le panneau est en bas de l'écran, il
  // se replie pour laisser la place au tirage
  approcher() {
    const pliable = this.zone.dessous && this.ou === 'choix', recule = (this.plie || !pliable) && this.v.orbite.vr < this.pres * 1.15;
    if (pliable) this.plier(!recule);
    this.v.cibler(0, recule ? LOIN : this.pres);
  }
  get pres() {      // d'où le tirage remplit la place, entre les boutons, avec ses cotes
    const { zone, v: { musee: { tiree: t } } } = this, [L, H] = t.papier.map(cm => cm / 100 + 2 * t.cadre);
    if (this.plie) zone.h = innerHeight - this.replie;
    return Math.max(1, 0.035 + this.pixels(zone) * LOIN * Math.max(H / Math.max(zone.h - 144, zone.h * 0.6), L / Math.min(zone.l * 0.8, zone.l - 84)));      // 0.035 : la baguette avance vers nous
  }
  plier(oui) {      // replié, le panneau garde le titre, le prix et le bouton
    const panneau = $('achat'), b = $('achat-plier');
    this.plie = oui && this.zone.dessous;
    this.replie = panneau.querySelector('header').offsetHeight + $('achat-pied').offsetHeight + 24;
    panneau.scrollTop = 0;
    panneau.style.setProperty('--replie', `${this.replie}px`);
    panneau.classList.toggle('plie', this.plie);
    for (const id of ['photos', 'formats', 'finitions']) $(`achat-${id}`).inert = this.plie;
    b.setAttribute('aria-expanded', String(!this.plie));
  }
  // une seule fois : comment se déplacer
  expliquer() {
    clearTimeout(this.minute);
    $('achat-geste').classList.toggle('gone', !!this.tourne);
    this.minute = setTimeout(() => $('achat-geste').classList.add('gone'), 9000);
  }
  // La largeur et la hauteur du papier, écrites le long du cadre, à 13 pixels de son bord. Elles le suivent à chaque image
  coter() {
    const { orbite, camera, musee: { tiree: t }, enMarche, ecarte } = this.v;
    if (!orbite || !t || $('mur').hidden || !(this.aCoter || enMarche)) return;
    this.aCoter = false;
    const { l, h } = this.zone, [a, b, c] = t.coins, plus = (p, u, d) => [p[0] + u[0] * d, p[1] + u[1] * d], ecrire = (p, q) => `M${p.map(v => v.toFixed(1))}L${q.map(v => v.toFixed(1))}`;
    const ecran = p => { const q = p.project(camera); return [(q.x + 1) / 2 * innerWidth, (1 - q.y) / 2 * innerHeight]; };
    for (const [nom, p, q, dehors, cm] of [['large', a, b, b.clone().sub(c).normalize(), t.papier[0]], ['haut', b, c, b.clone().sub(a).normalize(), t.papier[1]]]) {
      // le bord du cadre à l'écran : celui de sa face avant ou, vu de l'autre côté, celui qui touche le mur
      const [P, Q, u, M] = [0, t.epaisseur].map(e => {
        const [P, Q] = [p, q].map(v => ecran(v.clone().addScaledVector(dehors, t.cadre).addScaledVector(orbite.n, -e))), d = Math.hypot(Q[0] - P[0], Q[1] - P[1]) || 1;
        return [P, Q, [(Q[1] - P[1]) / d, (P[0] - Q[0]) / d], [(P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2]];
      }).reduce((avant, mur) => (mur[3][0] - avant[3][0]) * avant[2][0] + (mur[3][1] - avant[3][1]) * avant[2][1] > 0 ? mur : avant);
      const g = $('cotes').querySelector('.' + nom), [trait, texte] = g.children, mot = `${cm} cm`;
      if (texte.textContent !== mot) texte.textContent = mot;
      const demi = texte.getComputedTextLength() / 2, debout = nom === 'haut' && M[0] + 13 + 8 + 2 * demi > l - 4, [dx, dy] = debout ? [5.5, demi] : [demi, 5.5];      // pas la place à droite : la hauteur s'écrit le long de sa ligne
      const [x, y] = plus(M, u, 13 + 8 + dx * Math.abs(u[0]) + (debout ? 0 : dy * Math.abs(u[1])));      // le texte ne touche jamais sa ligne, même de biais
      trait.setAttribute('d', ecrire(plus(P, u, 13), plus(Q, u, 13)) + [P, Q].map(v => ecrire(plus(v, u, 9.5), plus(v, u, 16.5))).join(''));
      texte.setAttribute('transform', `translate(${x.toFixed(1)} ${y.toFixed(1)})${debout ? ' rotate(-90)' : ''}`);
      g.style.opacity = x - dx < 2 || x + dx > l - 2 || y - dy < 2 || y + dy > h - 2 ? 0 : '';      // de très près, la cote sort de l'image
    }
    const face = $('achat-face'), mot = Math.abs(orbite.va) > 0.03 ? 'Revoir de face' : 'Reculer';
    face.hidden = !ecarte;
    if (face.ariaLabel !== mot) face.ariaLabel = face.lastElementChild.textContent = mot;
    if (ecarte && !this.tourne) { this.tourne = true; $('achat-geste').classList.add('gone'); }
  }
  // revenir à la photo, que la fenêtre soit ouverte ou non
  fermer() {
    const i = this.index;
    if (!this.ouvert && this.ui.etat.vue !== 'piece') return;
    this.ui.noter({ salle: this.oeuvre.salle, photo: i }); this.cacher(); this.ui.versPhoto(i);
  }
  cacher() {
    if (!this.ouvert) return;
    this.ouvert = false;
    setTimeout(() => {      // pendant le fondu
      if (this.ouvert) return;
      $('achat').hidden = $('mur').hidden = true; $('ui').hidden = false; $('ui').inert = false;
      this.v.orbite = null; this.v.ouverture = null; this.v.decaler(0, 0);
      this.v.canvas.focus({ preventScroll: true });
    }, calme ? 0 : 270);
  }

  // ---------- Choisir ----------
  preparer(i) {
    this.index = i;
    const o = this.oeuvre, { formats, finitions } = this.plan.tirages, [titre, detail] = this.ui.legende(o);
    $('achat-titre').textContent = titre;
    $('achat-sous').textContent = detail || (titre === this.plan.salles[o.salle].titre ? `Photo\u00a0${this.ui.place(i)}` : this.plan.salles[o.salle].titre);
    // la taille déjà choisie, sinon une taille moyenne
    const vises = o.vente, loin = k => Math.abs(formats[k].taille[1] - (this.voulu ?? 90));
    this.choix.format = String(vises.reduce((a, b) => loin(b) < loin(a) ? b : a, vises[0]));
    const radios = (nom, liste) => liste.map(([v, t]) => `<label class="choix"><input type="radio" name="${nom}" value="${v}"${String(v) === String(this.choix[nom]) ? ' checked' : ''}><span>${t}</span></label>`).join('');
    $('achat-formats').querySelector('div').innerHTML = radios('format', vises.map(k => [k, `${this.dimensions(o, formats[k]).join(' × ')} cm`]));
    $('achat-finitions').lastElementChild.innerHTML = radios('finition', finitions.map(f => [f.id, f.nom.replace(/^Cadre (.)/, (_, c) => c.toUpperCase())]));      // sous le titre « Cadre » : Noir, Chêne…
    this.etape('choix');
    this.tarif();
    this.montrerChoisie(true);
  }
  etape(nom) {
    this.ou = nom;
    if (nom !== 'choix' && this.plie) this.plier(false);
    $('achat-plier').hidden = nom !== 'choix';
    for (const e of ['choix', 'coordonnees', 'merci']) $(`achat-${e}`).hidden = e !== nom;
    $('achat-etat').textContent = '';
    if (nom === 'coordonnees') { $('achat-resume').textContent = `${this.resume()}. ${this.prix()}.`; $('achat-nom').focus({ preventScroll: true }); $('achat').scrollTop = 0; }
    if (nom === 'merci') $('achat-recu').textContent = `${this.nom}. ${this.resume()}.`;
  }
  get format() { return this.plan.tirages.formats[this.choix.format]; }
  get finition() { return this.plan.tirages.finitions.find(f => f.id === this.choix.finition); }
  get image() { return this.v.musee.imprimee(this.oeuvre, this.dimensions(this.oeuvre, this.format)).map(v => Math.round(v)).join(' × '); }      // la photo sans ses bords blancs, en centimètres
  // sans titre, une photo s'appelle par sa salle et son numéro
  get nom() { return [...new Set([this.ui.legende(this.oeuvre)[0], this.plan.salles[this.oeuvre.salle].titre, `photo ${this.ui.place(this.index)}`])].join(', '); }
  get auMur() { return `${this.ui.legende(this.oeuvre)[0]}, ${this.dimensions(this.oeuvre, this.format).join(' × ')}\u00a0cm, ${this.finition.nom.toLowerCase()}`; }      // ce qu'on a sous les yeux, fenêtre fermée
  resume() { return `Tirage ${this.dimensions(this.oeuvre, this.format).join(' × ')} cm avec bords blancs (image ${this.image} cm), ${this.finition.nom.toLowerCase()}${this.finition.id === 'seul' ? '' : ' et passe-partout blanc'}`; }
  // un prix n'est affiché que s'il est connu en entier : la taille et le cadre
  total() { const { prix } = this.format, plus = this.finition.id === 'seul' ? this.finition.supplement ?? 0 : this.finition.supplement; return prix == null || plus == null ? null : prix + plus; }
  prix() { const t = this.total(); return t === null ? 'Prix sur devis' : `${t.toLocaleString('fr-FR')} €`; }
  tarif() {
    const payer = $('achat-payer'), lien = this.total() !== null && this.format.paiement;
    $('achat-prix').textContent = this.prix();
    $('achat-bords').textContent = `Bords blancs compris : l’image fait ${this.image} cm.`;
    $('achat-suivi').hidden = this.total() !== null;
    payer.hidden = !lien;
    if (lien) payer.href = lien;
    $('achat-suite').textContent = lien ? 'Poser une question' : 'Demander ce tirage';
  }
  changer() { this.tarif(); this.accrocher(); }
  async accrocher() {
    await this.v.musee.tirer(this.oeuvre, this.dimensions(this.oeuvre, this.format), this.choix.finition).catch(() => {});
    if (this.visible) this.placer(); else if (!this.ouvert && this.v.salle === 'salon') this.ui.cartel(null);
    this.v.salir(3);
  }

  // ---------- Demander ----------
  // ce qui manque se dit sous le champ, et s'efface dès qu'on écrit
  manque(champ, texte) {
    const e = $(`achat-${champ}-manque`);
    e.textContent = texte;
    $(`achat-${champ}`).toggleAttribute('aria-invalid', false);
    if (texte) $(`achat-${champ}`).setAttribute('aria-invalid', 'true');
  }
  async envoyer() {
    const f = $('achat-form'), etat = $('achat-etat'), bouton = $('achat-envoyer');
    if ($('achat-coordonnees').hidden || this.envoi) return;
    const faux = [['nom', 'Il manque votre nom.'], ['email', 'Vérifiez votre adresse email.']].filter(([id, texte]) => { const bon = $(`achat-${id}`).checkValidity(); this.manque(id, bon ? '' : texte); return !bon; });
    if (faux.length) return $(`achat-${faux[0][0]}`).focus();
    if (f.elements.namedItem('_gotcha').value) return;
    const o = this.oeuvre, d = new FormData();
    d.set('nom', $('achat-nom').value); d.set('email', $('achat-email').value); d.set('projet', 'tirage');
    d.set('photo', this.nom);
    d.set('fichier', o.photo);
    d.set('tirage', this.resume()); d.set('prix', this.prix());
    d.set('lien', new URL(this.ui.adresse({ salle: o.salle, photo: this.index }), location.href).href);
    d.set('message', $('achat-message').value || 'Demande de tirage');
    this.envoi = true; bouton.disabled = true; bouton.textContent = 'Envoi en cours…'; etat.textContent = '';
    const arret = new AbortController(), minute = setTimeout(() => arret.abort(), 20000);
    try {
      const r = await fetch(this.plan.tirages.envoi, { method: 'POST', body: d, headers: { Accept: 'application/json' }, signal: arret.signal });
      if (!r.ok) throw new Error(r.status === 422 ? 'refus' : 'echec');
      this.etape('merci');
      $('achat-message').value = '';
      $('achat-continuer').focus({ preventScroll: true });
    } catch (e) {
      etat.textContent = e.name === 'AbortError' ? 'La confirmation prend trop de temps. Votre demande est peut-être partie.' : e.message === 'refus' ? 'Votre demande n’est pas partie. Vérifiez votre adresse email, puis réessayez.' : 'L’envoi n’a pas pu être confirmé. Votre texte est conservé : réessayez dans un instant.';
      etat.focus();
    } finally { clearTimeout(minute); this.envoi = false; bouton.disabled = false; bouton.textContent = 'Envoyer ma demande'; }
  }
}
