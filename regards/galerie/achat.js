// Acheter un tirage : la photo s'accroche au-dessus d'un canapé, à la taille et dans le cadre choisis ; puis une demande
// part par le même formulaire que le reste du site. Tailles, prix et liens de paiement : data/tirages.json.
import { calme } from './visite.js?v=30';

const $ = id => document.getElementById(id);

export class Achat {
  constructor(ui) {
    Object.assign(this, { ui, v: ui.v, plan: ui.plan, index: null, ouvert: false, choix: { format: null, finition: ui.plan.tirages.finitions[0].id } });
    for (const [champ, id] of [['format', 'achat-formats'], ['finition', 'achat-finitions']]) $(id).addEventListener('change', e => { this.choix[champ] = e.target.value; if (champ === 'format') this.voulu = this.format.taille[1]; this.changer(); });
    addEventListener('resize', () => { if (this.ouvert) this.placer(); });
    for (const id of ['nom', 'email']) $(`achat-${id}`).addEventListener('input', () => this.manque(id, ''));
    this.bande();
    $('achat-suite').onclick = () => this.etape('coordonnees');
    $('achat-modifier').onclick = () => { this.etape('choix'); $('achat-suite').focus({ preventScroll: true }); };
    $('achat-fermer').onclick = $('achat-continuer').onclick = () => this.fermer();
    $('achat-form').addEventListener('submit', e => { e.preventDefault(); this.envoyer(); });
  }

  get oeuvre() { return this.ui.oeuvres[this.index]; }
  // la dernière photo regardée, si elle est en vente ; sinon la première de la salle, puis de la galerie
  parDefaut() {
    const { oeuvres, quittee } = this.ui, bon = i => i != null && oeuvres[i].vente.length;
    if (bon(quittee)) return quittee;
    if (bon(this.index)) return this.index;
    return oeuvres.filter(o => o.vente.length).sort((a, b) => b.w * b.h - a.w * a.h)[0]?.index;
  }
  dimensions(o, format) { const [petit, grand] = format.taille; return o.w > o.h ? [grand, petit] : [petit, grand]; }      // du papier, en centimètres : largeur × hauteur

  ouvrir(i) { if (i == null || !this.ui.oeuvres[i]?.vente.length) return; this.ui.arreterGuide(); this.ui.noter({ salle: this.ui.oeuvres[i].salle, photo: i, vue: 'achat' }); this.ui.cacherLoupe(); this.montrer(i); }
  montrer(i) {
    this.ui.aider(); this.ui.fermerPlan();
    this.ouvert = true;
    this.preparer(i);
    this.ui.fondu(async () => {
      await this.v.musee.batir('salon').catch(() => {});
      if (!this.ouvert) return;
      await this.accrocher();
      $('ui').inert = true; $('ui').hidden = true;
      $('achat').hidden = false; $('achat').scrollTop = 0;
      this.montrerChoisie(false);
      this.placer();
      ($('achat').querySelector('input:checked') ?? $('achat-suite')).focus({ preventScroll: true });
    });
  }
  // toutes les photos en vente, en petit : on en touche une, elle s'accroche au mur
  bande() {
    for (const o of this.ui.oeuvres) if (o.vente.length) {
      const [x, y, w, h] = o.apercu, b = document.createElement('button');
      b.type = 'button';
      b.dataset.photo = o.index;
      b.setAttribute('aria-label', `Essayer ${this.ui.legende(o)[0]}`);
      b.style.cssText = `aspect-ratio:${(o.w / o.h).toFixed(3)};background-size:${100 / w}% ${100 / h}%;background-position:${x / (1 - w) * 100}% ${y / (1 - h) * 100}%`;
      b.onclick = () => this.essayer(o.index);
      $('achat-photos').append(b);
    }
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
      if (+p.dataset.photo !== this.index) { p.removeAttribute('aria-current'); continue; }
      p.setAttribute('aria-current', 'true');
      b.scrollTo({ left: p.offsetLeft - (b.clientWidth - p.offsetWidth) / 2, behavior: doucement && !calme ? 'smooth' : 'instant' });
    }
  }
  // devant le mur ; l'image se décale pour laisser la place au panneau
  placer() {
    const debout = this.v.camera.aspect < 0.8, r = $('achat').getBoundingClientRect(), [x, , z] = this.plan.tirage.centre, recul = 5.9;
    // de loin, au téléobjectif : de près, le canapé (il avance vers nous) paraîtrait un tiers trop grand à côté du tirage
    this.v.recentrage = null;
    this.v.ouverture = 2 * Math.atan((debout ? 3.15 : 1.85) / recul) * 180 / Math.PI;
    this.v.decaler(debout ? 0 : r.width / 2, debout ? r.height / 2 : innerHeight * 0.085);
    this.v.poser(x - recul, z, -Math.PI / 2, 0, 1.38, true);
    this.coter();
  }
  // la largeur et la hauteur du papier, écrites le long de ses bords
  coter() {
    requestAnimationFrame(() => requestAnimationFrame(() => {
      const e = $('cotes'), { camera, canvas, musee } = this.v, t = musee.tiree;
      e.hidden = !this.ouvert || $('achat').hidden || !t;
      if (e.hidden) return;
      camera.updateMatrixWorld();
      const r = canvas.getBoundingClientRect(), [a, b, c] = t.coins.map(p => { const q = p.clone().project(camera); return [r.left + (q.x + 1) / 2 * r.width, r.top + (1 - q.y) / 2 * r.height]; });
      const [large, haut] = e.children, [L, H] = this.dimensions(this.oeuvre, this.format), jeu = 13 + t.cadre * Math.hypot(b[0] - a[0], b[1] - a[1]) / (L / 100);
      large.style.cssText = `left:${a[0]}px;width:${b[0] - a[0]}px;top:${a[1] - jeu}px`;
      haut.style.cssText = `left:${b[0] + jeu}px;height:${c[1] - b[1]}px;top:${b[1]}px`;
      large.firstElementChild.textContent = `${L} cm`; haut.firstElementChild.textContent = `${H} cm`;
    }));
  }
  fermer() {
    const i = this.index, mer = /^[a-z]+-\d+$/.exec(new URLSearchParams(location.search).get('mer') ?? '');
    if (!this.ouvert) return;
    if (mer) return location.replace(`../galerie-nuit/index.html#${mer[0]}`);      // venu de la traversée : on la retrouve
    this.ui.noter({ salle: this.oeuvre.salle, photo: i }); this.cacher(); this.ui.versPhoto(i);
  }
  cacher() {
    if (!this.ouvert) return;
    this.ouvert = false;
    setTimeout(() => {      // pendant le fondu
      if (this.ouvert) return;
      $('achat').hidden = true; $('ui').hidden = false; $('ui').inert = false;
      $('cotes').hidden = true;
      this.v.ouverture = null; this.v.decaler(0, 0);
      this.v.canvas.focus({ preventScroll: true });
    }, calme ? 0 : 270);
  }

  // ---------- Choisir ----------
  preparer(i) {
    this.index = i;
    const o = this.oeuvre, { formats, finitions } = this.plan.tirages, [titre, detail] = this.ui.legende(o);
    $('achat-titre').textContent = titre;
    $('achat-sous').textContent = detail || this.plan.salles[o.salle].titre;
    // la taille déjà choisie, sinon une taille moyenne
    const vises = o.vente, loin = k => Math.abs(formats[k].taille[1] - (this.voulu ?? 90));
    this.choix.format = String(vises.reduce((a, b) => loin(b) < loin(a) ? b : a, vises[0]));
    const radios = (nom, liste) => liste.map(([v, t]) => `<label class="choix"><input type="radio" name="${nom}" value="${v}"${String(v) === String(this.choix[nom]) ? ' checked' : ''}><span>${t}</span></label>`).join('');
    $('achat-formats').querySelector('div').innerHTML = radios('format', vises.map(k => [k, `${this.dimensions(o, formats[k]).join(' × ')} cm`]));
    $('achat-finitions').lastElementChild.innerHTML = radios('finition', finitions.map(f => [f.id, f.nom]));
    this.etape('choix');
    this.tarif();
    this.montrerChoisie(true);
  }
  etape(nom) {
    for (const e of ['choix', 'coordonnees', 'merci']) $(`achat-${e}`).hidden = e !== nom;
    $('achat-etat').textContent = '';
    if (nom === 'coordonnees') { $('achat-resume').textContent = `${this.resume()}. ${this.prix()}.`; $('achat-nom').focus({ preventScroll: true }); $('achat').scrollTop = 0; }
    if (nom === 'merci') $('achat-recu').textContent = `${this.ui.legende(this.oeuvre)[0]}. ${this.resume()}.`;
  }
  get format() { return this.plan.tirages.formats[this.choix.format]; }
  get finition() { return this.plan.tirages.finitions.find(f => f.id === this.choix.finition); }
  get entiere() { return this.v.musee.marge(this.oeuvre, this.dimensions(this.oeuvre, this.format)) > 0; }      // imprimée entière, dans une marge blanche
  resume() { return `Tirage ${this.dimensions(this.oeuvre, this.format).join(' × ')} cm, ${this.finition.nom.toLowerCase()}${this.entiere ? ', avec marge blanche' : ''}`; }
  // un prix n'est affiché que s'il est connu en entier : la taille et le cadre
  total() { const { prix } = this.format, plus = this.finition.id === 'seul' ? this.finition.supplement ?? 0 : this.finition.supplement; return prix == null || plus == null ? null : prix + plus; }
  prix() { const t = this.total(); return t === null ? 'Prix sur devis' : `${t.toLocaleString('fr-FR')} €`; }
  tarif() {
    const payer = $('achat-payer'), lien = this.total() !== null && this.format.paiement;
    $('achat-prix').textContent = this.prix();
    $('achat-marge').hidden = !this.entiere;
    $('achat-suivi').hidden = this.total() !== null;
    payer.hidden = !lien;
    if (lien) payer.href = lien;
    $('achat-suite').textContent = lien ? 'Poser une question' : 'Demander ce tirage';
  }
  changer() { this.tarif(); this.accrocher(); }
  async accrocher() { await this.v.musee.tirer(this.oeuvre, this.dimensions(this.oeuvre, this.format), this.choix.finition).catch(() => {}); this.v.salir(3); this.coter(); }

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
    const o = this.oeuvre, [titre] = this.ui.legende(o), d = new FormData();
    d.set('nom', $('achat-nom').value); d.set('email', $('achat-email').value); d.set('projet', 'tirage');
    d.set('photo', `${titre} (${this.plan.salles[o.salle].titre})`);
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
