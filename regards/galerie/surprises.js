// Les surprises de la galerie, à trouver soi-même. Toucher l'eau du bassin fait remonter un canard en plastique ; toucher un
// canard en fait venir d'autres, jusqu'à remplir le bassin ; en hiver (hiver.js), il glisse sur la glace. Quand on ne joue plus avec
// eux, ils replongent un par un. Et qui joue trop avec le jour et la nuit se fait remarquer.
import * as THREE from 'three';
import { commun, doigt, telephone, SORTIE, LUMIERE } from './musee.js?v=42';
import { calme } from './visite.js?v=42';

const $ = id => document.getElementById(id);
const alea = (a, b) => a + Math.random() * (b - a);
const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const doux = (a, b, v) => { const t = borne((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const PLEIN = telephone ? 24 : 40, DALLE = 0.48, FOSSE = 0.66;      // les dalles et la fosse de l'arbre (scripts/galerie_3d/architecture.py)
const REPOS = 45, PLONGEON = 0.95;      // secondes : sans que l'on y touche, avant qu'ils repartent ; pour disparaître
const FACE = { normal: new THREE.Vector3(0, 0, 1) };

// ---------- Le canard ----------
// Des boules, une seule forme : le corps relevé en queue, la tête, le bec, les ailes, les yeux. y = 0 : la ligne d'eau
function forme() {
  const pos = [], nor = [], col = [], idx = [], jaune = [0.80, 0.50, 0.018], orange = [0.80, 0.17, 0.012], noir = [0.012, 0.011, 0.010];
  const boule = (teinte, centre, [rx, ry, rz], tour = 0, plier = p => p) => {
    const g = new THREE.SphereGeometry(1, telephone ? 18 : 28, telephone ? 12 : 18), p = g.attributes.position, v = new THREE.Vector3(), base = pos.length / 3;
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); v.set(v.x * rx, v.y * ry, v.z * rz); plier(v).applyAxisAngle(new THREE.Vector3(1, 0, 0), tour); p.setXYZ(i, v.x + centre[0], v.y + centre[1], v.z + centre[2]); }
    g.computeVertexNormals();
    pos.push(...p.array); nor.push(...g.attributes.normal.array);
    for (let i = 0; i < p.count; i++) col.push(...teinte);
    for (const i of g.index.array) idx.push(base + i);
  };
  const queue = (debut, long, haut) => v => { const t = Math.max(0, (-v.z - debut) / long); v.y += t * t * haut; v.x *= 1 - 0.5 * Math.min(1, t); return v; };
  boule(jaune, [0, 0.028, 0], [0.100, 0.070, 0.138], 0, queue(0.035, 0.103, 0.075));
  boule(jaune, [0, 0.146, 0.062], [0.066, 0.064, 0.066]);
  for (const s of [-1, 1]) {
    boule(jaune, [s * 0.090, 0.052, -0.012], [0.022, 0.036, 0.072], 0, queue(0.01, 0.062, 0.030));
    boule(noir, [s * 0.031, 0.163, 0.1155], [0.0095, 0.0125, 0.006]);
  }
  boule(orange, [0, 0.139, 0.130], [0.030, 0.0085, 0.031], -0.16);
  boule(orange, [0, 0.129, 0.124], [0.024, 0.0070, 0.024], 0.10);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('teinte', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
}
const SOMMETS = `
attribute vec3 teinte;
uniform vec4 carte;
varying vec3 vP, vN, vC;
varying vec2 vL;
void main() {
	vec4 p = modelMatrix * instanceMatrix * vec4( position, 1.0 );
	vP = p.xyz; vN = mat3( instanceMatrix ) * normal; vC = teinte; vL = carte.xy + p.xz * carte.zw;
	gl_Position = projectionMatrix * viewMatrix * p;
}`;
// Il prend la lumière là où il flotte, celle qui est calculée pour l'eau : le soleil, l'ombre de l'arbre, les lampes le soir
const PLASTIQUE = `
${SORTIE}
varying vec3 vP, vN, vC;
${LUMIERE}
uniform vec4 soleil;
uniform float eau;
varying vec2 vL;
void main() {
	if ( miroir > 0.5 && vP.y < eau ) discard;
	vec3 J, A;
	lumiere( vL, J, A );
	vec3 n = normalize( vN ), v = normalize( cameraPosition - vP );
	float s = 0.72 * smoothstep( soleil.w * 0.5, soleil.w * 1.5, dot( J, LUMA ) / max( dot( jour, LUMA ), 1e-4 ) ), h = 0.74 + 0.26 * n.y;
	vec3 c = 1.4 * vC * ( J * ( ( 1.0 - s ) * h + s * max( dot( n, soleil.xyz ), 0.0 ) / soleil.y ) + A * h );
	//@bonnet
	c *= mix( 0.6, 1.0, smoothstep( 0.0, 0.045, vP.y - eau ) );
	c += J * s * pow( max( dot( n, normalize( v + soleil.xyz ) ), 0.0 ), 70.0 ) * 0.8 + ( J + A ) * 0.10 * pow( 1.0 - max( dot( n, v ), 0.0 ), 4.0 );
	sortir( c * autour( vP ), max( vP.y, 0.0 ) );
}`;

export class Surprises {
  constructor(ui) {
    Object.assign(this, { ui, v: ui.v, musee: ui.v.musee, canards: [], repos: 0 });
    this.eau = this.musee.plan.eau;
    this.fabriquer();
    this.v.surPas = dt => { this.vivre(dt); ui.secrete?.vivre(dt); ui.hiver?.vivre(); };
    // jour, nuit, jour, nuit…
    let fois = 0, dernier = 0;
    $('heure').addEventListener('click', () => {
      const t = performance.now();
      fois = t - dernier < 3000 ? fois + 1 : 1;
      dernier = t;
      if (fois === 5) { fois = 0; ui.conseiller('Bon, il faudrait savoir.', 5000); }
    });
  }

  fabriquer() {
    const { musee } = this, hall = musee.groupes.hall, eau = hall.children.find(m => m.userData.eau), { position: p, uv1 } = eau.geometry.attributes;
    // où lire la lumière de l'eau, d'après deux coins opposés du bassin
    const coin = i => [p.getX(i) * eau.scale.x + eau.position.x, p.getZ(i) * eau.scale.z + eau.position.z, uv1.getX(i), uv1.getY(i)], a = coin(0);
    let b = a;
    for (let i = 1; i < p.count; i++) { const c = coin(i); if (Math.abs(c[0] - a[0]) > 1 && Math.abs(c[1] - a[1]) > 1) b = c; }
    const du = (b[2] - a[2]) / (b[0] - a[0]), dv = (b[3] - a[3]) / (b[1] - a[1]);
    const mesh = this.mesh = new THREE.InstancedMesh(forme(), new THREE.ShaderMaterial({ vertexShader: SOMMETS, fragmentShader: PLASTIQUE,
      uniforms: { ...commun, ...musee.cartes.hall, eau: { value: this.eau.y }, carte: { value: new THREE.Vector4(a[2] - a[0] * du, a[3] - a[1] * dv, du, dv) } } }), PLEIN);
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    mesh.userData = { canard: true };
    // toucher un canard : une boule autour de lui, un peu plus large au doigt
    const boule = new THREE.Sphere(), point = new THREE.Vector3();
    mesh.raycast = (rayon, trouves) => this.canards.forEach((c, i) => {
      if (c.age < 0.3 || c.part) return;
      boule.center.set(c.x, this.eau.y + c.y + 0.08 * c.k, c.z); boule.radius = (doigt ? 0.19 : 0.145) * c.k;
      if (rayon.ray.intersectSphere(boule, point)) trouves.push({ distance: point.distanceTo(rayon.ray.origin), point: point.clone(), object: mesh, instanceId: i, face: FACE });
    });
    this.bougies = [];
    const ici = hall.children.find(m => m.geometry?.attributes.ici)?.geometry.attributes.ici;
    for (let i = 0; i < (ici?.count ?? 0); i++) this.bougies.push([ici.getX(i), ici.getY(i)]);
    hall.add(mesh);
    musee.habiller?.('hall', mesh);
    musee.cibles.push(mesh);
    musee.compiler?.(mesh).catch(() => {});
  }

  // ---------- Ce que l'on touche ----------
  toucherEau(x, z) {
    this.repos = 0;
    if (!this.canards.length) { this.naitre(x, z); $('annonce').textContent = 'Un canard en plastique remonte à la surface.'; } else this.pousser(x, z);
  }
  pousser(x, z) {
    this.repos = 0;
    for (const c of this.canards) {      // la vague pousse ceux qui sont tout près
      const dx = c.x - x, dz = c.z - z, d = Math.hypot(dx, dz) || 1;
      if (d < 1.3) { c.vx += dx / d * 0.5 * (1 - d / 1.3); c.vz += dz / d * 0.5 * (1 - d / 1.3); }
    }
  }
  toucher(i) {
    const c = this.canards[i], { camera } = this.v;
    if (!c || c.part) return;
    this.repos = 0;
    c.saut = calme ? 0 : 0.42;
    c.vers = Math.atan2(camera.position.x - c.x, camera.position.z - c.z);      // il se tourne vers vous
    this.dire(c);
    if (this.ui.hiver?.la) {      // sur la glace, il file en tournant, et rebondit sur les bords et sur les autres
      const a = c.vers + Math.PI + alea(-0.5, 0.5), f = alea(1.5, 2.3);
      c.vers = null; c.vx = Math.sin(a) * f; c.vz = Math.cos(a) * f; c.vrille = (Math.random() < 0.5 ? -1 : 1) * alea(5, 11);
      return;
    }
    const n = Math.min(PLEIN - this.canards.length, 1 + Math.floor(this.canards.length / 6));
    for (let k = 0; k < n; k++) this.naitre(c.x, c.z, 0.15 + k * 0.13);
    if (this.canards.length === PLEIN && !this.complet) { this.complet = true; this.ui.conseiller('Bravo, le bassin est plein.', 6000); }
  }
  // un canard de plus, à la place libre la plus proche
  naitre(x, z, retard = 0) {
    const k = this.canards.length ? alea(1.05, 1.5) : 1.4, r = 0.15 * k;
    let mieux = null, note = Infinity;
    for (let i = 0; i < 160; i++) {
      const q = { x: x + (i ? alea(-1, 1) * i * 0.05 : 0), z: z + (i ? alea(-1, 1) * i * 0.05 : 0), r };
      this.retenir(q);
      const serre = this.canards.reduce((s, c) => s + Math.max(0, c.r + r - Math.hypot(c.x - q.x, c.z - q.z)), 0), n = Math.hypot(q.x - x, q.z - z) + serre * 40;
      if (n < note) { note = n; mieux = q; }
    }
    this.canards.push({ ...mieux, k, y: -0.4, vx: 0, vz: 0, cap: alea(-Math.PI, Math.PI), vers: null, tour: 0, phase: alea(0, 6.28), saut: 0, age: calme ? 1 : -retard, part: 0 });
    this.v.salir();
  }
  // dans l'eau, et nulle part ailleurs : ni sur les dalles, ni dans la fosse de l'arbre, ni à travers le bord
  retenir(c) {
    const m = this.eau.demi - c.r, [ax, az] = this.eau.arbre, f = FOSSE + c.r;
    const dx = c.x - ax, dz = c.z - az;
    if (Math.abs(dx) < f && Math.abs(dz) < f) { if (Math.abs(dx) > Math.abs(dz)) c.x = ax + (dx < 0 ? -f : f); else c.z = az + (dz < 0 ? -f : f); }
    c.x = (c.x < 0 ? -1 : 1) * borne(Math.abs(c.x), DALLE + c.r, m);
    c.z = borne(c.z, -m, m);
  }
  // en hiver : posé sur la glace, il ne bouge que si on le touche, ou si un autre lui rentre dedans
  glisser(c, i, dt, frein) {
    c.vx *= frein; c.vz *= frein; c.vrille = (c.vrille ?? 0) * frein;
    c.x += c.vx * dt; c.z += c.vz * dt; c.cap += c.vrille * dt;
    for (let j = 0; j < this.canards.length; j++) {
      const o = this.canards[j], dx = c.x - o.x, dz = c.z - o.z, d = Math.hypot(dx, dz) || 1e-3, e = c.r + o.r - d;
      if (j === i || e <= 0 || o.age < 0 || o.part) continue;
      const nx = dx / d, nz = dz / d, choc = Math.min(0, (c.vx - o.vx) * nx + (c.vz - o.vz) * nz) * 0.9;
      c.x += nx * e / 2; c.z += nz * e / 2; o.x -= nx * e / 2; o.z -= nz * e / 2;
      c.vx -= nx * choc; c.vz -= nz * choc; o.vx += nx * choc; o.vz += nz * choc;
      if (choc < -0.1) o.vrille = (o.vrille ?? 0) - choc * alea(-5, 5);
      this.retenir(o);
    }
    const { x, z } = c;
    this.retenir(c);
    if (Math.abs(c.x - x) > 1e-4) c.vx *= -0.7;
    if (Math.abs(c.z - z) > 1e-4) c.vz *= -0.7;
  }
  dire(c) {
    const p = new THREE.Vector3(c.x, this.eau.y + 0.25 * c.k, c.z).project(this.v.camera), b = document.createElement('p');
    b.className = 'coin'; b.ariaHidden = 'true';
    b.textContent = Math.random() < 0.8 ? 'Coin !' : 'Coin coin !';
    b.style.left = `${borne((p.x + 1) / 2 * innerWidth, 60, innerWidth - 60)}px`;
    b.style.top = `${Math.max(50, (1 - p.y) / 2 * innerHeight)}px`;
    document.body.append(b);
    setTimeout(() => b.remove(), 1100);
  }

  // ---------- Ils repartent ----------
  // on ne joue plus avec eux : ils s'en vont un par un, au hasard. Y toucher retient ceux qui restent ; dans la salle secrète, le temps
  // ne compte pas, pour les retrouver sur la glace en ressortant
  partir(dt) {
    const l = this.canards;
    for (let i = l.length; i--;) if (l[i].part > PLONGEON) l.splice(i, 1);
    if (!l.length) { this.repos = 0; this.complet = false; return; }
    if (this.v.enSecret || (this.repos += dt) < REPOS) return;
    if (calme) { l.length = 0; this.v.salir(); return; }
    this.repos -= alea(0.1, 0.5);
    const la = l.filter(c => !c.part && c.age > 1);
    if (la.length) la[Math.floor(Math.random() * la.length)].part = 1e-3;
  }

  // ---------- Ils flottent ----------
  vivre(dt) {
    const l = this.canards, { mesh } = this;
    this.partir(dt);
    const gel = !!this.ui.hiver?.la;
    if (!l.length && !mesh.count || calme && mesh.count === l.length && gel === this.gel) return;
    this.gel = gel;
    const t = commun.temps.value, nuit = commun.nuit.value > 0.3, frein = Math.exp(-dt * (gel ? 0.55 : 0.9));
    if (!calme) for (let i = 0; i < l.length; i++) {
      const c = l[i], avant = c.age;
      c.age += dt;
      if (avant < 0.22 && c.age >= 0.22 && !gel) this.v.onde(c.x, c.z, 0.2);      // il perce la surface
      if (c.age < 0) continue;
      if (c.part) {      // il pique du nez et disparaît sous l'eau ; sur la glace, il s'en va en tournant
        const d = c.part;
        c.part += dt;
        if (gel) c.cap += dt * 11; else if (d < 0.5 && c.part >= 0.5) this.v.onde(c.x, c.z, 0.2);
        continue;
      }
      if (c.saut > 0 && (c.saut -= dt) <= 0) { c.saut = 0; if (!gel) this.v.onde(c.x, c.z, 0.14); }
      if (gel) { this.glisser(c, i, dt, frein); continue; }
      // il se laisse porter, le nez au vent
      c.tour += (alea(-1, 1) * 1.6 - c.tour) * Math.min(1, dt * 0.8);
      if (c.vers !== null) { const e = Math.atan2(Math.sin(c.vers - c.cap), Math.cos(c.vers - c.cap)); c.cap += e * (1 - Math.exp(-dt * 9)); if (Math.abs(e) < 0.03) c.vers = null; } else c.cap += c.tour * dt * 0.5;
      c.vx = c.vx * frein + Math.sin(c.cap) * 0.035 * dt; c.vz = c.vz * frein + Math.cos(c.cap) * 0.035 * dt;
      c.x += c.vx * dt; c.z += c.vz * dt;
      for (let j = 0; j < i; j++) {      // et ils se poussent
        const o = l[j], dx = c.x - o.x, dz = c.z - o.z, d = Math.hypot(dx, dz) || 1e-3, e = c.r + o.r - d;
        if (e <= 0 || o.age < 0 || o.part) continue;
        const f = Math.min(e, dt * 0.6) / 2 / d;
        c.x += dx * f; c.z += dz * f; o.x -= dx * f; o.z -= dz * f;
        c.vx += dx / d * dt * 0.12; c.vz += dz / d * dt * 0.12; o.vx -= dx / d * dt * 0.12; o.vz -= dz / d * dt * 0.12;
      }
      if (nuit) for (const [x, z] of this.bougies) { const dx = c.x - x, dz = c.z - z, d = Math.hypot(dx, dz) || 1e-3, e = c.r + 0.22 - d; if (e > 0) { const f = Math.min(e, dt * 0.3) / d; c.x += dx * f; c.z += dz * f; } }
      this.retenir(c);
    }
    const m = this.matrice ??= new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(0, 0, 0, 'YXZ'), p = new THREE.Vector3(), s = new THREE.Vector3();
    l.forEach((c, i) => {
      const u = borne(c.age / 0.8, 0, 1) - 1, monte = 1 + 2.7 * u * u * u + 1.7 * u * u, w = calme || gel ? 0 : 1;      // il remonte trop vite, dépasse un peu, se pose
      c.y = -0.4 * (1 - monte) + (gel ? 0.036 * c.k : 0) + w * 0.005 * Math.sin(t * 1.7 + c.phase) + 0.17 * Math.sin(Math.PI * c.saut / 0.42);
      const d = c.part / PLONGEON, f = gel ? 1 - doux(0.2, 1, d) : 1;
      if (d) c.y += gel ? 0.16 * Math.sin(Math.PI * d) : 0.08 * Math.sin(Math.PI * Math.min(1, d * 2)) - 0.55 * doux(0.35, 1, d);
      e.set((gel ? 0 : 1.9 * doux(0, 0.55, d)) + w * 0.05 * Math.sin(t * 1.4 + c.phase * 2), c.cap, w * 0.06 * Math.sin(t * 1.15 + c.phase));
      mesh.setMatrixAt(i, m.compose(p.set(c.x, this.eau.y + c.y, c.z), q.setFromEuler(e), s.setScalar(c.k * f)));
    });
    mesh.count = l.length;
    mesh.instanceMatrix.needsUpdate = true;
  }
}
