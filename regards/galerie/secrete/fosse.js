// La salle secrète : l’étage du bas. Une brume au ras du sol, que le réacteur éclaire ; trois tuyaux qui soufflent, chacun son tour ; et,
// de loin en loin, une gerbe d’étincelles entre deux rouages. Pendant le voyage, tout s’emballe
import * as THREE from 'three';
import { commun, telephone } from '../musee.js?v=42';

const SOL = -2.08, MUR = 7.42;
const ADDITIF = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const BRUIT = `
float h( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
float n( vec2 p ) { vec2 i = floor( p ), f = p - i; f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( h( i ), h( i + vec2( 1.0, 0.0 ) ), f.x ), mix( h( i + vec2( 0.0, 1.0 ) ), h( i + 1.0 ), f.x ), f.y ); }`;

export function creer(secrete) {
  const { centre, souffle, vol } = secrete.uniforms, Z = centre.value.z, uniforms = { ...commun, centre, souffle, vol, elan: { value: 0 } }, objet = new THREE.Group();
  const ajouter = (g, vertexShader, fragmentShader, Genre = THREE.Mesh) => { const m = new Genre(g, new THREE.ShaderMaterial({ ...ADDITIF, uniforms, vertexShader, fragmentShader })); m.renderOrder = 6; m.frustumCulled = false; objet.add(m); return m; };
  const forme = attributs => { const g = new THREE.BufferGeometry(); for (const [nom, [t, k]] of Object.entries(attributs)) g.setAttribute(nom, new THREE.Float32BufferAttribute(t, k)); return g; };
  const COINS = [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]];

  // la brume : des nappes l’une sur l’autre, du pied du réacteur au pied du mur
  const pos = [], nappe = [], NAPPES = telephone ? [0.10] : [0.07, 0.24], N = 40;
  NAPPES.forEach((y, k) => {
    for (let i = 0; i < N; i++) for (const [u, w] of COINS) { const a = (i + u) * 2 * Math.PI / N, r = w ? MUR : 1.5; pos.push(r * Math.sin(a), SOL + y, Z + r * Math.cos(a)); nappe.push(k); }
  });
  ajouter(forme({ position: [pos, 3], nappe: [nappe, 1] }), `
    attribute float nappe; uniform vec3 centre; varying vec3 vQ; varying float vK;
    void main() { vQ = position - centre; vK = nappe; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }`, `
    uniform float miroir, expo, temps, souffle, vol, elan; uniform vec3 centre; varying vec3 vQ; varying float vK;${BRUIT}
    void main() {
      if ( miroir > 0.5 ) discard;
      float r = length( vQ.xz ), t = temps * 0.045 + elan * 0.5 + vK * 9.0, s = ( 0.05 + 0.03 * vK ) * t, bat = 0.72 + 0.28 * souffle + vol * ( 0.95 * souffle - 0.22 );
      vec2 p = mat2( cos( s ), sin( s ), - sin( s ), cos( s ) ) * vQ.xz;      // elle tourne lentement autour du réacteur
      float gros = n( p * 0.75 + vec2( t, - t * 0.6 ) ), fin = n( p * 2.1 + gros * 2.2 - vec2( t * 1.7, t ) );
      float d = smoothstep( 0.46, 0.80, gros * 0.62 + fin * 0.38 + 0.05 * vol ) * smoothstep( 1.5, 1.9, r ) * smoothstep( 7.35, 6.6, r );
      vec3 vue = cameraPosition - centre - vQ;
      d *= smoothstep( 0.25, 1.3, length( vue ) );
      float pres = max( r - 1.2, 0.0 );
      vec3 c = vec3( 1.0, 0.43, 0.16 ) * 0.150 * bat / ( 0.55 + pres * pres ) + vec3( 1.0, 0.60, 0.30 ) * 0.030 * smoothstep( 4.5, 7.2, r ) + vec3( 0.30, 0.42, 0.62 ) * 0.0035;
      c *= d * ( 1.0 - 0.22 * vK ) * expo;
      gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 );
    }`);

  // des filets de lumière : sous le nez de chaque marche des quatre escaliers
  const filets = { position: [[], 3], bande: [[], 3] };
  const filet = (n, r, y, large, haut) => {
    const a = n * Math.PI / 10, [s, c] = [Math.sin(a), Math.cos(a)];
    for (const [u, w] of COINS) { const x = (u - 0.5) * 2 * large; filets.position[0].push(-s * r + c * x, y + w * haut, Z - c * r - s * x); filets.bande[0].push(x, w * Math.abs(haut), large); }
  };
  for (const n of [2, 7, 12, 16]) for (let j = 0; j < 10; j++) filet(n, 4.218 + 0.1667 * j, -0.222 - 0.1875 * j, 0.44, -0.16);
  ajouter(forme(filets), `
    attribute vec3 bande; varying vec3 vB; void main() { vB = bande; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }`, `
    uniform float miroir, expo, vol, souffle; varying vec3 vB;
    void main() {
      if ( miroir > 0.5 ) discard;
      float f = max( fwidth( vB.y ), 1e-4 ), bout = 1.0 - smoothstep( vB.z - 0.10, vB.z, abs( vB.x ) );
      float trait = ( 1.0 - smoothstep( 0.005, 0.005 + 1.5 * f, vB.y ) ) * min( 1.0, 0.007 / f );      // au loin, il s’élargit et pâlit d’autant
      vec3 c = ( vec3( 1.0, 0.64, 0.30 ) * trait * 0.55 + vec3( 1.0, 0.56, 0.25 ) * 0.12 * exp( - vB.y * 22.0 ) * smoothstep( 0.20, 0.10, vB.y ) ) * bout * bout * ( 1.0 + vol * ( souffle - 0.4 ) ) * expo;
      gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 );
    }`);
  // la vapeur : d’une bride de tuyau, vers la salle et vers le haut ; [secteur, hauteur, longueur]
  const jets = { position: [[], 3], coin: [[], 3], vers: [[], 3] };
  (telephone ? [[8.325, -1.45, 1.0]] : [[8.325, -1.45, 1.0], [14.325, -0.55, 0.9], [5.325, -1.45, 0.85]]).forEach(([n, y, long], k) => {
    const a = n * Math.PI / 10, d = [-Math.sin(a), -Math.cos(a)], r = MUR + 0.05;
    for (const [u, w] of COINS) { jets.position[0].push(d[0] * r, y, Z + d[1] * r); jets.coin[0].push(u, w, k); jets.vers[0].push(-d[0] * 0.72 * long, 0.62 * long, -d[1] * 0.72 * long); }
  });
  ajouter(forme(jets), `
    attribute vec3 coin, vers; uniform float temps, vol; varying vec3 vU; varying float vA;
    void main() {
      float t = fract( temps / ( 9.0 + 2.3 * coin.z ) + coin.z * 0.37 ) * ( 9.0 + 2.3 * coin.z );      // un souffle, puis plus rien pendant de longues secondes
      vA = max( smoothstep( 0.0, 0.25, t ) * ( 1.0 - smoothstep( 1.4, 3.4, t ) ), vol * ( 1.5 + 0.4 * sin( temps * 7.0 + coin.z * 2.0 ) ) );
      vec3 p = position + vers * coin.y * ( 1.0 + 0.25 * vol ), cote = normalize( cross( vers, cameraPosition - position ) );
      vU = coin;
      gl_Position = projectionMatrix * viewMatrix * vec4( p + cote * ( coin.x - 0.5 ) * 0.95, 1.0 );
      if ( vA < 0.004 ) gl_Position = vec4( 2.0, 2.0, 2.0, 1.0 );
    }`, `
    uniform float miroir, expo, temps; varying vec3 vU; varying float vA;${BRUIT}
    void main() {
      if ( miroir > 0.5 ) discard;
      float y = vU.y, file = y * 3.2 - temps * 3.4 + vU.z * 7.0, large = 0.045 + 0.62 * y, x = ( vU.x - 0.5 ) * 2.0 + ( n( vec2( file * 0.7, vU.z ) ) - 0.5 ) * 0.5 * y;
      float flocon = 0.35 + 0.95 * n( vec2( x * 2.4 / ( 0.3 + y ), file ) ) * ( 0.5 + n( vec2( x * 5.0 + 9.0, file * 2.0 ) ) );
      float a = exp( - x * x / ( large * large ) * 1.6 ) * flocon * smoothstep( 0.0, 0.03, y ) * pow( max( 1.0 - y, 0.0 ), 1.15 ) * smoothstep( 1.0, 0.7, abs( vU.x - 0.5 ) * 2.0 );
      vec3 c = vec3( 0.34, 0.27, 0.21 ) * a * vA * expo;
      gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 );
    }`);

  // les étincelles : là où deux rouages se touchent, elles jaillissent ensemble, retombent et s’éteignent
  const r = n => secrete.parts[`rouage${n}`]?.position, contacts = [[1, 2, 0.66], [1, 3, 0.68], [1, 5, 0.68]], eclats = { position: [[], 3], sens: [[], 3], graine: [[], 2] };
  if (r(1)) for (let i = 0; i < (telephone ? 8 : 21); i++) {
    const [a, b, k] = contacts[i % 3], p = r(a).clone().lerp(r(b), k), dedans = [-p.x, Z - p.z].map(v => v / Math.hypot(p.x, Z - p.z)), t = (Math.random() - 0.5) * 1.5, s = 0.5 + 0.6 * Math.random();
    eclats.position[0].push(p.x + dedans[0] * 0.07, p.y, p.z + dedans[1] * 0.07);
    eclats.sens[0].push(dedans[0] * s * 0.5 - dedans[1] * t, 0.3 + 1.2 * Math.random(), dedans[1] * s * 0.5 + dedans[0] * t);
    eclats.graine[0].push(i % 3, Math.random());
  }
  ajouter(forme(eclats), `
    attribute vec3 sens; attribute vec2 graine; uniform float temps, vol; varying float vA;
    void main() {
      float tour = mix( 13.0, 2.6, step( 0.5, vol ) ), t = fract( temps / tour + graine.x / 3.0 ) * tour - 0.12 * graine.y, vie = 0.45 + 0.45 * graine.y;
      vec3 p = position + sens * t + vec3( 0.0, - 3.2 * t * t, 0.0 );
      vec4 q = viewMatrix * vec4( p, 1.0 );
      vA = step( 0.0, t ) * ( 1.0 - smoothstep( 0.4 * vie, vie, t ) );
      gl_Position = vA > 0.0 ? projectionMatrix * q : vec4( 2.0, 2.0, 2.0, 1.0 );
      gl_PointSize = clamp( 13.0 / - q.z, 2.0, 7.0 );
    }`, 'uniform float miroir, expo; varying float vA; void main() { if ( miroir > 0.5 ) discard; vec3 c = mix( vec3( 1.0, 0.28, 0.05 ), vec3( 1.0, 0.72, 0.36 ), vA ) * vA * 1.4 * smoothstep( 0.5, 0.1, length( gl_PointCoord - 0.5 ) ) * expo; gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 ); }', THREE.Points);

  return { objet, animer(dt, v) { uniforms.elan.value += dt * v; } };      // la brume accélère sans sauter
}
