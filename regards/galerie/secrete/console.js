// La salle secrète : la console. Ses deux écrans, ses deux cartes du ciel et ses touches lumineuses remplacent les dessins figés du
// modèle ; un petit globe de lignes flotte au-dessus de la carte dont on s'approche.
import * as THREE from 'three';
import { commun, SORTIE } from '../musee.js?v=41';

const V3 = (...a) => new THREE.Vector3(...a);
// Tout est mesuré sur le modèle, depuis le milieu de la salle : six pupitres inclinés (k = 0 vers le fond, 3 vers la porte), t le long
// du bord, b vers la colonne, n la face
const PUPITRE = k => { const a = k * Math.PI / 3, s = Math.sin(a), c = Math.cos(a), t = V3(c, 0, -s), n = V3(s * 0.4256, 0.9049, c * 0.4256); return { o: V3(0.795 * s, 1.0675, 0.795 * c), t, n, b: n.clone().cross(t) }; };
const ECRANS = [[V3(-0.162, 1.489, 0.688), V3(-0.2291, 0, 0.9734)], [V3(-0.216, 1.489, -0.673), V3(-0.3053, 0, -0.9523)]].map(([o, n]) => ({ o, n, b: V3(0, 1, 0), t: V3(n.z, 0, -n.x) }));
const CARTES = [0, 3].map(k => ({ ...PUPITRE(k), o: V3(0, 1.107, k ? -0.816 : 0.816) })), RAYON = 0.1945;
// leurs matières, par numéro : télémétrie, ambre, cobalt, émeraude, rubis
const TEINTES = { 16: [0.30, 0.68, 1.0], 24: [1.0, 0.44, 0.07], 25: [0.12, 0.30, 1.0], 50: [0.08, 0.80, 0.42], 51: [1.0, 0.09, 0.05] };
const dans = ({ o, t, b, n }, x, y, z) => { x -= o.x; y -= o.y; z -= o.z; return [x * t.x + y * t.y + z * t.z, x * b.x + y * b.y + z * b.z, x * n.x + y * n.y + z * n.z]; };

const COMMUN = `${SORTIE}
const vec3 AMBRE = vec3( 1.0, 0.40, 0.08 ), PALE = vec3( 0.32, 0.62, 1.0 );
uniform samplerCube tSalle, tSalleDoux;
uniform float vol, tour;
varying vec3 vP, vN;
// un trait de demi-largeur w, jamais plus fin qu'un point de l'image : il pâlit au lieu de scintiller
float trait( float d, float w, float px ) { float l = max( w, px * 0.75 ); return ( 1.0 - smoothstep( l - px * 0.5, l + px * 0.5, abs( d ) ) ) * min( 1.0, w / l ); }
float bande( float d, float w, float px ) { return 1.0 - smoothstep( w - px, w + px, abs( d ) ); }
float finesse( vec2 p ) { return max( max( length( dFdx( p ) ), length( dFdy( p ) ) ), 1e-4 ); }
// des graduations : n traits par tour, de demi-largeur w ; trop serrés, ils se fondent en un gris
float gradue( float a, float n, float w, float r, float px ) { float x = a * n / 6.2832, l = px * n / ( 6.2832 * r ), g = w * n / ( 6.2832 * r ); return mix( trait( abs( fract( x ) - 0.5 ) - 0.5, g, l ), 2.0 * g, smoothstep( 0.30, 0.60, l ) ); }
vec3 verre( vec3 n, float force ) { vec3 v = normalize( cameraPosition - vP ), l = textureLod( tSalle, reflect( - v, n ), 2.5 ).rgb; return min( l, 1.6 ) * ( 0.035 + force * pow( 1.0 - clamp( dot( n, v ), 0.0, 1.0 ), 5.0 ) ); }
`;

const CARTE = `${COMMUN}
uniform vec3 planetes[ 5 ];
varying vec3 vL;
varying vec4 vU;
float n2( vec2 p ) { vec2 i = floor( p ), f = p - i; f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( h1( i ), h1( i + vec2( 1.0, 0.0 ) ), f.x ), mix( h1( i + vec2( 0.0, 1.0 ) ), h1( i + 1.0 ), f.x ), f.y ); }
float segment( vec2 p, vec2 a, vec2 b ) { vec2 d = b - a; return length( p - a - d * clamp( dot( p - a, d ) / dot( d, d ), 0.0, 1.0 ) ); }
void main() {
	if ( miroir > 0.5 ) discard;
	vec3 n = normalize( vN ), l;
	if ( vU.w > 0.5 ) {      // la tranche du verre
		l = vec3( 0.03, 0.10, 0.20 ) * ( 0.3 + 1.1 * vU.z * vU.z ) + verre( n, 0.5 );
		sortir( l * autour( vP ), 0.0 );
		return;
	}
	vec2 p = vU.xy, fuite = - vL.xy / max( vL.z, length( vL ) * 0.30 );      // ce que l'on voit plus bas glisse avec le regard
	float px = finesse( p ), r = length( p ), vif = 1.0 + 0.7 * vol;
	// tout au fond, la nuit et ses étoiles
	vec2 q = p + fuite * 0.40;
	float rq = length( q ), nue = n2( q * 2.6 + 7.0 ) * 0.65 + n2( q * 6.1 + 3.0 ) * 0.35;
	l = mix( vec3( 0.004, 0.010, 0.030 ), vec3( 0.024, 0.056, 0.135 ), smoothstep( 0.35, 0.80, nue ) * ( 1.0 - 0.6 * rq ) );
	vec2 g = q * 8.0, c = floor( g ), e = h2( c );
	float brille = h1( c + 9.0 ), re = 0.030 + 0.085 * brille * brille, le = max( re, px * 8.0 * 0.9 );
	l += mix( PALE, vec3( 1.0, 0.86, 0.66 ), e.x ) * 0.75 * smoothstep( le, 0.0, length( g - c - 0.2 - 0.6 * e ) ) * ( re * re ) / ( le * le ) * step( 0.35, brille ) * ( 0.8 + 0.2 * sin( temps * ( 0.5 + e.y ) + e.x * 40.0 ) );
	l *= smoothstep( 1.06, 0.90, rq );
	// un peu plus haut, trois constellations
	q = p + fuite * 0.26;
	float d = segment( q, vec2( - 0.74, 0.22 ), vec2( - 0.55, 0.47 ) );
	d = min( d, segment( q, vec2( - 0.55, 0.47 ), vec2( - 0.27, 0.52 ) ) ); d = min( d, segment( q, vec2( - 0.27, 0.52 ), vec2( - 0.10, 0.76 ) ) );
	d = min( d, segment( q, vec2( 0.36, 0.62 ), vec2( 0.60, 0.37 ) ) ); d = min( d, segment( q, vec2( 0.60, 0.37 ), vec2( 0.76, 0.05 ) ) );
	d = min( d, segment( q, vec2( - 0.52, - 0.36 ), vec2( - 0.20, - 0.58 ) ) ); d = min( d, segment( q, vec2( - 0.20, - 0.58 ), vec2( 0.15, - 0.70 ) ) ); d = min( d, segment( q, vec2( 0.15, - 0.70 ), vec2( 0.47, - 0.50 ) ) );
	l += PALE * 0.22 * trait( d, 0.004, px );
	// les planètes, chacune sur son cercle, éclairées par le soleil du milieu
	q = p + fuite * 0.11; rq = length( q );
	vec3 astres = vec3( 0.0 );
	float cache = 0.0;
	for ( int i = 0; i < 5; i ++ ) {
		vec3 a = planetes[ i ];
		float ra = length( a.xy ), suit = dot( q, a.xy ) / max( rq * ra, 1e-3 ), derriere = step( 0.0, a.x * q.y - a.y * q.x );
		l += PALE * trait( rq - ra, 0.0045, px ) * ( 0.20 + 0.75 * derriere * smoothstep( 0.1, 1.0, suit ) ) * vif;
		vec2 o = ( q - a.xy ) / a.z;
		float dans = 1.0 - smoothstep( 1.0 - px / a.z, 1.0 + px / a.z, length( o ) );
		if ( dans > 0.0 ) {
			vec3 bombe = vec3( o, sqrt( max( 1.0 - dot( o, o ), 0.0 ) ) );
			float jourA = 0.10 + 0.95 * max( dot( bombe, normalize( vec3( - a.xy / ra, 0.55 ) ) ), 0.0 );
			astres = mix( astres, ( i == 1 ? vec3( 0.95, 0.52, 0.24 ) : i == 3 ? vec3( 0.90, 0.72, 0.46 ) : i == 2 ? vec3( 0.32, 0.66, 0.92 ) : vec3( 0.66, 0.74, 0.86 ) ) * jourA * ( 0.88 + 0.12 * sin( o.y * 7.0 + o.x ) ), dans );
			cache = max( cache, dans );
		}
		if ( i == 3 ) { vec2 b = mat2( 0.90, 0.44, - 0.44, 0.90 ) * o; b.y *= 2.6; l += vec3( 0.80, 0.62, 0.40 ) * 0.6 * trait( length( b ) - 1.75, 0.16, px / a.z * 1.6 ); }      // celle-ci a un anneau
	}
	l = mix( l, astres, cache );
	l += AMBRE * ( 1.3 * exp( - rq * rq * 420.0 ) + 0.42 * exp( - rq * 9.0 ) ) * ( 0.9 + 0.1 * sin( temps * 1.3 ) ) * vif;
	// sur le verre, le cercle gradué, et son repère d'ambre qui avance
	float w = atan( p.y, p.x ), a = mod( w - tour * 0.05, 6.2832 );
	l += PALE * 0.55 * ( trait( r - 0.965, 0.004, px ) + trait( r - 0.880, 0.003, px ) + gradue( w, 72.0, 0.0035, 0.93, px ) * smoothstep( 0.905 - px, 0.905 + px, r ) * step( r, 0.965 ) + gradue( w, 12.0, 0.007, 0.92, px ) * step( 0.88, r ) * step( r, 0.965 ) );
	l += AMBRE * 1.1 * trait( r - 0.922, 0.011, px ) * smoothstep( 0.0, 0.02, a ) * smoothstep( 0.42, 0.40, a );
	sortir( ( l * ( 1.45 + 0.15 * vol ) + verre( n, 0.35 ) ) * autour( vP ), 0.0 );
}`;

const ECRAN = `${COMMUN}
varying vec3 vL, vT;
varying vec4 vU;
void main() {
	vec2 s = vU.xy;      // de -1,72 à 1,72 et de -1 à 1
	vec3 n = normalize( vN + vT * s.x * 0.085 + vec3( 0.0, s.y * 0.075, 0.0 ) );      // le verre est un peu bombé
	vec2 p = s * ( 1.0 + 0.018 * dot( s, s ) ) - vL.xy / max( vL.z, length( vL ) * 0.3 ) * 0.05;
	float px = finesse( p ), t = tour;
	vec3 l = vec3( 0.0015, 0.0035, 0.0085 ) + vec3( 0.0035, 0.0085, 0.019 ) * exp( - dot( p, p ) * 0.55 );
	// les cercles gradués, chacun à son allure
	vec2 q = p - vec2( - 0.74, 0.0 );
	float r = length( q ), w = atan( q.y, q.x );
	l += PALE * 0.60 * ( trait( r - 0.80, 0.0055, px ) + trait( r - 0.46, 0.004, px ) );
	l += PALE * 0.55 * gradue( w + t * 0.10, 60.0, 0.0045, 0.76, px ) * bande( r - 0.755, 0.030, px );
	l += PALE * 0.75 * gradue( w + t * 0.10, 12.0, 0.0075, 0.74, px ) * bande( r - 0.735, 0.050, px );
	l += AMBRE * 0.60 * gradue( w - t * 0.23, 36.0, 0.0050, 0.58, px ) * bande( r - 0.585, 0.028, px );
	l += AMBRE * 0.70 * trait( r - 0.625, 0.006, px ) * smoothstep( - 0.25, - 0.15, sin( w * 2.0 - t * 0.46 ) );
	l += PALE * 0.50 * gradue( w + t * 0.42, 8.0, 0.010, 0.42, px ) * bande( r - 0.415, 0.025, px );
	// la trajectoire : une ellipse qui se trace, tourne un peu à chaque passage, et s'efface derrière son point
	float penche = t * 0.045, v = w - penche, tete = t * 0.55, ro = 0.335 / ( 1.0 + 0.52 * cos( v ) ), pente = 0.52 * sin( v ) * ro * ro / 0.335;
	float passe = mod( tete - v, 6.2832 ), fin = max( 1.0 - passe / 6.2832, 0.0 );
	l += vec3( 1.0, 0.56, 0.20 ) * 1.15 * trait( ( r - ro ) / sqrt( 1.0 + pente * pente / ( ro * ro ) ), 0.0075, px ) * fin * sqrt( fin );
	float rt = 0.335 / ( 1.0 + 0.52 * cos( tete ) );
	vec2 bout = q - rt * vec2( cos( tete + penche ), sin( tete + penche ) );
	l += vec3( 1.0, 0.80, 0.52 ) * ( 1.3 * ( 1.0 - smoothstep( 0.026 - px, 0.026 + px, length( bout ) ) ) + 0.35 * exp( - dot( bout, bout ) * 260.0 ) );
	l += PALE * ( 1.1 * ( 1.0 - smoothstep( 0.040 - px, 0.040 + px, r ) ) + 0.25 * exp( - r * r * 90.0 ) );
	// à droite, une onde qui défile, puis ses niveaux
	if ( p.x > 0.10 ) {
		float x = ( p.x - 0.24 ) / 1.30, dedans = smoothstep( 0.0, 0.10, x ) * smoothstep( 1.0, 0.90, x ), f = p.x * 9.0 - t * 1.7, g = p.x * 21.0 - t * 2.9, ampli = 0.55 + 0.45 * sin( p.x * 2.3 - t * 0.6 );
		float y = ( 0.155 * sin( f ) + 0.075 * sin( g ) ) * ampli * dedans, dy = ( 1.395 * cos( f ) + 1.575 * cos( g ) ) * ampli * dedans;
		float cadre = smoothstep( - px, px, min( min( x, 1.0 - x ), 0.36 - abs( p.y - 0.42 ) ) );
		vec2 m = abs( fract( vec2( p.x - 0.24, p.y - 0.42 ) / 0.1625 + vec2( 0.0, 0.5 ) + 0.5 ) - 0.5 ) * 0.1625;
		l += PALE * 0.085 * max( trait( m.x, 0.003, px ), trait( m.y, 0.003, px ) ) * cadre;
		l += PALE * ( 1.25 * trait( ( p.y - 0.42 - y ) / sqrt( 1.0 + dy * dy ), 0.0085, px ) + 0.16 * exp( - abs( p.y - 0.42 - y ) * 14.0 ) ) * dedans;
		float k = floor( x * 16.0 ), h = 0.10 + 0.40 * ( 0.5 + 0.5 * sin( t * ( 0.5 + 0.9 * h1( vec2( k, 3.0 ) ) ) + k * 2.4 ) ) * ( 0.6 + 0.4 * sin( k * 0.55 + 0.6 ) ), z = p.y + 0.72;
		float barre = ( 1.0 - smoothstep( 0.30 - px * 6.0, 0.30 + px * 6.0, abs( fract( x * 16.0 ) - 0.5 ) ) ) * step( 0.0, x ) * step( x, 1.0 ) * smoothstep( - px, px, z );
		l += mix( AMBRE, vec3( 1.0, 0.56, 0.20 ), z * 1.6 ) * barre * ( 0.50 * ( 1.0 - smoothstep( h - px, h + px, z ) ) + 0.025 * step( z, 0.54 ) );
	}
	l *= ( 0.94 + 0.06 * sin( p.y * 330.0 ) * ( 1.0 - smoothstep( 0.004, 0.010, px ) ) ) * ( 1.0 + 0.35 * vol );
	vec2 bord = vec2( 1.72, 1.0 ) - abs( s );
	l *= smoothstep( 0.0, 0.10, min( bord.x, bord.y ) );
	// le reflet : la salle, et une nappe claire en biais, comme sur un vieux tube
	l += verre( n, 0.45 ) * 0.6 + vec3( 0.008, 0.010, 0.014 ) * smoothstep( 0.0, 0.9, s.y + s.x * 0.35 - 0.35 );
	sortir( l * autour( vP ), max( vP.y - vU.z, 0.0 ) );
}`;

// le rythme d'une lumière : les voyants du modèle ont le leur (secrete.js), les touches s'allument et s'éteignent en douceur
const RYTHME = `
uniform float temps, vol, tour;
float allume( vec2 g ) { return g.y > 0.5 ? smoothstep( - 0.55, 0.35, sin( tour * ( 0.20 + 0.65 * g.x ) + g.x * 80.0 ) ) : smoothstep( - 0.62, - 0.50, sin( temps * ( 0.25 + 1.1 * g.x ) * ( 1.0 + 4.0 * vol ) + g.x * 80.0 ) ); }`;

const TOUCHES = [`attribute vec3 coin, teinte; attribute vec2 rythme; varying vec3 vP, vN, vC, vT; varying float vA; ${RYTHME}
void main() { vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; vN = normal; vC = coin; vT = teinte; vA = allume( rythme ); gl_Position = projectionMatrix * viewMatrix * p; }`, `${COMMUN}
varying vec3 vC, vT;
varying float vA;
void main() {      // un capuchon translucide, éclairé par-dessous
	vec3 n = normalize( vN );
	vec2 c = abs( vC.xy );
	float dessus = step( 0.98, vC.z ), bord = max( c.x, c.y ), coeur = exp( - dot( vC.xy, vC.xy ) * 1.7 ), px = max( fwidth( vC.x ), fwidth( vC.y ) );
	float lueur = mix( 0.22 + 0.30 * vC.z, 0.24 + 1.10 * coeur, dessus ), arete = smoothstep( 0.80 - px, 0.94, bord ) * dessus;
	vec3 l = vT * vT * ( 0.050 + 0.72 * lueur * vA * ( 1.0 + 0.4 * vol ) ) + vT * 0.30 * coeur * coeur * coeur * dessus * vA;
	l = l * ( 1.0 - 0.45 * arete ) + vec3( 1.0, 0.80, 0.60 ) * 0.035 * arete + verre( n, 0.35 );
	sortir( l * autour( vP ), 0.0 );
}`];

const ADDITIF = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const HALOS = [`attribute vec2 coin, rythme; attribute vec3 teinte; varying vec2 vU; varying vec3 vC; ${RYTHME}
void main() { vU = coin; vC = teinte * allume( rythme ) * ( 1.0 + 0.5 * vol ); gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4( position, 1.0 ); }`,
`uniform float miroir, expo; varying vec2 vU; varying vec3 vC;
void main() { if ( miroir > 0.5 ) discard; float r = dot( vU, vU ), a = max( 1.0 - r, 0.0 ); vec3 c = vC * a * a / ( 1.0 + 5.0 * r ) * expo; gl_FragColor = vec4( c / ( 1.0 + max( c.r, max( c.g, c.b ) ) ), 0.0 ); }`];

const GLOBE = [`attribute vec3 pied; attribute vec2 coin; varying vec2 vU; varying vec3 vM; varying float vF;
void main() {
	vec3 m = ( modelMatrix * vec4( position, 1.0 ) ).xyz, v = normalize( cameraPosition - m ), d = normalize( cross( vec3( 0.0, 1.0, 0.0 ), v ) );
	vF = 1.0 - smoothstep( 1.70, 2.15, distance( cameraPosition, ( modelMatrix * vec4( pied, 1.0 ) ).xyz ) );      // on s'approche, il paraît
	vU = coin; vM = v;
	gl_Position = vF > 0.0 ? projectionMatrix * viewMatrix * vec4( m + ( d * coin.x + cross( v, d ) * coin.y ) * 0.080 * ( 0.8 + 0.2 * vF ), 1.0 ) : vec4( 2.0, 2.0, 2.0, 1.0 );
}`, `${COMMUN.replace('varying vec3 vP, vN;', 'vec3 vP = vec3( 0.0 );')}
varying vec2 vU;
varying vec3 vM;
varying float vF;
float mailles( vec3 p, float px ) {      // un méridien tous les 30°, un parallèle tous les 30°
	p.yz = mat2( 0.92, 0.39, - 0.39, 0.92 ) * p.yz;
	float h = clamp( p.y, - 1.0, 1.0 ), rl = sqrt( 1.0 - h * h ), lon = ( atan( p.x, p.z ) + tour * 0.22 ) / 0.5236, lat = asin( h ) / 0.5236;
	return max( trait( ( abs( fract( lon ) - 0.5 ) - 0.5 ) * 0.5236 * rl, 0.0065, px ) * smoothstep( 0.10, 0.30, rl ), trait( ( abs( fract( lat ) - 0.5 ) - 0.5 ) * 0.5236, 0.0065, px ) );
}
void main() {
	if ( miroir > 0.5 ) discard;
	vec3 v = normalize( vM ), d = normalize( cross( vec3( 0.0, 1.0, 0.0 ), v ) ), h = cross( v, d ), s = d * vU.x + h * vU.y;
	float px = finesse( vU ), r2 = dot( vU, vU ), r = sqrt( r2 );
	vec3 l = vec3( 0.0 );
	if ( r < 1.0 ) {
		float z = sqrt( 1.0 - r2 ), l3 = px / max( z, 0.30 );
		l += PALE * ( mailles( s + v * z, l3 ) * 0.36 + mailles( s - v * z, l3 ) * 0.11 + 0.008 + 0.028 * r2 * r2 );
	}
	l += PALE * 0.28 * trait( r - 1.0, 0.008, px );
	// un anneau penché, et le petit astre qui le suit
	vec3 axe = vec3( 0.30, 0.93, 0.21 );
	float face = dot( v, axe );
	face = abs( face ) < 0.12 ? 0.12 : face;
	vec3 o = s - v * dot( s, axe ) / face;
	l += AMBRE * 0.42 * trait( length( o ) - 1.36, 0.0075, px / abs( face ) );
	vec3 e = normalize( cross( axe, vec3( 0.0, 0.0, 1.0 ) ) ), lune = ( e * cos( tour * 0.5 ) + cross( axe, e ) * sin( tour * 0.5 ) ) * 1.36;
	float dl = distance( vU, vec2( dot( lune, d ), dot( lune, h ) ) );
	l += vec3( 1.0, 0.70, 0.36 ) * ( 0.9 * ( 1.0 - smoothstep( 0.045 - px, 0.045 + px, dl ) ) + 0.18 * exp( - dl * dl * 90.0 ) );
	// le faisceau qui le porte, à peine visible
	float y = clamp( ( - vU.y - 0.6 ) / 1.7, 0.0, 1.0 ), x = vU.x / mix( 0.95, 0.30, y );
	l += PALE * 0.024 * exp( - x * x * 2.2 ) * smoothstep( 0.0, 0.25, y ) * smoothstep( 1.0, 0.70, y );
	l *= vF * ( 0.85 + 0.6 * vol ) * expo;
	gl_FragColor = vec4( l / ( 1.0 + max( l.r, max( l.g, l.b ) ) ), 0.0 );
}`];

// des surfaces posées dans un repère, réunies en un seul maillage
class Tas {
  constructor(...noms) { this.noms = noms; this.pos = []; this.nor = []; this.idx = []; this.plus = noms.map(() => []); }
  point(p, n, ...plus) { this.pos.push(p.x, p.y, p.z); this.nor.push(n.x, n.y, n.z); plus.forEach((v, i) => this.plus[i].push(...v)); return this.pos.length / 3 - 1; }
  carre(a, b, c, d) { this.idx.push(a, b, c, a, c, d); }
  maille(matiere, ordre = 0) {
    const g = new THREE.BufferGeometry(), n = this.pos.length / 3, poser = (nom, t) => g.setAttribute(nom, new THREE.Float32BufferAttribute(t, t.length / n));
    poser('position', this.pos); poser('normal', this.nor); this.noms.forEach((nom, i) => poser(nom, this.plus[i])); g.setIndex(this.idx);
    const m = new THREE.Mesh(g, matiere);
    m.position.z = 24.92; m.renderOrder = ordre;
    return m;
  }
}
const lieu = ({ o, t, b, n }, u, v, w) => V3().copy(o).addScaledVector(t, u).addScaledVector(b, v).addScaledVector(n, w);

// Dans le modèle, on retire les dessins figés et les touches qui brûlaient (leurs triangles se replient sur un point), et l'on
// relève au passage la place de chaque lumière
function relever(secrete) {
  const part = secrete.parts.fixe101, tenue = secrete.tenues.find(([m]) => m.parent === part), [mesh, geo, , esquisse] = tenue;
  const { array: place } = geo.attributes.place, { array: lum } = geo.attributes.lumPiece, { array: nor } = geo.attributes.normal, marque = new Uint8Array(place.length / 4), touches = new Map(), voyants = new Map(), pupitres = Array.from({ length: 6 }, (_, k) => PUPITRE(k));
  for (let i = 0; i < marque.length; i++) {
    const m = place[i * 4 + 3];
    if (!TEINTES[m] && m !== 28) continue;
    const [x, y, z] = [0, 1, 2].map(q => place[i * 4 + q] * mesh.scale.x + mesh.position.getComponent(q));
    if (x * x + z * z > 1.3 || y < 0.98 || y > 1.7) continue;
    if (m === 28) {      // le dos ivoire des écrans devient de l'acier bleu sombre ; leur cadre et leurs côtés ne changent pas
      if (ECRANS.some(e => { const [u, v, w] = dans(e, x, y, z); return Math.abs(u) < 0.245 && Math.abs(v) < 0.155 && w > -0.056 && w < -0.050 && nor[i * 4] * e.n.x + nor[i * 4 + 2] * e.n.z < -114; })) place[i * 4 + 3] = 1;
      continue;
    }
    if (y > 1.35) { if (ECRANS.some(e => { const [u, v, w] = dans(e, x, y, z); return Math.abs(u) < 0.21 && Math.abs(v) < 0.12 && w > 0.0083 && w < 0.024; })) marque[i] = 1; continue; }
    const k = (Math.round(Math.atan2(x, z) / (Math.PI / 3)) + 6) % 6, [u, v, w] = dans(pupitres[k], x, y, z);
    if (k % 3 === 0 && Math.hypot(u, v) < 0.24) { if (m === 16) marque[i] = 1; continue; }
    const touche = w > 0.015 && Math.abs(u) < 0.27;
    if (!touche && (m === 16 || Math.abs(w) > 0.014 || Math.abs(Math.abs(u) - 0.335) > 0.05)) continue;
    const cle = touche ? [k, Math.round((u + 0.21) / 0.084), Math.round((v + 0.1475) / 0.097)].join() : [k, u > 0, Math.round(v / 0.06)].join(), liste = touche ? touches : voyants;
    if (touche) marque[i] = 1;
    let t = liste.get(cle);
    if (!t) liste.set(cle, t = { k, m, numero: lum[i * 4] / 255, bas: [9, 9, 9], haut: [-9, -9, -9] });
    [u, v, w].forEach((c, q) => { t.bas[q] = Math.min(t.bas[q], c); t.haut[q] = Math.max(t.haut[q], c); });
  }
  geo.attributes.place.needsUpdate = true;
  for (const { index } of [geo, esquisse]) {
    const { array: a } = index;
    for (let i = 0; i < a.length; i += 3) if (marque[a[i]]) a[i + 1] = a[i + 2] = a[i];
    index.needsUpdate = true;
  }
  return { touches: [...touches.values()], voyants: [...voyants.values()], pupitres, tenue };
}

export function creer(secrete) {
  const { tSalle, tSalleDoux, vol } = secrete.uniforms, tour = { value: 0 }, planetes = { value: Array.from({ length: 5 }, () => V3()) }, uniforms = { ...commun, tSalle, tSalleDoux, vol, tour, planetes };
  const matiere = ([vertexShader, fragmentShader], plus) => new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader, side: THREE.DoubleSide, ...plus });
  const { touches, voyants, pupitres, tenue: [modele, , metaux] } = relever(secrete), objet = new THREE.Group();
  // chaque surface connaît la place de l'œil dans son propre repère : c'est ce qui donne la profondeur
  const SURFACE = `attribute vec3 cote; attribute vec4 lieu; varying vec3 vP, vN, vL, vT; varying vec4 vU;
    void main() { vec4 p = modelMatrix * vec4( position, 1.0 ); vec3 d = cameraPosition - p.xyz; vP = p.xyz; vN = normal; vT = cote; vU = lieu; vL = vec3( dot( d, cote ), dot( d, cross( normal, cote ) ), dot( d, normal ) ); gl_Position = projectionMatrix * viewMatrix * p; }`;

  const cartes = new Tas('cote', 'lieu'), ecrans = new Tas('cote', 'lieu'), N = 72;
  for (const c of CARTES) {
    const milieu = cartes.point(lieu(c, 0, 0, 0.0118), c.n, c.t.toArray(), [0, 0, 1, 0]);
    let avant;
    for (let i = 0; i <= N; i++) {
      const a = i / N * 2 * Math.PI, x = Math.cos(a), y = Math.sin(a), dehors = V3().addScaledVector(c.t, x).addScaledVector(c.b, y), p = (r, w, n, ...l) => cartes.point(lieu(c, x * r, y * r, w), n, c.t.toArray(), l);
      const la = [p(RAYON, 0.0118, c.n, x, y, 1, 0), p(RAYON, 0.0118, dehors, x, y, 1, 1), p(RAYON + 0.0012, -0.004, dehors, x, y, 0, 1)];
      if (avant) { cartes.idx.push(milieu, avant[0], la[0]); cartes.carre(avant[2], la[2], la[1], avant[1]); }
      avant = la;
    }
  }
  objet.add(cartes.maille(matiere([SURFACE, CARTE])));
  for (const e of ECRANS) {
    const grille = [];
    for (let j = 0; j <= 8; j++) for (let i = 0; i <= 12; i++) { const x = i / 6 - 1, y = j / 4 - 1; grille.push(ecrans.point(lieu(e, x * 0.2168, y * 0.1258, 0.0084 + 0.0060 * (1 - x * x) * (1 - y * y)), e.n, e.t.toArray(), [x * 1.72, y, 0, 0])); }
    for (let j = 0; j < 8; j++) for (let i = 0; i < 12; i++) { const a = j * 13 + i; ecrans.carre(grille[a], grille[a + 1], grille[a + 14], grille[a + 13]); }
  }
  objet.add(ecrans.maille(matiere([SURFACE, ECRAN])));

  // au dos des écrans, une tôle de laiton patiné (5), quatre fentes (fer noir, 0) au-dessus du bras, quatre vis (laiton doré, 12) :
  // les métaux du modèle, sous la lumière moyenne relevée sur ce dos
  const dos = new Tas('place', 'lumPiece', 'lumColonne'), grain = modele.scale.x;
  for (const e of ECRANS) {
    const point = (m, n, u, v, w) => { const p = lieu(e, u, v, w).sub(modele.position).divideScalar(grain); return dos.point(p, n, [p.x, p.y, p.z, m], [0.122, 0.122, 0.125], [0.251, 0.192, 0.129]); };
    const plaque = (m, contour, w0, w1) => {      // un contour, de la profondeur w0 à w1 : sa face, puis sa tranche
      const n = e.n.clone().negate(), face = contour.map(([u, v]) => point(m, n, u, v, w1));
      for (let i = 2; i < face.length; i++) dos.idx.push(face[0], face[i - 1], face[i]);
      contour.forEach(([u, v], i) => {
        const [a, b] = contour[(i + 1) % contour.length], cote = V3().addScaledVector(e.t, b - v).addScaledVector(e.b, u - a).normalize();
        dos.carre(point(m, cote, u, v, w0), point(m, cote, a, b, w0), point(m, cote, a, b, w1), point(m, cote, u, v, w1));
      });
    };
    const rect = (x, y0, y1) => [[-x, y0], [x, y0], [x, y1], [-x, y1]];
    plaque(5, rect(0.205, -0.120, 0.121), -0.0510, -0.0545);
    for (const v of [0.042, 0.060, 0.078, 0.096]) plaque(0, rect(0.140, v - 0.0035, v + 0.0035), -0.0545, -0.0555);
    for (const u of [-0.188, 0.188]) for (const v of [-0.104, 0.105]) plaque(12, Array.from({ length: 10 }, (_, i) => [u + 0.007 * Math.cos(i * Math.PI / 5), v + 0.007 * Math.sin(i * Math.PI / 5)]), -0.0545, -0.0570);
  }
  const tole = dos.maille(metaux[0]);
  tole.scale.copy(modele.scale); tole.position.add(modele.position);
  objet.add(tole);

  const caps = new Tas('coin', 'teinte', 'rythme'), halos = new Tas('coin', 'teinte', 'rythme');
  const halo = (t, r, w, force, vite) => {
    const p = pupitres[t.k], [u, v] = [0, 1].map(q => (t.bas[q] + t.haut[q]) / 2), c = TEINTES[t.m].map(x => x * force);
    halos.carre(...[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, y]) => halos.point(lieu(p, u + x * r, v + y * r, w), p.n, [x, y], c, [t.numero, vite])));
  };
  for (const t of touches) {
    const p = pupitres[t.k], coin = (x, y, z) => lieu(p, ...[x, y, z].map((s, q) => s > 0 ? t.haut[q] : t.bas[q]));
    const face = (n, coins) => caps.carre(...coins.map(([x, y, z]) => caps.point(coin(x, y, z), n, [x, y, z], TEINTES[t.m], [t.numero, 1])));
    face(p.n, [[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]);
    for (const s of [-1, 1]) {
      face(p.t.clone().multiplyScalar(s), [[s, -1, 0], [s, 1, 0], [s, 1, 0.97], [s, -1, 0.97]]);
      face(p.b.clone().multiplyScalar(s), [[-1, s, 0], [1, s, 0], [1, s, 0.97], [-1, s, 0.97]]);
    }
    halo(t, 0.080, t.bas[2] + 0.0025, 0.42, 1);
  }
  for (const t of voyants) halo(t, 0.055, -0.0062, 0.30, 0);
  if (touches.length) objet.add(caps.maille(matiere(TOUCHES)));
  if (halos.pos.length) objet.add(halos.maille(matiere(HALOS, { ...ADDITIF, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }), 5));

  // le globe flotte entre la carte et le bas de l'écran : il ne cache ni l'un ni la colonne
  const globes = new Tas('pied', 'coin');
  for (const c of CARTES) globes.carre(...[[-1.5, -2.4], [1.5, -2.4], [1.5, 1.5], [-1.5, 1.5]].map(coin => globes.point(V3(0, c.o.y + 0.205, c.o.z * 1.03), c.n, c.o.toArray(), coin)));
  const globe = globes.maille(matiere(GLOBE, ADDITIF), 6);
  globe.frustumCulled = false;
  objet.add(globe);

  const ORBITES = [[0.215, 0.030, 0.31, 0.4], [0.335, 0.038, 0.215, 2.3], [0.475, 0.052, 0.150, 4.4], [0.635, 0.066, 0.098, 5.6], [0.785, 0.044, 0.066, 1.2]];
  const avancer = () => ORBITES.forEach(([r, taille, vite, depart], i) => planetes.value[i].set(r * Math.cos(depart + tour.value * vite), r * Math.sin(depart + tour.value * vite), taille));
  avancer();
  return {
    objet,
    animer(dt, vol) {
      tour.value += dt * (1 + 7 * vol);
      avancer();
      const { x, z } = secrete.v.pose.pos;
      globe.visible = Math.hypot(x, Math.abs(z - 24.92) - 0.816) < 2.3;
    },
  };
}
