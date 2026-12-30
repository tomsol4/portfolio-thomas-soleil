// La salle secrète : la voûte. Le ciel est composé une seule fois, en entier, dans une image (projection stéréographique depuis le zénith :
// une étoile y reste ronde partout) ; la matière de la voûte n'a plus qu'à la lire, dans la direction du regard. À côté, les mêmes étoiles
// en longue pose, sur quatre durées : le voyage passe de l'une à l'autre
import * as THREE from 'three';
import { telephone } from '../musee.js?v=43';

const COTE = telephone ? 2048 : 4096, POSES = telephone ? 1024 : 3072, BORD = 1.1;      // le bord de l'image, un peu sous l'horizon (secrete.js le connaît aussi)
const vers = (secteur, zenith) => new THREE.Vector3(-Math.sin(secteur * Math.PI / 10) * Math.sin(zenith), Math.cos(zenith), -Math.cos(secteur * Math.PI / 10) * Math.sin(zenith));
// la Voie lactée : un grand cercle, dont on voit le cœur en entrant, à droite de la colonne
const COEUR = vers(8.5, 1.17), AXE = new THREE.Vector3().crossVectors(COEUR, vers(4.6, 0.75)).normalize(), LONG = new THREE.Vector3().crossVectors(AXE, COEUR);
// centre, rayon (en radians), nombre d'étoiles, éclat, couleur
const AMAS = [[vers(6.4, 0.86), 0.030, 90, 0.030, 0], [vers(12.25, 1.17), 0.055, 60, 0.018, 0], [vers(9.6, 0.98), 0.022, 260, 0.010, 3], [vers(3.4, 0.98), 0.026, 120, 0.016, 1], [vers(18.2, 1.02), 0.020, 240, 0.010, 3]];

const PLEIN = 'varying vec2 vU; void main() { vU = position.xy; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
// le ciel sans ses étoiles (scripts/galerie_3d/ciel_secrete.py) ; celles qui sont trop faibles pour être posées une à une sont semées
// ici, serrées, d'autant plus vives que la Voie lactée est claire : de près, elle n'est faite que d'étoiles
const CIEL = `
varying vec2 vU;
uniform sampler2D t;
vec4 h4( vec2 p ) { vec4 q = fract( p.xyxy * vec4( 0.1031, 0.1030, 0.0973, 0.1099 ) ); q += dot( q, q.wzxy + 33.33 ); return fract( ( q.xxyz + q.yzzw ) * q.zywx ); }
vec3 semis( vec2 p, float pente, float seuil, float net ) {
	vec3 s = vec3( 0.0 );
	for ( int k = 0; k < 9; k ++ ) {
		vec2 i = floor( p ) + vec2( k % 3 - 1, k / 3 - 1 );
		vec4 a = h4( i );
		vec2 e = p - i - a.xy;
		s += clamp( pow( a.z + 1e-4, - pente ) - seuil, 0.0, 60.0 ) * exp( - dot( e, e ) * net ) * mix( vec3( 1.15, 0.86, 0.60 ), vec3( 0.72, 0.90, 1.20 ), a.w );
	}
	return s;
}
void main() {
	vec2 e = vec2( clamp( vU.x * 0.25 + 0.25, 0.001, 0.499 ), 0.5 - vU.y * 0.5 );
	vec3 c = pow( max( texture2D( t, e ).rgb + ( h4( gl_FragCoord.xy ).x - 0.5 ) / 200.0, 0.0 ), vec3( 2.4 ) ) * 0.5;
	float clair = dot( c, vec3( 0.25, 0.55, 0.20 ) ), passe = texture2D( t, e + vec2( 0.5, 0.0 ) ).g;
	float gaz = smoothstep( 0.35, 0.75, 1.0 - c.g / ( c.r + 1e-4 ) );      // un nuage d'hydrogène luit, il n'est pas fait d'étoiles
	c = c * mix( 0.68 + 0.72 * semis( gl_FragCoord.xy / 2.7, 0.62, 1.0, 12.0 ), vec3( 1.0 ), 1.0 - ( 1.0 - 0.75 * gaz ) * ( 0.25 + 0.75 * smoothstep( 0.004, 0.030, clair ) ) ) + ( 0.0004 + 0.055 * clair ) * passe * semis( gl_FragCoord.xy / 8.0 + 400.0, 0.95, 2.2, 70.0 );
	gl_FragColor = vec4( c, 1.0 );
}`;
// une étoile : un point rond, jamais plus fin que deux points de l'image, voilé par la poussière ; les plus vives ont un halo
const ETOILES = `
attribute vec4 teinte;
uniform sampler2D t;
varying vec4 vT;
varying float vD;
void main() { vT = vec4( teinte.rgb * texture2D( t, vec2( position.x * 0.25 + 0.75, 0.5 - position.y * 0.5 ) ).g, teinte.a ); vD = 2.0 * ceil( teinte.a * 5.5 ) + 2.0; gl_Position = vec4( position.xy, 0.0, 1.0 ); gl_PointSize = vD; }`;
const ETOILE = `
varying vec4 vT;
varying float vD;
void main() { float r = length( gl_PointCoord - 0.5 ) * vD / vT.a; gl_FragColor = vec4( min( vT.rgb * ( exp( - r * r ) + 0.030 * exp( - r * 1.05 ) * smoothstep( 5.5, 3.0, r ) ), 6.0 ), 1.0 ); }`;
// la même, en longue pose : un arc autour du zénith, vif en tête
const TRAITS = `
attribute vec4 etoile;
uniform float longueur;
varying vec2 vT;
varying float vF;
void main() {
	float a = etoile.y - position.x * longueur, r = etoile.x + position.y * ${(5.4 * BORD / POSES).toFixed(7)};
	vT = position.xy; vF = etoile.z;
	gl_Position = vec4( r * vec2( cos( a ), sin( a ) ) / ${BORD.toFixed(2)}, 0.0, 1.0 );
}`;
const TRAIT = `
uniform vec4 voie;
varying vec2 vT;
varying float vF;
void main() { gl_FragColor = voie * vF * exp( - vT.y * vT.y * 9.0 ) * pow( max( 1.0 - vT.x, 0.0 ), 1.3 ) * smoothstep( 0.0, 0.03, vT.x ); }`;

let image;
export async function preparer(musee) { image = await createImageBitmap(await musee.lire('secrete/ciel.webp?v=43').then(r => r.blob()), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); }

function peindre(renderer) {
  const fond = Object.assign(new THREE.Texture(image), { generateMipmaps: false, minFilter: THREE.LinearFilter, flipY: false, needsUpdate: true });
  let graine = 20261229;      // toujours le même ciel
  const hasard = () => { graine = graine + 0x6D2B79F5 | 0; let t = Math.imul(graine ^ graine >>> 15, 1 | graine); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const N = telephone ? 16000 : 46000, pos = [], teinte = [], vives = [], d = new THREE.Vector3(), COULEURS = [[0.46, 0.66, 1], [0.70, 0.84, 1], [1, 0.96, 0.90], [1, 0.80, 0.52], [1, 0.60, 0.32]];
  const poserEtoile = (flux, [r, v, b]) => {
    const x = d.x / (1 + d.y), z = d.z / (1 + d.y), vif = Math.min(flux / 2, 1), taille = 0.72 + 0.95 * vif ** 0.6, force = flux * 1.05 / (taille * taille);
    pos.push(x / BORD, z / BORD, 0); teinte.push(r * force, v * force, b * force, taille);
    vives.push([Math.hypot(x, z), Math.atan2(z, x), flux]);
  };
  while (pos.length < N * 3) {
    const y = 1.1 * hasard() - 0.1, a = 2 * Math.PI * hasard(), c = Math.sqrt(1 - y * y);
    d.set(c * Math.cos(a), y, c * Math.sin(a));
    const s = Math.asin(d.dot(AXE)), l = Math.atan2(d.dot(LONG), d.dot(COEUR)), dense = Math.exp(-s * s / 0.035) * (0.4 + 0.6 * Math.exp(-l * l / 1.2));
    if (hasard() > 0.05 + 0.95 * dense) continue;
    poserEtoile(Math.min(0.0060 * hasard() ** -0.88, 6), COULEURS[Math.min(4, Math.floor(5 * (0.55 * hasard() + 0.45 * hasard())))]);
  }
  // quelques amas : des étoiles nées ensemble, bleues quand elles sont jeunes, dorées quand elles sont vieilles
  for (const [centre, rayon, combien, vif, couleur] of AMAS) for (let i = 0; i < combien; i++) {
    const r = rayon * hasard() ** 1.6, a = 2 * Math.PI * hasard(), e = new THREE.Vector3(0, 1, 0).cross(centre).normalize();
    d.copy(centre).addScaledVector(e, r * Math.cos(a)).addScaledVector(e.cross(centre), r * Math.sin(a)).normalize();
    poserEtoile(Math.min(vif * hasard() ** -0.85, 3), COULEURS[couleur + (hasard() < 0.25)]);
  }
  const plein = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const etoiles = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)).setAttribute('teinte', new THREE.Float32BufferAttribute(teinte, 4));
  const PLAT = { depthTest: false, depthWrite: false }, somme = (blendSrc, blendSrcAlpha) => ({ ...PLAT, transparent: true, blending: THREE.CustomBlending, blendSrc, blendDst: THREE.OneFactor, blendSrcAlpha, blendDstAlpha: THREE.OneFactor });
  const u = value => ({ value }), camera = new THREE.Camera(), scene = new THREE.Scene();
  const poser = (geo, mat, Genre = THREE.Mesh) => { const m = new Genre(geo, mat); m.frustumCulled = false; scene.add(m); };
  const cible = (cote, plus) => new THREE.WebGLRenderTarget(cote, cote, { depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, ...plus });
  const avant = [renderer.getRenderTarget(), renderer.autoClear, renderer.getClearColor(new THREE.Color()), renderer.getClearAlpha()];
  renderer.autoClear = true; renderer.setClearColor(0, 0);
  const rendre = c => { renderer.setRenderTarget(c); renderer.render(scene, camera); for (const m of scene.children) m.material.dispose(); scene.clear(); };
  // rangé sur 32 bits par point : moitié moins de mémoire à lire
  const ciel = cible(COTE, { type: THREE.HalfFloatType, ...(renderer.extensions.has('EXT_color_buffer_float') ? { format: THREE.RGBFormat, internalFormat: 'R11F_G11F_B10F' } : {}) });
  poser(plein, new THREE.ShaderMaterial({ ...PLAT, uniforms: { t: u(fond) }, vertexShader: PLEIN, fragmentShader: CIEL }));
  poser(etoiles, new THREE.ShaderMaterial({ ...somme(THREE.OneFactor, THREE.OneFactor), uniforms: { t: u(fond) }, vertexShader: ETOILES, fragmentShader: ETOILE }), THREE.Points);
  rendre(ciel);
  // les longues poses : une par couche de l'image
  const arc = new THREE.InstancedBufferGeometry(), P = 40, bande = [], liste = [];
  for (let i = 0; i <= P; i++) for (const e of [-1, 1]) bande.push(i / P, e, 0);
  for (let i = 0; i < P; i++) liste.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 2, 2 * i + 1, 2 * i + 3);
  vives.sort((a, b) => b[2] - a[2]).length = telephone ? 600 : 1000;
  arc.setAttribute('position', new THREE.Float32BufferAttribute(bande, 3)); arc.setIndex(liste);
  arc.setAttribute('etoile', new THREE.InstancedBufferAttribute(new Float32Array(vives.flatMap(([r, a, f]) => [r, a, Math.min(0.9, 0.60 * f ** 0.75), 0])), 4));
  const traits = cible(POSES, { type: THREE.UnsignedByteType });
  [0.03, 0.11, 0.32, 0.75].forEach((longueur, i) => poser(arc, new THREE.ShaderMaterial({ ...somme(THREE.OneFactor, THREE.OneFactor), side: THREE.DoubleSide, uniforms: { longueur: u(longueur), voie: u(new THREE.Vector4(...[0, 1, 2, 3].map(k => +(k === i)))) }, vertexShader: TRAITS, fragmentShader: TRAIT })));
  rendre(traits);
  for (const x of [plein, etoiles, arc, fond]) x.dispose();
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
