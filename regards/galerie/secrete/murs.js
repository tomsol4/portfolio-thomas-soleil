// La salle secrète : la lumière que les lampes des murs posent autour d'elles, et celle qui descend sur la bibliothèque.
// Deux maillages de grands plans, juste devant les murs : l'un avive ce qui est derrière lui et y ajoute une lueur, l'autre éclaire les
// livres. Les places sont relevées dans salle.bin.gz (secteurs de 18°, rayon, hauteur)
import * as THREE from 'three';
import { commun, telephone, SORTIE } from '../musee.js?v=42';

const CHAUD = [1.0, 0.50, 0.17], BLEU = [0.22, 0.46, 1.0], SOMMETS = `
attribute vec4 forme, teinte;
varying vec4 vF, vT;
varying vec3 vP;
void main() { vF = forme; vT = teinte; vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }`;

export function creer(secrete) {
  if (telephone) return {};
  const Z = secrete.uniforms.centre.value.z;
  // des plans qui regardent le milieu de la salle : secteur, rayon, hauteur ; demi-côtés ; ce que le shader en sait
  const plans = () => {
    const pos = [], forme = [], teinte = [], idx = [];
    return {
      poser(n, r, y, a, b, f, t) {
        const w = n * Math.PI / 10, s = Math.sin(w), c = Math.cos(w), k = pos.length / 3;
        for (const [i, j] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { pos.push(-r * s + i * a * c, y + j * b, Z - r * c - i * a * s); forme.push(i * a, j * b, ...f); teinte.push(...t); }
        idx.push(k, k + 1, k + 2, k, k + 2, k + 3);
      },
      // autour d'un anneau, une couronne à huit côtés : le vide du milieu et des coins ne coûte rien
      couronne(n, r, y, dedans, dehors, f, t) {
        const w = n * Math.PI / 10, s = Math.sin(w), c = Math.cos(w), k = pos.length / 3;
        for (let i = 0; i < 16; i++) { const q = (i >> 1) * Math.PI / 4, d = i % 2 ? dehors / Math.cos(Math.PI / 8) : dedans, a = d * Math.cos(q), b = d * Math.sin(q); pos.push(-r * s + a * c, y + b, Z - r * c - a * s); forme.push(a, b, ...f); teinte.push(...t); }
        for (let i = 0; i < 16; i += 2) { const j = (i + 2) % 16; idx.push(k + i, k + i + 1, k + j + 1, k + i, k + j + 1, k + j); }
      },
      finir(plus, fragmentShader) {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('forme', new THREE.Float32BufferAttribute(forme, 4)); g.setAttribute('teinte', new THREE.Float32BufferAttribute(teinte, 4));
        g.setIndex(idx);
        const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { ...commun, centre: secrete.uniforms.centre, vol: secrete.uniforms.vol }, vertexShader: SOMMETS, fragmentShader, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, ...plus }));
        m.renderOrder = 3; m.frustumCulled = false;
        return m;
      },
    };
  };
  const suite = (de, a, plus = 0) => Array.from({ length: a - de + 1 }, (_, i) => de + i + plus);

  // ---------- Autour des lampes ----------
  const l = plans(), rond = (n, r, y, R, w, t, plein) => plein ? l.poser(n, r, y, R + 3 * w, R + 3 * w, [0, -R], [...t, w]) : l.couronne(n, r, y, Math.max(R - 3 * w, 0) * 0.92, R + 3 * w, [0, R], [...t, w]);      // la lueur s'éteint à trois fois sa largeur
  for (const n of [0.64, 1.73, ...suite(2, 17, 0.75), 18.81]) for (const y of [0.866, 0.052]) rond(n, 7.82, y, 0.33, 0.055, CHAUD);
  for (const n of [1.19, ...suite(2, 17, 0.25), 18.27, 19.36]) for (const y of [0.461, -0.353]) rond(n, 7.82, y, 0.33, 0.055, CHAUD);
  for (const n of [4, 6, 8, 11, 13, 16]) rond(n, 7.862, 2.919, 0.488, 0.11, CHAUD);
  rond(18, 7.85, 2.57, 0.812, 0.11, CHAUD);
  for (const n of [0.91, 2, 2.95, 3.98, 5, 6.05, 7, 8, 9.97, 11.03, 12, 12.96, 14, 15.04, 16, 17, 19.09]) { rond(n, 5.842, 2.137, 0.21, 0.026, BLEU); rond(n, 5.80, 2.137, 0.053, 0.045, CHAUD, true); }
  // les bandeaux, tout en haut
  for (const n of [0.68, 1.15, ...suite(2, 18, -0.22), ...suite(2, 18, 0.22), 18.85, 19.32]) l.poser(n, 7.635, 3.592, 0.41 + 0.27, 0.045 + 0.27, [0.365, -0.045], [...CHAUD, 0.09]);
  // le ruban au bord de la galerie, que les escaliers interrompent ; les montants bleus
  for (const [de, a] of [[0.55, 8.5], [9.49, 17.5], [18.52, 19.45]]) {
    const N = Math.round((a - de) * 4), p = (a - de) / N;
    for (let i = 0; i < N; i++) l.poser(de + (i + 0.5) * p, 5.80, 1.018, 5.80 * Math.tan(p * Math.PI / 20), 0.11, [99, 0], [...BLEU, 0.036]);
  }
  for (const n of [1.45, ...suite(2, 17, 0.5), 18.55]) l.poser(n, 7.52, 0.16, 0.18, 0.82, [-0.64, -0.012], [...BLEU, 0.055]);
  // forme.z : la demi-longueur de la lampe (debout si négative) ; forme.w : le rayon de l'anneau (plein si négatif)
  const lueurs = l.finir({ blendSrc: THREE.OneFactor, blendDst: THREE.SrcAlphaFactor }, `
${SORTIE}
uniform vec3 centre;
uniform float vol;
varying vec4 vF, vT;
varying vec3 vP;
void main() {
	if ( miroir > 0.5 ) discard;
	vec2 u = vF.z < 0.0 ? vF.yx : vF.xy, q = vP.xz - centre.xz;
	float d = length( vec2( max( abs( u.x ) - abs( vF.z ), 0.0 ), u.y ) ) - abs( vF.w );
	d = vF.w > 0.0 ? abs( d ) : max( d, 0.0 );
	float grand = step( 0.4, vF.w ), x = min( d / ( 3.0 * vT.w ), 1.0 ), a = ( 1.0 - x ) * ( 1.0 - x ) / ( 1.0 + 5.0 * x * x );
	float w = atan( q.x, q.y ), vague = mix( 0.80 + 0.30 * sin( w - temps * 0.63 ), 0.75 + 0.95 * pow( 0.5 + 0.5 * sin( w * 2.0 - temps * 3.2 ), 2.0 ), vol );
	vec3 c = vT.rgb * a * a * ( 0.085 + 0.05 * grand ) * vague * expo;
	gl_FragColor = vec4( c / ( 1.0 + c.r ), 1.0 + ( 1.5 - 1.1 * grand ) * a * vague * smoothstep( 0.016, 0.05, d ) );      // la lampe même n'est pas avivée : elle déborderait
}`);

  // ---------- La bibliothèque ----------
  const b = plans();
  for (const n of [3, 5, 7, 10, 12, 14, 15]) b.poser(n, 7.30, 2.25, 0.975, 1.10, [0.44, 1.10], [1.0, 0.72, 0.44, 1.2]);
  for (const n of [2, 4, 6, 8, 11, 13, 16]) b.poser(n, 7.30, 1.68, 0.90, 0.54, [0.44, 0.54], [1.0, 0.72, 0.44, 0.85]);
  const rayons = b.finir({ blendSrc: THREE.DstColorFactor, blendDst: THREE.OneFactor }, `
${SORTIE}
uniform float vol;
varying vec4 vF, vT;
varying vec3 vP;
void main() {
	if ( miroir > 0.5 ) discard;
	float bas = vF.w - vF.y, x = abs( vF.x ) - vF.z, ouvert = 0.16 + 0.34 * bas;      // deux nappes, une par applique, qui s'élargissent en descendant
	float nappe = exp( - x * x / ( ouvert * ouvert ) ), a = ( 0.24 + 0.92 * nappe ) * ( 0.34 + 0.66 * exp( - bas * 1.1 ) );
	gl_FragColor = vec4( vT.rgb * vT.w * a * smoothstep( 0.0, 0.10, bas ) * ( 1.0 + 0.25 * vol * sin( temps * 3.2 + vP.x ) ), 0.0 );
}`);
  const objet = new THREE.Group();
  objet.add(lueurs, rayons);
  return { objet };
}
