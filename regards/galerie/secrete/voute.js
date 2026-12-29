// La salle secrète : la voûte. Le ciel est composé une seule fois, en entier, dans une image (projection stéréographique depuis le zénith :
// une étoile y reste ronde partout) ; la matière de la voûte n'a plus qu'à la lire, dans la direction du regard. À côté, les mêmes étoiles
// en longue pose, sur quatre durées : le voyage passe de l'une à l'autre
import * as THREE from 'three';
import { telephone } from '../musee.js?v=41';

const COTE = telephone ? 1024 : 3072, BORD = 1.1;      // le bord de l'image, un peu sous l'horizon (secrete.js le connaît aussi)
const vers = (secteur, zenith) => new THREE.Vector3(-Math.sin(secteur * Math.PI / 10) * Math.sin(zenith), Math.cos(zenith), -Math.cos(secteur * Math.PI / 10) * Math.sin(zenith));
// la Voie lactée : un grand cercle, dont on voit le cœur en entrant, à droite de la colonne
const COEUR = vers(8.5, 1.17), AXE = new THREE.Vector3().crossVectors(COEUR, vers(4.6, 0.75)).normalize(), LONG = new THREE.Vector3().crossVectors(AXE, COEUR);

const PLEIN = 'varying vec2 vU; void main() { vU = position.xy; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
// le ciel sans ses étoiles (scripts/galerie_3d/ciel_secrete.py) : un grain très léger efface les marches de ses 256 tons
const CIEL = `
varying vec2 vU;
uniform sampler2D t;
float h( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
void main() {
	vec2 e = vec2( clamp( vU.x * 0.25 + 0.25, 0.001, 0.499 ), 0.5 - vU.y * 0.5 );
	vec3 c = texture2D( t, e ).rgb + ( h( gl_FragCoord.xy ) - 0.5 ) / 200.0;
	gl_FragColor = vec4( pow( max( c, 0.0 ), vec3( 2.2 ) ) * 0.25, texture2D( t, e + vec2( 0.5, 0.0 ) ).g );      // alpha : ce que la poussière laisse passer des étoiles
}`;
// une étoile : un point rond, jamais plus fin que deux points de l'image ; les plus vives ont un halo
const ETOILES = `
attribute vec4 teinte;
varying vec4 vT;
varying float vD;
void main() { vT = teinte; vD = 2.0 * ceil( teinte.a * 3.2 ) + 2.0; gl_Position = vec4( position.xy, 0.0, 1.0 ); gl_PointSize = vD; }`;
const ETOILE = `
varying vec4 vT;
varying float vD;
void main() { float r = length( gl_PointCoord - 0.5 ) * vD / vT.a; gl_FragColor = vec4( vT.rgb * ( exp( - r * r ) + 0.05 * exp( - r * 1.7 ) * smoothstep( 3.2, 2.0, r ) ), 1.0 ); }`;
// la même, en longue pose : un arc autour du zénith, vif en tête
const TRAITS = `
attribute vec4 etoile;
uniform float longueur;
varying vec2 vT;
varying float vF;
void main() {
	float a = etoile.y - position.x * longueur, r = etoile.x + position.y * ${(5.4 * BORD / COTE).toFixed(7)};
	vT = position.xy; vF = etoile.z;
	gl_Position = vec4( r * vec2( cos( a ), sin( a ) ) / ${BORD.toFixed(2)}, 0.0, 1.0 );
}`;
const TRAIT = `
uniform vec4 voie;
varying vec2 vT;
varying float vF;
void main() { gl_FragColor = voie * vF * exp( - vT.y * vT.y * 9.0 ) * pow( max( 1.0 - vT.x, 0.0 ), 1.3 ) * smoothstep( 0.0, 0.03, vT.x ); }`;

let image;
export async function preparer(musee) { image = await createImageBitmap(await musee.lire('secrete/ciel.webp?v=41').then(r => r.blob()), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); }

function peindre(renderer) {
  const fond = Object.assign(new THREE.Texture(image), { generateMipmaps: false, minFilter: THREE.LinearFilter, flipY: false, needsUpdate: true });
  let graine = 20261229;      // toujours le même ciel
  const hasard = () => { graine = graine + 0x6D2B79F5 | 0; let t = Math.imul(graine ^ graine >>> 15, 1 | graine); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const N = telephone ? 14000 : 46000, pos = [], teinte = [], vives = [], d = new THREE.Vector3(), COULEURS = [[0.62, 0.76, 1], [0.80, 0.88, 1], [1, 0.97, 0.92], [1, 0.84, 0.62], [1, 0.68, 0.42]];
  while (pos.length < N * 3) {
    const y = 1.1 * hasard() - 0.1, a = 2 * Math.PI * hasard(), c = Math.sqrt(1 - y * y);
    d.set(c * Math.cos(a), y, c * Math.sin(a));
    const s = Math.asin(d.dot(AXE)), l = Math.atan2(d.dot(LONG), d.dot(COEUR)), dense = Math.exp(-s * s / 0.035) * (0.4 + 0.6 * Math.exp(-l * l / 1.2));
    if (hasard() > 0.05 + 0.95 * dense) continue;
    const x = d.x / (1 + y), z = d.z / (1 + y), flux = Math.min(0.011 * hasard() ** -0.84, 4), vif = Math.min(flux / 2, 1), [r, v, b] = COULEURS[Math.min(4, Math.floor(5 * (0.55 * hasard() + 0.45 * hasard())))];
    const taille = 0.66 + 0.50 * Math.sqrt(vif), force = flux * 0.95 / (taille * taille);
    pos.push(x / BORD, z / BORD, 0); teinte.push(r * force, v * force, b * force, taille);
    vives.push([Math.hypot(x, z), Math.atan2(z, x), flux]);
  }
  const plein = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const etoiles = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)).setAttribute('teinte', new THREE.Float32BufferAttribute(teinte, 4));
  const PLAT = { depthTest: false, depthWrite: false }, somme = (blendSrc, blendSrcAlpha) => ({ ...PLAT, transparent: true, blending: THREE.CustomBlending, blendSrc, blendDst: THREE.OneFactor, blendSrcAlpha, blendDstAlpha: THREE.OneFactor });
  const u = value => ({ value }), camera = new THREE.Camera(), scene = new THREE.Scene();
  const poser = (geo, mat, Genre = THREE.Mesh) => { const m = new Genre(geo, mat); m.frustumCulled = false; scene.add(m); };
  const cible = plus => new THREE.WebGLRenderTarget(COTE, COTE, { depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, ...plus });
  const avant = [renderer.getRenderTarget(), renderer.autoClear, renderer.getClearColor(new THREE.Color()), renderer.getClearAlpha()];
  renderer.autoClear = true; renderer.setClearColor(0, 0);
  const rendre = c => { renderer.setRenderTarget(c); renderer.render(scene, camera); for (const m of scene.children) m.material.dispose(); scene.clear(); };
  // le ciel d'abord en grand (la poussière, dans alpha, voile les étoiles), puis rangé sur 32 bits par point : moitié moins de mémoire à lire
  const brouillon = cible({ type: THREE.HalfFloatType, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  const ciel = cible({ type: THREE.HalfFloatType, ...(renderer.extensions.has('EXT_color_buffer_float') ? { format: THREE.RGBFormat, internalFormat: 'R11F_G11F_B10F' } : {}) });
  poser(plein, new THREE.ShaderMaterial({ ...PLAT, uniforms: { t: u(fond) }, vertexShader: PLEIN, fragmentShader: CIEL }));
  poser(etoiles, new THREE.ShaderMaterial({ ...somme(THREE.DstAlphaFactor, THREE.ZeroFactor), vertexShader: ETOILES, fragmentShader: ETOILE }), THREE.Points);
  rendre(brouillon);
  poser(plein, new THREE.ShaderMaterial({ ...PLAT, uniforms: { t: u(brouillon.texture) }, vertexShader: PLEIN, fragmentShader: 'varying vec2 vU; uniform sampler2D t; void main() { gl_FragColor = vec4( min( texture2D( t, vU * 0.5 + 0.5 ).rgb, 6.0 ), 1.0 ); }' }));
  rendre(ciel);
  // les longues poses : une par couche de l'image
  const arc = new THREE.InstancedBufferGeometry(), P = 40, bande = [], liste = [];
  for (let i = 0; i <= P; i++) for (const e of [-1, 1]) bande.push(i / P, e, 0);
  for (let i = 0; i < P; i++) liste.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 2, 2 * i + 1, 2 * i + 3);
  vives.sort((a, b) => b[2] - a[2]).length = telephone ? 600 : 1000;
  arc.setAttribute('position', new THREE.Float32BufferAttribute(bande, 3)); arc.setIndex(liste);
  arc.setAttribute('etoile', new THREE.InstancedBufferAttribute(new Float32Array(vives.flatMap(([r, a, f]) => [r, a, Math.min(0.9, 0.60 * f ** 0.75), 0])), 4));
  const traits = cible({ type: THREE.UnsignedByteType });
  [0.03, 0.11, 0.32, 0.75].forEach((longueur, i) => poser(arc, new THREE.ShaderMaterial({ ...somme(THREE.OneFactor, THREE.OneFactor), side: THREE.DoubleSide, uniforms: { longueur: u(longueur), voie: u(new THREE.Vector4(...[0, 1, 2, 3].map(k => +(k === i)))) }, vertexShader: TRAITS, fragmentShader: TRAIT })));
  rendre(traits);
  for (const x of [plein, etoiles, arc, brouillon, fond]) x.dispose();
  image.close();
  renderer.setRenderTarget(avant[0]); renderer.autoClear = avant[1]; renderer.setClearColor(avant[2], avant[3]);
  return [ciel.texture, traits.texture];
}

export function creer(secrete) {
  const { uniforms: u, v } = secrete, h = Math.random;
  [u.tCiel.value, u.tTraits.value] = peindre(secrete.musee.renderer);
  return {
    attente: 9, age: 9, duree: 1,
    animer(dt, vol) {
      u.tourne.value = (u.tourne.value + dt * (0.0011 + 0.55 * vol * vol)) % (2 * Math.PI);
      // une étoile filante, de loin en loin, à côté de ce que l'on regarde : ailleurs, ou derrière la colonne, personne ne la verrait
      if (vol < 0.05 && (this.attente -= dt) < 0) {
        const cote = h() < 0.5 ? 1 : -1, cap = v.pose.cap + cote * (0.32 + 0.25 * h()), r = 0.56 + 0.14 * h(), a = cap + cote * (1.6 + 0.8 * h()), l = 0.24 + 0.14 * h();
        this.route = [-Math.sin(cap) * r, -Math.cos(cap) * r, -Math.sin(a) * l, -Math.cos(a) * l];
        this.attente = 20 + 20 * h(); this.age = 0; this.duree = 0.7 + 0.5 * h();
      }
      if (this.age > 1.5) return void (u.eclat.value = 0);
      this.age += dt / this.duree;
      const [x, z, dx, dz] = this.route, tete = Math.min(this.age, 1), queue = Math.max(0, Math.min(this.age, 1.4) - 0.45) / 0.95;
      u.filante.value.set(x + dx * tete, z + dz * tete, x + dx * queue, z + dz * queue);
      u.eclat.value = Math.min(1, this.age * 5) * Math.max(0, 1 - Math.max(0, this.age - 0.7) / 0.8) ** 2;
    }
  };
}
