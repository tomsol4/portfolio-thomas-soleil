// Le visiteur : où il est, où il regarde, comment il marche. Et l'image : reflets du sol, œil qui s'habitue, finesse
// réglée sur la puissance de l'appareil. On ne redessine que si quelque chose a bougé.
import * as THREE from 'three';
import { commun, telephone } from './musee.js?v=29';

export const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MARGE = 0.34, PAS = 0.2, TAU = Math.PI * 2;
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const doux = (a, b, x) => { const t = borne((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const ecartAngle = (a, b) => { const d = (b - a) % TAU; return d > Math.PI ? d - TAU : d < -Math.PI ? d + TAU : d; };

// ---------- Où l'on peut marcher ----------
class Sol {
  constructor(plan) {
    this.salles = Object.entries(plan.salles).map(([id, s]) => {
      const pts = s.contour, c = pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
      const bords = pts.map((p, i) => {     // droites du contour, normale vers l'intérieur
        const q = pts[(i + 1) % pts.length], l = Math.hypot(q[0] - p[0], q[1] - p[1]);
        let n = [-(q[1] - p[1]) / l, (q[0] - p[0]) / l];
        if ((c[0] - p[0]) * n[0] + (c[1] - p[1]) * n[1] < 0) n = [-n[0], -n[1]];
        return [n[0], n[1], n[0] * p[0] + n[1] * p[1]];
      });
      return { id, bords, centre: c };
    });
    this.passages = plan.passages.map(p => p.rect).map(([x0, x1, z0, z1]) => this.traverse(x0, x1, z0, z1)
      ? [x0, x1, z0 + MARGE, z1 - MARGE] : [x0 + MARGE, x1 - MARGE, z0, z1]);
    this.obstacles = plan.obstacles.map(([x0, x1, z0, z1]) => [x0 - 0.3, x1 + 0.3, z0 - 0.3, z1 + 0.3]);
    this.x0 = -21; this.z0 = -17.4; this.nx = Math.ceil(42 / PAS); this.nz = Math.ceil(27 / PAS);
    this.grille = new Uint8Array(this.nx * this.nz);
    for (let j = 0; j < this.nz; j++) for (let i = 0; i < this.nx; i++) this.grille[j * this.nx + i] = this.libre(this.x0 + i * PAS, this.z0 + j * PAS) ? 1 : 0;
  }
  // un passage suit x s'il relie deux salles côte à côte : ses deux bouts sont alors dans des salles, à gauche et à droite
  traverse(x0, x1, z0, z1) {
    const z = (z0 + z1) / 2;
    return !!(this.salleEn(x0 + 0.05, z) && this.salleEn(x1 - 0.05, z)) && this.salleEn(x0 + 0.05, z) !== this.salleEn(x1 - 0.05, z);
  }
  salleEn(x, z, marge = 0) { return this.salles.find(s => s.bords.every(b => b[0] * x + b[1] * z - b[2] >= marge))?.id; }
  libre(x, z) {
    if (this.obstacles.some(o => x > o[0] && x < o[1] && z > o[2] && z < o[3])) return false;
    return !!this.salleEn(x, z, MARGE) || this.passages.some(p => x >= p[0] && x <= p[1] && z >= p[2] && z <= p[3]);
  }
  // Avance en glissant le long des murs et des bancs
  avancer(pos, dx, dz) {
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.06));
    for (let k = 0; k < n; k++) {
      const x = pos.x + dx / n, z = pos.z + dz / n;
      if (this.libre(x, z)) { pos.x = x; pos.z = z; continue; }
      const s = this.salles.find(s => s.id === this.salleEn(pos.x, pos.z));
      let qx = x, qz = z;
      for (const b of s?.bords ?? []) { const d = b[0] * qx + b[1] * qz - b[2] - MARGE - 1e-4; if (d < 0) { qx -= b[0] * d; qz -= b[1] * d; } }
      if (this.libre(qx, qz)) { pos.x = qx; pos.z = qz; } else if (this.libre(x, pos.z)) pos.x = x; else if (this.libre(pos.x, z)) pos.z = z; else return false;
    }
    return true;
  }
  droit(a, b) {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.08);
    for (let i = 1; i < n; i++) if (!this.libre(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)) return false;
    return true;
  }
  proche(x, z) {        // la case libre la plus proche
    const ci = Math.round((x - this.x0) / PAS), cj = Math.round((z - this.z0) / PAS);
    let mieux = -1, dm = Infinity;
    for (let j = Math.max(0, cj - 12); j <= Math.min(this.nz - 1, cj + 12); j++) for (let i = Math.max(0, ci - 12); i <= Math.min(this.nx - 1, ci + 12); i++) {
      const d = (i - ci) ** 2 + (j - cj) ** 2;
      if (d < dm && this.grille[j * this.nx + i]) { dm = d; mieux = j * this.nx + i; }
    }
    return mieux;
  }
  // Chemin le plus court (A*), puis tendu comme une ficelle
  chemin(a, b) {
    if (this.droit(a, b)) return [a, b];
    const { nx, grille } = this, dep = this.proche(...a), but = this.proche(...b);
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
        const c = cout[k] + (di && dj ? 1.414 : 1);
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
    for (let k = but; k >= 0; k = venu[k]) pts.push([this.x0 + (k % nx) * PAS, this.z0 + ((k / nx) | 0) * PAS]);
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
    this.miroir = new THREE.PerspectiveCamera();
    this.pose = { pos: new THREE.Vector3(0, this.plan.oeil, 0), cap: 0, tangage: 0 };
    this.vise = { cap: 0, tangage: 0 };
    this.vel = new THREE.Vector3();
    this.envie = { avant: 0, cote: 0, tour: 0, vite: false, molette: 0 };
    this.salle = null; this.devant = null; this.trajet = null; this.face = null; this.seuil = false; this.hauteur = this.plan.oeil;
    this.surSalle = this.surOeuvre = this.surPose = this.surArrivee = () => {};
    this.sale = 3;           // images à redessiner
    this.finesse = 1; this.durees = []; this.actif = true;
    this.rayon = new THREE.Raycaster();
    this.ordonner();
    this.cible = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter });
    commun.tReflet.value = this.cible.texture;
    if (telephone) commun.reflets.value = 0;
    // le repère posé sur le sol, là où l'on peut aller
    this.repere = new THREE.Mesh(new THREE.RingGeometry(0.17, 0.2, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false, toneMapped: false }));
    this.repere.renderOrder = 4;
    musee.scene.add(this.repere);
    musee.surChangement = () => this.salir();
    this.file = []; this.immobile = 0;
    musee.calme = () => new Promise(f => this.file.push([f, performance.now()]));
    this.dimensionner();
    addEventListener('resize', () => this.dimensionner());
  }

  salir(n = 2) { this.sale = Math.max(this.sale, n); }

  // L'ordre de la visite : salle après salle, dans le sens des aiguilles d'une montre à partir de l'entrée
  ordonner() {
    this.ordre = [];
    this.parSalle = {};
    for (const id of this.plan.visite) {
      const s = this.plan.salles[id], c = this.sol.salles.find(v => v.id === id).centre;
      const angle = (x, z) => Math.atan2(z - c[1], x - c[0]), a0 = angle(s.entree[0], s.entree[1]);
      const la = this.musee.oeuvres.filter(o => o.salle === id).map(o => [((angle(o.c.x, o.c.z) - a0) % TAU + TAU) % TAU, o]).sort((a, b) => a[0] - b[0]).map(v => v[1]);
      // sur un téléphone, le tour commence par la photo que l'on a devant soi en entrant : la maîtresse, ou le mur du fond du hall
      const k = telephone ? la.findIndex(o => id === 'hall' ? o.n.z > 0.9 : o.id === s.maitresse) : 0;
      if (k > 0) la.push(...la.splice(0, k));
      this.parSalle[id] = la.map(o => o.index);
      this.ordre.push(...this.parSalle[id]);
    }
  }

  dimensionner() {
    const w = innerWidth, h = innerHeight, k = Math.min(devicePixelRatio || 1, telephone ? 1.75 : 2) * this.finesse;
    this.renderer.setPixelRatio(k);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    // un champ large sans déformer les bords : resserré sur un écran large, élargi sur un téléphone tenu debout
    this.camera.fov = borne(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(43)) / this.camera.aspect) * 180 / Math.PI, 50, 72);
    // téléphone tenu debout : l'image est décalée vers le haut (sans incliner la tête, les cadres restent droits)
    if (this.camera.aspect < 0.8) this.camera.setViewOffset(w, h, 0, h * 0.065, w, h); else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
    const m = Math.min(0.45, 640 / (w * k));
    this.cible.setSize(Math.max(8, Math.round(w * k * m)), Math.max(8, Math.round(h * k * m)));
    commun.tailleReflet.value.set(this.cible.width, this.cible.height);
    this.salir(3);
  }

  // ---------- Déplacements ----------
  poser(x, z, cap, tangage = 0, y = this.plan.oeil, seuil = false) {
    this.trajet = null; this.arrive = null; this.face = null; this.seuil = seuil; this.vel.set(0, 0, 0);
    this.hauteur = y;
    this.pose.pos.set(x, y, z);
    this.pose.cap = this.vise.cap = cap; this.pose.tangage = this.vise.tangage = tangage;
    this.changer(true); this.salir(3);
  }
  // devant une photo : le regard à la hauteur de son centre, bien en face, pour que le cadre soit parfaitement droit
  placer(p) { this.poser(p.x, p.z, p.cap, 0, p.y); this.face = p.oeuvre; this.changer(true); }
  // en arrivant dans une salle : toute la salle ; sur un téléphone tenu debout, face à sa photo maîtresse (le hall, lui, se voit en entier)
  arrivee(id) {
    const s = this.plan.salles[id], o = id !== 'hall' && this.camera.aspect < 0.8 && this.musee.oeuvres.find(o => o.id === s.maitresse);
    if (o) return this.devantPhoto(o.index);
    const [x, z, cap] = s.entree;
    return { x, z, cap, y: this.plan.oeil };
  }
  entrer(id) { const a = this.arrivee(id); if (a.oeuvre !== undefined) this.placer(a); else { this.poser(a.x, a.z, a.cap, 0, a.y, true); this.changer(true); } }
  // quelques pas en arrière depuis une photo, toujours face à elle, pour voir la salle
  recul(index) {
    const o = this.musee.oeuvres[index], cap = Math.atan2(o.n.x, o.n.z);
    for (let d = 8; d > 1; d -= 0.1) {
      const x = o.c.x + o.n.x * d, z = o.c.z + o.n.z * d;
      if (this.sol.libre(x, z) && this.sol.salleEn(x, z) === o.salle) return { x, z, cap, y: this.plan.oeil };
    }
    const [x, z, c] = this.plan.salles[o.salle].entree;
    return { x, z, cap: c, y: this.plan.oeil };
  }
  // la photo devant laquelle on est posé, ou vers laquelle on marche
  get posee() { return this.trajet && !this.trajet.libre ? this.trajet.oeuvre : this.face; }
  // le regard suit un peu le doigt, sans quitter la photo ; 0 : on revient bien en face
  pencher(d) { if (this.trajet || this.face === null) return; const n = this.musee.oeuvres[this.face].n; this.vise.cap = this.pose.cap + ecartAngle(this.pose.cap, Math.atan2(n.x, n.z)) + borne(d, -0.5, 0.5); this.salir(); }

  marcher(x, z, { cap = null, tangage = 0, oeuvre = null, y = this.plan.oeil, seuil = false, reculer = false } = {}) {
    const p = this.pose.pos, pts = this.sol.chemin([p.x, p.z], [x, z]);
    if (!pts) return false;
    const cumul = [0];
    for (let i = 1; i < pts.length; i++) cumul.push(cumul[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const long = cumul.at(-1), tour = cap === null ? 0 : Math.abs(ecartAngle(this.pose.cap, cap));
    this.vel.set(0, 0, 0); this.face = null; this.seuil = seuil;
    this.trajet = { y0: this.pose.pos.y, y, pts, cumul, long, t: 0, duree: borne(Math.max(long / (telephone ? 3 : 2.4), tour * 0.75) + 0.6, 0.9, 7), cap0: this.pose.cap, tan0: this.pose.tangage, cap, tangage, oeuvre, reculer, libre: cap === null };
    this.salir();
    return true;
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

  // Le bon recul devant une photo : entière à l'écran, avec de l'air autour, et bien en face
  devantPhoto(index, air = 1) {
    const o = this.musee.oeuvres[index], tv = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)), th = tv * this.camera.aspect;
    const debout = this.camera.aspect < 0.8, cap = Math.atan2(o.n.x, o.n.z);
    const ideal = air * Math.max(o.cadre[1] / 2 / (tv * (debout ? 0.56 : 0.68)), o.cadre[0] / 2 / (th * (debout ? 0.88 : 0.66)), 1.25);
    for (const e of [0, 0.35, -0.35, 0.7, -0.7]) for (let d = ideal; d > Math.max(0.8, ideal * 0.6); d -= 0.05) {
      const x = o.c.x + o.n.x * d + o.droite.x * e, z = o.c.z + o.n.z * d + o.droite.z * e;
      if (this.sol.libre(x, z) && this.sol.salleEn(x, z) === o.salle) return { x, z, cap, y: o.c.y, tangage: 0, oeuvre: index };
    }
    const [x, z, c] = this.plan.salles[o.salle].entree;
    return { x, z, cap: c, y: this.plan.oeil, tangage: 0, oeuvre: index };
  }

  regarder(dcap, dtan) {
    if (this.trajet) this.trajet.libre = true;
    this.seuil = false; this.face = null;
    this.vise.cap += dcap;
    this.vise.tangage = borne(this.vise.tangage + dtan, telephone ? -0.6 : -1.15, telephone ? 0.7 : 1.25);
    this.salir();
  }
  arreter() { this.trajet = null; this.vise.cap = this.pose.cap; this.vise.tangage = this.pose.tangage; }

  // ---------- Ce que l'on touche ----------
  // Au doigt, on vise large : le cadre et ses abords comptent pour la photo, et toucher un mur fait avancer vers lui
  viserDoigt(px, py) {
    const q = this.viser(px, py);
    if (q?.genre === 'oeuvre' || q?.genre === 'salle') return q;
    let mieux = null, note = 24;
    for (const i of this.parSalle[this.salle] ?? []) {
      const o = this.musee.oeuvres[i], xs = [], ys = [];
      if (o.n.dot(this.camera.position.clone().sub(o.c)) < 0.1) continue;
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
    for (const max = Math.min(5, t ? t.distance * l - 1 : 5); d + 0.1 <= max && this.sol.libre(x + v.x / l * (d + 0.1), z + v.z / l * (d + 0.1));) d += 0.1;
    return d < 0.5 ? null : { genre: 'sol', x: x + v.x / l * d, z: z + v.z / l * d };
  }
  viser(px, py) {
    this.rayon.setFromCamera(new THREE.Vector2(px / innerWidth * 2 - 1, 1 - py / innerHeight * 2), this.camera);
    const t = this.rayon.intersectObjects(this.musee.cibles, false)[0];
    if (!t) return null;
    const u = t.object.userData;
    if (u.oeuvre !== undefined) return { genre: 'oeuvre', index: u.oeuvre, distance: t.distance };
    if (u.vers) return { genre: 'salle', id: u.vers };
    if (t.point.y < 0.02 && t.face.normal.y > 0.9 && this.sol.proche(t.point.x, t.point.z) >= 0) {
      const p = this.sol.libre(t.point.x, t.point.z) ? [t.point.x, t.point.z] : null;
      if (p) return { genre: 'sol', x: p[0], z: p[1] };
    }
    return null;
  }
  montrerRepere(p) {
    const m = this.repere.material, voulu = p ? 0.85 : 0;
    if (p) { this.repere.position.set(p.x, 0.012, p.z); this.repere.updateMatrix(); this.repere.updateMatrixWorld(true); }
    if (p || m.opacity) { m.opacity = voulu; this.salir(); }
  }

  // Salle et photo devant soi
  changer(force) {
    const { x, z } = this.pose.pos, id = this.sol.salleEn(x, z) ?? this.salle;
    if (id !== this.salle) {
      this.salle = id;
      // la salle où l'on est se dessine d'abord : ce qu'elle cache des autres ne coûte plus rien
      for (const [nom, groupe] of Object.entries(this.musee.groupes)) groupe.renderOrder = nom === id ? 0 : 1;
      this.renderer.setClearColor(this.plan.salles[id].fond);      // un pixel oublié entre deux surfaces prend le ton du mur
      this.surSalle(id);
      this.musee.affiner(id);
    }
    if (force) commun.expo.value = this.expoVoulue();
    let mieux = null;
    if (this.seuil) mieux = null;      // on vient d'entrer : la salle d'abord
    else if (this.face !== null) mieux = this.face;
    else if (this.trajet?.oeuvre != null) mieux = this.trajet.oeuvre;
    else if (!telephone) {      // sur un téléphone, l'étiquette ne vient que si l'on est posé devant la photo : balayer passe alors à la suivante
      let note = Infinity;
      const vx = -Math.sin(this.pose.cap), vz = -Math.cos(this.pose.cap);
      for (const i of this.parSalle[this.salle] ?? []) {
        const o = this.musee.oeuvres[i], dx = o.c.x - x, dz = o.c.z - z, d = Math.hypot(dx, dz), angle = Math.acos(borne((dx * vx + dz * vz) / d, -1, 1));
        const face = -(dx * o.n.x + dz * o.n.z) / d;
        if (d > Math.max(3.3, 2.3 * Math.max(...o.cadre)) || angle > 0.36 || face < 0.4) continue;
        if (angle + d * 0.03 < note) { note = angle + d * 0.03; mieux = i; }
      }
    }
    if (mieux !== this.devant) {
      this.devant = mieux;
      if (mieux !== null) {      // la photo que l'on regarde passe en premier, puis ses deux voisines
        const l = this.parSalle[this.musee.oeuvres[mieux].salle], k = l.indexOf(mieux);
        this.musee.montrer(this.musee.oeuvres[mieux], telephone ? 960 : 1600).then(() => {
          if (this.devant === mieux && !telephone) for (const j of [k + 1, k - 1]) if (l[j] !== undefined) this.musee.montrer(this.musee.oeuvres[l[j]], 1600);
        });
      }
      this.surOeuvre(mieux);
    }
    this.surPose();
  }
  expoVoulue() { return this.plan.salles[this.salle].exposition; }

  // ---------- Une image ----------
  pas(maintenant) {
    const brut = (maintenant - (this.avant ?? maintenant)) / 1000, dt = Math.min(brut, 0.1);
    this.avant = maintenant;
    if (!this.actif) return;
    const { pose, vise, envie, vel } = this;
    let bouge = false;
    if (envie.avant || envie.cote || Math.abs(envie.molette) > 0.01) {
      if (this.trajet) this.arreter();
      this.seuil = false; this.face = null; this.hauteur = this.plan.oeil;
      this.surMarche?.();
    }
    if (envie.tour) { this.seuil = false; this.face = null; vise.cap -= envie.tour * dt * 1.7; if (this.trajet) this.trajet.libre = true; }
    if (this.trajet) {
      const T = this.trajet, u = Math.min(1, (T.t += dt) / T.duree), e = u * u * u * (u * (u * 6 - 15) + 10), s = e * T.long;
      let x = 0, z = 0;
      for (const k of [-0.4, -0.2, 0, 0.2, 0.4]) { const r = Math.min(s, T.long - s) < 0.4 ? k * Math.min(s, T.long - s) / 0.4 : k, p = this.surLeChemin(s + r); x += p[0] / 5; z += p[1] / 5; }
      pose.pos.x = x; pose.pos.z = z;
      pose.pos.y = this.hauteur = T.y0 + (T.y - T.y0) * doux(0.35, 1, u);
      if (!T.libre) {
        let cap = T.cap0;
        const but = T.cap0 + ecartAngle(T.cap0, T.cap);
        if (T.long > 3 && !T.reculer) {      // en reculant, on garde les yeux sur la photo
          const p = this.surLeChemin(Math.min(T.long, s + 1.5)), d = Math.hypot(p[0] - x, p[1] - z);
          if (d > 0.3) T.route = Math.atan2(x - p[0], z - p[1]);
          cap += ecartAngle(cap, T.route ?? T.cap) * doux(0, 0.3, u);
          cap += ecartAngle(cap, T.cap) * doux(0.45, 0.95, u);
        } else cap += (but - T.cap0) * e;
        vise.cap = pose.cap + ecartAngle(pose.cap, cap);
        vise.tangage = T.tan0 * (1 - doux(0, 0.3, u)) + T.tangage * doux(0.55, 1, u);
      }
      bouge = true;
      if (u >= 1) { this.trajet = null; this.arrive = T; if (T.oeuvre !== null && !T.libre) this.face = T.oeuvre; }
    } else {
      const v = envie.vite ? 4.2 : 2.3, s = Math.sin(pose.cap), c = Math.cos(pose.cap), n = Math.max(1, Math.hypot(envie.avant, envie.cote));
      const wx = (-s * envie.avant + c * envie.cote) / n * v - s * envie.molette, wz = (-c * envie.avant - s * envie.cote) / n * v - c * envie.molette;
      envie.molette *= Math.exp(-dt * 5);
      if (Math.abs(envie.molette) < 0.02) envie.molette = 0;
      const k = 1 - Math.exp(-dt * 8);
      vel.x += (wx - vel.x) * k; vel.z += (wz - vel.z) * k;
      if (!wx && !wz && vel.length() < 0.03) vel.set(0, 0, 0);
      if (vel.lengthSq()) { if (!this.sol.avancer(pose.pos, vel.x * dt, vel.z * dt)) vel.multiplyScalar(0.5); bouge = true; }
    }
    const k = 1 - Math.exp(-dt * (this.trajet ? 9 : 15)), dc = vise.cap - pose.cap, dp = vise.tangage - pose.tangage;
    if (Math.abs(dc) + Math.abs(dp) > 2e-4) { pose.cap += dc * k; pose.tangage += dp * k; bouge = true; } else { pose.cap = vise.cap; pose.tangage = vise.tangage; }
    const dy = this.hauteur - pose.pos.y;
    if (Math.abs(dy) > 1e-3) { pose.pos.y += dy * (1 - Math.exp(-dt * 5)); bouge = true; } else pose.pos.y = this.hauteur;
    if (bouge) { this.changer(); this.salir(2); this.immobile = 0; } else this.immobile++;
    // textures en attente : une seule par image, dès qu'on s'arrête (ou au bout de trois secondes de marche)
    if (this.file.length && (this.immobile > 4 || maintenant - this.file[0][1] > 3000)) this.file.shift()[0]();
    // devant une photo, le reste de la salle baisse d'un ton
    const voulue = this.face !== null ? 1 : 0, da = voulue - commun.attention.value;
    if (voulue) { const o = this.musee.oeuvres[this.face]; commun.foyer.value.set(o.c.x, o.c.y, o.c.z, Math.hypot(...o.cadre) / 2 + 0.02); }
    if (Math.abs(da) > 0.004) { commun.attention.value += da * (1 - Math.exp(-dt * (voulue ? 3 : 6))); this.salir(); } else commun.attention.value = voulue;
    if (this.arrive && !bouge) { const T = this.arrive; this.arrive = null; this.surArrivee(T); }
    const expo = this.expoVoulue(), de = Math.log(expo / commun.expo.value);
    if (Math.abs(de) > 0.003) { commun.expo.value *= Math.exp(de * (1 - Math.exp(-dt * 2.2))); this.salir(); }
    // la poussière danse dans le rai de soleil : quand on est dans la salle, on redessine doucement
    if (this.salle === this.plan.soleil.salle && !calme) { commun.temps.value += dt; if ((this.tic = !this.tic)) this.salir(1); }
    if (this.sale > 0) { this.sale--; this.dessiner(); this.mesurer(brut); } else {
      this.suite = 0;
      if (brut > 0.004 && brut < 0.1) this.repos = this.repos ? this.repos * 0.95 + brut * 0.05 : brut;     // la cadence de l'écran, sans rien dessiner
    }
  }

  dessiner() {
    const { renderer, camera, miroir, pose, musee } = this;
    camera.position.copy(pose.pos);
    camera.rotation.set(pose.tangage, pose.cap, 0);
    camera.updateMatrixWorld();
    if (commun.reflets.value) {
      miroir.position.set(pose.pos.x, -pose.pos.y, pose.pos.z);
      miroir.rotation.order = 'YXZ';
      miroir.rotation.set(-pose.tangage, pose.cap, 0);
      miroir.projectionMatrix.copy(camera.projectionMatrix);
      miroir.projectionMatrix.elements[9] *= -1;      // le décalage vertical, vu dans le miroir
      miroir.projectionMatrixInverse.copy(miroir.projectionMatrix).invert();
      miroir.updateMatrixWorld();
      commun.mReflet.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(miroir.projectionMatrix).multiply(miroir.matrixWorldInverse);
      const repere = this.repere.visible;
      this.repere.visible = false;
      for (const s of musee.sols) s.visible = false;
      commun.miroir.value = 1; commun.tReflet.value = null;
      renderer.setRenderTarget(this.cible);
      renderer.setClearAlpha(0);
      renderer.clear();
      renderer.render(musee.scene, miroir);
      renderer.setClearAlpha(1);
      renderer.setRenderTarget(null);
      commun.miroir.value = 0; commun.tReflet.value = this.cible.texture;
      for (const s of musee.sols) s.visible = true;
      this.repere.visible = repere;
    }
    renderer.render(musee.scene, camera);
  }

  // Trop lent ? Moins de pixels d'abord, puis plus de reflets : la visite reste fluide partout
  mesurer(duree) {
    this.suite = (this.suite ?? 0) + 1;
    if (this.suite < 8 || duree > 0.5 || document.hidden) return;
    this.durees.push(duree);
    if (this.durees.length < 45) return;
    const m = this.durees.sort((a, b) => a - b)[22];
    this.durees = [];
    if (m < 1 / 40 || (this.repos && m < this.repos * 1.35)) return;      // c'est l'écran qui va à cette vitesse, pas nous qui sommes lents
    if (this.finesse > 0.75) this.finesse = Math.max(0.7, this.finesse * (m > 1 / 22 ? 0.72 : 0.85));
    else if (commun.reflets.value) commun.reflets.value = 0;
    else if (this.finesse > 0.5) this.finesse = 0.5;
    else return;
    this.dimensionner();
  }
}
