// Le visiteur : où il est, où il regarde, comment il marche. Et l'image : reflets, œil qui s'habitue, nuages qui
// passent, finesse réglée sur la puissance de l'appareil.
import * as THREE from 'three';
import { commun, doigt, telephone, IMG } from './musee.js?v=43';
import { Pellicule } from './pellicule.js?v=43';

export const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MARGE = 0.36, PAS = 0.2, TAU = Math.PI * 2, HAUT_PORTE = 3.05;
// fenêtre des choix ouverte, l'image est plus serrée : on se tient un peu plus loin du tirage que quand on marche librement
const RETRAIT = 1.17;
// l'image, de la plus belle à la plus légère : bords lissés, finesse, halo, reflets
const halton = (n, b) => { let r = 0, f = 1; for (; n; n = Math.floor(n / b)) r += (f /= b) * (n % b); return r; };
const QUALITES = [[4, 1, true, 1], [2, 1, true, 1], [2, 0.85, true, 1], [2, 0.7, true, 1], [2, 0.7, false, 1], [2, 0.55, false, 1], [2, 0.55, false, 0]];
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const doux = (a, b, x) => { const t = borne((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const ecartAngle = (a, b) => { const d = (b - a) % TAU; return d > Math.PI ? d - TAU : d < -Math.PI ? d + TAU : d; };

// ---------- Où l'on peut marcher ----------
class Sol {
  constructor(plan) {
    this.zones = Object.entries(plan.salles).flatMap(([id, s]) => s.zones.map(pts => {
      const c = pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
      const bords = pts.map((p, i) => {     // droites du contour, normale vers l'intérieur
        const q = pts[(i + 1) % pts.length], l = Math.hypot(q[0] - p[0], q[1] - p[1]);
        let n = [-(q[1] - p[1]) / l, (q[0] - p[0]) / l];
        if ((c[0] - p[0]) * n[0] + (c[1] - p[1]) * n[1] < 0) n = [-n[0], -n[1]];
        return [n[0], n[1], n[0] * p[0] + n[1] * p[1]];
      });
      return { id, bords };
    }));
    this.passages = plan.passages.map(({ rect: [x0, x1, z0, z1], axe }) => axe === 'x' ? [x0, x1, z0 + 0.3, z1 - 0.3] : [x0 + 0.3, x1 - 0.3, z0, z1]);
    // les portes entre deux salles : un rectangle debout au milieu du mur
    this.portes = plan.passages.filter(p => p.salles[0] !== p.salles[1]).map(({ salles, axe, rect: [x0, x1, z0, z1] }) => ({ salles, axe, a0: axe === 'x' ? z0 : x0, a1: axe === 'x' ? z1 : x1, d: axe === 'x' ? (x0 + x1) / 2 : (z0 + z1) / 2, long: (axe === 'x' ? x1 - x0 : z1 - z0) / 2, mur: Math.max(0, (axe === 'x' ? x1 - x0 : z1 - z0) / 2 - 0.7) }));      // mur : la demi-épaisseur percée (un passage déborde de 0,7 m de chaque côté)
    this.obstacles = plan.obstacles; this.pied = 0;
    const xs = Object.values(plan.salles).flatMap(s => s.zones.flat().map(p => p[0])), zs = Object.values(plan.salles).flatMap(s => s.zones.flat().map(p => p[1]));
    this.x0 = Math.min(...xs) - 0.2; this.z0 = Math.min(...zs) - 0.2;
    this.nx = Math.ceil((Math.max(...xs) - this.x0) / PAS) + 2; this.nz = Math.ceil((Math.max(...zs) - this.z0) / PAS) + 2;
    const { nx, nz } = this, g = this.grille = new Uint8Array(nx * nz);
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) g[j * nx + i] = this.libre(this.x0 + i * PAS, this.z0 + j * PAS) ? 1 : 0;
    // l'aisance : à combien de cases du premier mur (7 au plus) ; on marche au milieu, on ne s'arrête pas le nez contre un mur
    const a = this.aise = new Uint8Array(nx * nz);
    let bord = [];
    for (let k = 0; k < g.length; k++) if (!g[k]) bord.push(k);
    const vu = new Uint8Array(g.length);
    for (const k of bord) vu[k] = 1;
    for (let d = 1; d <= 7; d++) {
      const suite = [];
      for (const k of bord) for (const v of [k - 1, k + 1, k - nx, k + nx]) if (v >= 0 && v < g.length && !vu[v]) { vu[v] = 1; a[v] = d; suite.push(v); }
      bord = suite;
    }
    for (let k = 0; k < g.length; k++) if (g[k] && !a[k]) a[k] = 8;
  }
  // la salle secrète a des étages (etages.js) ; ailleurs, le sol est partout à zéro
  suivre() { return 0; }
  salleEn(x, z, marge = 0) { return this.zones.find(s => s.bords.every(b => b[0] * x + b[1] * z - b[2] >= marge))?.id; }
  libre(x, z) {
    if (this.obstacles.some(o => x > o[0] && x < o[1] && z > o[2] && z < o[3])) return false;
    return !!this.salleEn(x, z, MARGE) || this.passages.some(p => x >= p[0] && x <= p[1] && z >= p[2] && z <= p[3]);
  }
  // rien ne cache la vue entre deux points (les bancs et le bassin ne comptent pas)
  voit(a, b) {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.15);
    for (let i = 1; i < n; i++) {
      const x = a[0] + (b[0] - a[0]) * i / n, z = a[1] + (b[1] - a[1]) * i / n;
      if (!this.salleEn(x, z) && !this.passages.some(p => x >= p[0] - 0.3 && x <= p[1] + 0.3 && z >= p[2] - 0.3 && z <= p[3] + 0.3)) return false;
    }
    return true;
  }
  // Avance en glissant le long des murs et des bancs
  avancer(pos, dx, dz) {
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.06));
    let avance = false;
    for (let k = 0; k < n; k++) {
      const ux = dx / n, uz = dz / n, dehors = !this.libre(pos.x, pos.z);      // dehors : au-dessus d'un meuble, d'où il faut pouvoir sortir
      // tout droit, sinon de biais, sinon le long du mur : un banc ou un angle ne bloque pas
      for (const a of [0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05, 1.35, -1.35]) {
        const c = Math.cos(a), s = Math.sin(a), f = c, x = pos.x + (ux * c - uz * s) * f, z = pos.z + (ux * s + uz * c) * f;
        if (this.libre(x, z) || dehors && this.salleEn(x, z, MARGE)) { pos.x = x; pos.z = z; avance = true; break; }
      }
    }
    return avance;
  }
  droit(a, b) {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.08);
    for (let i = 1; i < n; i++) if (!this.libre(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)) return false;
    return true;
  }
  case(x, z) { return Math.round((z - this.z0) / PAS) * this.nx + Math.round((x - this.x0) / PAS); }
  // la case libre la plus proche, avec un peu d'air autour si on le demande
  proche(x, z, air = 1, rayon = 14) {
    const ci = Math.round((x - this.x0) / PAS), cj = Math.round((z - this.z0) / PAS);
    let mieux = -1, dm = Infinity;
    for (let j = Math.max(0, cj - rayon); j <= Math.min(this.nz - 1, cj + rayon); j++) for (let i = Math.max(0, ci - rayon); i <= Math.min(this.nx - 1, ci + rayon); i++) {
      const d = (i - ci) ** 2 + (j - cj) ** 2, k = j * this.nx + i;
      if (d < dm && this.grille[k] && this.aise[k] >= air) { dm = d; mieux = k; }
    }
    return mieux;
  }
  point(k) { return [this.x0 + (k % this.nx) * PAS, this.z0 + ((k / this.nx) | 0) * PAS]; }
  // Chemin le plus court (A*), au large des murs, puis tendu comme une ficelle
  chemin(a, b) {
    if (this.droit(a, b)) return [a, b];
    const { nx, grille, aise } = this, dep = this.proche(...a), but = this.proche(...b);
    if (dep < 0 || but < 0) return null;
    const cout = new Float32Array(grille.length).fill(Infinity), venu = new Int32Array(grille.length).fill(-1), tas = [[0, dep]];
    const bi = but % nx, bj = (but / nx) | 0, reste = k => { const i = Math.abs(k % nx - bi), j = Math.abs(((k / nx) | 0) - bj); return Math.max(i, j) + 0.414 * Math.min(i, j); };
    cout[dep] = 0;
    while (tas.length) {
      const k = tas[0][1], f = tas[0][0], der = tas.pop();
      if (tas.length) {
        let i = 0;
        for (;;) { let c = 2 * i + 1; if (c >= tas.length) break; if (c + 1 < tas.length && tas[c + 1][0] < tas[c][0]) c++; if (tas[c][0] >= der[0]) break; tas[i] = tas[c]; i = c; }
        tas[i] = der;
      }
      if (k === but) break;
      if (f > cout[k] + reste(k) + 1e-3) continue;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        const v = k + dj * nx + di;
        if ((!di && !dj) || !grille[v] || (di && dj && !(grille[k + di] && grille[k + dj * nx]))) continue;
        const c = cout[k] + (di && dj ? 1.414 : 1) * (aise[v] < 3 ? 1.5 : 1);
        if (c >= cout[v] - 1e-4) continue;
        cout[v] = c; venu[v] = k;
        const e = [c + reste(v), v];
        let i = tas.push(e) - 1;
        while (i) { const p = (i - 1) >> 1; if (tas[p][0] <= e[0]) break; tas[i] = tas[p]; i = p; }
        tas[i] = e;
      }
    }
    if (venu[but] < 0 && but !== dep) return null;
    const pts = [b];
    for (let k = but; k >= 0; k = venu[k]) pts.push(this.point(k));
    pts.push(a);
    pts.reverse();
    const tendu = [pts[0]];
    for (let i = 0; i < pts.length - 1;) { let j = pts.length - 1; while (j > i + 1 && !this.droit(pts[i], pts[j])) j--; tendu.push(pts[j]); i = j; }
    return tendu;
  }
}

export class Visite {
  constructor(renderer, musee, canvas) {
    Object.assign(this, { renderer, musee, canvas, plan: musee.plan });
    this.sol = new Sol(this.plan);
    this.camera = new THREE.PerspectiveCamera(58, 1, 0.06, 90);
    this.camera.rotation.order = 'YXZ';
    this.miroir = new THREE.PerspectiveCamera(); this.regard = new THREE.Matrix4(); this.champVu = new THREE.Frustum();
    this.pose = { pos: new THREE.Vector3(0, this.plan.oeil, 0), cap: 0, tangage: 0 };
    this.vise = { cap: 0, tangage: 0 };
    this.vel = new THREE.Vector3();
    this.envie = { avant: 0, cote: 0, tour: 0, vite: false, molette: 0 };
    this.salle = null; this.devant = null; this.trajet = null; this.face = null; this.seuil = false; this.hauteur = this.plan.oeil; this.orbite = null; this.fige = false;      // fige : pendant un fondu
    this.surSalle = this.surOeuvre = this.surPose = this.surArrivee = () => {};
    this.sale = 3;           // images à redessiner
    this.qualite = this.meilleure = telephone && doigt ? 1 : 0; this.net = this.lent = false; this.remontees = 0; this.durees = []; this.actif = true; this.heure = 0; this.nuitVoulue = 0;
    this.rayon = new THREE.Raycaster();
    this.ordonner();
    this.pellicule = new Pellicule(renderer, telephone);
    renderer.autoClear = false;
    renderer.setClearColor(0x000000, 0);
    this.cible = new THREE.WebGLRenderTarget(4, 4, { type: this.pellicule.type, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, samples: telephone ? 0 : 4, resolveDepthBuffer: false });
    commun.tReflet.value = this.cible.texture;
    // le repère posé sur le sol, là où l'on peut aller
    this.repere = new THREE.Mesh(new THREE.RingGeometry(0.165, 0.2, 56).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      uniforms: { force: { value: 0 }, racine: commun.racine }, vertexShader: 'void main() { gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }', fragmentShader: 'uniform float force, racine; void main() { gl_FragColor = vec4( vec3( racine > 0.5 ? 0.787 : 0.62 ), force ); }' }));
    this.repere.renderOrder = 4;
    this.repere.visible = false;
    musee.scene.add(this.repere);
    musee.surChangement = () => this.salir();
    musee.surSalle = id => this.trier(id);
    this.file = []; this.immobile = 0; this.fine = document.getElementById('fine'); this.finePour = null;
    musee.calme = () => this.enMarche ? new Promise(f => this.file.push([f, performance.now()])) : Promise.resolve();
    this.dimensionner();
    addEventListener('resize', () => { this.dimensionner(); this.finePour = null; this.fine.classList.remove('la'); });
  }

  salir(n = 2) { this.sale = Math.max(this.sale, n); }

  // L'ordre de la visite : salle après salle, dans le sens des aiguilles d'une montre à partir de l'entrée
  ordonner() {
    this.ordre = [];
    this.parSalle = {};
    for (const id of this.plan.visite) {
      const s = this.plan.salles[id], pts = s.zones.flat(), xs = pts.map(p => p[0]), zs = pts.map(p => p[1]), c = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...zs) + Math.max(...zs)) / 2];
      const angle = (x, z) => Math.atan2(z - c[1], x - c[0]), a0 = angle(s.entree[0], s.entree[1]);
      const la = this.musee.oeuvres.filter(o => o.salle === id).map(o => [((angle(o.c.x, o.c.z) - a0) % TAU + TAU) % TAU, o]).sort((a, b) => a[0] - b[0]).map(v => v[1]);
      this.parSalle[id] = la.map(o => o.index);
      this.ordre.push(...this.parSalle[id]);
    }
  }

  dimensionner() {
    const [bords, finesse, halo, reflets] = QUALITES[this.net ? this.meilleure : this.qualite];
    const w = innerWidth, h = innerHeight, k = Math.min(devicePixelRatio || 1, telephone ? 1.6 : 1.5) * finesse;
    this.finesse = finesse; this.aTailler = false;
    this.pellicule.bords = bords; this.pellicule.halo = halo; commun.reflets.value = reflets;
    this.renderer.setPixelRatio(k);
    this.renderer.setSize(w, h, false);
    this.pellicule.dimensionner(Math.floor(w * k), Math.floor(h * k));
    this.camera.aspect = w / h;
    // un champ large sans déformer les bords : resserré sur un écran large, élargi sur un téléphone tenu debout
    this.champ = borne(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(44)) / this.camera.aspect) * 180 / Math.PI, 52, 74);
    this.cadrer();
    this.mirer();
    this.salir(3);
  }
  // La taille du miroir : grande là où l'on voit le bassin ; ailleurs les sols polis ne rendent qu'un reflet flou, une petite suffit
  mirer() {
    const { width: w, height: h } = this.canvas, m = Math.min(0.5, (telephone ? 420 : this.salle === 'hall' || this.salle === 'porche' ? 960 : 560) / w), W = Math.max(8, Math.round(w * m)), H = Math.max(8, Math.round(h * m));
    if (this.cible.width !== W || this.cible.height !== H) this.cible.setSize(W, H);
    commun.tailleReflet.value.set(W, H);
  }

  decaler(dx, dy) { this.decalage = [dx, dy]; this.cadrer(); this.salir(3); }
  // l'image glisse vers son milieu, et retrouve son champ habituel ; sens -1 : elle en repart, vers la vue d'un tirage
  recentrer(dure = 1.8, sens = 1, attente = 0) { this.recentrage = { t: this.recentrage?.t ?? (sens > 0 ? 0 : 1), sens, dure: calme ? 0.01 : dure, attente }; }
  cadrer() {      // l'image est décalée sans incliner la tête : les cadres restent droits
    const w = innerWidth, h = innerHeight, repos = [0, h * (this.camera.aspect < 0.8 ? 0.07 : 0.042)], [dx, dy] = this.decalage?.some(Boolean) ? this.decalage : repos, r = this.recentrage;
    const k = r ? doux(0, 1, r.t) : 0;
    this.camera.fov = this.ouverture ? this.ouverture + (this.champ - this.ouverture) * k : this.champ;      // l'accueil a le champ de son image
    this.camera.setViewOffset(w, h, dx + (repos[0] - dx) * k, dy + (repos[1] - dy) * k, w, h);
    this.camera.updateProjectionMatrix();
  }

  // ---------- Déplacements ----------
  poser(x, z, cap, tangage = 0, y, seuil = false) {
    const pied = this.sol.suivre(x, z, (y ?? this.plan.oeil) - this.plan.oeil);
    y ??= this.plan.oeil + pied;
    this.trajet = null; this.arrive = null; this.face = null; this.seuil = seuil; this.orbite = null; this.vel.set(0, 0, 0);
    this.hauteur = y; this.envie.molette = 0;
    this.immobile = 0;      // les images d'avant ne s'ajoutent plus à celles d'ici : la salle que l'on quitte restait en transparence (dessiner)
    this.pose.pos.set(x, y, z);
    this.pose.cap = this.vise.cap = cap; this.pose.tangage = this.vise.tangage = tangage;
    this.changer(true); this.salir(3);
  }
  // devant une photo : le regard à la hauteur de son centre, bien en face, pour que le cadre soit parfaitement droit
  placer(p) { this.poser(p.x, p.z, p.cap, 0, p.y); this.face = p.oeuvre; this.changer(true); }
  // en arrivant dans une salle : son plus beau point de vue. L'entrée en a trois, selon la forme de l'écran : les mots de Thomas
  // et l'arche ; les mots et le début de l'arche ; sur un téléphone, l'arche de face (mêmes limites que dans index.html)
  arrivee(id, depuis) {
    // en revenant d'une salle : au bord du bassin, face à la plus belle vue ; dans l'entrée, devant les mots de Thomas, là où
    // l'écran les montre en entier (« mots » : le mur, leur largeur, leur hauteur)
    const s = this.plan.salles[id], retour = s.retours?.[depuis], forme = this.camera.aspect;
    const [x, z, cap, tangage = 0] = retour ?? (s.etroit && forme >= 0.667 ? (forme < 1.25 ? s.etroit : s.entree) : (forme < 0.8 && s.debout) || s.entree);
    return { x: retour && s.mots ? s.mots[0] + this.reculPour(s.mots.slice(1)) : x, z, cap, tangage, y: this.plan.oeil };
  }
  entrer(id, a = this.arrivee(id)) { this.poser(a.x, a.z, a.cap, a.tangage, a.y, true); this.changer(true); }
  // quelques pas en arrière depuis une photo, toujours face à elle, pour voir la salle
  recul(index) {
    const { salle, c } = this.musee.oeuvres[index], loin = p => Math.hypot(p[0] - c.x, p[1] - c.z);
    if (salle !== 'hall') return this.arrivee(salle);
    const [x, z, cap, tangage = 0] = Object.values(this.plan.salles.hall.retours).reduce((a, b) => loin(b) < loin(a) ? b : a);
    return { x, z, cap, tangage, y: this.plan.oeil };
  }
  // la photo devant laquelle on est posé, ou vers laquelle on marche
  get posee() { return this.trajet && !this.trajet.libre ? this.trajet.oeuvre : this.face; }
  // le regard suit un peu le doigt, sans quitter la photo ; 0 : on revient bien en face
  pencher(d) { if (this.trajet || this.face === null) return; const n = this.musee.oeuvres[this.face].n; this.vise.cap = this.pose.cap + ecartAngle(this.pose.cap, Math.atan2(n.x, n.z)) + borne(d, -0.5, 0.5); this.salir(); }

  // vers : ce que l'on regarde en marchant ({ c, n }) ; droit : par-dessus les meubles, sans les contourner
  marcher(x, z, { cap = null, tangage = 0, oeuvre = null, vers = null, y = this.plan.oeil, sol = 0, seuil = false, reculer = false, droit = false } = {}) {
    const p = this.pose.pos, pied = this.sol.pied, pts = droit ? [[p.x, p.z], [x, z]] : this.sol.chemin([p.x, p.z], [x, z, sol]);
    if (!pts) return false;
    const cumul = [0];
    for (let i = 1; i < pts.length; i++) cumul.push(cumul[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const long = cumul.at(-1), tour = cap === null ? 0 : Math.abs(ecartAngle(this.pose.cap, cap));
    this.vel.set(0, 0, 0); this.face = null; this.seuil = seuil;
    const duree = borne(Math.max(0.7 + long / 2.5 - Math.max(0, long - 8) * 0.22, tour * 0.8 + 0.5), 0.9, 9);
    this.trajet = { y0: this.pose.pos.y - pied, y, pied, pts, cumul, long, t: 0, duree, tan0: this.pose.tangage, cap, tangage, oeuvre, vers: oeuvre !== null ? this.musee.oeuvres[oeuvre] : vers, reculer, libre: false, tourne: 0 };
    this.salir();
    return true;
  }
  // au doigt, une marche finit tournée vers la photo la plus proche du chemin pris
  regardVers(x, z) {
    const p = this.pose.pos, sens = Math.hypot(x - p.x, z - p.z) > 0.6 ? Math.atan2(p.x - x, p.z - z) : this.pose.cap;
    let mieux = null;
    for (const { c, n } of this.salle === 'salon' && this.musee.tiree ? [this.musee.tiree] : this.musee.oeuvres) {
      const vx = c.x - x, vz = c.z - z, d = Math.hypot(vx, vz), cap = Math.atan2(-vx, -vz), e = Math.abs(ecartAngle(sens, cap)), note = e + d * 0.07;
      if (d < 1.2 || d > 9 || e > 1 || -(vx * n.x + vz * n.z) / d < 0.35 || note > (mieux?.note ?? 9) || !this.sol.voit([x, z], [c.x + n.x * 0.1, c.z + n.z * 0.1])) continue;
      mieux = { note, cap };
    }
    return mieux?.cap ?? null;
  }
  longueurVers(x, z) {
    const pts = this.sol.chemin([this.pose.pos.x, this.pose.pos.z], [x, z]);
    return pts ? pts.reduce((s, p, i) => i ? s + Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0, 0) : Infinity;
  }
  surLeChemin(s) {
    const { pts, cumul } = this.trajet;
    let i = 1;
    while (i < pts.length - 1 && cumul[i] < s) i++;
    const t = borne((s - cumul[i - 1]) / (cumul[i] - cumul[i - 1] || 1), 0, 1);
    return [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t];
  }

  // Le bon recul devant un cadre : entier à l'écran, avec de l'air autour
  reculPour([large, haut]) {
    const tv = Math.tan(THREE.MathUtils.degToRad(this.champ / 2)), th = tv * this.camera.aspect, debout = this.camera.aspect < 0.8, couche = innerHeight < 500;
    return Math.max(haut / 2 / (tv * (debout ? 0.58 : couche ? 0.60 : 0.645)), large / 2 / (th * (debout ? 0.93 : 0.62)), 1.2);
  }
  // … et bien en face
  devantPhoto(index, air = 1) {
    // plus près que devant un tirage du salon, qui a besoin de place pour ses cotes ; debout, la photo tient déjà toute la largeur
    const o = this.musee.oeuvres[index], cap = Math.atan2(o.n.x, o.n.z), ideal = air * (this.camera.aspect < 0.8 ? 1 : 0.84) * this.reculPour(o.cadre);
    for (const e of [0, 0.35, -0.35, 0.7, -0.7]) for (let d = ideal; d > Math.max(0.8, ideal * 0.55); d -= 0.05) {
      const x = o.c.x + o.n.x * d + o.droite.x * e, z = o.c.z + o.n.z * d + o.droite.z * e;
      if (this.sol.libre(x, z) && this.sol.voit([x, z], [o.c.x + o.n.x * 0.1, o.c.z + o.n.z * 0.1])) return { x, z, cap, y: o.c.y, tangage: 0, oeuvre: index };
    }
    return { ...this.arrivee(o.salle), tangage: 0, oeuvre: index };
  }
  // devant le tirage du salon : au plus près d'où on le voit en entier, là où les meubles laissent la place de se tenir
  devantTirage() {
    const { c, n, papier, cadre } = this.musee.tiree, p = { cap: Math.atan2(n.x, n.z), tangage: 0, y: c.y };
    let d = this.reculPour(papier.map(cm => cm / 100 + 2 * cadre));
    while (d < 5 && !this.sol.libre(c.x + n.x * d, c.z + n.z * d)) d += 0.05;
    return { ...p, x: c.x + n.x * d, z: c.z + n.z * d };
  }

  regarder(dcap, dtan) {
    if (this.trajet) this.trajet.libre = true;
    this.seuil = false; this.face = null;
    this.vise.cap += dcap;
    this.vise.tangage = borne(this.vise.tangage + dtan, telephone ? -0.7 : -1.15, telephone ? 0.95 : 1.3);
    this.salir();
  }
  arreter() { this.trajet = null; this.vise.cap = this.pose.cap; this.vise.tangage = this.pose.tangage; }

  // ---------- Autour d'un tirage (achat.js) ----------
  // On tourne autour de lui et l'on s'en approche sans jamais le quitter des yeux. a : l'angle, depuis sa face ; r : la
  // distance. va et vr sont ceux que l'on demande (souris, doigts, clavier, clic au sol) ; la vue les rejoint en douceur
  // ici : on est déjà dans la pièce ; la vue part de là, et le regard revient vers le tirage
  entourer(o, ici = false) {
    const { orbite, pose: { pos, cap, tangage } } = this, depart = {};
    if (!orbite && ici) {
      const [a, r] = this.depuis(o, pos.x, pos.z);
      Object.assign(depart, { a, r, va: borne(a, ...o.angles), vr: borne(r * RETRAIT, o.pres, o.loin), vif: 4, venue: { pos: pos.clone(), cap, tangage, t: 0 } });
      this.poser(pos.x, pos.z, cap, tangage, pos.y, true);
      this.recentrer(1, -1);
    } else if (!orbite) this.poser(o.c.x + o.n.x * o.loin, o.c.z + o.n.z * o.loin, Math.atan2(o.n.x, o.n.z), 0, o.oeil, true);
    if (this.recentrage?.sens > 0) this.recentrage = null;
    this.orbite = { a: 0, va: 0, r: o.loin, vr: o.loin, vif: 9, ...orbite, ...depart, ...o };
    this.autour();
  }
  // la fenêtre se ferme : on marche librement. On garde sa place ; mais on se tient dans la pièce, ni sur le pas de sa porte ni
  // au-dessus d'un meuble. Le regard ne quitte pas le tirage
  liberer() {
    const { c } = this.orbite, { pos, cap } = this.pose, r = Math.hypot(pos.x - c.x, pos.z - c.z), la = d => [c.x + (pos.x - c.x) * d / r, c.z + (pos.z - c.z) * d / r];
    let d = r / RETRAIT;
    while (d < 5.9 && !this.sol.libre(...la(d))) d += 0.05;
    const [x, z] = la(d);
    this.orbite = null;
    this.recentrer(1);
    if (calme) return this.poser(x, z, cap, 0, this.plan.oeil, true);
    this.marcher(x, z, { droit: true });
    this.trajet.libre = true;
  }
  depuis({ c, n }, x, z) { const vx = x - c.x, vz = z - c.z; return [Math.atan2(vx * n.z - vz * n.x, vx * n.x + vz * n.z), Math.hypot(vx, vz)]; }      // un point de la pièce, vu du tirage : angle et distance
  cibler(a, r, vif = 4) { Object.assign(this.orbite, { va: borne(a, ...this.orbite.angles), vr: borne(r, 1, this.orbite.loin), vif }); this.salir(); }
  tourner(da, vif = 16) { if (this.orbite) this.cibler(this.orbite.va + da, this.orbite.vr, vif); }
  approcher(k) { if (!this.orbite) return; const { va, vr } = this.orbite, d = this.distance(va, vr) * k; this.cibler(va, k > 1 ? Math.max(vr, d) : d, 10); }
  rejoindre(x, z) { this.cibler(...this.depuis(this.orbite, x, z)); }
  get ecarte() { const o = this.orbite; return !!o && (Math.abs(o.va) > 0.03 || o.vr < o.loin - 0.1); }
  // la pièce a des murs : à quelle distance du tirage on peut se tenir de ce côté
  distance(a, r) { const { fond, large } = this.orbite, c = Math.cos(a); return borne(r, 1 / c, Math.min(fond / c, large / Math.max(1e-6, Math.abs(Math.sin(a))))); }
  graviter(dt) {
    const o = this.orbite, { avant, cote, tour } = this.envie, { venue } = o;
    if (venue && (calme || (venue.t += dt) >= 1)) o.venue = null;
    if (tour || cote) this.tourner((tour || cote) * dt * 0.9);
    if (avant) this.approcher(Math.exp(-avant * dt));
    const da = o.va - o.a, dr = this.distance(o.va, o.vr) - o.r, k = calme || Math.abs(da) < 3e-4 && Math.abs(dr) < 1e-3 ? 1 : 1 - Math.exp(-dt * o.vif);
    if (!da && !dr && !venue) return false;
    o.a = k === 1 ? o.va : o.a + da * k;
    o.r = this.distance(o.a, k === 1 ? o.vr : o.r + dr * k);
    this.autour();
    return true;
  }
  autour() {      // de près, l'œil monte à la hauteur du tirage, et l'image se centre sur lui
    const { c, n, a, r, loin, oeil, gauche, haut, milieu, venue } = this.orbite, { pose, vise } = this, p = 1 - doux(2.4, loin, r), cos = Math.cos(a) * r, sin = Math.sin(a) * r;
    pose.pos.set(c.x + n.x * cos + n.z * sin, oeil + (c.y - oeil) * p, c.z + n.z * cos - n.x * sin);
    let cap = Math.atan2(pose.pos.x - c.x, pose.pos.z - c.z), tangage = 0;
    if (venue) { const m = 1 - doux(0, 1, venue.t); pose.pos.lerp(venue.pos, m); cap += ecartAngle(cap, venue.cap) * m; tangage = venue.tangage * m; }
    this.hauteur = pose.pos.y;
    pose.cap = vise.cap = cap; pose.tangage = vise.tangage = tangage;
    this.decaler(gauche, haut + (milieu - haut) * p);
  }

  // ---------- Ce que l'on touche ----------
  // Au doigt, on vise large : le cadre et ses abords comptent pour la photo, et toucher un mur fait avancer vers lui
  viserDoigt(px, py) {
    const q = this.viser(px, py);
    if (['oeuvre', 'salle', 'eau', 'tirage', 'canard', 'secrete', 'console'].includes(q?.genre)) return q;
    let mieux = null, note = 24;
    for (const i of this.parSalle[this.salle] ?? []) {
      const o = this.musee.oeuvres[i], xs = [], ys = [];
      if (o.n.dot(this.camera.position.clone().sub(o.c)) < 0.1 || !this.sol.voit([this.pose.pos.x, this.pose.pos.z], [o.c.x + o.n.x * 0.1, o.c.z + o.n.z * 0.1])) continue;
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        const p = o.c.clone().addScaledVector(o.droite, a * o.cadre[0] / 2).setY(o.c.y + b * o.cadre[1] / 2).applyMatrix4(this.camera.matrixWorldInverse);
        if (p.z > -0.1) break;
        p.applyMatrix4(this.camera.projectionMatrix);
        xs.push((p.x + 1) / 2 * innerWidth); ys.push((1 - p.y) / 2 * innerHeight);
      }
      if (xs.length < 4) continue;
      const d = Math.hypot(Math.max(Math.min(...xs) - px, px - Math.max(...xs), 0), Math.max(Math.min(...ys) - py, py - Math.max(...ys), 0));
      if (d < note) { note = d; mieux = i; }
    }
    if (mieux !== null) return { genre: 'oeuvre', index: mieux };
    if (q) return q;
    const t = this.rayon.intersectObjects(this.musee.cibles, false)[0], v = this.rayon.ray.direction, l = Math.hypot(v.x, v.z), { x, z } = this.pose.pos;
    if (l < 0.2) return null;
    let d = 0;
    for (const max = this.salle === 'secrete' ? 2.5 : Math.min(5, t ? t.distance * l - 1.4 : 5); d + 0.1 <= max && this.sol.libre(x + v.x / l * (d + 0.1), z + v.z / l * (d + 0.1));) d += 0.1;
    return d < 0.5 ? null : { genre: 'sol', x: x + v.x / l * d, z: z + v.z / l * d };
  }
  viser(px, py) {
    this.rayon.setFromCamera(new THREE.Vector2(px / innerWidth * 2 - 1, 1 - py / innerHeight * 2), this.camera);
    const t = this.rayon.intersectObjects(this.musee.cibles, false)[0], { origin: o, direction: r } = this.rayon.ray, loin = t ? t.distance : 60;
    const u = t?.object.userData, sol = t && !u.eau && u.oeuvre === undefined && t.point.y < 0.02 && t.face.normal.y > 0.9 ? [t.point.x, t.point.z] : null;
    if (u?.oeuvre !== undefined) return { genre: 'oeuvre', index: u.oeuvre, distance: t.distance };
    if (u?.tirage) return { genre: 'tirage' };
    if (u?.canard) return { genre: 'canard', index: t.instanceId };
    if (u?.secrete) return { genre: 'secrete' };
    if (u?.console && o.y > 0.4) return { genre: 'console' };
    if (u?.vers) return { genre: 'salle', id: u.vers };
    // le regard passe-t-il par une porte ? un clic y mène, d'un seul coup
    for (const p of this.sol.portes) {
      const [ox, dx, oa, da] = p.axe === 'x' ? [o.x, r.x, o.z, r.z] : [o.z, r.z, o.x, r.x], k = (p.d - ox) / dx;
      if (k < 0.05 || k > loin + 0.5 || Math.abs(dx) < 1e-4) continue;
      const a = oa + da * k, y = o.y + r.y * k;
      if (a < p.a0 || a > p.a1 || y < -0.05 || y > HAUT_PORTE) continue;
      const vers = p.salles[0] === this.salle ? p.salles[1] : p.salles[1] === this.salle ? p.salles[0] : this.sol.salleEn(o.x + r.x * (k + 0.8), o.z + r.z * (k + 0.8));
      if (!vers) continue;
      const id = sol && this.sol.salleEn(...sol);
      if (id && id === vers && (vers === 'hall' || t.distance > 6)) break;      // un point précis du sol, plus loin dans la salle d'à côté
      return { genre: 'salle', id: vers };
    }
    if (u?.eau) return { genre: 'eau', x: t.point.x, z: t.point.z };
    if (this.salle === 'secrete') return this.sol.viserEtage?.(o, r) ?? null;
    if (sol) {
      const k = this.sol.proche(...sol, 1, 5), kk = this.sol.proche(...sol, 4, 5);      // un peu au large du mur, si c'est tout près
      if (k >= 0) { const p = kk >= 0 ? this.sol.point(kk) : this.sol.point(k); return { genre: 'sol', x: p[0], z: p[1], vx: sol[0], vz: sol[1] }; }
    }
    return null;
  }
  montrerRepere(p) {
    const voulu = p ? 0.75 : 0, f = this.repere.material.uniforms.force;
    if (p) { this.repere.position.set(p.vx ?? p.x, 0.014 + (p.vy ?? 0), p.vz ?? p.z); this.repere.updateMatrix(); this.repere.updateMatrixWorld(true); }
    if (p || f.value) { f.value = voulu; this.repere.visible = voulu > 0; this.salir(); }
  }
  // Un doigt dans l'eau
  onde(x, z, force = 0.16) {
    const o = commun.ondes.value;
    this.prochaine = ((this.prochaine ?? -1) + 1) % o.length;
    o[this.prochaine].set(x, z, commun.temps.value, force);
    this.salir();
  }

  // Ce que l'on voit d'ici : la salle où l'on est, puis, de porte en porte, celles que chaque ouverture laisse voir. Le reste
  // n'est pas dessiné. bas : jusqu'où descend une ouverture (dans le miroir du sol, on regarde d'en dessous). Rien : tout montrer
  vues(camera, bas) {
    const { sol, pose: { pos: { x, z } } } = this, vues = new Set();
    if (this.salle === 'secrete' || z > 15.6 && Math.abs(x) < 1.5) return null;
    const ici = sol.salleEn(x, z), seuil = sol.portes.filter(p => { const [u, v] = p.axe === 'x' ? [x, z] : [z, x]; return Math.abs(u - p.d) < p.long && v > p.a0 - 0.5 && v < p.a1 + 0.5; });
    if (!ici && !seuil.length) return null;
    const M = this.regard.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements, coins = [[0, 0], [1, 0], [1, 1], [0, 1]];
    // le rectangle de l'écran qu'occupe un bout de la porte (à u du nord ou de l'ouest), pris dans celui d'où l'on regarde
    const cadrer = (p, u, f) => {
      const P = coins.map(([i, j]) => { const v = i ? p.a1 + 0.03 : p.a0 - 0.03, y = j ? HAUT_PORTE + 0.06 : bas, [X, Z] = p.axe === 'x' ? [u, v] : [v, u]; return [M[0] * X + M[4] * y + M[8] * Z + M[12], M[1] * X + M[5] * y + M[9] * Z + M[13], M[3] * X + M[7] * y + M[11] * Z + M[15]]; });
      let x0 = 9, y0 = 9, x1 = -9, y1 = -9;
      const voir = ([a, b, w]) => { x0 = Math.min(x0, a / w); x1 = Math.max(x1, a / w); y0 = Math.min(y0, b / w); y1 = Math.max(y1, b / w); };
      P.forEach((a, i) => { const b = P[(i + 1) % 4]; if (a[2] > 0.02) voir(a); if (a[2] > 0.02 !== b[2] > 0.02) { const t = (0.02 - a[2]) / (b[2] - a[2]); voir([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.02]); } });
      const q = [Math.max(x0 - 0.01, f[0]), Math.max(y0 - 0.01, f[1]), Math.min(x1 + 0.01, f[2]), Math.min(y1 + 0.01, f[3])];
      return q[0] < q[2] && q[1] < q[3] ? q : null;
    };
    const entrer = (id, f, venue) => {
      vues.add(id);
      for (const p of sol.portes) {
        if (p === venue || !p.salles.includes(id)) continue;
        const a = cadrer(p, p.d - p.mur, f), b = cadrer(p, p.d + p.mur, f), autre = p.salles[p.salles[0] === id ? 1 : 0], g = a && b && [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
        if (g && g[0] < g[2] && g[1] < g[3]) entrer(autre, g, p); else if (a || b) vues.add(autre);      // de biais, on ne voit d'elle que l'épaisseur du mur, qui lui appartient
      }
    };
    const tout = [-1, -1, 1, 1];
    if (ici) entrer(ici, tout);
    for (const p of seuil) for (const id of p.salles) entrer(id, tout, p);
    for (const id of this.musee.neuves) vues.add(id);      // une salle qui vient d'être bâtie se dessine une fois, où que l'on regarde : la carte graphique la prépare
    return vues;
  }
  // Dessine en ne montrant que ces salles
  cacherAutour(vues, action) {
    const { groupes } = this.musee, caches = [];
    if (vues) for (const id in groupes) if (groupes[id].visible && !vues.has(id)) { groupes[id].visible = false; caches.push(groupes[id]); }
    action();
    for (const g of caches) g.visible = true;
  }

  // Salle et photo devant soi
  trier() {      // la salle où l'on est se dessine d'abord : ce qu'elle cache des autres ne coûte plus rien
    for (const [nom, g] of Object.entries(this.musee.groupes)) g.renderOrder = nom === this.salle ? 0 : nom === 'hall' ? 1 : 2;
  }
  changer(force) {
    const { x, z } = this.pose.pos, id = this.sol.salleEn(x, z) ?? this.salle;
    if (id !== this.salle) {
      this.salle = id;
      this.trier();
      this.surSalle(id);
      this.musee.batir(id).then(() => { this.musee.affiner(id); this.musee.preciser(id).then(() => this.musee.preciser('hall')); }).catch(() => {});
    }
    if (force) commun.expo.value = this.expoVoulue();
    let mieux = null;
    if (this.seuil) mieux = null;      // on vient d'entrer : la salle d'abord
    else if (this.face !== null) mieux = this.face;
    else if (this.trajet?.oeuvre != null && !this.trajet.libre) mieux = this.trajet.oeuvre;
    else if (!telephone) {      // sur un téléphone, l'étiquette ne vient que si l'on est posé devant la photo : balayer passe alors à la suivante
      let note = Infinity;
      const vx = -Math.sin(this.pose.cap), vz = -Math.cos(this.pose.cap);
      for (const i of this.parSalle[this.salle] ?? []) {
        const o = this.musee.oeuvres[i], dx = o.c.x - x, dz = o.c.z - z, d = Math.hypot(dx, dz), angle = Math.acos(borne((dx * vx + dz * vz) / d, -1, 1));
        const face = -(dx * o.n.x + dz * o.n.z) / d;
        if (d > Math.max(3.3, 2.1 * Math.max(...o.cadre)) || angle > 0.36 || face < 0.4) continue;
        if (angle + d * 0.03 < note) { note = angle + d * 0.03; mieux = i; }
      }
    }
    if (mieux !== this.devant) {
      this.devant = mieux;
      if (mieux !== null) {      // la photo que l'on regarde passe en premier, puis ses deux voisines
        const l = this.parSalle[this.musee.oeuvres[mieux].salle], k = l.indexOf(mieux);
        this.musee.montrer(this.musee.oeuvres[mieux], telephone ? 960 : this.canvas.width > 2300 ? 2560 : 1600).then(() => {      // sur un très grand écran, le plus grand fichier
          if (this.devant === mieux && !telephone) for (const j of [k + 1, k - 1]) if (l[j] !== undefined) this.musee.montrer(this.musee.oeuvres[l[j]], 1600);
        });
      }
      this.surOeuvre(mieux);
    }
    this.surPose();
  }
  expoVoulue() {
    const s = this.plan.salles[this.salle] ?? this.plan.salles.hall, k = commun.nuit.value, m = e => Math.exp(Math.log(e[0]) * (1 - k) + Math.log(e[1]) * k), { x, z } = this.pose.pos;
    if (this.salle !== 'hall') return m(s.expo);
    const c = 1 - doux(5.4, 8.2, Math.max(Math.abs(x), Math.abs(z)));      // en plein ciel, l'œil se ferme
    return Math.exp(Math.log(m(s.expo)) * (1 - c) + Math.log(m(s.expo_cour)) * c);
  }

  // La place exacte d'une photo à l'écran, vue d'ici ; rien si l'on n'est pas bien en face
  placeDe(o) {
    const coin = (a, b) => { const p = o.c.clone().addScaledVector(o.n, o.recul).addScaledVector(o.droite, a * o.w / 2); p.y += b * o.h / 2; p.project(this.camera); return [(p.x + 1) / 2 * innerWidth, (1 - p.y) / 2 * innerHeight]; };
    const [x, y] = coin(-1, 1), [x1, y1] = coin(1, -1), [x2, y2] = coin(1, 1);
    return Math.abs(y2 - y) < 0.3 && Math.abs(x2 - x1) < 0.3 ? [x, y, x1 - x, y1 - y] : null;
  }
  // Dès qu'on s'arrête devant une photo, elle se pose exactement sur celle de la 3D, tirée de son plus grand fichier et réduite au
  // point près pour cet écran (nette.js)
  affinerDevant() {
    const o = this.face === null ? null : this.musee.oeuvres[this.face], u = o?.mesh?.material.uniforms;
    const la = o && !this.trajet && !this.orbite && !this.recentrage && !this.fige && this.immobile > 6 && u?.propre.value === 1 && u.voile.value === 1 ? this.face : null;
    if (la === this.finePour) return;
    this.finePour = la;
    this.fine.classList.remove('la');
    const place = la === null ? null : this.placeDe(o);
    if (!place) return;
    // la zone rendue déborde un peu, sans rien y mettre : ses bords tombent sur des points entiers, pour la page comme pour
    // l'écran (à 125 %, tous les quatre points). Sinon le navigateur l'étire d'un rien, et elle est floue
    const d = devicePixelRatio, [x, y, w, h] = place, m = [1, 2, 3, 4, 5, 8, 10, 20].find(q => Math.abs(q * d - Math.round(q * d)) < 1e-3) ?? 1;
    const [g, t] = [x, y].map(q => Math.floor(q / m) * m), [l, b] = [Math.ceil((x + w) / m) * m - g, Math.ceil((y + h) / m) * m - t], taille = [Math.round(l * d), Math.round(b * d)];
    // un téléphone n'a ni la mémoire ni le forfait des plus grands fichiers : le sien reste bien plus fin que son écran
    const adresse = (v, large) => new URL(`${IMG}${v.photo}-${telephone || navigator.connection?.saveData ? this.musee.largeurDe(v, large * 1.4) : v.tailles.at(-1)}.webp`, location.href).href;
    this.reduire(adresse(o, w * d), [x - g, y - t, w, h].map(q => q * d), taille).then(image => {
      if (this.finePour !== la) return image.close();
      const toile = this.fine.firstElementChild;
      [toile.width, toile.height] = taille;
      toile.getContext('bitmaprenderer').transferFromImageBitmap(image);
      this.fine.style.cssText = `width:${l}px;height:${b}px;transform:translate(${g}px,${t}px);--photo:${y - t}px ${g + l - x - w}px ${t + b - y - h}px ${x - g}px`;
      this.fine.classList.add('la');
      if (navigator.connection?.saveData) return;
      const voisines = this.parSalle[o.salle], k = voisines.indexOf(la);      // elles seront prêtes quand on y passera
      for (const j of [k + 1, k - 1]) if (voisines[j] !== undefined) { const p = this.musee.oeuvres[voisines[j]]; new Image().src = adresse(p, Math.min(w, h) * d * (p.w > p.h ? 1.4 : 1)); }
    }).catch(() => {});      // sans réseau, celle de la 3D reste
  }
  async reduire(adresse, place, taille) {
    if (this.reducteur === undefined) {
      this.reducteur = null; this.attentes = new Map(); this.demandes = 0;
      try {
        if (typeof OffscreenCanvas !== 'undefined') this.reducteur = new Worker(new URL('./nette.js?v=43', import.meta.url));
        if (this.reducteur) { this.reducteur.onmessage = ({ data: { n, image } }) => { this.attentes.get(n)?.(image); this.attentes.delete(n); }; this.reducteur.onerror = () => { this.reducteur = null; for (const f of this.attentes.values()) f(); this.attentes.clear(); }; }
      } catch { /* vieux navigateur : il réduit lui-même */ }
    }
    const image = this.reducteur && await new Promise(f => { const n = ++this.demandes; this.attentes.set(n, f); this.reducteur.postMessage({ n, adresse, place, taille }); });
    if (image) return image;
    const photo = await createImageBitmap(await fetch(adresse).then(r => r.ok ? r.blob() : Promise.reject())), toile = Object.assign(document.createElement('canvas'), { width: taille[0], height: taille[1] }), c = toile.getContext('2d');
    c.imageSmoothingQuality = 'high';
    c.drawImage(photo, ...place);
    return createImageBitmap(toile);
  }

  // Un pas de plus : au bout d'un trajet, ou en marchant soi-même. Dit si l'on a bougé
  marche(dt) {
    const { pose, vise, envie, vel } = this;
    let bouge = false;
    if (envie.avant || envie.cote || Math.abs(envie.molette) > 0.01) {
      if (this.trajet) this.arreter();
      this.seuil = false; this.face = null; this.hauteur = this.plan.oeil + this.sol.pied;
      this.surMarche?.();
    }
    if (envie.tour) { this.seuil = false; this.face = null; vise.cap -= envie.tour * dt * 1.7; if (this.trajet) this.trajet.libre = true; }
    let vitesseTour = this.trajet ? 9 : 15;
    if (this.trajet) {
      const T = this.trajet, u = Math.min(1, (T.t += dt) / T.duree), e = u * u * u * (u * (u * 6 - 15) + 10), s = e * T.long;
      let x = 0, z = 0;
      for (const k of [-0.5, -0.25, 0, 0.25, 0.5]) { const m = Math.min(s, T.long - s), r = m < 0.5 ? k * m / 0.5 : k, p = this.surLeChemin(s + r); x += p[0] / 5; z += p[1] / 5; }
      pose.pos.x = x; pose.pos.z = z;
      T.pied += (this.sol.suivre(x, z, this.sol.pied) - T.pied) * (1 - Math.exp(-dt * 10));
      pose.pos.y = this.hauteur = T.y0 + (T.y - T.y0) * doux(0.35, 1, u) + (u < 1 ? T.pied : this.sol.pied);
      if (!T.libre) {
        // on regarde où l'on va ; dès que la photo est en vue, on ne la quitte plus des yeux
        const o = T.vers, p = this.surLeChemin(Math.min(T.long, s + 1.7)), d = Math.hypot(p[0] - x, p[1] - z);
        if (d > 0.4) T.route = Math.atan2(x - p[0], z - p[1]);
        let but = T.route ?? T.cap ?? pose.cap;
        if (o) {
          const ici = [x, z], la = [o.c.x + o.n.x * 0.15, o.c.z + o.n.z * 0.15];
          T.vue = T.vue || this.sol.voit(ici, la);
          if (T.vue || T.reculer) but = T.reculer ? T.cap : Math.atan2(x - o.c.x, z - o.c.z);
        }
        if (T.cap !== null) but += ecartAngle(but, T.cap) * (T.long < 1.2 ? 1 : doux(o ? 0.55 : 0.6, 0.95, u));
        // la tête tourne sans à-coup : départ et arrivée doux, vitesse limitée
        const ecart = ecartAngle(vise.cap, but), v = borne(ecart * 3.2, -1.9, 1.9);
        T.tourne += (v - T.tourne) * (1 - Math.exp(-dt * 7));
        vise.cap += u > 0.93 && T.cap !== null ? ecartAngle(vise.cap, T.cap) * (1 - Math.exp(-dt * 9)) : T.tourne * dt;
        vise.tangage = T.tan0 * (1 - doux(0, 0.4, u)) + T.tangage * doux(0.5, 1, u);
        vitesseTour = 14;
      }
      bouge = true;
      if (u >= 1 && (T.libre || T.cap === null || Math.abs(ecartAngle(pose.cap, T.cap)) < 0.012 || T.t > T.duree + 1.2)) {
        this.trajet = null; this.arrive = T;
        if (T.cap !== null && !T.libre) vise.cap = pose.cap + ecartAngle(pose.cap, T.cap);
        if (T.oeuvre !== null && !T.libre) this.face = T.oeuvre;
      }
    } else {
      const v = envie.vite ? 4.4 : 2.4, s = Math.sin(pose.cap), c = Math.cos(pose.cap), n = Math.max(1, Math.hypot(envie.avant, envie.cote));
      const wx = (-s * envie.avant + c * envie.cote) / n * v - s * envie.molette, wz = (-c * envie.avant - s * envie.cote) / n * v - c * envie.molette;
      envie.molette *= Math.exp(-dt * 5);
      if (Math.abs(envie.molette) < 0.02) envie.molette = 0;
      const k = 1 - Math.exp(-dt * 8);
      vel.x += (wx - vel.x) * k; vel.z += (wz - vel.z) * k;
      if (!wx && !wz && vel.length() < 0.03) vel.set(0, 0, 0);
      if (vel.lengthSq()) { if (!this.sol.avancer(pose.pos, vel.x * dt, vel.z * dt)) vel.multiplyScalar(0.5); if (this.sol.pied) this.hauteur = this.plan.oeil + this.sol.pied; bouge = true; }
    }
    const k = 1 - Math.exp(-dt * vitesseTour), dc = vise.cap - pose.cap, dp = vise.tangage - pose.tangage;
    if (Math.abs(dc) + Math.abs(dp) > 2e-4) { pose.cap += dc * k; pose.tangage += dp * k; bouge = true; } else { pose.cap = vise.cap; pose.tangage = vise.tangage; }
    const dy = this.hauteur - pose.pos.y;
    if (Math.abs(dy) > 1e-3) { pose.pos.y += dy * (1 - Math.exp(-dt * 5)); bouge = true; } else pose.pos.y = this.hauteur;
    return bouge;
  }

  // ---------- Une image ----------
  pas(maintenant) {
    const brut = (maintenant - (this.avant ?? maintenant)) / 1000, dt = Math.min(brut, 0.1);
    this.avant = maintenant;
    if (!this.actif) return;
    const bouge = this.fige ? false : this.orbite ? this.graviter(dt) : this.marche(dt);
    if (bouge) { this.changer(); this.salir(2); this.immobile = 0; } else this.immobile++;
    this.enMarche = bouge;
    // à l'arrêt, l'image est toujours nette ; un appareil trop lent pour la suivre en dessine alors une sur quatre
    // (sauf dans la salle secrète : la même image en marchant et à l'arrêt, sans quoi tout y saute à chaque pas)
    const secrete = this.salle === 'secrete', net = !secrete && this.qualite > this.meilleure && this.immobile > 20;
    if (secrete !== !!this.enSecret) { this.enSecret = secrete; const q = this.ailleurs ?? this.meilleure; this.ailleurs = this.qualite; this.aTailler ||= q !== this.qualite; this.qualite = q; this.durees = []; this.suite = 0; }
    if (net !== this.net) { this.net = net; this.lent = false; this.durees = []; this.aTailler = true; }
    // textures en attente : une seule par image, dès qu'on s'arrête (ou au bout de trois secondes de marche)
    if (this.file.length && (this.immobile > 4 || maintenant - this.file[0][1] > 3000)) this.file.shift()[0]();
    // devant une photo, le reste de la salle baisse d'un ton
    const voulue = this.face !== null ? 1 : 0, da = voulue - commun.attention.value;
    if (voulue) { const o = this.musee.oeuvres[this.face]; commun.foyer.value.set(o.c.x, o.c.y, o.c.z, Math.hypot(...o.cadre) / 2 + 0.02); }
    if (Math.abs(da) > 0.004) { commun.attention.value += da * (1 - Math.exp(-dt * (voulue ? 3 : 6))); this.salir(); } else commun.attention.value = voulue;
    // les couleurs d'une photo sont exactes dès qu'on se tourne vers elle
    for (const o of this.musee.oeuvres) { const p = o.mesh?.material.uniforms.propre; if (!p) continue; const q = (o.index === this.devant ? 1 : 0) - p.value; if (Math.abs(q) > 0.01) { p.value += q * (1 - Math.exp(-dt * 4)); this.salir(); } else if (q) p.value += q; }
    if (this.arrive && !bouge) { const T = this.arrive; this.arrive = null; this.surArrivee(T); }
    if (this.recentrage) {
      const r = this.recentrage;
      if (r.attente > 0) r.attente -= dt; else r.t = borne(r.t + r.sens * dt / r.dure, 0, 1);
      if (r.t === (r.sens > 0 ? 1 : 0)) { this.recentrage = null; if (r.sens > 0) this.decalage = this.ouverture = null; }
      this.cadrer(); this.salir();
    }
    // la nuit tombe, le jour se lève
    if (this.heure !== this.nuitVoulue) { this.heure = calme ? this.nuitVoulue : this.heure < this.nuitVoulue ? Math.min(1, this.heure + dt / 3.6) : Math.max(0, this.heure - dt / 3.6); this.lune = true; }
    // des nuages passent devant le soleil ; l'eau, le vent et la poussière bougent
    if (!calme) {
      commun.temps.value += dt;
      const t = commun.temps.value, n = 0.5 + 0.5 * Math.sin(t * 0.11 + 1.3) * Math.sin(t * 0.047 + 0.6);
      this.nuage = 1.02 - 0.34 * doux(0.62, 0.98, n);
    }
    this.surPas?.(dt);      // surprises.js ; cachee : la lueur d'une porte couvre tout, on ne dessine rien (secrete.js)
    this.affinerDevant();
    this.musee.luminer(this.heure, this.nuage ?? 1);
    const expo = this.expoVoulue(), de = Math.log(expo / commun.expo.value);
    if (Math.abs(de) > 0.003) { commun.expo.value *= Math.exp(de * (1 - Math.exp(-dt * 2.2))); this.salir(); }
    if (!calme) { this.tic = ((this.tic ?? 0) + 1) % (net ? (this.lent ? 4 : 1) : !bouge && (telephone && (doigt || !this.enSecret) || this.immobile > 90 && !this.vivante) ? 2 : 1); if (!this.tic) this.salir(1); }      // à l'arrêt, là où seuls les rais et les nuages bougent, une image sur deux suffit
    if (calme && this.immobile === 6) this.salir(1);      // sans animations, rien d'autre ne redessine : l'image s'affine quand même (dessiner)
    if (this.aTailler) this.dimensionner();
    if (this.sale > 0 && !this.cachee) { this.sale--; this.dessiner(); this.mesurer(brut); } else this.suite = 0;
  }

  dessiner() {
    const { renderer, camera, miroir, pose, musee } = this;
    camera.position.copy(pose.pos);
    camera.rotation.set(pose.tangage, pose.cap, 0);
    if (this.tremble) { const t = commun.temps.value * 60; camera.position.y += this.tremble * Math.sin(t * 0.71) * Math.sin(t * 0.13); camera.rotation.z = this.tremble * 0.35 * Math.sin(t * 0.47) * Math.sin(t * 0.09); }      // secrete.js
    camera.updateMatrixWorld();
    musee.placerRais(camera.position);
    const secrete = !!musee.groupes.secrete?.visible, lisses = telephone ? 0 : 4;      // sans bords lissés, les lampes fines de la salle secrète clignotent dans le sol dès qu'on bouge
    this.pellicule.ranger(!secrete);
    if (this.cible.samples !== lisses) { this.cible.dispose(); this.cible.samples = lisses; }
    const ici = this.vues(camera, -0.05);
    this.vivante = !ici || ici.has('hall') || ici.has('salon');      // l'eau, le feuillage
    this.champVu.setFromProjectionMatrix(this.regard.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    if (commun.reflets.value && (secrete ? !telephone : musee.sols.some(s => musee.groupes[s.userData.salle]?.visible !== false && (!ici || !s.userData.salle || ici.has(s.userData.salle)) && this.champVu.intersectsObject(s)))) {
      this.mirer();
      miroir.position.set(camera.position.x, 2 * commun.plancher.value - camera.position.y, camera.position.z);
      miroir.rotation.order = 'YXZ';
      miroir.rotation.set(-pose.tangage, pose.cap, 0);
      miroir.projectionMatrix.copy(camera.projectionMatrix);
      miroir.projectionMatrix.elements[9] *= -1;      // le décalage vertical, vu dans le miroir
      miroir.projectionMatrixInverse.copy(miroir.projectionMatrix).invert();
      miroir.updateMatrixWorld();
      commun.mReflet.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(miroir.projectionMatrix).multiply(miroir.matrixWorldInverse);
      if (secrete) { const e = miroir.projectionMatrix.elements, n = this.pasReflet = (this.pasReflet ?? 0) % 8 + 1; e[8] += (halton(n, 2) - 0.5) * 2 / this.cible.width; e[9] += (halton(n, 3) - 0.5) * 2 / this.cible.height; }      // chaque image vise un peu à côté : ensemble, elles voient tout (suivre, pellicule.js)
      const repere = this.repere.visible;
      this.repere.visible = false;
      for (const s of musee.sols) s.visible = false;
      musee.feuiller(miroir.position, 0.6);
      commun.miroir.value = 1; commun.tReflet.value = null; musee.surMiroir?.(true);
      renderer.setRenderTarget(this.cible);
      renderer.clear();
      this.cacherAutour(this.vues(miroir, miroir.position.y), () => renderer.render(musee.scene, miroir));
      commun.miroir.value = 0; musee.surMiroir?.(false);
      commun.tReflet.value = secrete ? this.pellicule.suivre(this.cible, commun.mReflet.value, miroir.position, commun.plancher.value, this.immobile > 5 ? 0.04 : 0.12) : this.cible.texture;
      for (const s of musee.sols) s.visible = true;
      this.repere.visible = repere;
    }
    musee.feuiller(camera.position, 1);
    if (musee.groupes.hall?.visible && (!ici || ici.has('hall'))) musee.onduler();
    // Dans une salle où rien ne bouge, à l'arrêt, les images s'ajoutent, chacune décalée d'une fraction de point : les bords, les
    // joints et le grain des matières se dessinent bien plus finement qu'en marchant, sans rien coûter de plus
    const fixe = !this.vivante && this.immobile > 5 && !this.recentrage && !this.cachee;
    this.poses = fixe ? (this.poses ?? 0) + 1 : 0;
    commun.biais.value = fixe ? 0.6 : 1;
    if (fixe) {
      const n = this.poses % 16 + 1, e = camera.projectionMatrix.elements, [x, y] = [e[8], e[9]];
      e[8] += (halton(n, 2) - 0.5) * 2 / this.pellicule.w; e[9] += (halton(n, 3) - 0.5) * 2 / this.pellicule.h;
      this.cacherAutour(ici, () => this.pellicule.rendre(musee.scene, camera, Math.max(1 / this.poses, 1 / 16)));
      e[8] = x; e[9] = y;
      if (this.poses < 16) this.salir(1);
    } else this.cacherAutour(ici, () => this.pellicule.rendre(musee.scene, camera));
    if (musee.neuves.size) musee.preparees();
    this.surImage?.();
  }

  // Trop lent ? Des bords un peu moins lissés, puis moins de pixels, puis plus de halo ni de reflets : fluide partout. Mais un
  // ralentissement passager n'abîme pas la suite : si, à l'arrêt, l'appareil suit sans peine l'image la plus belle, il la garde
  mesurer(duree) {
    this.suite = (this.suite ?? 0) + 1;
    if (this.suite < 12 || duree > 0.5 || document.hidden || this.tremble) return;      // pendant le voyage dans le temps, la qualité ne bouge pas
    this.durees.push(duree);
    if (this.durees.length < 50) return;
    const m = this.durees.sort((a, b) => a - b)[25] / (telephone && !this.enMarche && !this.net ? 2 : 1);
    this.durees = [];
    if (this.net) {
      this.lent = m > 1 / 45;
      if (!this.lent && this.remontees < 4) { this.remontees++; this.qualite = this.meilleure; this.net = false; }
    } else if (this.enSecret && !this.enMarche && m < 1 / 55 && this.qualite > this.meilleure && this.remontees < 4) { this.remontees++; this.qualite--; this.aTailler = true; }      // là, pas de va-et-vient : on ne remonte qu'à l'arrêt, et peu de fois
    else if (m > 1 / 38 && this.pellicule.fine) { this.pellicule.finesse = 4; this.aTailler = true; }
    else if (m > 1 / 38 && this.qualite < QUALITES.length - 1) { this.qualite += m > 1 / 20 ? 2 : 1; this.qualite = Math.min(this.qualite, QUALITES.length - 1); this.aTailler = true; }
  }
}
