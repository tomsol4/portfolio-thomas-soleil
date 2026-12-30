// La salle secrète, derrière la porte de l'entrée. La porte ne s'ouvre pas : on passe au travers, dans une lueur, et c'est
// là seulement que la salle se charge. Le modèle est de Thomas ; scripts/salle_secrete.py en retire ce qui ne se voit pas et calcule sa
// lumière. Ici : les matières, la porte, ce qui bouge. On y marche sur trois étages :
// etages.js. Sa console fait voyager dans le temps : hiver.js.
import * as THREE from 'three';
import { commun, telephone, doigt, SORTIE, REFLET } from './musee.js?v=43';
import { calme } from './visite.js?v=43';
import { Etages } from './etages.js?v=43';

const $ = id => document.getElementById(id);
const V3 = (...a) => new THREE.Vector3(...a), V4 = (...a) => new THREE.Vector4(...a);
const doux = (a, b, x) => { const t = borne((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }, borne = (v, a, b) => Math.min(b, Math.max(a, v));
const Z = 16, DERRIERE = 17.2, COEUR = 16.1;   // le mur de l'entrée ; ici, on a fini de le traverser ; au cœur de la lueur, on ne voit plus qu'elle
const CENTRE = 24.92;                          // le milieu de la salle (scripts/galerie_3d/secrete.py)
// ses trois planchers, et les escaliers de l'un à l'autre (secteurs de 18° du modèle)
const PLANCHERS = [-2.0825, -0.0105, 1.1295], ESCALIERS = [[9, 1], [18, 1], [2, -1], [7, -1], [12, -1], [16, -1]].map(([n, vers]) => ({ sens: [-Math.sin(n * Math.PI / 10), -Math.cos(n * Math.PI / 10)], vers }));

// ---------- Matières ----------
// Plus d'un million de triangles : chaque sommet ne porte que le strict nécessaire, sa matière se lit au point dessiné. Son numéro
// est le même sur tout le triangle, mais surtout pas « flat » : sous Windows, cela double le temps de chaque image
const SOMMETS = `
attribute vec4 place;
attribute vec3 lumPiece, lumColonne;
uniform vec2 K;
varying vec3 vP, vN;
centroid varying vec3 vA, vB;
varying float vK;
invariant gl_Position;
void main() {
	vK = place.w;
	vec4 p = modelMatrix * vec4( place.xyz, 1.0 );
	vP = p.xyz; vN = mat3( modelMatrix ) * normal;
	vA = lumPiece * lumPiece * K.x; vB = lumColonne * lumColonne * K.y;
	gl_Position = projectionMatrix * viewMatrix * p;
}`;

// Les grandes formes d'abord, sans rien peindre : ce qu'elles cachent ne paie plus le calcul de sa matière
const FORMES = `
attribute vec4 place;
invariant gl_Position;
void main() {
	vec4 p = modelMatrix * vec4( place.xyz, 1.0 );
	gl_Position = projectionMatrix * viewMatrix * p;
}`;

// Le métal rend la salle elle-même (deux images prises depuis son milieu, en haut et en bas, relues au bon endroit) ; le bois, le
// cuir et la peinture ont leur grain. La lumière et ses ombres sont calculées d'avance ; celle de la colonne respire.
// Chaque genre de surface a son propre calcul (GENRE), sans payer celui des autres ; BRUT : ce que voient le miroir et les métaux
const [BRUT, METAL, SOL, PEINT, RESTE, LUEURS, VOUTE, VERRE] = [-1, 0, 1, 2, 3, 4, 5, 6];
const genreDe = g => g > 4.5 && g < 5.5 || g > 9.5 || g > 6.5 && g < 7.5 ? LUEURS : g > 8.5 ? VOUTE : g < 0.5 ? METAL : g < 1.5 ? PEINT : RESTE;
const MATIERE = `
${SORTIE}
${REFLET}
uniform highp sampler2DArray tDessins;
uniform mat4 modelMatrix;
uniform samplerCube tSalle, tBas, tSalleDoux, tBasDoux;
uniform vec3 centre, coin;
uniform vec2 K;
uniform float prise, souffle, sol, plancher, net, vol, finesse;
varying vec3 vP, vN;
centroid varying vec3 vA, vB;
varying float vK;
uniform highp sampler2D tMatieres;
const vec3 LAMPE = vec3( 1.0, 0.62, 0.30 );
float n2( vec2 p ) { vec2 i = floor( p ), f = p - i; f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( h1( i ), h1( i + vec2( 1.0, 0.0 ) ), f.x ), mix( h1( i + vec2( 0.0, 1.0 ) ), h1( i + 1.0 ), f.x ), f.y ); }
// une des huit matières (matieres_secrete.py) : la pente de son relief, et son ton
vec3 dessin( float n, vec2 u, vec2 dx, vec2 dy ) { return textureGrad( tDessins, vec3( u, n ), dx, dy ).rbg; }
// sous le plateau (0) ou au-dessus (1) ; au-delà de son bord, le mur va de l'un à l'autre sans que cela se voie
float etageDe( vec3 p ) { return dot( p.xz, p.xz ) < 18.5 ? step( - 0.12, p.y ) : smoothstep( - 1.0, 0.6, p.y ); }
// ce que l'on verrait dans cette direction, depuis ce point : la salle est un cylindre ; sous le plateau, un autre, plus bas
vec3 vuDe( vec3 p, vec3 r, float lod, bool doux, bool bas ) {
	float a = max( dot( r.xz, r.xz ), 1e-5 ), b = dot( p.xz, r.xz ), c = dot( p.xz, p.xz ) - ( bas ? 59.0 : 51.0 ), t = ( - b + sqrt( max( b * b - a * c, 0.0 ) ) ) / a;
	t = max( min( t, ( r.y > 0.0 ? ( bas ? 1.0 : 6.2 ) - p.y : ( bas ? - 2.07 : - 1.2 ) - p.y ) / ( r.y > 0.0 ? max( r.y, 1e-3 ) : min( r.y, - 1e-3 ) ) ), 0.0 );      // le même signe des deux côtés : sinon, une ligne de points court à hauteur des yeux
	vec3 d = p + r * t - vec3( 0.0, bas ? - 0.95 : 1.9, 0.0 );
	vec3 l;
	if ( doux ) { if ( bas ) l = textureLod( tBasDoux, d, lod - 2.0 ).rgb; else l = textureLod( tSalleDoux, d, lod - 2.0 ).rgb; }
	else if ( bas ) l = textureLod( tBas, d, lod ).rgb; else l = textureLod( tSalle, d, lod ).rgb;
	return l;
}
vec3 autourDe( vec3 r, float lod, bool doux ) {
	vec3 p = vP - centre;
	float m = etageDe( p );
	vec3 l = vuDe( p, r, lod, doux, m < 0.5 );
	if ( m > 0.0 && m < 1.0 ) l = mix( l, vuDe( p, r, lod, doux, m >= 0.5 ), m < 0.5 ? m : 1.0 - m );
	return l;
}
// l'air de la salle : la lumière de la colonne s'y accroche, tout le long du regard
float traine( vec3 o, vec3 d, float loin, vec3 s, float doux ) {
	vec3 v = s - o;
	float b = dot( v, d ), h = sqrt( max( dot( v, v ) - b * b, 0.0 ) + doux );
	return atan( loin * h, h * h - ( loin - b ) * b ) / h;      // la somme de deux arcs tangentes, en un seul
}
#if GENRE == 4
uniform float flux;
// Du plasma dans un verre, vu au travers. x : d'un bord à l'autre (-1 à 1) ; y : la hauteur au milieu, en rayons ; pente : ce qu'elle gagne
// vers le fond ; g : sa graine ; f : un point de l'image. Rend ses filaments, sa brume et ses bulles
vec3 plasma( float x, float y, float pente, float g, float f, float t ) {
	float creux = sqrt( max( 1.0 - x * x, 0.0 ) ), fils = 0.0, large = max( 0.070, f * 0.8 );
	for ( int i = 0; i < 3; i ++ ) {      // trois filaments, enroulés l'un autour de l'autre : ceux du fond glissent derrière ceux de devant
		float k = float( i ) * 2.0944 + g * 5.0, a = y * 0.40 + k - t * 0.30 + 3.4 * ( n2( vec2( y * 0.30 - t * 0.55, k ) ) - 0.5 );
		float ecart = 0.20 + 0.66 * n2( vec2( y * 0.45 - t * 0.8, k + 40.0 ) ), fond = ecart * sin( a ), e = ( x - ecart * cos( a + 0.40 * pente * fond ) ) / large;
		fils += exp( - e * e ) * ( 0.75 - 0.50 * fond );
	}
	float brume = 0.6 * n2( vec2( x * 1.2 + g * 17.0, ( y - pente * creux * 0.7 ) * 0.50 - t * 0.7 ) ) + 0.4 * n2( vec2( g * 31.0 - x * 2.0, ( y + pente * creux * 0.7 ) * 0.85 - t * 1.1 ) );
	float s = y * 0.45 - t, b = h1( vec2( floor( s ), g * 13.0 + 5.0 ) ), d = length( vec2( x - ( b - 0.5 ) * 1.1, ( fract( s ) - 0.5 ) / 0.45 ) ), bulle = ( d - 0.10 - 0.16 * fract( b * 7.0 ) ) / max( 0.045, f );
	return vec3( fils * 0.070 / large, ( 0.20 + 1.5 * brume * brume ) * creux, exp( - bulle * bulle ) * step( 0.35, b ) * smoothstep( 0.22, 0.08, f ) );
}
// du cuivre à l'or, selon la chaleur ; pendant le voyage, le plus chaud tire vers le bleu
vec3 braise( float l ) {
	vec3 c = mix( mix( vec3( 0.60, 0.085, 0.006 ), vec3( 1.0, 0.27, 0.022 ), smoothstep( 0.0, 0.7, l ) ), vec3( 1.0, 0.66, 0.28 ), smoothstep( 0.7, 2.6, l ) );
	return l * mix( c, vec3( 0.52, 0.80, 1.0 ), 0.60 * vol * smoothstep( 0.15, 1.3, l ) );
}
#endif
vec3 voile( float bat ) {
	vec3 o = cameraPosition - centre, d = vP - cameraPosition;
	float loin = length( d );
	d /= loin;
	float haut = ( traine( o, d, loin, vec3( 0.0, 1.65, 0.0 ), 0.12 ) + traine( o, d, loin, vec3( 0.0, 2.55, 0.0 ), 0.12 ) ) * step( - 0.3, o.y ), bas = traine( o, d, loin, vec3( 0.0, - 1.1, 0.0 ), 0.5 );
	return ( vec3( 1.0, 0.52, 0.20 ) * ( haut * 0.0040 + bas * 0.0050 ) * bat + vec3( 0.10, 0.16, 0.30 ) * loin * 0.00022 ) * ( 1.0 + vol * 0.35 );
}
// la lumière que l'étage du bas reçoit en plus de celle calculée d'avance
vec3 enPlus( vec3 q, vec3 n, float bat ) {
	if ( q.y > - 0.12 ) return vec3( 0.0 );
	float r = max( length( q.xz ), 0.05 ), w = atan( - q.x, - q.z ) / 0.31415927, m = floor( w + 0.5 ), k = ( w - m ) * 0.31415927;
	vec3 er = vec3( q.x, 0.0, q.z ) / r, et = vec3( er.z, 0.0, - er.x );
	float monte = 1.0 - smoothstep( - 0.95, - 0.14, q.y ) * smoothstep( 3.9, 4.3, r );      // le mur continue jusqu'à la galerie : tout s'éteint avant
	// le réacteur : une colonne de braise, vue de son point le plus proche
	vec3 L = - er * max( r - 1.15, 0.10 ); L.y = clamp( q.y, - 1.55, - 0.75 ) - q.y;
	float d2 = dot( L, L );
	vec3 l = vec3( 1.0, 0.68, 0.42 ) * bat * 0.68 * max( dot( n, L ) / sqrt( d2 ) * 0.85 + 0.15, 0.0 ) / ( 0.40 + d2 ) * smoothstep( 1.12, 1.40, r );
	// au pied du mur, une lampe par secteur, tournée vers le haut
	L = er * ( 7.22 - r * cos( k ) ) - et * ( r * sin( k ) ); L.y = - 1.74 - q.y;
	d2 = dot( L, L ); L /= sqrt( d2 );
	l += vec3( 1.0, 0.81, 0.58 ) * 0.31 * max( dot( n, L ) * 0.8 + 0.2, 0.0 ) * ( 0.35 + 0.65 * max( - L.y, 0.0 ) ) / ( 0.12 + d2 );
	return l * monte;
}
#if GENRE == 5
uniform sampler2D tCiel, tTraits;
uniform vec4 filante;
uniform float tourne, eclat;
vec2 tourner( vec2 p, float a ) { float s = sin( a ), c = cos( a ); return vec2( c * p.x - s * p.y, s * p.x + c * p.y ); }
#endif
void main() {
	int k = int( vK + 0.5 );
	vec4 vC = texelFetch( tMatieres, ivec2( k, 0 ), 0 ), vE = texelFetch( tMatieres, ivec2( k, 1 ), 0 );
	vec4 vD = texelFetch( tMatieres, ivec2( k, 2 ), 0 );      // son genre ; puis son dessin, la taille et le relief de celui-ci
	float vG = vD.x;
	vD = vD.yzwx;
	vec3 q = vP - centre;
	#if GENRE < 0
		if ( prise > 0.5 ) { if ( length( q.xz ) < 1.36 ) discard; }
		else if ( vP.y < plancher + 0.004 ) discard;
	#endif
	vec3 n = normalize( vN ), v = normalize( cameraPosition - vP ), c = vC.rgb;
	if ( dot( n, v ) < 0.0 ) n = - n;
	float metal = vC.a, rugueux = vE.a, nv = max( dot( n, v ), 1e-3 ), bat = 0.72 + 0.28 * souffle + vol * ( 0.95 * souffle - 0.22 ), y = vP.y - plancher;
	vec3 A = vA, B = vB * bat, E = A + B + enPlus( q, n, bat );
	#if GENRE < 0 || GENRE == 4
	if ( vG > 4.5 && vG < 5.5 || vG > 9.5 ) {      // une lampe : plus vive de face, comme sous un verre dépoli
		float numero = sqrt( vA.r / K.x );      // chacune a le sien
		vec3 l = vE.rgb * ( 0.55 + 0.6 * nv );
		float fort = max( vE.r, max( vE.g, vE.b ) );
		if ( prise < 0.5 && miroir < 0.5 && vG < 10.5 && ( fort > 3.5 || fort > 1.05 && fort < 1.15 || vG > 9.5 ) ) {      // presque blanche au cœur ; au bord, sa couleur, plus sombre. Les écrans et les constellations gardent la leur
			float coeur = smoothstep( 0.10, 1.0, nv ), s = atan( - q.x, - q.z ) * 3.1831, n0 = floor( s + 0.5 ), r = length( q.xz );
			vec3 ton = vE.rgb / fort;
			if ( r > 7.5 && q.y > 3.5 ) {      // un bandeau : des carreaux dépolis, leur lampe au milieu
				ton = vec3( 1.0, 0.74, 0.40 ); fort = 14.0;
				float x = ( abs( s - n0 ) - 0.22 ) / 0.168, h = ( q.y - 3.592 ) / 0.045;
				coeur = ( 1.0 - 0.45 * h * h ) * ( 0.95 - 0.55 * x * x );
			} else if ( r > 7.5 && fort < 1.2 ) {      // un cadran, éclairé par derrière
				float x = ( s - n0 - ( abs( n0 - 1.0 ) < 0.5 ? - 0.09 : abs( n0 + 1.0 ) < 0.5 ? 0.09 : 0.0 ) ) * 2.39, h = q.y - 2.5;
				coeur = 0.95 - 8.0 * min( x * x + h * h, 0.08 );
			}
			coeur = mix( clamp( coeur, 0.0, 1.0 ), 0.55, smoothstep( 0.30, 0.90, fwidth( nv ) ) );      // plus petite que quelques points de l'image : une seule teinte, sans grain
			bool anneau = r > 7.5 && q.y < 1.25 && ton.r > ton.b, grille = r < 4.2 && abs( q.y ) < 0.08;      // nombreux : plus doux, pour laisser la vedette à la console
			l = mix( pow( ton, vec3( 2.0 ) ) * 0.60, pow( ton, vec3( anneau || vG > 9.5 ? 1.0 : 0.6 ) ), coeur * coeur ) * 4.4 * fort / ( 3.0 + fort ) * ( anneau ? 0.65 : grille ? 0.60 : 1.0 );
			// une vague fait le tour de la salle en dix secondes ; pendant le voyage, deux, qui courent
			float w = atan( q.x, q.z ) + 0.8 * numero;
			l *= mix( 0.86 + 0.22 * sin( w - temps * 0.63 ), 0.70 + 1.10 * pow( 0.5 + 0.5 * sin( w * 2.0 - temps * 3.2 ), 2.0 ), vol );
		}
		if ( vG > 10.5 ) l *= 0.55 + 0.6 * numero + 0.35 * sin( temps * ( 0.9 + 2.6 * numero ) + numero * 60.0 );      // une étoile scintille
		else if ( vG > 9.5 ) l *= mix( 0.10, 1.15, smoothstep( - 0.62, - 0.50, sin( temps * ( 0.25 + 1.1 * numero ) * ( 1.0 + 4.0 * vol ) + numero * 80.0 ) ) );      // un voyant s'éteint, se rallume
		if ( prise > 0.5 ) gl_FragColor = vec4( l, 1.0 ); else sortir( miroir > 0.5 ? l : l * autour( vP ) + voile( bat ), y );
		return;
	}
	#if GENRE < 0
	if ( vG > 6.5 && vG < 7.5 )
	#endif
	{      // la colonne : des tubes de verre pleins de plasma
		#if GENRE < 0
		float monte = 0.5 + 0.5 * sin( q.y * 7.0 - temps * ( 1.6 + 5.0 * vol ) ), fil = n2( vec2( atan( q.x, q.z ) * 5.0, q.y * 3.0 - temps * ( 0.7 + 3.0 * vol ) ) );
		float coeur = pow( nv, 2.5 );
		vec3 l = vE.rgb * bat * ( prise > 0.5 ? 1.0 : 0.17 ) * mix( vec3( 0.80, 0.26, 0.05 ), vec3( 1.10, 0.80, 0.48 ), coeur ) * ( 0.34 + 0.90 * coeur ) * ( 0.55 + 0.50 * monte + 0.55 * fil );
		if ( prise > 0.5 ) gl_FragColor = vec4( l, 1.0 ); else sortir( miroir > 0.5 ? l : l + voile( bat ), y );
		#else
		vec3 d = - v;
		vec2 e = normalize( d.xz + 1e-5 ), aCote = vec2( - e.y, e.x );
		bool fond = q.y < - 0.5, socle = q.y > - 0.5 && q.y < 1.0, tube = fond || vE.g > 10.0;
		float pas = fond ? 0.349066 : 0.785398, rang = atan( q.z, q.x ) / pas, k = tube ? mod( floor( rang + 0.5 ), fond ? 18.0 : 8.0 ) : 9.0, R = fond ? 0.041 : tube ? 0.0365 : socle ? 0.393 : 0.175;
		vec2 p = ( q.xz - ( tube ? ( fond ? 1.067 : 0.220 ) * vec2( cos( k * pas ), sin( k * pas ) ) : vec2( 0.0 ) ) ) / R;
		float x = dot( p, aCote ), devant = dot( p, e ), pente = clamp( d.y / max( length( d.xz ), 0.25 ), - 2.0, 2.0 ) * 0.7, f = length( cameraPosition - vP ) * length( dFdx( v ) ) / R;
		vec3 m = plasma( clamp( x / ( tube ? 0.80 : 1.0 ), - 1.0, 1.0 ), q.y / R - pente * devant, pente, k, f, flux * ( tube ? 1.0 : socle ? 0.22 : 0.45 ) );
		float houle = 0.5 + 0.5 * sin( q.y * 2.6 - flux * 0.9 + k * 0.4 ), hauteur = socle || fond ? 0.4 : smoothstep( 1.3, 3.2, q.y );
		houle = ( 0.62 + 0.75 * houle * houle ) * mix( 1.15, 0.72, hauteur ) * ( 0.70 + 0.30 * bat ) * ( 1.0 + 0.35 * vol );
		vec3 l;
		if ( tube ) {      // le cœur incandescent, puis l’épaisseur du verre : sombre, avec un liseré
			float bord = abs( x ), filet = ( bord - 0.93 ) / max( 0.035, f * 0.7 );
			l = braise( ( 1.45 * exp( - x * x * 9.0 ) + 2.5 * m.x + 0.75 * m.y + 1.2 * m.z ) * houle );
			l = mix( l, vec3( 0.075, 0.014, 0.002 ), smoothstep( 0.76 - f, 0.86 + f, bord ) ) + vec3( 0.80, 0.25, 0.035 ) * exp( - filet * filet ) * min( 1.0, 0.035 / f ) * houle;
		} else {      // entre les tubes, on voit au travers : le grand plasma du milieu et, derrière lui, les tubes d’en face
			l = braise( ( 1.10 * m.x + 0.50 * m.y + 0.35 * m.z ) * houle * ( socle ? 1.25 : 0.42 ) );
			if ( ! socle ) {
				float loin = sqrt( max( 1.31 - x * x, 0.0 ) );
				vec2 w = aCote * x + e * loin, s = vec2( cos( ( floor( rang ) + 0.5 ) * pas ), sin( ( floor( rang ) + 0.5 ) * pas ) );
				float j = mod( floor( atan( w.y, w.x ) / pas + 0.5 ), 8.0 ), c0 = abs( x * R - 0.220 * dot( vec2( cos( j * pas ), sin( j * pas ) ), aCote ) ) / 0.0365;
				l += braise( 0.9 * ( 1.0 - smoothstep( 0.35 - f, 0.90 + 3.0 * f, c0 ) ) * ( 0.35 + n2( vec2( j * 9.0, ( q.y + pente * ( loin - devant ) * R ) * 16.0 - flux * 0.6 ) ) ) * houle ) * 0.55;
				l *= 0.25 + 0.75 * smoothstep( 0.054, 0.030, abs( dot( q.xz, vec2( - s.y, s.x ) ) ) );      // dans l’angle, contre le tube
			}
		}
		l += autourDe( reflect( - v, n ), 3.0, false ) * ( 0.04 + 0.55 * pow( 1.0 - nv, 5.0 ) );
		sortir( l + voile( bat ), y );
		#endif
		return;
	}
	#endif
	#if GENRE < 0
		if ( prise > 0.5 ) gl_FragColor = vec4( min( c * E * ( 1.0 - 0.25 * metal ), 24.0 ), 1.0 ); else sortir( c * E, y );
	#elif GENRE != 4

	// le dessin de la matière, posé selon la face : au sol à plat, sur le reste en faisant le tour de la salle. Sur ce qui tourne, il
	// tourne avec
	mat3 pose = mat3( modelMatrix ) / length( modelMatrix[ 0 ].xyz );
	vec3 ql = ( vP - modelMatrix[ 3 ].xyz ) * pose + coin, nl = n * pose;      // le point et sa face, au repos
	float r0 = max( length( ql.xz ), 0.05 ), loin = length( cameraPosition - vP ), tour;
	tour = max( floor( r0 * 2.0 + 0.5 ), 1.0 ) * 0.5;
	vec3 er = vec3( ql.x, 0.0, ql.z ) / r0, et = vec3( - er.z, 0.0, er.x ), T, H, a = abs( vec3( dot( nl, er ), nl.y, dot( nl, et ) ) );
	bool aPlat = a.y > max( a.x, a.z ), bois = vG > 1.5 && vG < 2.5;
	vec2 u;
	if ( aPlat && ! bois ) { u = ql.xz; T = vec3( 1.0, 0.0, 0.0 ); H = vec3( 0.0, 0.0, 1.0 ); }
	else if ( aPlat ) { u = vec2( atan( ql.z, ql.x ) * tour, r0 ); T = et; H = er; }
	else if ( a.x > a.z ) { u = vec2( atan( ql.z, ql.x ) * tour, ql.y ); T = et; H = vec3( 0.0, 1.0, 0.0 ); }
	else { u = vec2( r0, ql.y ); T = er; H = vec3( 0.0, 1.0, 0.0 ); }
	vec2 pente = vec2( 0.0 );
	vec2 dx = dFdx( u ), dy = dFdy( u );
	if ( dot( dx, dx ) + dot( dy, dy ) > 0.25 ) { dx = vec2( loin * 0.0015, 0.0 ); dy = dx.yx; }      // là où le tour se referme
	float pres = 1.0 - smoothstep( 2.5, 7.0, loin ), taille = abs( vD.y );
	#if GENRE == 1
	bool auSol = n.y > 0.9 && abs( y ) < ( q.y < - 1.0 ? 0.05 : 0.02 ) && vG < 2.5, plateau = n.y > 0.9 && ( abs( q.y + 0.0105 ) < 0.012 && r0 < 4.15 || q.y < - 2.03 || abs( q.y - 1.1295 ) < 0.012 );
	#else
	const bool auSol = false, plateau = false;
	#endif
	#if GENRE <= 1
	if ( GENRE == 0 || vG < 0.5 ) {
		if ( plateau ) {      // les planchers : des plaques brossées en rond, rivetées, usées là où l'on passe ; en bas, une sur deux est en tôle à larmes
			float rang = ( r0 - 1.61 ) / 0.90, anneau = floor( rang ), pair = mod( anneau, 2.0 ), w = atan( q.x, q.z ) / 0.31415927 + 0.5 * pair, plaque = h1( vec2( floor( w ) + 31.0, anneau + 7.0 * floor( q.y + 3.5 ) ) );
			vec2 la = vec2( ( fract( w ) - 0.5 ) * 0.31415927 * r0, r0 ), gx = vec2( - dot( dx, et.xz ), dot( dx, er.xz ) ), gy = vec2( - dot( dy, et.xz ), dot( dy, er.xz ) );
			bool tole = q.y < - 1.0 && pair > 0.5;
			float e = tole ? 0.46 : 0.62;
			vec3 t = dessin( tole ? 7.0 : 0.0, la / e + plaque * 7.3, gx / e, gy / e ), f = dessin( 1.0, u / 1.3, dx / 1.3, dy / 1.3 );
			c *= ( 0.84 + 0.30 * plaque ) * ( tole ? 0.62 + 0.76 * t.b : 0.86 + 0.32 * t.b ) * ( 0.66 + 0.72 * f.b );
			rugueux = clamp( rugueux + ( plaque - 0.5 ) * 0.12 + ( 0.52 - f.b ) * 0.55 + ( 0.5 - t.b ) * 0.25, 0.08, 0.85 );
			vec2 creuse = ( t.xy - 0.5 ) * ( tole ? 0.9 : 0.16 );
			// le joint entre deux plaques, et un rivet à chaque coin
			float fp = max( length( gx ), length( gy ) );
			vec2 milieu = fract( vec2( w, rang ) ) - 0.5, bord = ( 0.5 - abs( milieu ) ) * vec2( 0.31415927 * r0, 0.90 ), d = bord - 0.048;
			float joint = ( 1.0 - smoothstep( 0.0014, 0.0040 + fp, min( bord.x, bord.y ) ) ) * min( 1.0, 0.0045 / fp ), rr = length( d ), tete = ( 1.0 - smoothstep( 0.0085, 0.0100 + fp, rr ) ) * min( 1.0, 0.010 / fp );
			c *= ( 1.0 - 0.80 * joint ) * ( 1.0 + 0.30 * tete ) * ( 1.0 - 0.35 * smoothstep( 0.016, 0.010, rr ) * ( 1.0 - tete ) );
			creuse = mix( creuse, - sign( milieu ) * d * 62.0, tete );
			pente = ( f.xy - 0.5 ) * 0.22;
			vec2 monde = - et.xz * creuse.x + er.xz * creuse.y;
			pente += vec2( dot( monde, T.xz ), dot( monde, H.xz ) );
		} else {      // les autres métaux : leur dessin, et de près, de fines rayures
			vec3 t = dessin( vD.x, u / taille, dx / taille, dy / taille );
			bool fils = vD.x < 0.5;      // le brossé : ses fils accrochent moins la lumière qu'une vraie patine
			c *= fils ? 0.83 + 0.34 * t.b : 0.58 + 0.84 * t.b;
			rugueux = clamp( rugueux + ( 0.52 - t.b ) * ( fils ? 0.16 : 0.45 ), 0.06, 0.9 );
			pente = ( t.xy - 0.5 ) * vD.z * 2.0;
			if ( pres > 0.0 ) {
				vec3 f = dessin( 1.0, u.yx / 0.23 + 0.37, dx.yx / 0.23, dy.yx / 0.23 );
				c *= 1.0 + ( f.b - 0.52 ) * 0.40 * pres; rugueux = clamp( rugueux + ( 0.52 - f.b ) * 0.25 * pres, 0.06, 0.9 );
				pente += ( f.yx - 0.5 ) * 0.16 * pres;
			}
		}
	}
	#endif
	#if GENRE == 1 || GENRE == 2
	if ( GENRE == 2 || vG > 0.5 && vG < 1.5 ) {      // peinture, émail, bakélite : passée par endroits, posée au pinceau, écaillée de près
		vec3 t = dessin( vD.x, u.yx / taille, dx.yx / taille, dy.yx / taille );
		c *= ( 0.62 + 0.76 * t.b ) * ( 0.90 + 0.20 * n2( u * 1.7 + 4.0 ) );
		rugueux = clamp( rugueux + ( 0.5 - t.b ) * 0.40, 0.05, 0.95 );
		pente = ( t.yx - 0.5 ) * vD.z;
		if ( pres > 0.0 ) {
			vec3 f = dessin( vD.x, u / 0.17 + 0.21, dx / 0.17, dy / 0.17 );
			pente += ( f.xy - 0.5 ) * 0.15 * pres;
			rugueux = clamp( rugueux + ( f.b - 0.5 ) * 0.30 * pres, 0.05, 0.95 );
			c *= 1.0 + ( f.b - 0.51 ) * 0.55 * pres;
		}
	}
	#endif
	#if GENRE == 1 || GENRE == 3
	if ( bois ) {      // le bois ciré : le fil suit chaque planche, et chacune a sa veine
		vec2 k = vK * vec2( 0.37, 0.61 );
		bool debout = vD.y < 0.0;
		vec3 t = debout ? dessin( 4.0, u.yx / taille + k, dx.yx / taille, dy.yx / taille ) : dessin( 4.0, u / taille + k, dx / taille, dy / taille );
		c *= mix( vec3( 0.36, 0.30, 0.25 ), vec3( 1.55, 1.58, 1.62 ), clamp( t.b * 1.15 - 0.08, 0.0, 1.0 ) );
		rugueux = clamp( rugueux + ( 0.55 - t.b ) * 0.35, 0.12, 0.95 );
		pente = ( debout ? t.yx - 0.5 : t.xy - 0.5 ) * vD.z;
	} else if ( GENRE == 3 && vG > 2.5 && vG < 3.5 ) {      // le cuir des livres et des sièges, la laine des tapis et de l'écharpe
		vec3 t = dessin( vD.x, u / taille, dx / taille, dy / taille );
		c *= ( 0.45 + 1.10 * t.b ) * ( 0.82 + 0.36 * n2( u * vec2( 9.0, 5.0 ) ) );
		rugueux = clamp( rugueux + ( 0.5 - t.b ) * 0.45, 0.12, 1.0 );
		pente = ( t.xy - 0.5 ) * vD.z * ( 0.35 + 0.65 * pres );
	} else if ( GENRE == 3 && vG > 3.5 && vG < 4.5 ) c *= 0.80 + 0.20 * mix( 0.5, n2( vec2( u.x * 420.0, 3.0 ) ), 1.0 - smoothstep( 0.15, 0.45, ( length( dx ) + length( dy ) ) * 420.0 ) );      // les pages serrées
	#endif
	#if GENRE == 5
	{      // la voûte : une verrière un peu poussiéreuse et, derrière, très loin, le ciel (secrete/voute.js)
		vec2 p = - v.xz / ( 1.0 + max( - v.y, - 0.2 ) ), e = tourner( p, - tourne ) / 2.2 + 0.5;
		float fin = length( fwidth( p ) ), r = length( p );
		vec3 l = texture2D( tCiel, e ).rgb;
		if ( vol > 0.0 ) {      // le voyage : la pose s'allonge, les étoiles filent en arcs autour du sommet
			vec4 pose = max( 1.0 - abs( min( vol, 1.0 ) * 4.0 - vec4( 1.0, 2.0, 3.0, 4.0 ) ), 0.0 );
			vec3 flou = vec3( 0.0 );
			for ( int i = 0; i < 5; i ++ ) flou += texture2D( tCiel, tourner( e - 0.5, float( i ) * 0.05 * vol ) + 0.5, 3.5 ).rgb * 0.2;
			float onde = 0.5 + 0.5 * sin( 3.0 * atan( p.y, p.x ) + 9.0 * r - tourne * 3.0 );
			l = mix( l, flou * ( 1.0 + 0.2 * vol ) + vec3( 0.003, 0.009, 0.028 ) * vol * onde * exp( - r * 1.6 ), smoothstep( 0.05, 0.45, vol ) );
			l += dot( texture2D( tTraits, e ), pose ) * mix( vec3( 0.50, 0.70, 1.0 ), vec3( 1.0, 0.72, 0.42 ), smoothstep( 0.35, 0.75, n2( vec2( r * 60.0, 3.0 ) ) ) ) * 0.42;
		}
		if ( eclat > 0.0 ) {      // l'étoile filante : sa tête, puis sa traîne
			vec2 a = p - filante.xy, b = filante.zw - filante.xy;
			float t = clamp( dot( a, b ) / max( dot( b, b ), 1e-6 ), 0.0, 1.0 ), w = length( a - b * t ) / max( 0.0011 * ( 1.0 - 0.6 * t ), 0.8 * fin );
			l += vec3( 0.80, 0.92, 1.0 ) * eclat * 0.9 * exp( - w * w ) * ( 1.0 - t ) * ( 1.0 - t );
		}
		sortir( l + mix( c, vec3( 0.016, 0.026, 0.058 ), 0.70 ) * E * 0.045 + voile( bat ), y );
	}
	#else
	vec3 nb = normalize( n + pose * ( T * pente.x + H * pente.y ) );
	// d'où vient la lumière : surtout de la colonne et des anneaux du plafond ; en bas, du réacteur
	float dessus = etageDe( q );
	bool dessous = q.y < - 0.12;
	vec3 versLampe = normalize( vec3( - q.x, mix( - 1.0, 2.6, dessus ) - q.y, - q.z ) );
	E *= clamp( ( max( dot( nb, versLampe ), 0.0 ) + 0.4 ) / ( max( dot( n, versLampe ), 0.0 ) + 0.4 ), 0.5, 1.5 );
	nv = max( dot( nb, v ), 1e-3 );
	// sur une barre ou un verre courbe, un point de l'image embrasse une large part de la salle : le reflet se lit d'autant plus flou
	vec3 r0x = dFdx( reflect( - v, n ) ), r0y = dFdy( reflect( - v, n ) );
	float large = 0.5 * log2( max( max( dot( r0x, r0x ), dot( r0y, r0y ) ), 1e-9 ) ) + log2( float( textureSize( tSalle, 0 ).x ) * 0.5 );
	// tout à fait de profil, une face est plus fine qu'un point de l'image : si elle y brillait, son arête clignoterait en marchant
	float rasant = pow( 1.0 - nv, 5.0 ) * smoothstep( 0.02, 0.14, dot( n, v ) );
	vec3 F0 = mix( vec3( 0.04 ), c, metal ), F = F0 + ( max( vec3( 1.0 - rugueux ), F0 ) - F0 ) * rasant, R = reflect( - v, nb );
	#if GENRE == 6
	{      // le verre : ce qu'il rend, posé sur ce que l'on voit au travers ; plus épais sur ses bords
		float bord = pow( 1.0 - max( dot( n, v ), 0.0 ), 3.0 );
		vec3 rendu = autourDe( reflect( - v, n ), clamp( large, 1.0, 5.0 ), false );
		sortir( ( rendu * ( 0.06 + 0.9 * bord ) + E * vec3( 0.30, 0.34, 0.40 ) * bord * 0.5 ) / ( 0.05 + 0.60 * bord ) + voile( bat ), y );
		gl_FragColor.a = 0.05 + 0.60 * bord;
	}
	#else
	float recu = dot( E, LUMA ), ombre = clamp( sqrt( recu * 5.0 ), 0.0, 1.0 );      // au fond d'un recoin, le métal n'a rien à rendre
	vec3 rendu;
	float direct = 1.0, lodCube = max( sqrt( rugueux ) * 6.6 + finesse, min( large, 6.0 ) );
	#if GENRE == 1
	if ( auSol && sol * net > 0.0 && reflets > 0.0 ) {      // le sol poli : un vrai miroir, flou
		vec4 m = mReflet * vec4( vP, 1.0 );
		vec2 uv = m.xy / m.w + ( nb.xz - n.xz ) * 0.10;
		float haut = floue( uv, 3.0 ).a * 5.0, lod = clamp( log2( 1.0 + ( 0.25 + rugueux ) * tailleReflet.y * 0.30 * haut / ( haut + loin ) ), 0.0, 5.5 );
		rendu = mix( floue( uv, floor( lod ) ), floue( uv, floor( lod ) + 1.0 ), fract( lod ) ).rgb;
		if ( net < 1.0 ) rendu = mix( autourDe( R, lodCube, true ), rendu, net );
		if ( dessous ) F = max( F, vec3( 0.20, 0.18, 0.17 ) * ( 1.15 - rugueux ) );      // en bas, un vernis sur l'acier
		F = min( F, vec3( 0.75 ) );
		ombre = max( ombre, 0.75 * net ); direct = 1.0 - 0.75 * net;      // la colonne y est déjà
	} else
	#endif
	{
		rendu = autourDe( R, lodCube, lodCube > 2.0 + finesse );
	}
	// la colonne (en bas, le réacteur), vue dans la matière : un trait de lumière, d'autant plus large que c'est mat
	vec3 vers = vec3( 0.0, mix( - 1.54, 1.3, dessus ), 0.0 ) - q;
	vers.xz *= mix( max( 1.0 - 1.05 / length( q.xz ), 0.05 ), 1.0, dessus );
	float kL = clamp( ( dot( vers, R ) * R.y - vers.y ) / max( 1.0 - R.y * R.y, 0.02 ), 0.0, mix( 0.84, 1.9, dessus ) );
	vec3 L = vers + vec3( 0.0, kL, 0.0 );
	float d2 = dot( L, L ), al = max( rugueux * rugueux, 0.02 ), nh = max( dot( nb, normalize( normalize( L ) + v ) ), 0.0 ), dd = nh * nh * ( al * al - 1.0 ) + 1.0;
	float tache = min( al * al / ( dd * dd ), 14.0 ) * smoothstep( 0.0, 0.25, dot( nb, normalize( L ) ) ) / ( 1.0 + d2 );
	vec3 couleur = c * ( 1.0 - metal ) * E + F * ( rendu * mix( 1.0, bat, 0.4 ) * ombre + LAMPE * tache * 0.9 * direct * bat * clamp( dot( vB, LUMA ) * 30.0, 0.0, 1.0 ) );
	#if GENRE == 3
	if ( vG > 7.5 && vG < 8.5 ) couleur += vE.rgb;      // l'écran : son image est dans secrete/console.js ; ici, il n'en reste que la tranche
	#endif
	sortir( couleur * autour( vP ) + voile( bat ), y );
	#endif
	#endif
	#endif
}`;

// Un métal mat rend une image floue de la salle : ce flou est préparé une fois, du plus léger au plus fort
const ADOUCIR = `
varying vec3 vD;
uniform samplerCube tImage;
uniform float lod, large;
void main() {
	vec3 R = normalize( vD ), e = normalize( cross( R, vec3( 0.31, 0.9, 0.29 ) ) ), g = cross( R, e );
	vec3 c = textureLod( tImage, R, lod ).rgb * 2.0;
	for ( int i = 0; i < 8; i ++ ) { float a = float( i ) * 0.7854; c += textureLod( tImage, R + ( e * cos( a ) + g * sin( a ) ) * large * ( i % 2 == 0 ? 1.0 : 0.6 ), lod ).rgb; }
	gl_FragColor = vec4( c * 0.1, 1.0 );
}`;

const ADDITIF = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const LUEUR = corps => new THREE.ShaderMaterial({ ...ADDITIF, uniforms: { ...commun, force: { value: 1 } }, vertexShader: 'varying vec2 vU; varying vec3 vP; void main() { vU = uv; vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
  fragmentShader: `${SORTIE} uniform float force; varying vec2 vU; varying vec3 vP; void main() { if ( miroir > 0.5 ) discard; float x = abs( vU.x - 0.5 ) * 2.0; ${corps} sortir( vec3( 1.0, 0.60, 0.28 ) * a * force, vP.y ); }` });

// Ce qui s'ajoute au modèle, un fichier par partie (secrete/<nom>.js) : creer(secrete) rend { objet, animer(dt, vol) }, l'un ou l'autre
// pouvant manquer. Ces fichiers n'arrivent qu'avec la salle
const AJOUTS = ['colonne', 'voute', 'murs', 'console', 'fosse', 'voyage'];

export class Secrete {
  constructor(ui) {
    Object.assign(this, { ui, v: ui.v, musee: ui.v.musee, sens: 1 });
    this.prete = this.musee.batir('porche').then(g => this.poser(g));
  }

  // ---------- La porte de l'entrée ----------
  poser(porche) {
    const plan = (w, h, x, y, z, rx, corps) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), LUEUR(corps)); m.position.set(x, y, z); m.rotation.x = rx; m.renderOrder = 7; porche.add(m); m.updateMatrixWorld(true); m.matrixAutoUpdate = false; return m; };
    // un filet de lumière, entre les vantaux
    this.fentes = [plan(0.012, 2.5, 0, 1.29, Z + 0.07, 0, 'float a = 0.75;')];
    // ce que l'on touche
    const cible = new THREE.Mesh(new THREE.BoxGeometry(2.3, 2.55, 0.1), new THREE.MeshBasicMaterial());
    cible.position.set(0, 1.28, Z + 0.02); cible.updateMatrixWorld(true);
    cible.userData = { secrete: true };
    this.musee.cibles.push(cible);
    // la lueur que l'on traverse
    this.lueur = Object.assign(document.createElement('div'), { id: 'traversee' });
    $('fondu').after(this.lueur);
    this.v.sol.passages.push([-1.1, 1.1, 15.2, COEUR + 0.1]);      // la porte se traverse sur toute sa largeur, avant même que la salle soit là
    this.v.salir(3);
  }
  // On touche la porte : on y va, au travers. De l'autre côté, elle ramène dans l'entrée
  async toucher() {
    const { ui, v } = this, ici = v.salle;
    if (ici === 'secrete') return ui.allerSalle('porche');
    if (this.ouverte) return ui.allerSalle('secrete');
    if (!calme) { ui.fermerPlan(); return void v.marcher(0, COEUR, { cap: Math.PI }); }
    if (this.enCours) return;
    const dire = setTimeout(() => ui.conseiller('Encore un instant…', 20000), 700), prete = await this.charger();
    clearTimeout(dire);
    if (prete) ui.aider();
    if (prete && v.salle === ici) ui.allerSalle('secrete');
  }
  // Dans la lueur, la salle se charge ; on y reste le temps qu'il faut, puis on entre, même si l'on a lâché la touche entre-temps.
  // On peut aussi faire demi-tour
  async passer() {
    const { ui, v, lueur } = this, dedans = () => v.pose.pos.z > 15.62 && this.sens > 0;
    lueur.classList.add('attend');
    $('annonce').textContent = 'Encore un instant…';
    const prete = await this.charger();
    lueur.classList.remove('attend');
    if (!dedans()) return;
    if (!prete) { this.recule = true; v.arreter(); } else if (!v.envie.avant) ui.allerSalle('secrete');
  }
  async charger() {
    this.enCours = true;
    try { await this.batir(); return true; }
    catch { this.ui.conseiller('Rien ne se passe. Réessayez dans un instant.', 5000); return false; }
    finally { this.enCours = false; }
  }
  // y aller tout de suite : un retour en arrière du navigateur, une page actualisée
  async rejoindre() { await this.prete; await this.batir(); }

  // ---------- La salle ----------
  batir() { return this.salle ??= this.construire().catch(e => { this.salle = null; throw e; }); }
  async construire() {
    const { musee, v } = this;
    await this.prete;
    [this.image, this.dessous] = [1, 2].map(k => new THREE.WebGLCubeRenderTarget((telephone ? 128 : 512) / k, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }));
    [this.imageDouce, this.dessousDoux] = [this.image, this.dessous].map(i => new THREE.WebGLCubeRenderTarget(i.width / 4, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }));
    const uniforms = this.uniforms = { ...commun, tMatieres: { value: null }, K: { value: new THREE.Vector2() }, tDessins: { value: null }, tSalle: { value: this.image.texture }, tBas: { value: this.dessous.texture }, tSalleDoux: { value: this.imageDouce.texture }, tBasDoux: { value: this.dessousDoux.texture }, centre: { value: V3(0, 0, CENTRE) }, coin: { value: V3() }, prise: { value: 0 }, souffle: { value: 1 }, sol: { value: telephone ? 0 : 1 }, net: { value: 1 }, vol: { value: 0 }, finesse: { value: telephone ? -1 : 0.7 },
      tCiel: { value: null }, tTraits: { value: null }, tourne: { value: 0 }, eclat: { value: 0 }, filante: { value: V4() } };
    const peindre = (GENRE, plus) => new THREE.ShaderMaterial({ uniforms, vertexShader: SOMMETS, fragmentShader: MATIERE, defines: { GENRE }, side: THREE.DoubleSide, ...plus });
    const deuxFois = !(telephone && doigt), forme0 = new THREE.ShaderMaterial({ vertexShader: FORMES, fragmentShader: 'void main() { gl_FragColor = vec4( 0.0 ); }', side: THREE.DoubleSide, colorWrite: false });
    const matieres = [METAL, SOL, PEINT, RESTE, LUEURS, VOUTE].map(k => peindre(k)), brut = peindre(BRUT), POSE = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor }, verre = peindre(VERRE, POSE), verreBrut = peindre(BRUT, POSE);
    uniforms.flux = { value: 0 };      // le chemin du plasma dans la colonne (secrete/colonne.js) : il s'emballe sans jamais sauter
    // les matières se préparent pendant que le fichier arrive : c'est ce qui prend le plus de temps
    const essai = new THREE.Group(), forme = new THREE.BufferGeometry();
    forme.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3));
    essai.add(...[...matieres, brut, verre, forme0].map(m => new THREE.Mesh(forme, m)));
    const pretes = Promise.resolve(musee.compiler?.(essai)).catch(() => {}), dessins = this.dessins();
    dessins.catch(() => {});
    const ajouts = Promise.all(AJOUTS.map(async nom => { const m = await import(`./secrete/${nom}.js?v=43`); await m.preparer?.(musee); return m; }));
    ajouts.catch(() => {});
    let buf = await musee.lire('secrete/salle.bin.gz?v=43').then(r => r.arrayBuffer());
    if (new Uint8Array(buf, 0, 2).join() === '31,139') buf = await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    const n = new DataView(buf).getUint32(0, true), infos = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), octets = new Uint8Array(buf, 4 + n), M = infos.matieres, [bx, by, bz, grain] = infos.boite;
    const table = new Float32Array(M.length * 12);
    M.forEach((m, i) => { table.set([...m.c, m.m], i * 4); table.set([...m.e, m.r], (M.length + i) * 4); table.set([m.g, ...m.d], (2 * M.length + i) * 4); });
    const tMatieres = new THREE.DataTexture(table, M.length, 3, THREE.RGBAFormat, THREE.FloatType);
    tMatieres.needsUpdate = true;
    uniforms.tDessins.value = await dessins;
    const modules = await ajouts;      // tout est arrivé avant de rien confier à la carte graphique
    uniforms.tMatieres.value = tMatieres; uniforms.K.value.set(...infos.K); uniforms.coin.value.set(bx, by, bz - CENTRE);
    const g = new THREE.Group();
    g.name = 'secrete';
    this.parts = {}; this.tenues = []; this.formes = [];
    for (const p of infos.parts) {
      const geo = this.lireGeometrie(octets, p);
      const esquisse = p.nom === 'verre' ? geo : this.trier(geo, M, y => y * grain + by, grain);
      const mesh = new THREE.Mesh(geo, p.nom === 'verre' ? verre : matieres);
      this.tenues.push([mesh, geo, mesh.material, esquisse, p.nom === 'verre' ? verreBrut : brut]);
      const pivot = this.parts[p.nom] = new THREE.Group(), milieu = V3(...p.pivot ?? [0, 0, CENTRE]);      // presque tout ce qui tourne, tourne autour de la colonne
      mesh.scale.setScalar(grain); mesh.position.set(bx, by, bz).sub(milieu);
      pivot.position.copy(milieu); pivot.add(mesh);
      if (p.axe) pivot.userData.axe = V3(...p.axe);
      if (p.nom === 'verre') mesh.renderOrder = 4;
      else if (deuxFois) { const f = new THREE.Mesh(esquisse, forme0); f.scale.copy(mesh.scale); f.position.copy(mesh.position); f.renderOrder = -5; f.visible = false; pivot.add(f); this.formes.push(f); }
      g.add(pivot);
    }
    g.updateMatrixWorld(true);
    await pretes;
    for (const [mesh, , , , brute] of this.tenues) mesh.material = brute;
    this.photographier(g);
    this.esquisser(false);
    musee.surMiroir = oui => { if (g.visible) this.esquisser(oui); };
    g.add(this.poussiere(), this.vapeur());
    this.ajouts = modules.map(m => m.creer(this));
    const neufs = new THREE.Group();
    for (const { objet } of this.ajouts) if (objet) neufs.add(objet);
    neufs.updateMatrixWorld(true);
    await Promise.resolve(musee.compiler?.(neufs)).catch(() => {});
    g.add(neufs);
    this.installer(octets, infos.marche);
    g.visible = false;
    musee.groupes.secrete = g; musee.salles.secrete = Promise.resolve(g);
    musee.scene.add(g);
    v.trier();
    this.ouverte = true;
  }
  // ses huit matières, l'une sous l'autre dans une seule image, deviennent huit couches d'une seule texture
  async dessins() {
    const image = await createImageBitmap(await this.musee.lire('secrete/matieres.webp?v=43').then(r => r.blob()), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const cote = telephone ? 512 : image.width, n = image.height / image.width, points = new Uint8Array(cote * cote * 4 * n), c = Object.assign(document.createElement('canvas'), { width: cote, height: cote }).getContext('2d', { willReadFrequently: true });
    for (let i = 0; i < n; i++) {
      c.drawImage(image, 0, i * image.width, image.width, image.width, 0, 0, cote, cote);
      points.set(c.getImageData(0, 0, cote, cote).data, i * cote * cote * 4);
      await new Promise(r => setTimeout(r));      // une par une : l'image ne se fige pas
    }
    image.close();
    const t = new THREE.DataArrayTexture(points, cote, cote, n);
    Object.assign(t, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, magFilter: THREE.LinearFilter, minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: this.musee.anisotropie, needsUpdate: true });
    t.onUpdate = () => { t.image.data = null; t.onUpdate = null; };      // une fois dans la carte graphique, plus besoin en mémoire
    return t;
  }
  // chaque point est écrit par son écart à un point déjà lu (ranger et fichiers, dans scripts/galerie_3d/secrete.py)
  lireGeometrie(o, { debut: d, sommets: n, indices: m }) {
    const place = new Uint16Array(n * 4), nor = new Int8Array(n * 4), la = new Uint8Array(n * 4), lb = new Uint8Array(n * 4), idx = new (n > 65535 ? Uint32Array : Uint16Array)(m);
    const p = d + 3 * m, r = p + 9 * n, z = r + n, c = z + 3 * n;      // reculs, positions, matières, normales, lumières
    for (let i = 0, neuf = 0; i < m; i++) {
      const recul = o[d + i] | o[d + m + i] << 8 | o[d + 2 * m + i] << 16;
      idx[i] = neuf - recul;
      if (recul) continue;
      const k = neuf * 4, a = neuf ? idx[i % 3 ? i - 1 : i - 3] * 4 : -1, v = neuf++, sur = (t, q) => a < 0 ? 0 : t[a + q];
      for (let q = 0; q < 3; q++) {
        const e = o[p + q * n + v] | o[p + (q + 3) * n + v] << 8 | o[p + (q + 6) * n + v] << 16;
        place[k + q] = sur(place, q) + (e & 1 ? -(e + 1 >> 1) : e >> 1);
        nor[k + q] = sur(nor, q) + o[z + q * n + v];
      }
      place[k + 3] = sur(place, 3) + o[r + v] & 255;
      for (let s = 0; s < 2; s++) {
        const t = s ? lb : la, g = c + s * 3 * n + v, vert = a < 0 ? 0 : t[a + 1];
        t[k + 1] = vert + o[g];
        t[k] = t[k + 1] + (a < 0 ? 0 : t[a] - vert) + o[g + n]; t[k + 2] = t[k + 1] + (a < 0 ? 0 : t[a + 2] - vert) + o[g + 2 * n];
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('place', new THREE.BufferAttribute(place, 4)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 4, true));
    g.setAttribute('lumPiece', new THREE.BufferAttribute(la, 4, true)); g.setAttribute('lumColonne', new THREE.BufferAttribute(lb, 4, true));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    const bas = [1e9, 1e9, 1e9], haut = [0, 0, 0];      // pour ne pas dessiner ce qui est derrière soi
    for (let i = 0; i < n * 4; i++) if (i % 4 < 3) { const v = place[i], q = i % 4; if (v < bas[q]) bas[q] = v; if (v > haut[q]) haut[q] = v; }
    g.boundingBox = new THREE.Box3(V3(...bas), V3(...haut)); g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
    return g;
  }
  // Les triangles, rangés par genre de surface ; le sol : ce qui est à plat, à la hauteur d'un plancher. Et, pour le reflet flou
  // du sol, une esquisse de la salle : ses lumières et ses grandes formes, sans ses milliers de petits détails
  trier(geo, M, hauteur, grain) {
    const idx = geo.index.array, { array: place } = geo.attributes.place, { array: nor } = geo.attributes.normal, N = idx.length / 3, genres = new Uint8Array(N), nombre = new Uint32Array(6);
    const auSol = i => { const y = hauteur(place[i * 4 + 1]); return nor[i * 4 + 1] > 112 && (y < -2.02 || PLANCHERS.some(p => Math.abs(y - p) < 0.06)); };
    const grands = [];
    for (let t = 0; t < N; t++) {
      const i = idx[t * 3], g = M[place[i * 4 + 3]].g, k = genreDe(g), [a, b, c] = [i * 4, idx[t * 3 + 1] * 4, idx[t * 3 + 2] * 4];
      nombre[genres[t] = g < 2.5 && auSol(i) ? SOL : k]++;
      const [ux, uy, uz, wx, wy, wz] = [place[b] - place[a], place[b + 1] - place[a + 1], place[b + 2] - place[a + 2], place[c] - place[a], place[c + 1] - place[a + 1], place[c + 2] - place[a + 2]];
      if (k === LUEURS || Math.hypot(uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx) * grain * grain > 0.0012) grands.push(i, idx[t * 3 + 1], idx[t * 3 + 2]);
    }
    const range = new idx.constructor(idx.length), ou = new Uint32Array(6);
    for (let k = 1; k < 6; k++) ou[k] = ou[k - 1] + nombre[k - 1];
    for (let k = 0; k < 6; k++) if (nombre[k]) geo.addGroup(ou[k] * 3, nombre[k] * 3, k);
    for (let t = 0; t < N; t++) { const v = ou[genres[t]]++ * 3; range[v] = idx[t * 3]; range[v + 1] = idx[t * 3 + 1]; range[v + 2] = idx[t * 3 + 2]; }
    geo.setIndex(new THREE.BufferAttribute(range, 1));
    const esquisse = new THREE.BufferGeometry();
    Object.assign(esquisse.attributes, geo.attributes);
    esquisse.setIndex(new THREE.BufferAttribute(new idx.constructor(grands), 1));
    esquisse.boundingBox = geo.boundingBox; esquisse.boundingSphere = geo.boundingSphere;
    return esquisse;
  }
  esquisser(oui) { for (const [mesh, geo, matiere, esquisse, brute] of this.tenues) { mesh.geometry = oui ? esquisse : geo; mesh.material = oui ? brute : matiere; } for (const f of this.formes) f.visible = !oui; }
  // la salle vue de son milieu, en haut et en bas, une fois pour toutes : c'est elle que rendent les métaux
  photographier(g) {
    const { renderer } = this.musee, scene = new THREE.Scene(), avant = renderer.autoClear;
    scene.add(g);
    const { tSalle, tBas, tSalleDoux, tBasDoux, prise } = this.uniforms, reflet = commun.tReflet.value;
    tSalle.value = tBas.value = tSalleDoux.value = tBasDoux.value = null; prise.value = 1; commun.tReflet.value = null; renderer.autoClear = true;
    for (const [image, y] of [[this.image, 1.9], [this.dessous, -0.95]]) { const camera = new THREE.CubeCamera(0.1, 30, image); camera.position.set(0, y, CENTRE); camera.updateMatrixWorld(true); camera.update(renderer, scene); }
    const adoucir = new THREE.ShaderMaterial({ uniforms: { tImage: { value: null }, lod: { value: 0 }, large: { value: 0 } }, vertexShader: 'varying vec3 vD; void main() { vD = position; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }', fragmentShader: ADOUCIR, side: THREE.DoubleSide, depthTest: false, depthWrite: false });
    const boite = new THREE.Scene(), cube = new THREE.Mesh(new THREE.BoxGeometry(2, 2, 2), adoucir);
    boite.add(cube);
    for (const [image, douce] of [[this.image, this.imageDouce], [this.dessous, this.dessousDoux]]) {
      const camera = new THREE.CubeCamera(0.1, 10, douce), u = adoucir.uniforms;
      u.tImage.value = image.texture;
      for (let k = 0; douce.width >> k; k++) {      // le niveau k se lit pour un métal d'une certaine rugosité (lodCube) : son flou va avec
        u.lod.value = k + 2; u.large.value = 0.35 * (Math.max(k + 2 - this.uniforms.finesse.value, 0) / 6.6) ** 2;
        camera.activeMipmapLevel = k; douce.viewport.set(0, 0, douce.width >> k, douce.width >> k); douce.scissor.copy(douce.viewport);
        camera.update(renderer, boite); douce.texture.generateMipmaps = false;
      }
      douce.viewport.set(0, 0, douce.width, douce.width); douce.scissor.copy(douce.viewport);
    }
    cube.geometry.dispose(); adoucir.dispose();
    tSalle.value = this.image.texture; tBas.value = this.dessous.texture; tSalleDoux.value = this.imageDouce.texture; tBasDoux.value = this.dessousDoux.texture; prise.value = 0; commun.tReflet.value = reflet; renderer.autoClear = avant;
    renderer.setRenderTarget(null);
  }
  // des grains de poussière, que la colonne éclaire en passant
  poussiere() {
    const N = telephone ? 150 : 420, pos = new Float32Array(N * 3), graine = new Float32Array(N), g = new THREE.BufferGeometry();
    for (let i = 0; i < N; i++) { const a = Math.random() * 6.2832, r = 0.7 + 6.2 * Math.sqrt(Math.random()), y = i % 3 ? 4.9 * Math.random() : -1.9 + 1.5 * Math.random(); pos.set([r * Math.cos(a), y, CENTRE + r * Math.sin(a)], i * 3); graine[i] = Math.random(); }
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('graine', new THREE.BufferAttribute(graine, 1));
    const points = new THREE.Points(g, new THREE.ShaderMaterial({ ...ADDITIF, uniforms: { ...commun, centre: this.uniforms.centre, vol: this.uniforms.vol },
      vertexShader: `attribute float graine; uniform float temps, vol; uniform vec3 centre; varying float vA;
        void main() {
          float w = graine * 40.0, tour = temps * ( 0.006 + 0.012 * graine );
          vec3 p = position - centre + vec3( sin( temps * 0.11 + w ), sin( temps * 0.07 + w * 1.7 ), cos( temps * 0.09 + w * 0.6 ) ) * 0.25;
          p.xz = mat2( cos( tour ), sin( tour ), - sin( tour ), cos( tour ) ) * p.xz;
          float d = dot( p.xz, p.xz );
          vec4 q = viewMatrix * vec4( p + centre, 1.0 );
          gl_Position = projectionMatrix * q;
          gl_PointSize = clamp( ( 4.0 + 8.0 * graine * graine ) / - q.z, 1.3, 6.0 );
          vA = ( 0.05 + 0.30 * graine * graine ) * ( 0.55 + 0.45 * sin( temps * 0.8 + w * 3.0 ) ) * smoothstep( 0.3, 1.2, - q.z ) * ( 0.25 + 2.2 / ( 0.8 + d ) ) * ( 1.0 + vol );
        }`,
      fragmentShader: 'uniform float miroir, expo; varying float vA; void main() { if ( miroir > 0.5 ) discard; vec3 c = vec3( 1.0, 0.66, 0.34 ) * vA * smoothstep( 0.5, 0.05, length( gl_PointCoord - 0.5 ) ) * expo; gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 ); }' }));
    points.renderOrder = 6; points.frustumCulled = false;
    return points;
  }
  // le thé fume (sa place : the, dans scripts/galerie_3d/secrete_neuf.py) : trois volutes, du bec et des deux tasses, toujours de face
  vapeur() {
    const g = new THREE.BufferGeometry(), pos = [], coin = [];
    for (const [x, y, z, taille] of [[-3.41, 0.71, CENTRE - 0.05, 1], [-3.30, 0.665, CENTRE - 0.01, 0.7], [-3.29, 0.665, CENTRE + 0.13, 0.7]])
      for (const [u, w] of [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]) { pos.push(x, y, z); coin.push(u, w, taille); }
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('coin', new THREE.Float32BufferAttribute(coin, 3));
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ ...ADDITIF, uniforms: commun,
      vertexShader: `attribute vec3 coin; varying vec3 vU;
        void main() {
          vec2 vue = normalize( cameraPosition.xz - position.xz );
          vec3 p = position + vec3( - vue.y, 0.0, vue.x ) * ( coin.x - 0.5 ) * 0.16 * coin.z + vec3( 0.0, coin.y * 0.34 * coin.z, 0.0 );
          vU = vec3( coin.xy, position.z * 9.0 );
          gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );
        }`,
      fragmentShader: `uniform float miroir, expo, temps; varying vec3 vU;
        float h( vec2 p ) { return fract( sin( dot( p, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 ); }
        float n( vec2 p ) { vec2 i = floor( p ), f = p - i; f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( h( i ), h( i + vec2( 1.0, 0.0 ) ), f.x ), mix( h( i + vec2( 0.0, 1.0 ) ), h( i + 1.0 ), f.x ), f.y ); }
        void main() {
          if ( miroir > 0.5 ) discard;
          float y = vU.y, monte = y * 3.0 - temps * 0.55 + vU.z, x = ( vU.x - 0.5 ) * 2.0 + ( n( vec2( monte, vU.z ) ) - 0.5 ) * 1.5 * y;      // plus elle monte, plus elle ondule
          float large = 0.10 + 0.45 * y, fil = exp( - x * x / ( large * large ) ) * ( 0.35 + 0.95 * n( vec2( x * 2.6 + 5.0, monte * 1.6 ) ) );
          float a = fil * smoothstep( 0.0, 0.10, y ) * ( 1.0 - smoothstep( 0.35, 1.0, y ) ) * smoothstep( 1.0, 0.7, abs( vU.x - 0.5 ) * 2.0 );
          vec3 c = vec3( 0.075, 0.066, 0.056 ) * a * expo;
          gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 );
        }` }));
    m.renderOrder = 6; m.frustumCulled = false;
    return m;
  }
  // On touche la console : la colonne s'emballe, les anneaux tournent, tout vibre. Puis le calme revient… et dehors, la saison
  // a changé. Le voyage dure le temps qu'il faut pour la préparer
  decoller() {
    if (this.envol) return;
    const e = this.envol = { t: 0, vu: performance.now() };
    import('./hiver.js?v=43').then(({ saison }) => saison(this.ui)).then(hiver => { e.dire = hiver ? 'Vous venez de voyager dans le temps. Allez voir dehors.' : 'C’est de nouveau l’été. Allez voir dehors.'; }).catch(() => {}).finally(() => { e.prete = true; if (calme) this.arriver(e); });
  }
  arriver(e) { if (e.dire) this.ui.conseiller(e.dire, 9000); e.dire = null; if (calme || e.t > 11) this.envol = null; }
  animer(dt) {
    const { parts: p, uniforms: u, v } = this, e = this.envol;
    if (e) {
      const la = performance.now();
      if (e.prete && la - e.vu > 2000) e.t = 12;      // on est sorti avant la fin : le voyage s'est achevé sans nous
      e.vu = la;
      e.t = e.prete ? e.t + dt : Math.min(e.t + dt, 7.4); u.vol.value = doux(0, 1.8, e.t) * (1 - doux(7.5, 11, e.t));
      if (e.t > 9) this.arriver(e);
    }
    const vol = u.vol.value;
    this.battement = (this.battement ?? 0) + dt * (0.85 + 2.3 * vol);
    u.souffle.value = 0.5 + 0.5 * Math.sin(this.battement);
    p.haut.position.y = (0.15 + 0.06 * vol) * Math.sin(this.battement); p.bas.position.y = -p.haut.position.y;
    p.spirale.rotation.y -= dt * (0.30 + 2.4 * vol);
    [0.045, -0.030, 0.020].forEach((w, i) => { p[`anneau${i + 1}`].rotation.y += dt * w * (1 + 22 * vol); });
    [0.105, 0.072, 0.050, 0.034, 0.024].forEach((w, i) => { p[`orbite${i + 1}`].rotation.y += dt * w * (1 + 14 * vol); });      // les planètes, chacune à son allure
    for (const nom of ['haut', 'bas', 'spirale', 'anneau1', 'anneau2', 'anneau3', 'orbite1', 'orbite2', 'orbite3', 'orbite4', 'orbite5']) p[nom].updateMatrixWorld(true);
    // en bas, les rouages s'entraînent l'un l'autre : d'autant plus vite qu'ils ont peu de dents ; et le balancier bat la seconde
    this.rouage = (this.rouage ?? 0) + dt * (0.16 + 2.6 * vol);
    [40, -21, -18, -15, 19, -24].forEach((dents, i) => this.tourner(`rouage${i + 1}`, this.rouage * 40 / dents));
    this.tourner('disque', - commun.temps.value * 3.49);      // trente-trois tours
    this.tourner('balancier', 0.10 * Math.sin(commun.temps.value * Math.PI));
    v.tremble = vol * 0.007;
    for (const a of this.ajouts) a.animer?.(dt, vol);
  }
  tourner(nom, angle) { const p = this.parts[nom]; p.quaternion.setFromAxisAngle(p.userData.axe, angle); p.updateMatrixWorld(true); }
  // les deux horloges qui marchent donnent l'heure qu'il est ; pendant le voyage, une journée entière y passe
  horloges() {
    const la = new Date(), e = this.envol, h = la.getHours() + la.getMinutes() / 60 + la.getSeconds() / 3600 + (e && !calme ? 24 * doux(0, 11, e.t) : 0);
    for (const k of [1, 2]) { this.tourner(`heures${k}`, h * Math.PI / 6); this.tourner(`minutes${k}`, (h % 1) * 2 * Math.PI); }
  }
  // le sol qui reflète est celui où l'on marche ; dans l'escalier, on passe de l'un à l'autre sans que cela se voie
  refleter(dedans) {
    const pied = this.v.sol.pied, k = pied > 0.9 ? 2 : pied > -0.42 ? 1 : 0;
    commun.plancher.value = dedans ? PLANCHERS[k] : 0;
    this.uniforms.net.value = k === 2 ? 1 : k === 1 ? doux(-0.40, -0.12, pied) * (1 - doux(0.5, 0.88, pied)) : 1 - doux(-0.8, -0.44, pied);
  }
  // où l'on marche : la porte, que l'on traverse sur toute sa largeur, puis les trois étages (etages.js)
  installer(octets, m) {
    const { v } = this, { plan } = v;
    plan.salles.secrete = { titre: 'Salle secrète', phrase: 'Vous l’avez trouvée. On peut y monter, et y descendre.', expo: [2.3, 2.3], annexe: true, sombre: true, entree: [0, CENTRE - 3.8, Math.PI, 0.03], zones: [[[-0.77, 16.3], [0.77, 16.3], [0.77, 18.4], [-0.77, 18.4]]] };
    const passages = [...plan.passages, { salles: ['porche', 'porche'], rect: [-1.4, 1.4, 15.2, 16.9], axe: 'z' }, { salles: ['porche', 'secrete'], rect: [-0.82, 0.82, 15.4, 17.45], axe: 'z' }];
    const cible = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 1.2, 0.62, 12), new THREE.MeshBasicMaterial());
    cible.position.set(0, 1.0, CENTRE); cible.updateMatrixWorld(true);
    cible.userData = { console: true };
    this.musee.cibles.push(cible);
    v.sol = new (Etages(v.sol.constructor))({ ...plan, passages }, octets.slice(m.debut, m.debut + 3 * m.large * m.long), m, { centre: CENTRE, etages: PLANCHERS, escaliers: ESCALIERS });
  }

  // ---------- À chaque image ----------
  vivre(dt) {
    if (!this.lueur) return;
    const { v } = this, { envie, trajet } = v, p = v.pose.pos, ici = v.salle, s = Math.sin(v.pose.cap), c = Math.cos(v.pose.cap);
    const va = -c * (envie.avant + envie.molette) - s * envie.cote;      // vers la salle (> 0) ou vers l'entrée (< 0)
    if (ici === 'porche' && !calme) {      // la lumière tremble un peu entre les vantaux
      const t = commun.temps.value;
      for (const f of this.fentes) f.material.uniforms.force.value = 0.92 + 0.08 * Math.sin(t * 1.9) * Math.sin(t * 5.3);
    }
    // à pied : la porte et le pont sont étroits, on y est guidé ; et l'on ne reste pas au milieu de la porte
    const la = Math.abs(p.x) < 1.5 || p.z > 17, dansLaPorte = la && p.z > 15.72 && p.z < DERRIERE;      // à côté, le salon va presque aussi loin
    if (this.recule && !trajet) { this.sens = -1; v.vel.set(0, 0, 0); this.recule = p.z > 15.4; }      // la salle n'est pas venue : la porte nous rend à l'entrée
    else if (Math.abs(va) > 0.1) this.sens = Math.sign(va);
    else if (trajet) this.recule = false, this.sens = Math.sign(trajet.pts.at(-1)[1] - p.z) || this.sens;
    if (!trajet && !v.fige && (dansLaPorte || this.recule || la && va > 0.3 && p.z > 14.6 && p.z < DERRIERE && Math.abs(p.x) < 1.5 || va < -0.6 && p.z > 19.8 && p.z < 22.3 && Math.abs(p.x) < 1.3 && Math.abs(v.sol.pied) < 0.1)) {
      v.sol.avancer(p, borne(borne(p.x, -0.3, 0.3) - p.x, -1.9 * dt, 1.9 * dt), (dansLaPorte && Math.abs(va) < 0.3) || this.recule ? this.sens * 2.4 * dt : 0);
      v.changer(); v.salir(2);
    }
    if (la && !this.ouverte) {      // la salle est lourde : elle ne se charge qu'ici, au cœur de la lueur
      if (p.z > COEUR) { p.z = COEUR; v.vel.set(0, 0, 0); }
      if (p.z > 15.95 && this.sens > 0 && !this.enCours) this.passer();
    }
    const e = la ? doux(15.62, 16.0, p.z) * (1 - doux(16.9, 17.5, p.z)) : 0, dedans = la && p.z > 16.4;
    if (e !== this.eclat) { this.eclat = e; this.lueur.style.opacity = e; }
    v.cachee = !this.ouverte && e === 1;
    if (!this.ouverte) return;
    if (dedans && !calme) this.animer(dt); else v.tremble = 0;
    if (dedans) this.horloges();
    this.refleter(dedans);
    if (dedans && !this.vue && !trajet && p.z > 18) { this.vue = true; this.ui.conseiller(`${doigt ? 'Touchez' : 'Cliquez sur'} un escalier pour monter ou descendre, et la console pour voir`, 9000); }
    // d'un côté la maison, de l'autre la salle : jamais les deux
    if (dedans !== this.dedans) { this.dedans = dedans; v.salir(3); }
    for (const [nom, g] of Object.entries(this.musee.groupes)) g.visible = (nom === 'secrete') === dedans;
  }
}
