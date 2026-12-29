// La salle secrète : le voyage. Une onde de lumière part de la colonne ; puis des filets d'énergie et des poussières d'or montent
// autour d'elle, avec quelques arcs jusqu'aux anneaux ; enfin un dernier souffle, et l'or retombe comme de la neige. Rien n'éclate ni ne
// clignote : chaque lumière met du temps à venir et à partir. Hors du voyage, rien ne se dessine
import * as THREE from 'three';
import { commun, telephone } from '../musee.js?v=41';
import { calme } from '../visite.js?v=41';

const doux = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hasard = x => { const s = Math.sin(x * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s); };
const LONG = 0.2, FIN = 19, FILETS = telephone ? 3 : 5, ARCS = 2;      // la neige d'or finit de tomber bien après l'arrivée
// L'image est déjà resserrée entre 0 et 1 : une lumière s'y pose sans jamais dépasser 1, sinon les lampes éblouiraient
const POSEE = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcColorFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const POSER = 'void poser( vec3 c ) { if ( miroir < 0.5 ) c *= expo; gl_FragColor = vec4( c / ( 1.0 + max( c.r, max( c.g, c.b ) ) ), 0.0 ); }';

// L'onde éclaire la salle elle-même : ses grandes faces sont redessinées à la même place, avec cette seule lumière
const ONDE = {
  vertexShader: `
attribute vec4 place;
varying vec3 vP, vN;
varying float vK;
invariant gl_Position;
void main() {
	vK = place.w;
	vec4 p = modelMatrix * vec4( place.xyz, 1.0 );
	vP = p.xyz; vN = mat3( modelMatrix ) * normal;
	gl_Position = projectionMatrix * viewMatrix * p;
}`,
  fragmentShader: `
uniform float expo, miroir;
uniform vec3 centre;
uniform vec4 onde;      // où en est le front ; sa douceur, sa traîne, sa force
uniform highp sampler2D tMatieres;
varying vec3 vP, vN;
varying float vK;
${POSER}
void main() {
	vec3 q = vP - centre;
	float x = onde.x - length( q - vec3( 0.0, 0.2, 0.0 ) );
	if ( miroir > 0.5 || x < - onde.y || x > onde.z * 5.0 ) discard;
	vec3 c = texelFetch( tMatieres, ivec2( int( vK + 0.5 ), 0 ), 0 ).rgb, n = normalize( vN ), l = normalize( vec3( 0.0, 1.7, 0.0 ) - q );
	if ( dot( n, cameraPosition - vP ) < 0.0 ) n = - n;
	float bande = smoothstep( - onde.y, 0.0, x ) * exp( - max( x, 0.0 ) / onde.z );
	poser( vec3( 1.0, 0.60, 0.22 ) * ( 0.06 + c ) * ( bande + 0.7 * exp( - x * x * 90.0 ) * onde.y / ( onde.y + onde.z ) ) * onde.w * ( 0.25 + 0.75 * max( dot( n, l ), 0.0 ) ) );
}` };

const RUBANS = {
  vertexShader: `
attribute vec3 fil;      // où l'on est le long du fil, de quel côté, et son numéro
uniform float tour, avance, force, haut;
uniform vec3 centre;
uniform vec4 arcs[ ${ARCS} ];      // un arc : sa direction, son hasard, sa force
varying vec4 vU;
varying float vF;
float h( float x ) { return fract( sin( x * 127.1 ) * 4375.85 ); }
float brise( float x ) { float i = floor( x ); return mix( h( i ), h( i + 1.0 ), x - i ) - 0.5; }
vec3 rond( float a, float r, float y ) { return vec3( r * sin( a ), y, r * cos( a ) ); }
vec3 lieu( float s, float n ) {
	if ( n < ${FILETS}.0 - 0.5 ) {      // un filet : autour du verre, puis le long du cuivre
		float y = 1.02 + 3.16 * s, r = 0.70 + 1.02 * max( y - 3.36, 0.0 ) + 0.045 * sin( s * 13.0 + n * 2.1 - tour * 2.6 ) + 0.025 * sin( s * 29.0 - n * 3.7 - tour * 4.1 );
		return rond( n * 6.2832 / ${FILETS}.0 + s * ( 6.6 + 0.9 * sin( n * 2.4 ) ) + tour * 0.8, r, y );
	}
	vec4 a = arcs[ int( ( n - ${FILETS}.0 ) * 0.5 + 0.01 ) ];
	float k = a.y * 40.0 + n * 9.0, tenu = sin( 3.1416 * s );
	return rond( a.x + s * ( a.y - 0.5 ) * 0.9 + tenu * ( brise( s * 7.0 + k ) * 0.55 + brise( s * 19.0 + k ) * 0.20 ), 0.62 + 1.12 * s + tenu * ( 0.26 + 0.30 * brise( s * 9.0 + k + 5.0 ) ), 3.22 + 1.42 * s + tenu * 0.16 * brise( s * 13.0 + k + 3.0 ) );
}
void main() {
	float s = fil.x, n = fil.z;
	bool arc = n > ${FILETS}.0 - 0.5;
	vec3 p = lieu( s, n ) + centre, t = lieu( s + 0.006, n ) + centre - p, v = cameraPosition - p;
	float point = 2.0 * length( v ) / ( projectionMatrix[ 1 ][ 1 ] * haut ), fin = arc ? 0.0055 : 0.006, large = max( fin, 0.75 * point ), bord = max( arc ? 0.05 : 0.075, 3.0 * point );      // jamais plus fin qu'un point : plus pâle, plutôt
	p += normalize( cross( t, v ) ) * fil.y * bord;
	vU = vec4( s, fil.y, n, bord / large );
	vF = fin / large;
	if ( arc ) vF *= arcs[ int( ( n - ${FILETS}.0 ) * 0.5 + 0.01 ) ].z * ( mod( n - ${FILETS}.0, 2.0 ) > 0.5 ? 0.45 : 1.0 );
	else vF *= force * ( 1.0 - smoothstep( avance - 0.25, avance, s ) );
	gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );
}`,
  fragmentShader: `
uniform float expo, miroir, tour;
varying vec4 vU;
varying float vF;
${POSER}
void main() {
	float s = vU.x, n = vU.z, d = vU.y * vU.w, trait = exp( - d * d ), nimbe = max( 1.0 - vU.y * vU.y, 0.0 );
	nimbe *= nimbe;
	if ( n > ${FILETS}.0 - 0.5 ) { poser( ( vec3( 1.9, 1.75, 1.7 ) * trait + vec3( 0.20, 0.13, 0.08 ) * nimbe ) * vF * smoothstep( 0.0, 0.04, s ) * ( 1.0 - 0.5 * s ) ); return; }
	float court = 0.5 + 0.5 * sin( s * 10.0 - tour * 3.4 + n * 1.9 ), vif = ( 0.08 + 1.10 * court * court * court ) * smoothstep( 0.10, 0.32, s ) * ( 1.0 - smoothstep( 0.80, 1.0, s ) );
	poser( ( vec3( 1.4, 0.90, 0.40 ) * trait + vec3( 0.12, 0.055, 0.016 ) * nimbe ) * vif * vF );
}` };

const OR = {
  vertexShader: `
attribute vec4 graine;
uniform float t, tour, haut;
uniform vec3 centre;
varying float vA;
void main() {
	float w = graine.w * 40.0, f = fract( graine.x + tour * ( 0.13 + 0.12 * graine.y ) ), serre = smoothstep( 0.08, 0.72, f );
	// aspirée : elle part du sol, se resserre autour de la colonne en tournant plus vite, et suit le cuivre
	float r = mix( 1.55 + 2.3 * graine.z, 0.72 + 0.55 * graine.z * graine.z, serre ), y = 0.03 + 4.1 * pow( f, 1.15 ), a = 6.2832 * graine.w + 2.4 * f + 6.0 * f * f;
	r += 1.05 * max( y - 3.36, 0.0 );
	// puis le souffle l'écarte, et elle tombe, comme de la neige
	float chute = max( t - 8.1 - 0.9 * graine.y, 0.0 ), lache = smoothstep( 0.0, 1.4, chute ), part = fract( graine.x * 7.31 + graine.z );
	r += ( 0.3 + 3.6 * part ) * ( 1.0 - exp( - 0.55 * chute ) );
	y += 0.35 * graine.z * ( 1.0 - exp( - 1.6 * chute ) ) - ( 0.34 + 0.22 * graine.y ) * ( chute - ( 1.0 - exp( - 1.1 * chute ) ) / 1.1 );
	a += 0.05 * chute;
	vec3 p = vec3( r * sin( a ), y, r * cos( a ) ) + vec3( sin( chute * 1.3 + w ), 0.0, cos( chute * 1.1 + w * 1.7 ) ) * 0.13 * lache;
	float sol = r > 4.75 ? 1.14 : 0.0, fond = smoothstep( 0.0, 0.55, sol - p.y );      // posée au sol, elle fond
	p.y = max( p.y, sol + 0.012 );
	vec4 q = viewMatrix * vec4( p + centre, 1.0 );
	gl_Position = projectionMatrix * q;
	float taille = ( 0.015 + 0.036 * pow( graine.y, 4.0 ) ) * projectionMatrix[ 1 ][ 1 ] * haut * 0.5 / max( - q.z, 0.1 ), vue = clamp( taille, 2.0, 11.0 );
	gl_PointSize = vue;
	float monte = smoothstep( 1.0 + 1.4 * graine.y, 2.2 + 1.4 * graine.y, t ) * smoothstep( 0.0, 0.10, f ) * ( 1.0 - smoothstep( 0.86, 1.0, f ) );
	vA = mix( monte * ( 0.55 + 0.6 * serre ), 1.15 + 0.3 * sin( chute * 1.6 + w ), lache ) * ( 1.0 - fond ) * ( 1.0 - smoothstep( ${FIN - 3}.0, ${FIN}.0, t ) ) * smoothstep( 0.35, 1.2, - q.z ) * min( taille * taille / ( vue * vue ), 1.0 );
}`,
  fragmentShader: `
uniform float expo, miroir, reste;
varying float vA;
${POSER}
void main() {
	if ( miroir > 0.5 || vA < 0.002 ) discard;
	float d = length( gl_PointCoord - 0.5 ) * 2.0, p = max( 1.0 - d, 0.0 );
	poser( mix( vec3( 1.0, 0.46, 0.10 ), vec3( 1.0, 0.68, 0.28 ), p ) * p * p * ( 0.5 + 1.6 * p ) * vA * reste );
}` };

// les planchers, puis ce qui est peint, en bois ou en cuir, sauf les petits détails : le métal et la voûte se passent de l'onde, qui coûte ainsi bien moins
function grandes(geo, grain, bas, { data, width }) {
  const { array: idx } = geo.index, { array: p } = geo.attributes.place, { array: n } = geo.attributes.normal, garde = [], g = new THREE.BufferGeometry(), assez = (LONG / grain) ** 2;
  const cote = (a, b) => (p[b] - p[a]) ** 2 + (p[b + 1] - p[a + 1]) ** 2 + (p[b + 2] - p[a + 2]) ** 2;
  for (let i = 0; i < idx.length; i += 3) {
    const a = idx[i] * 4, b = idx[i + 1] * 4, c = idx[i + 2] * 4, y = p[a + 1] * grain + bas, plat = n[a + 1] > 112 && (Math.abs(y + 0.01) < 0.03 || Math.abs(y - 1.13) < 0.03);
    const genre = data[(2 * width + p[a + 3]) * 4];
    if (plat || genre > 0.5 && genre < 4.5 && (cote(a, b) > assez || cote(b, c) > assez || cote(a, c) > assez)) garde.push(idx[i], idx[i + 1], idx[i + 2]);
  }
  Object.assign(g.attributes, { place: geo.attributes.place, normal: geo.attributes.normal });
  g.setIndex(new THREE.BufferAttribute(new idx.constructor(garde), 1));
  g.boundingBox = geo.boundingBox; g.boundingSphere = geo.boundingSphere;
  return g;
}

export function creer(secrete) {
  if (calme) return {};
  const { uniforms: U, musee, tenues, parts } = secrete, objet = new THREE.Group();
  objet.name = 'voyage'; objet.visible = false;
  const u = { ...commun, centre: U.centre, tMatieres: U.tMatieres, t: { value: 0 }, tour: { value: 0 }, haut: { value: 720 }, avance: { value: 0 }, force: { value: 0 }, reste: { value: 1 }, onde: { value: new THREE.Vector4(0, 1, 1, 0) }, arcs: { value: Array.from({ length: ARCS }, () => new THREE.Vector4()) } };
  const matiere = (m, plus) => new THREE.ShaderMaterial({ uniforms: u, ...m, ...POSEE, ...plus });
  const ajouter = (o, ordre) => { o.renderOrder = ordre; o.frustumCulled = false; objet.add(o); return o; };

  // l'onde : la salle, sans ce qui tourne ni ses petits détails
  const ondes = [], lumiere = matiere(ONDE);
  if (!telephone) for (const [mesh, complete] of tenues) if (Object.keys(parts).some(k => k.startsWith('fixe') && parts[k] === mesh.parent)) {
    const m = ajouter(new THREE.Mesh(grandes(complete, mesh.scale.x, mesh.position.y, U.tMatieres.value.image), lumiere), 3), boite = new THREE.Box3();
    m.frustumCulled = true; m.scale.copy(mesh.scale); m.position.copy(mesh.position).add(mesh.parent.position); m.updateMatrixWorld(true);
    boite.copy(m.geometry.boundingBox).applyMatrix4(m.matrixWorld).translate(new THREE.Vector3(0, -0.2, -U.centre.value.z));
    m.userData = { pres: boite.distanceToPoint(new THREE.Vector3()), loin: Math.hypot(...['x', 'y', 'z'].map(k => Math.max(-boite.min[k], boite.max[k]))) };
    ondes.push(m);
  }

  const fil = [], idx = [];
  for (let n = 0; n < FILETS + 2 * ARCS; n++) {
    const N = n < FILETS ? 96 : 36;
    for (let i = 0; i <= N; i++) { const k = fil.length / 3; fil.push(i / N, -1, n, i / N, 1, n); if (i < N) idx.push(k, k + 1, k + 2, k + 2, k + 1, k + 3); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('fil', new THREE.Float32BufferAttribute(fil, 3)); g.setIndex(idx);
  const rubans = ajouter(new THREE.Mesh(g, matiere(RUBANS)), 6);

  const N = telephone ? 300 : 1000, or = new THREE.BufferGeometry();
  or.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 3), 3));
  or.setAttribute('graine', new THREE.BufferAttribute(Float32Array.from({ length: N * 4 }, Math.random), 4));
  const poudre = ajouter(new THREE.Points(or, matiere(OR)), 6);

  const allure = t => doux(0.6, 2.8, t) * (1 - doux(7.4, 9.6, t));      // le tourbillon se lance, puis s'arrête
  let envol = null, t = FIN, reprise = 0, clarte = 0;
  const calmer = () => { objet.visible = false; t = FIN; if (clarte) U.K.value.y = clarte; };
  return {
    objet,
    animer(dt) {
      const e = secrete.envol;
      if (e && e !== envol) {
        if (t < FIN && t > 9 && (reprise += dt) < 0.7) { t += dt; u.reste.value = 1 - reprise / 0.7; }      // il neige encore d'un voyage d'avant : cet or-là s'efface d'abord
        else {
          envol = e; t = e.t; reprise = 0; clarte ||= U.K.value.y; u.reste.value = 1; u.tour.value = 0;
          for (let x = 0; x < t; x += 0.02) u.tour.value += 0.02 * allure(x);
        }
      } else if (e) { if (e.t > t + 1) return calmer(); t = Math.max(t, e.t); }      // le voyage s'est achevé sans nous
      else if (t < FIN) { if (t < 10) return calmer(); t += dt; }      // on est sorti en plein voyage : il ne reprend pas sans nous
      if (t >= FIN) { if (objet.visible) calmer(); return; }
      objet.visible = true;
      u.t.value = t; u.tour.value += dt * allure(t);
      u.haut.value = musee.renderer.domElement.height;
      const tour = u.tour.value, plein = doux(1.6, 3.4, t) * (1 - doux(7.4, 9.0, t));
      // l'onde du départ, vive et brève ; celle de l'arrivée, large et lente
      const x = Math.min(Math.max((t - 0.2) / 2.7, 0), 1), z = Math.min(Math.max((t - 8.2) / 3.4, 0), 1), o = u.onde.value;
      if (t < 5) o.set(0.5 + 10.5 * x * (1.35 - 0.35 * x), 0.16, 0.38, 1.35 * doux(0, 0.14, x) * (1 - doux(0.62, 1, x)));
      else o.set(0.5 + 12.5 * z * (1.4 - 0.4 * z), 1.6, 2.6, 0.40 * doux(0, 0.3, z) * (1 - doux(0.5, 1, z)));
      for (const m of ondes) m.visible = o.w > 0.002 && o.x + o.y > m.userData.pres && o.x - 5 * o.z < m.userData.loin;
      u.avance.value = 1.3 * doux(0.5, 2.4, t); u.force.value = doux(0.4, 1.4, t) * (1 - doux(7.4, 9.2, t));
      // un arc toutes les sept dixièmes de seconde, jamais deux à la fois
      u.arcs.value.forEach((a, i) => {
        const c = tour / (0.7 * ARCS) + i / ARCS, n = Math.floor(c), s = (c - n) * 0.7 * ARCS, k = hasard(n * ARCS + i);
        a.set(6.2832 * hasard(k * 9 + i), k, plein * doux(0, 0.12, s) * (1 - doux(0.18, 0.62, s)), 0);
      });
      rubans.visible = u.force.value > 0.002; poudre.visible = t > 1;
      U.K.value.y = clarte * (1 + plein * (0.13 * Math.sin(tour * 2.1) + 0.05 * Math.sin(tour * 3.7 + 1)));      // la lumière de la salle ondule
    },
  };
}
