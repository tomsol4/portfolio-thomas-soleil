// Marcher sur plusieurs étages : la salle secrète a un plancher bas, un plateau, une galerie, et des escaliers entre les trois.
// scripts/galerie_3d/secrete_marche.py a relevé, tous les 8 cm, à quelle hauteur on peut y poser le pied (trois au plus, l'une
// au-dessus de l'autre). « pied » : la hauteur du sol sous le visiteur ; partout ailleurs dans la galerie, zéro.
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const MARCHE = 0.34, PORTE = 17.4;      // ce que l'on monte d'un pas ; en deçà, le sol de la galerie
const VOISINS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];

// salle : { centre, etages : les trois hauteurs, escaliers : [{ sens : [x, z] du haut du plateau vers le mur, vers : 1 ou -1 }] }
export const Etages = Sol => class extends Sol {
  constructor(plan, octets, { large, long, coin, pas }, salle) {
    super(plan);
    Object.assign(this, { h: octets, large, long, gx: coin[0], gz: coin[1], pas, ...salle, pied: 0 });
    this.boucher();
    const n = large * long, bord = this.aisance = new Uint8Array(n * 3);      // à combien de cases du bord : on marche au milieu
    let file = [];
    for (let k = 0; k < n * 3; k++) if (octets[k] && this.voisins(k).length < 8) { bord[k] = 1; file.push(k); }
    for (let d = 2; d < 8; d++) { const suite = []; for (const k of file) for (const [v] of this.voisins(k)) if (!bord[v]) { bord[v] = d; suite.push(v); } file = suite; }
    for (let k = 0; k < n * 3; k++) if (octets[k] && !bord[k]) bord[k] = 8;
    // la pente de chaque escalier : le regard, lui, passe entre deux marches
    this.pentes = this.escaliers.map(({ sens: [sx, sz], vers }) => {
      const pts = [], bout = Math.abs(this.etages[vers > 0 ? 2 : 0]) - 0.06;
      for (let u = 3.3; u < 6.5; u += pas / 2) for (let c = 0, k = Math.round((this.centre + sz * u - this.gz) / pas) * large + Math.round((sx * u - this.gx) / pas); c < 3; c++, k += n) if (octets[k] && vers * this.haut(k) > 0.06 && vers * this.haut(k) < bout) { pts.push([u, this.haut(k)]); break; }
      const [[u0, y0], [u1, y1]] = [pts[0], pts[pts.length - 1]];
      return { u0, u1, y: u => y0 + (y1 - y0) * (u - u0) / (u1 - u0) };
    });
  }
  // Une case vide, et du sol à la même hauteur sur au moins trois de ses côtés : un creux du relevé, où l'on se coincerait
  boucher() {
    const { h, large, long } = this, n = large * long;
    for (let j = 1; j < long - 1; j++) for (let i = 1; i < large - 1; i++) for (const cote of [-1, 1]) for (let c = 0; c < 3; c++) {
      const k = c * n + j * large + i, la = h[k + cote] ? this.haut(k + cote) : null;
      if (la === null || this.etage(i, j, la) >= 0) continue;
      const autour = [[-1, 0], [1, 0], [0, -1], [0, 1]].map(([a, b]) => this.etage(i + a, j + b, la)).filter(v => v >= 0), vide = [0, 1, 2].find(e => !h[e * n + j * large + i]);
      if (autour.length > 2 && vide !== undefined) h[vide * n + j * large + i] = Math.round(autour.reduce((s, v) => s + h[v], 0) / autour.length);
    }
  }
  ici(x, z) { return !!this.h && z > PORTE && Math.hypot(x, z - this.centre) < 9; }
  salleEn(x, z, marge = 0) { return this.ici(x, z) ? 'secrete' : super.salleEn(x, z, marge); }
  haut(k) { return (this.h[k] - 1) * 0.015 - 2.4; }
  // la case (étage compris) dont le sol est le plus près de cette hauteur
  etage(i, j, y, ecart = MARCHE) {
    if (i < 0 || j < 0 || i >= this.large || j >= this.long) return -1;
    let mieux = -1, d = ecart;
    for (let c = 0, k = j * this.large + i; c < 3; c++, k += this.large * this.long) if (this.h[k]) { const e = Math.abs(this.haut(k) - y); if (e < d) { d = e; mieux = k; } }
    return mieux;
  }
  voisins(k) {
    const n = this.large * this.long, i = k % n % this.large, j = k % n / this.large | 0, y = this.haut(k), la = [];
    for (const [a, b] of VOISINS) { const v = this.etage(i + a, j + b, y); if (v >= 0) la.push([v, a && b ? 1.414 : 1]); }
    return la;
  }
  lieu(k) { const c = k % (this.large * this.long); return [this.gx + c % this.large * this.pas, this.gz + (c / this.large | 0) * this.pas, this.haut(k)]; }
  // la hauteur du sol, en partant d'une hauteur voisine ; null : on n'y tient pas
  sous(x, z, y = this.pied) {
    const a = (x - this.gx) / this.pas, b = (z - this.gz) / this.pas, i = Math.floor(a), j = Math.floor(b), u = a - i, v = b - j;
    if (this.etage(Math.round(a), Math.round(b), y) < 0) return null;
    let somme = 0, poids = 0;
    for (const [di, dj, p] of [[0, 0, (1 - u) * (1 - v)], [1, 0, u * (1 - v)], [0, 1, (1 - u) * v], [1, 1, u * v]]) { const k = this.etage(i + di, j + dj, y); if (k >= 0) { somme += this.haut(k) * p; poids += p; } }
    return poids > 1e-6 ? somme / poids : null;
  }
  pres(x, z, y, rayon = 0.7, ecart = 0.6) {
    const a = (x - this.gx) / this.pas, b = (z - this.gz) / this.pas, r = Math.ceil(rayon / this.pas);
    let mieux = -1, d = r * r + 1;
    for (let j = Math.round(b) - r; j <= Math.round(b) + r; j++) for (let i = Math.round(a) - r; i <= Math.round(a) + r; i++) { const e = (i - a) ** 2 + (j - b) ** 2; if (e < d) { const k = this.etage(i, j, y, ecart); if (k >= 0) { d = e; mieux = k; } } }
    return mieux;
  }
  // le visiteur est là, l'œil à cette hauteur au-dessus du plateau : sur quel sol est-il ?
  suivre(x, z, y) {
    if (!this.ici(x, z)) return this.pied = 0;
    const s = this.sous(x, z, y) ?? (k => k < 0 ? null : this.haut(k))(this.pres(x, z, y)) ?? this.sous(x, z, 0) ?? y;
    return this.pied = s;
  }
  libre(x, z) { return this.h && z > PORTE ? this.sous(x, z) !== null : super.libre(x, z); }
  avancer(pos, dx, dz) {
    if (!this.ici(pos.x, pos.z)) return super.avancer(pos, dx, dz);
    // dans un escalier, on va moins vite, et l'on est ramené au milieu des marches
    const pente = this.etages.every(e => Math.abs(this.pied - e) > 0.06), f = pente ? 0.62 : 1, long = Math.hypot(dx, dz) * f;
    dx *= f; dz *= f;
    for (const { sens: [sx, sz], vers } of long > 1e-4 ? this.escaliers : []) {
      const x = pos.x, z = pos.z - this.centre, u = x * sx + z * sz, s = x * sz - z * sx, droit = (dx * sx + dz * sz) / long, dedans = vers > 0 ? this.pied > -0.3 : this.pied < 0.1;
      if (!dedans || Math.abs(droit) < 0.75 || Math.abs(s) > 0.75 || u < 3 || u > 6.8 || droit > 0 && u > 5.8 || droit < 0 && u < 3.7) continue;
      const c = borne(-s, -long * 0.8, long * 0.8);
      dx += sz * c; dz -= sx * c;
    }
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.05));
    let avance = false;
    for (let k = 0; k < n; k++) {
      if (this.sous(pos.x, pos.z) === null) { const la = this.pres(pos.x, pos.z, this.pied); if (la >= 0) { [pos.x, pos.z, this.pied] = this.lieu(la); avance = true; } }
      for (const a of [0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05, 1.35, -1.35]) {
        const c = Math.cos(a), s = Math.sin(a), x = pos.x + (dx * c - dz * s) / n * c, z = pos.z + (dx * s + dz * c) / n * c;
        if (!this.ici(x, z)) { if (!super.libre(x, z)) continue; pos.x = x; pos.z = z; this.pied = 0; return true; }
        const y = this.sous(x, z);
        if (y !== null) { pos.x = x; pos.z = z; this.pied = y; avance = true; break; }
      }
    }
    return avance;
  }
  // Un chemin d'un étage à l'autre : [x, z, hauteur]
  chemin(a, b) {
    const da = this.ici(a[0], a[1]), db = this.ici(b[0], b[1]);
    if (!da && !db) return super.chemin(a, b);
    if (da !== db) {      // on passe par la porte
      const seuil = [0, PORTE + 0.02, 0], dehors = super.chemin(da ? [0, PORTE - 0.02] : a, da ? b : [0, PORTE - 0.02]), dedans = this.monter(da ? [a[0], a[1], this.pied] : seuil, da ? seuil : b);
      return dehors && dedans && (da ? [...dedans, ...dehors] : [...dehors, ...dedans]);
    }
    return this.monter([a[0], a[1], a[2] ?? this.pied], b);
  }
  tendu(a, b) {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05);
    let y = a[2];
    for (let i = 1; i <= n; i++) { y = this.sous(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, y); if (y === null) return false; }
    return Math.abs(y - b[2]) < 0.2;
  }
  monter(a, b) {
    const dep = this.pres(a[0], a[1], a[2]), but = this.pres(b[0], b[1], b[2] ?? 0, 1.6);
    if (dep < 0 || but < 0) return null;
    const fin = this.lieu(but), arrivee = this.sous(b[0], b[1], fin[2]) === null ? fin : [b[0], b[1], fin[2]];
    if (this.tendu(a, arrivee)) return [a, arrivee];
    const cout = new Float32Array(this.h.length).fill(Infinity), venu = new Int32Array(this.h.length).fill(-1), tas = [[0, dep]], reste = k => { const p = this.lieu(k); return Math.hypot(p[0] - fin[0], p[1] - fin[1]) / this.pas; };
    cout[dep] = 0;
    while (tas.length) {
      const [f, k] = tas[0], der = tas.pop();
      if (tas.length) {
        let i = 0;
        for (;;) { let c = 2 * i + 1; if (c >= tas.length) break; if (c + 1 < tas.length && tas[c + 1][0] < tas[c][0]) c++; if (tas[c][0] >= der[0]) break; tas[i] = tas[c]; i = c; }
        tas[i] = der;
      }
      if (k === but) break;
      if (f > cout[k] + reste(k) + 1e-3) continue;
      for (const [v, d] of this.voisins(k)) {
        const c = cout[k] + d * (1 + Math.max(0, 4 - this.aisance[v]) * 0.3);
        if (c >= cout[v] - 1e-4) continue;
        cout[v] = c; venu[v] = k;
        const e = [c + reste(v), v];
        let i = tas.push(e) - 1;
        while (i) { const p = (i - 1) >> 1; if (tas[p][0] <= e[0]) break; tas[i] = tas[p]; i = p; }
        tas[i] = e;
      }
    }
    if (venu[but] < 0 && but !== dep) return null;
    const pts = [arrivee];
    for (let k = but; k >= 0; k = venu[k]) pts.push(this.lieu(k));
    pts.push(a);
    pts.reverse();
    const net = [pts[0]];
    for (let i = 0; i < pts.length - 1;) { let j = Math.min(pts.length - 1, i + 60); while (j > i + 1 && !this.tendu(pts[i], pts[j])) j--; net.push(pts[j]); i = j; }
    return net;
  }
  // Où mène un clic : le premier sol que le regard rencontre. Sur un escalier, on va jusqu'au bout
  viserEtage(o, r) {
    const [bas, , haut] = this.etages, plat = Math.hypot(r.x, r.z);
    const aller = (e, x, z, y) => {      // jusqu'au bout de l'escalier
      const auBout = Math.abs(this.pied) < 0.4 ? 1 : Math.sign(this.pied) !== e.vers || Math.abs(this.pied) > 0.75 * Math.abs(e.vers > 0 ? haut : bas) ? 0 : 1, la = auBout ? (e.vers > 0 ? 6.4 : 6.2) : 3.5;
      const q = this.pres(e.sens[0] * la, this.centre + e.sens[1] * la, auBout ? (e.vers > 0 ? haut : bas) : 0, 1, 0.12);
      if (q < 0) return null;
      const s = this.lieu(q);
      return { genre: 'sol', texte: (auBout ? e.vers : -e.vers) > 0 ? 'Monter' : 'Descendre', x: s[0], z: s[1], y: s[2], vx: x, vz: z, vy: y };
    };
    const cote = this.escaliers.map(() => 0);      // de quel côté de chaque pente est le regard
    let y0 = o.y;
    for (let t = 0.1; t < 16; t += 0.04) {
      const x = o.x + r.x * t, y = o.y + r.y * t, z = o.z + r.z * t, d = Math.hypot(x, z - this.centre);
      if (d > 7.9 && z - this.centre > -3) return null;
      for (const [n, e] of this.escaliers.entries()) {
        const { u0, u1, y: pente } = this.pentes[n], u = x * e.sens[0] + (z - this.centre) * e.sens[1], g = y - pente(u);
        if (u < u0 - 0.1 || u > u1 + 0.1 || Math.abs(x * e.sens[1] - (z - this.centre) * e.sens[0]) > 0.5) { cote[n] = 0; continue; }
        if (g * cote[n] < 0 || Math.abs(g) < 0.05) { const la = aller(e, x, z, pente(u)); if (la) return la; }
        cote[n] = g;
      }
      const i = Math.round((x - this.gx) / this.pas), j = Math.round((z - this.gz) / this.pas);
      let k = -1;
      for (let c = 0; c < 3 && k < 0; c++) { const q = this.etage(i, j, (y + y0) / 2, (y0 - y) / 2 + 0.03); if (q >= 0) k = q; }
      if (k < 0) {      // un plancher là où l'on ne tient pas : au pied d'un meuble, d'une rampe
        for (const [h, ok] of [[0, d < 4.1], [haut, d > 5.85], [bas, true]]) if (ok && (y0 - h) * (y - h) <= 0) { if (r.y > 0) return null; k = this.pres(x, z, h, 0.6, 0.12); if (k < 0) return null; break; }
        if (k < 0 && (d < 1.05 && y > -0.05 && y < 1.05 || d < 1.15 && y < -0.2)) { k = this.pres(x - r.x / plat * 0.5, z - r.z / plat * 0.5, y > -0.1 ? 0 : bas, 1.2, 0.12); if (k < 0) return null; }
      }
      y0 = y;
      if (k < 0) continue;
      const p = this.lieu(k);
      if (r.y > 0 && this.etages.some(e => Math.abs(p[2] - e) < 0.06)) return null;      // un plancher vu par-dessous
      if (this.etages.every(e => Math.abs(p[2] - e) > 0.06)) {
        const e = this.escaliers.map(e => [e, Math.abs(p[0] * e.sens[1] - (p[1] - this.centre) * e.sens[0]) + (p[0] * e.sens[0] + (p[1] - this.centre) * e.sens[1] < 0 ? 99 : 0) + (e.vers * p[2] < 0 ? 99 : 0)]).sort((a, b) => a[1] - b[1])[0][0];
        const la = aller(e, x, z, p[2]);
        if (la) return la;
      }
      return { genre: 'sol', x: p[0], z: p[1], y: p[2], vx: x, vz: z, vy: p[2] };
    }
    return null;
  }
};
