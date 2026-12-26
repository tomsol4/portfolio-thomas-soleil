// La maison : chargement, matières, photos. La lumière est calculée d'avance dans Blender (scripts/galerie.py), en deux
// couches : celle du dehors (soleil, ciel, rebonds) et celle des lampes. La page les dose : un nuage passe, la nuit
// tombe. Elle ajoute ce qui dépend du regard et du temps : le relief des matières, les reflets, l'eau, le vent.
import * as THREE from 'three';

const IMG = '../../images/optimized/';
export const telephone = matchMedia('(max-width: 800px), (pointer: coarse) and (max-height: 500px)').matches;
export const doigt = matchMedia('(pointer: coarse)').matches;      // un écran que l'on touche ; une fenêtre étroite sur un ordinateur, elle, a une souris
const V3 = (...a) => new THREE.Vector3(...a), V4 = (...a) => new THREE.Vector4(...a);
const HAUT = V3(0, 1, 0);
const melange = (a, b, t) => a + (b - a) * t;

// ---------- Shaders ----------
// Réglages partagés par toutes les matières (les mêmes objets : une seule écriture par image)
export const commun = {
  expo: { value: 1 },          // l'œil s'habitue à chaque salle
  miroir: { value: 0 },        // 1 : on dessine l'image reflétée par le sol
  tReflet: { value: null }, mReflet: { value: new THREE.Matrix4() }, tailleReflet: { value: new THREE.Vector2(1, 1) }, reflets: { value: 1 },
  temps: { value: 0 },
  jour: { value: V3(1, 1, 1) },                         // couleur et force de la lumière du dehors : soleil, nuage ou lune
  nuit: { value: 0 },
  foyer: { value: V4(0, 0, 0, 1) },                     // la photo que l'on regarde (centre, rayon)…
  attention: { value: 0 },                              // … et de combien tout le reste s'assombrit
  ondes: { value: Array.from({ length: 6 }, () => V4(0, 0, -99, 0)) },      // ronds dans l'eau : x, z, instant, force
};

// La lumière se lit toujours dans la surface même (centroid) : au bord, un pixel à cheval la lirait à côté, chez sa voisine
const SOMMETS = `
attribute vec2 uv1;
varying vec3 vP, vN;
varying vec2 vU;
centroid varying vec2 vL;
void main() {
	vec4 p = modelMatrix * vec4( position, 1.0 );
	vP = p.xyz; vN = normal; vU = uv; vL = uv1;
	gl_Position = projectionMatrix * viewMatrix * p;
}`;
const SOMMETS_OBJET = `
attribute vec4 lumJour, lumLampes;
uniform vec2 K;
varying vec3 vP, vN;
centroid varying vec3 vJ, vA;
varying vec2 vU;
void main() {
	vec4 p = modelMatrix * vec4( position, 1.0 );
	vP = p.xyz; vN = normal; vU = uv;
	vJ = lumJour.rgb * lumJour.rgb * K.x; vA = lumLampes.rgb * lumLampes.rgb * K.y;
	gl_Position = projectionMatrix * viewMatrix * p;
}`;
const SIMPLE = 'varying vec2 vU; varying vec3 vP; void main() { vU = uv; vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }';

// Ce que chaque matière écrit : sa lumière, resserrée entre 0 et 1 (les bords restent lisses même contre un ciel très
// clair). pellicule.js la déplie et la développe. alpha = 1 : une photo, dont les couleurs ne passent par aucune courbe.
const SORTIE = `
uniform float expo, miroir, attention, temps, nuit;
uniform vec4 foyer;
uniform vec3 jour;
const vec3 LUMA = vec3( 0.2126, 0.7152, 0.0722 );
float autour( vec3 p ) { return 1.0 - attention * 0.38 * smoothstep( foyer.w - 0.1, foyer.w + 2.1, distance( p, foyer.xyz ) ); }
vec3 serrer( vec3 x ) { return x / ( 1.0 + max( x.r, max( x.g, x.b ) ) ); }
// dans le miroir : lumière brute et hauteur du point (un reflet est net au ras du sol, flou plus haut)
void sortir( vec3 c, float y ) {
	if ( miroir > 0.5 ) gl_FragColor = vec4( min( c, 24.0 ), clamp( y / 5.0, 0.0, 1.0 ) );
	else gl_FragColor = vec4( serrer( max( c, 0.0 ) * expo ), 0.0 );
}
float h1( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
vec2 h2( vec2 p ) { return vec2( h1( p + 3.1 ), h1( p.yx + 17.7 ) ); }
`;

const BICUBIQUE = `
// lecture bicubique : la lumière varie sans marches entre deux points de la carte
vec3 bicubique( sampler2D carte, float cote, vec2 uv ) {
	vec2 st = uv * cote - 0.5, i = floor( st ), f = st - i;
	vec2 g0 = ( 1.0 - f ) * ( 1.0 - f ) * ( 1.0 - f ) / 6.0, g1 = ( 4.0 - 6.0 * f * f + 3.0 * f * f * f ) / 6.0;
	vec2 g3 = f * f * f / 6.0, s0 = g0 + g1, s1 = 1.0 - s0;
	vec2 p0 = ( i - 0.5 + g1 / s0 ) / cote, p1 = ( i + 1.5 + g3 / s1 ) / cote;
	return ( texture2D( carte, p0 ).rgb * s0.x + texture2D( carte, vec2( p1.x, p0.y ) ).rgb * s1.x ) * s0.y
		+ ( texture2D( carte, vec2( p0.x, p1.y ) ).rgb * s0.x + texture2D( carte, p1 ).rgb * s1.x ) * s1.y;
}
`;
const LUMIERE = `
uniform sampler2D tJour, tLampes;
uniform vec2 K, cotes;
uniform float lampes;
${BICUBIQUE}
void lumiere( vec2 uv, out vec3 J, out vec3 A ) {
	if ( miroir > 0.5 ) { J = texture2D( tJour, uv ).rgb * K.x * jour; A = texture2D( tLampes, uv ).rgb * K.y * lampes; return; }
	J = bicubique( tJour, cotes.x, uv ) * K.x * jour;
	A = ${telephone ? 'texture2D( tLampes, uv ).rgb' : 'bicubique( tLampes, cotes.y, uv )'} * K.y * lampes;
}
`;
const REFLET = `
uniform sampler2D tReflet;
uniform mat4 mReflet;
uniform vec2 tailleReflet;
uniform float reflets;
vec4 floue( vec2 uv, float lod ) {
	vec2 t = tailleReflet / exp2( floor( lod + 0.5 ) ), st = uv * t - 0.5, i = floor( st ), f = st - i;
	vec2 g0 = ( 1.0 - f ) * ( 1.0 - f ) * ( 1.0 - f ) / 6.0, g1 = ( 4.0 - 6.0 * f * f + 3.0 * f * f * f ) / 6.0;
	vec2 g3 = f * f * f / 6.0, s0 = g0 + g1, s1 = 1.0 - s0;
	vec2 p0 = ( i - 0.5 + g1 / s0 ) / t, p1 = ( i + 1.5 + g3 / s1 ) / t;
	return ( textureLod( tReflet, p0, lod ) * s0.x + textureLod( tReflet, vec2( p1.x, p0.y ), lod ) * s1.x ) * s0.y
		+ ( textureLod( tReflet, vec2( p0.x, p1.y ), lod ) * s0.x + textureLod( tReflet, p1, lod ) * s1.x ) * s1.y;
}
`;
// Les mailles de lumière que l'eau renvoie sur les murs et les voûtes : les bords de cellules qui ondulent
const RIDES = `
float mailles( vec2 p, float t ) {
	vec2 i = floor( p ), f = p - i;
	float a = 9.0, b = 9.0;
	for ( int y = - 1; y <= 1; y ++ ) for ( int x = - 1; x <= 1; x ++ ) {
		vec2 g = vec2( float( x ), float( y ) ), h = h2( i + g ), r = g + 0.5 + 0.42 * sin( t * ( 0.6 + 0.5 * h ) + 6.2831 * h.yx ) - f;
		float d = dot( r, r );
		if ( d < a ) { b = a; a = d; } else b = min( b, d );
	}
	float e = sqrt( b ) - sqrt( a );
	return exp( - e * 9.0 );
}
float rides( vec2 p, float t ) {
	p += 0.22 * vec2( sin( p.y * 1.7 + t * 0.7 ), sin( p.x * 1.9 - t * 0.6 ) ) + 0.10 * vec2( sin( p.y * 4.1 - t ), sin( p.x * 3.7 + t * 0.9 ) );
	return mailles( p * 0.9, t ) * 0.75 + mailles( p * 1.9 + 5.0, t * 1.2 ) * 0.45;
}
`;

const SURFACE = `
${SORTIE}
varying vec3 vP, vN;
varying vec2 vU;
uniform vec3 albedo;
#ifdef OBJET
centroid varying vec3 vJ, vA;
uniform float lampes;
#else
centroid varying vec2 vL;
${LUMIERE}
#endif
#ifdef CAUSTIQUE
uniform sampler2D tEau;
uniform vec4 soleil;
${RIDES}
#endif
#ifdef MOTIF
uniform sampler2D tMotif;
uniform float relief, echelle;
uniform vec4 sources[ SOURCES ];
#ifndef CAUSTIQUE
uniform vec4 soleil;          // d'où il vient ; au-delà de quelle lumière un point est au soleil
#endif
#endif
#ifdef POSE
uniform vec4 pose;            // hauteur, longueur, joint, arrondi des bords
uniform vec3 mortier;
#endif
#ifdef POLI
uniform float poli, flou;
${REFLET}
#endif
void main() {
	#ifdef OBJET
		vec3 J = vJ * jour, A = vA * lampes;
	#else
		vec3 J, A;
		lumiere( vL, J, A );
	#endif
	if ( miroir > 0.5 ) { sortir( albedo * ( J + A ), vP.y ); return; }      // un reflet flou se passe de détails
	vec3 n = normalize( vN ), c = albedo, nb = n, E = J + A;
	#ifdef CAUSTIQUE
		float eau = texture2D( tEau, vL ).r;
		if ( eau > 0.004 ) {      // d'où, sur le bassin, est renvoyé le soleil qui arrive ici
			vec2 q = vP.xz + soleil.xz / soleil.y * vP.y;
			// dans l'ombre seulement : en plein soleil, l'œil ne les voit presque plus
			E += jour * eau * vec3( 1.0, 0.93, 0.80 ) * ( 0.06 + rides( q * 2.6, temps * 0.8 ) ) * 0.42 / ( 1.0 + 2.2 * dot( J, LUMA ) / max( dot( jour, LUMA ), 1e-4 ) );
		}
	#endif
	float ton = 0.5, joint = 0.0, piece = 0.0;
	#ifdef MOTIF
		vec2 u = vU, dx = dFdx( vU ) / echelle, dy = dFdy( vU ) / echelle, sens = vec2( 1.0 ), bosse = vec2( 0.0 );
		bool croix = false;
		#ifdef POSE
			// chaque dalle, chaque lame, chaque brique : son propre morceau de matière, son ton, son sens
			vec2 cell, l, dim = vec2( pose.y, pose.x );
			#ifdef CHEVRON
				vec2 p = mat2( 0.70711, 0.70711, - 0.70711, 0.70711 ) * vU / pose.x, ij = floor( p ), f = p - ij;
				float N = floor( pose.y / pose.x + 0.5 ), k = mod( ij.x - ij.y, 2.0 * N );
				croix = k >= N;
				float rangee = croix ? 2.0 * N - 1.0 - k : k;
				l = ( croix ? vec2( rangee + f.y, f.x ) : vec2( rangee + f.x, f.y ) ) * pose.x;
				cell = croix ? vec2( ij.x + 41.0, ij.y - rangee ) : vec2( ij.x - rangee, ij.y );
				dx = mat2( 0.70711, 0.70711, - 0.70711, 0.70711 ) * dx; dy = mat2( 0.70711, 0.70711, - 0.70711, 0.70711 ) * dy;
				if ( croix ) { dx = dx.yx; dy = dy.yx; }
			#else
				float rang = floor( u.y / pose.x );
				float decale = LAMES > 0 ? h1( vec2( rang, 4.0 ) ) : fract( rang * 0.5 );
				float col = floor( u.x / pose.y + decale );
				cell = vec2( col, rang ); l = vec2( u.x + decale * pose.y - col * pose.y, u.y - rang * pose.x );
			#endif
			vec2 bord = min( l, dim - l ), fw = vec2( length( vec2( dx.x, dy.x ) ), length( vec2( dx.y, dy.y ) ) ) * echelle * 0.75 + 1e-5;
			vec2 j = ( 1.0 - smoothstep( vec2( 0.0 ), fw, bord - pose.z * 0.5 ) ) * clamp( pose.z / fw, 0.0, 1.0 );
			joint = pose.z > 0.0 ? max( j.x, j.y ) : 0.0;
			// l'arête de chaque pièce est arrondie : elle accroche la lumière d'un côté, l'ombre de l'autre
			bosse = ( 1.0 - smoothstep( vec2( pose.z * 0.5 ), vec2( pose.z * 0.5 + pose.w ), bord ) ) * sign( l - dim * 0.5 ) * clamp( pose.w / fw * 0.6, 0.0, 1.0 ) * RONDEUR;
			piece = ( h1( cell + 0.5 ) - 0.5 ) * clamp( pose.x / fw.y * 0.3, 0.0, 1.0 );      // de loin, les briques se fondent
			sens = vec2( h1( cell + 9.0 ) > 0.5 ? 1.0 : - 1.0 );
			u = l * sens + h2( cell ) * 7.0;
			dx *= sens; dy *= sens;
		#endif
		vec3 t = textureGrad( tMotif, u / echelle, dx, dy ).rbg;      // pente en x, en y ; ton
		ton = t.b;
		#ifdef DEUX
			// deux échelles qui ne tombent jamais ensemble : pas de motif qui revient sur un grand mur
			vec3 t2 = texture2D( tMotif, mat2( 0.83, 0.557, - 0.557, 0.83 ) * vU / ( echelle * 2.7 ) ).rbg;
			ton = ton * 0.62 + t2.b * 0.38; t.xy = mix( t.xy, t2.xy, 0.3 );
		#endif
		#ifdef FIN
			float pres = 1.0 - smoothstep( 1.4, 5.0, length( cameraPosition - vP ) );
			if ( pres > 0.0 ) { vec3 g = textureGrad( tMotif, u / ( echelle * 0.21 ) + 0.37, dx / 0.21, dy / 0.21 ).rbg; ton += ( g.b - 0.5 ) * 0.42 * pres; t.xy += ( g.xy - 0.5 ) * 0.7 * pres; }
		#endif
		vec2 pente = ( t.xy * 2.0 - 1.0 ) * relief * sens + bosse;
		if ( croix ) pente = pente.yx;
		#ifdef CHEVRON
			pente = vec2( pente.x * 0.70711 + pente.y * 0.70711, - pente.x * 0.70711 + pente.y * 0.70711 );
		#endif
		vec3 px = dFdx( vP ), py = dFdy( vP );
		vec2 ux = dFdx( vU ), uy = dFdy( vU );
		vec3 a = cross( py, n ), b = cross( n, px );
		vec3 T = a * ux.x + b * uy.x, B = a * ux.y + b * uy.y;
		T *= inversesqrt( max( dot( T, T ), 1e-20 ) ); B *= inversesqrt( max( dot( B, B ), 1e-20 ) );
		nb = normalize( n + T * pente.x + B * pente.y );
		// d'où vient la lumière ici : la moyenne des sources de la salle, les plus proches et les plus de face ; le soleil, là où il se pose
		vec3 L = n * 0.0004;
		for ( int i = 0; i < SOURCES; i ++ ) {
			vec3 d = sources[ i ].xyz - vP;
			float r = inversesqrt( dot( d, d ) + 0.05 );
			d *= r;
			L += d * ( sources[ i ].w * r * r * max( dot( n, d ), 0.0 ) );
		}
		L = normalize( L );
		float plein = soleil.w > 0.0 ? smoothstep( soleil.w, soleil.w * 2.2, dot( J, LUMA ) / max( dot( jour, LUMA ), 1e-4 ) ) * step( 0.02, dot( n, soleil.xyz ) ) : 0.0;
		L = normalize( mix( L, soleil.xyz, plein ) );
		// à l'ombre la lumière vient de partout, le relief est doux ; au soleil il est franc
		float partout = mix( 0.62, 0.10, plein );
		E *= clamp( ( max( dot( nb, L ), 0.0 ) + partout ) / ( max( dot( n, L ), 0.0 ) + partout ), 0.4, 1.6 );
		#ifdef BOIS
			c = mix( albedo * vec3( 0.42, 0.36, 0.31 ), albedo * vec3( 1.42, 1.44, 1.46 ), clamp( ton + piece * VARIE, 0.0, 1.0 ) );
		#else
			c *= max( 1.0 + ( ton - 0.5 ) * TON + piece * VARIE, 0.12 );
			c *= vec3( 1.0 + piece * 0.05, 1.0, 1.0 - piece * 0.06 );
		#endif
		#ifdef MORTIER
			c = mix( c, mortier * ( 0.55 + 0.5 * ton ), joint );
		#else
			c *= 1.0 - joint * 0.66;
		#endif
	#endif
	vec3 v = normalize( cameraPosition - vP );
	#ifdef METAL
		vec3 R = reflect( - v, n );
		c += albedo * METAL * ( 0.35 + 2.4 * pow( clamp( R.y * 0.5 + 0.5, 0.0, 1.0 ), 6.0 ) ) + vec3( 0.05 ) * pow( 1.0 - max( dot( n, v ), 0.0 ), 4.0 );
	#endif
	vec3 couleur = c * E;
	#ifdef POLI
	if ( reflets > 0.0 ) {
		float f = 0.04 + 0.96 * pow( 1.0 - clamp( v.y, 0.0, 1.0 ), 5.0 );
		vec4 q = mReflet * vec4( vP, 1.0 );
		vec2 uv = q.xy / q.w + ( nb.xz - n.xz ) * 0.05;
		float haut = floue( uv, 3.0 ).a * 5.0, d = length( cameraPosition - vP );
		float lod = clamp( log2( 1.0 + flou * tailleReflet.y * 0.2 * haut / ( haut + d ) ), 0.0, 5.5 );
		vec3 r = mix( floue( uv, floor( lod ) ), floue( uv, floor( lod ) + 1.0 ), fract( lod ) ).rgb;
		couleur += r * min( f, 0.6 ) * poli * ( 1.0 - joint ) * ( 0.6 + 0.8 * ton );
	}
	#endif
	sortir( couleur * autour( vP ), vP.y );
}`;

// L'eau du bassin : presque noire, elle rend le ciel, les arches et l'arbre ; le vent la ride, un doigt y fait des ronds
const EAU = `
${SORTIE}
varying vec3 vP, vN;
varying vec2 vU;
centroid varying vec2 vL;
uniform vec3 albedo;
uniform vec4 soleil, ondes[ 6 ];
${LUMIERE}
${REFLET}
void main() {
	vec3 J, A;
	lumiere( vL, J, A );
	vec3 v = normalize( cameraPosition - vP );
	vec2 p = vP.xz, g = vec2( 0.0 );
	float t = temps, d = length( cameraPosition - vP );
	// le vent : cinq trains de petites vagues
	const float G = 2.39996;
	float k = 3.1, h = 0.0034, a = 0.7;
	for ( int i = 0; i < 6; i ++ ) {
		vec2 dir = vec2( cos( a ), sin( a ) );
		g += dir * k * h * cos( dot( dir, p ) * k + t * sqrt( 9.8 * k ) * 0.42 + float( i ) * 1.7 );
		k *= 1.62; h *= 0.50; a += G;
	}
	g *= 0.55 + 0.45 * sin( p.x * 0.5 + t * 0.21 ) * sin( p.y * 0.6 - t * 0.17 );
	for ( int i = 0; i < 6; i ++ ) {
		vec4 o = ondes[ i ];
		float age = t - o.z;
		if ( age < 0.0 || age > 7.0 ) continue;
		vec2 e = p - o.xy;
		float r = length( e ) + 1e-4, x = r - age * 0.62;
		g += e / r * o.w * cos( x * 22.0 ) * exp( - x * x * 14.0 ) * exp( - age * 0.55 ) / ( 0.6 + r );
	}
	vec3 n = normalize( vec3( - g.x, 1.0, - g.y ) );
	float f = 0.045 + 0.955 * pow( 1.0 - clamp( dot( n, v ), 0.0, 1.0 ), 5.0 );
	vec4 q = mReflet * vec4( vP, 1.0 );
	vec2 uv = q.xy / q.w + n.xz * vec2( 0.55, 0.9 ) / ( 1.0 + d * 0.28 );
	vec3 r = reflets > 0.0 ? textureLod( tReflet, uv, 0.35 ).rgb : jour * vec3( 0.34, 0.46, 0.62 );
	vec3 c = albedo * ( J + A ) * 1.6 + r * min( f * 1.5, 0.9 );
	// le soleil sur les rides
	float s = max( dot( reflect( - v, n ), soleil.xyz ), 0.0 );
	c += jour * vec3( 1.0, 0.9, 0.75 ) * pow( s, 1400.0 ) * 60.0 * smoothstep( soleil.w, soleil.w * 2.0, dot( J, LUMA ) / max( dot( jour, LUMA ), 1e-4 ) );
	sortir( c * autour( vP ), vP.y );
}`;

// Une photo encadrée : la vue, son passe-partout biseauté et l'ombre du cadre, en un seul rectangle.
// Les couleurs de la photo ne passent par aucune courbe : ce sont exactement celles du fichier.
const OEUVRE = `
${SORTIE}
varying vec3 vP, vN;
varying vec2 vU;
centroid varying vec2 vL;
${LUMIERE}
uniform sampler2D tPhoto, tApercu;
uniform vec4 part;              // la place de cette photo sur la planche des aperçus
uniform vec2 demi, demiPhoto;   // demi-tailles : intérieur du cadre, photo (m)
uniform vec3 passe;
uniform float voile, eclat, propre, papier, nu;      // papier : un tirage en vente, aux bords blancs ; nu : sans cadre ni passe-partout
void main() {
	vec2 q = vU, d = abs( q ) - demiPhoto;
	float bord = max( d.x, d.y ), fw = max( fwidth( q.x ), fwidth( q.y ) );
	vec3 J, A;
	lumiere( vL, J, A );
	vec3 E = J + A;
	float biseau = 0.0035;
	// le biseau du carton : clair en bas, dans l'ombre en haut
	float dansBiseau = ( 1.0 - nu ) * ( 1.0 - smoothstep( biseau - fw * 0.5, biseau + fw * 0.5, bord ) );
	vec3 carton = mix( passe, d.y > d.x && q.y > 0.0 ? passe * 0.62 : passe * 1.12, dansBiseau * clamp( biseau / fw, 0.0, 1.0 ) );
	// ombre de la baguette sur le carton
	vec2 r = demi - abs( q );
	float ombre = exp( - max( demi.y - q.y, 0.0 ) / 0.012 ) * 0.6 + exp( - min( r.x, r.y ) / 0.007 ) * 0.25;
	// un carton blanc reste blanc : il prend la force de la lumière, peu la couleur des murs
	float Y = dot( E, LUMA );
	vec3 c = carton * mix( E, vec3( Y ), 0.6 ) * ( 1.0 - ombre );
	// l'aperçu est là dès l'entrée ; la vraie photo le remplace en fondu
	vec2 uv = clamp( vec2( q.x, - q.y ) / ( 2.0 * demiPhoto ) + 0.5, 0.0, 1.0 );
	vec3 photo = mix( texture2D( tApercu, part.xy + uv * part.zw ).rgb, texture2D( tPhoto, uv ).rgb, voile );
	photo *= mix( 0.86, 1.0, propre ) * eclat;      // un peu retenue de loin, exacte dès qu'on la regarde
	photo *= 1.0 - 0.3 * ( 1.0 - nu ) * exp( - max( demiPhoto.y - q.y, 0.0 ) / 0.005 );
	float dedans = 1.0 - smoothstep( - fw * 0.5, fw * 0.5, bord ), calme = autour( vP );
	if ( miroir > 0.5 ) { sortir( mix( c, photo * 0.8 / expo, dedans ) * calme, vP.y ); return; }
	c *= expo;
	c *= mix( 1.0, clamp( 1.25 / max( dot( c, LUMA ), 1e-3 ), 1.0, 3.2 ), propre * 0.85 );      // devant elle, son passe-partout est blanc
	c = mix( c, carton * ( 1.0 - ombre ), papier );      // les bords d'un tirage restent blancs, comme les blancs de la photo
	gl_FragColor = vec4( serrer( mix( c, photo, dedans ) * calme ), max( dedans, papier ) );
}`;

// Cadres : la lumière de l'endroit, dessus éclairé, dessous sombre
const CADRE = `
${SORTIE}
varying vec3 vP, vN, vE, vC;
varying float vM;
void main() {
	vec3 n = normalize( vN ), v = normalize( cameraPosition - vP ), R = reflect( - v, n );
	float dessus = 0.5 + 0.5 * n.y;
	vec3 c = vC * vE * ( 0.35 + 0.75 * dessus * dessus ) * ( 1.0 - vM * 0.75 );
	float ciel = smoothstep( - 0.35, 0.9, R.y + 0.25 * sin( R.x * 5.0 + R.z * 4.0 ) );
	float f = 0.04 + 0.96 * pow( 1.0 - max( dot( n, v ), 0.0 ), 5.0 );
	c += mix( vec3( f * 0.45 ), vC * 1.5, vM ) * vE * ( 0.10 + 0.9 * ciel );
	sortir( c * autour( vP ), vP.y );
}`;
const CADRE_SOMMETS = `
attribute vec3 lumJour, lumLampes, teinte;
attribute float metal;
uniform vec3 jour;
uniform float lampes;
varying vec3 vP, vN, vE, vC;
varying float vM;
void main() { vP = position; vN = normal; vE = lumJour * jour + lumLampes * lampes; vC = teinte; vM = metal; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }`;

// L'olivier, les citronniers, le bougainvillier : chaque feuille est un petit losange, éclairé d'avance, que le vent remue
const FEUILLES_SOMMETS = `
attribute vec2 forme;
attribute vec4 place, axe, cote, lumJour, lumLampes;
uniform vec2 K;
uniform vec3 jour;
uniform float lampes, temps, ampleur;
varying vec3 vP, vE, vDessus, vDessous;
varying float vH;
void main() {
	vec3 p = ( modelMatrix * vec4( place.xyz, 1.0 ) ).xyz;
	float h = fract( dot( place.xyz, vec3( 917.3, 531.7, 773.1 ) ) ), haut = clamp( ( p.y - 0.8 ) * 0.4, 0.0, 1.0 );
	float vent = sin( temps * 0.7 + p.x * 0.8 + p.z * 0.6 ) + 0.5 * sin( temps * 1.9 + p.x * 2.1 - p.y );
	vec3 bouge = vec3( 0.016, 0.004, 0.011 ) * vent * haut * ampleur;
	float longueur = axe.w * 0.127, large = cote.w * 0.0254;
	vec3 a = axe.xyz + vec3( 0.0, 1.0, 0.0 ) * 0.22 * sin( temps * ( 2.0 + h ) + h * 40.0 ) * haut * ampleur;
	p += bouge + normalize( a ) * forme.x * longueur + cote.xyz * forme.y * large;
	vP = p; vH = h;
	vE = lumJour.rgb * lumJour.rgb * K.x * jour + lumLampes.rgb * lumLampes.rgb * K.y * lampes;
	float genre = floor( ( 1.0 - lumJour.a ) * 6.375 + 0.5 );
	if ( genre < 0.5 ) { vDessus = vec3( 0.115, 0.155, 0.066 ); vDessous = vec3( 0.255, 0.285, 0.205 ); }      // olivier : dessus vert, dessous d'argent
	else if ( genre < 1.5 ) { vDessus = vec3( 0.082, 0.138, 0.032 ); vDessous = vec3( 0.135, 0.195, 0.066 ); }
	else if ( genre < 2.5 ) { vDessus = mix( vec3( 0.52, 0.045, 0.20 ), vec3( 0.62, 0.075, 0.33 ), h ); vDessous = vDessus * 1.2; }      // la fleur
	else { vDessus = vec3( 0.050, 0.100, 0.020 ); vDessous = vec3( 0.105, 0.170, 0.048 ); }
	gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );
}`;
const FEUILLES = `
${SORTIE}
varying vec3 vP, vE, vDessus, vDessous;
varying float vH;
void main() {
	vec3 c = gl_FrontFacing ? vDessus : vDessous;
	sortir( c * ( 0.75 + 0.5 * vH ) * vE * mix( 1.35, 0.46, nuit ) * autour( vP ), vP.y );
}`;

// Le ciel de la nuit : le même au-dessus du cloître et derrière les fenêtres
const ETOILES = `
float h3( vec3 p ) { p = fract( p * 0.1031 ); p += dot( p, p.zyx + 31.32 ); return fract( ( p.x + p.y ) * p.z ); }
vec3 cielDeNuit( vec3 d ) {
	vec3 s = mix( vec3( 0.0045, 0.0075, 0.017 ), vec3( 0.0016, 0.0028, 0.0085 ), clamp( d.y * 1.4, 0.0, 1.0 ) );
	for ( int i = 0; i < 2; i ++ ) {
		vec3 p = d * ( i == 0 ? 62.0 : 118.0 ), q = floor( p ), f = fract( p ) - 0.5;
		float h = h3( q + float( i ) * 7.0 ), e = h3( q + 19.0 );
		vec3 o = ( vec3( h3( q + 3.0 ), h3( q + 5.0 ), h3( q + 11.0 ) ) - 0.5 ) * 0.6;
		float r = length( f - o );
		if ( h > 0.955 ) s += mix( vec3( 1.0, 0.86, 0.7 ), vec3( 0.75, 0.86, 1.0 ), e ) * smoothstep( 0.16, 0.0, r ) * ( 0.10 + 0.9 * e * e * e ) * ( 0.75 + 0.25 * sin( temps * ( 1.5 + 3.0 * e ) + h * 90.0 ) ) * 0.5;
	}
	return s;
}`;

const CIEL_DE_JOUR = `
uniform sampler2D tCiel;
uniform vec4 cadre;          // force, part de l'image, rotation
vec3 lire( vec3 d ) {
	float a = atan( - d.z, d.x ) + cadre.z;
	vec3 c = textureLod( tCiel, vec2( 0.5 - a / 6.2831853, min( acos( clamp( d.y, - 1.0, 1.0 ) ) / 3.14159265 / cadre.y, 0.998 ) ), 0.0 ).rgb * cadre.x;
	// au zénith la photo du ciel est presque marine : on l'éclaircit, et l'air blanchit vers les toits
	float l = dot( c, LUMA );
	c = mix( vec3( l ), c, 0.86 ) * ( 1.0 + 1.5 * exp( - l * 1.6 ) );
	return c + vec3( 0.16, 0.22, 0.28 ) * pow( 1.0 - max( d.y, 0.0 ), 3.0 );
}`;

// Le ciel au-dessus du cloître : photographié ; ses nuages glissent lentement ; la nuit, des étoiles et la lune
const CIEL = `
${SORTIE}
${ETOILES}
${CIEL_DE_JOUR}
varying vec3 vP;
uniform vec3 versSoleil;
vec3 glisser( vec3 d, vec2 w ) {      // les nuages sont un plafond plat, loin au-dessus : on le pousse
	vec2 p = d.xz / ( d.y + 0.35 ) + w;
	float a = dot( p, p ) + 1.0, b = dot( p, p ) * 0.35, c = dot( p, p ) * 0.1225 - 1.0, y = ( - b + sqrt( max( b * b - a * c, 0.0 ) ) ) / a;
	return vec3( p.x * ( y + 0.35 ), y, p.y * ( y + 0.35 ) );
}
void main() {
	vec3 d = normalize( vP - cameraPosition );
	if ( miroir > 0.5 ) d = normalize( d );
	vec3 c = vec3( 0.0 );
	if ( nuit < 0.999 ) {
		float t = temps / 90.0, a = fract( t ), b = fract( t + 0.5 );
		c = mix( lire( glisser( d, vec2( 0.10, 0.03 ) * ( a - 0.5 ) ) ), lire( glisser( d, vec2( 0.10, 0.03 ) * ( b - 0.5 ) ) ), abs( a * 2.0 - 1.0 ) ) * ( 1.0 - nuit ) * mix( 1.0, jour.g, 0.5 );
	}
	if ( nuit > 0.001 ) {
		vec3 s = cielDeNuit( d );
		float m = dot( d, versSoleil );
		s += vec3( 0.95, 0.97, 1.0 ) * ( smoothstep( 0.99984, 0.99990, m ) * 2.6 + pow( max( m, 0.0 ), 900.0 ) * 0.10 + pow( max( m, 0.0 ), 60.0 ) * 0.012 );
		c += s * nuit;
	}
	sortir( c, 5.0 );
}`;

// Un rai de soleil : la lumière traversée par chaque regard, de l'ouverture jusqu'au sol
const FAISCEAU = `
uniform mat3 vers;             // monde → faisceau (a, b : dans l'ouverture ; s : le long du soleil)
uniform vec3 centre, teinte, jour, lo, hi;
uniform vec4 genre;            // forme (0 rectangle, 1 arche, 2 rond), force, flou des bords
uniform float miroir, temps, expo, attention;
uniform vec3 photoC, photoN;   // la plus grande photo de la salle : le rayon passe devant sans la voiler
uniform vec4 photoD;
varying vec3 vP;
float n3( vec3 p ) {
	return sin( p.x * 1.7 + sin( p.y * 2.1 + temps * 0.05 ) ) * sin( p.y * 1.3 + p.z * 1.9 - temps * 0.07 ) * sin( p.z * 1.1 + sin( p.x * 1.4 ) );
}
void main() {
	vec3 o = cameraPosition, r = vP - cameraPosition;
	r /= length( r );
	vec3 a = ( lo - o ) / r, b = ( hi - o ) / r, m0 = min( a, b ), m1 = max( a, b );
	float t0 = max( max( m0.x, max( m0.y, m0.z ) ), 0.0 ), t1 = min( m1.x, min( m1.y, m1.z ) );
	vec3 p0 = vers * ( o - centre ), q = vers * r;
	vec3 lo2 = vec3( - 1.0, - 1.0, 0.0 ), hi2 = vec3( 1.0, 1.0, 40.0 );
	a = ( lo2 - p0 ) / q; b = ( hi2 - p0 ) / q; m0 = min( a, b ); m1 = max( a, b );
	t0 = max( t0, max( m0.x, max( m0.y, m0.z ) ) ); t1 = min( t1, min( m1.x, min( m1.y, m1.z ) ) );
	if ( t1 <= t0 ) discard;
	float somme = 0.0, h = fract( 52.98 * fract( dot( gl_FragCoord.xy, vec2( 0.0671, 0.00584 ) ) ) );
	const int N = ${telephone ? 7 : 11};
	for ( int i = 0; i < N; i ++ ) {
		float t = mix( t0, t1, ( float( i ) + h ) / float( N ) );
		vec3 p = o + r * t, l = p0 + q * t;
		float w = genre.z * ( 0.5 + l.z * 0.5 ), k;
		if ( genre.x > 1.5 ) k = smoothstep( 1.0, 1.0 - w, length( l.xy ) );
		else if ( genre.x > 0.5 ) {      // une arche : un rectangle surmonté d'un demi-rond
			vec2 e = vec2( l.x, max( l.y - 0.55, 0.0 ) / 0.45 );
			k = smoothstep( 1.0, 1.0 - w, length( e ) ) * smoothstep( - 1.0, - 1.0 + w * 0.6, l.y );
		} else k = smoothstep( 1.0, 1.0 - w, abs( l.x ) ) * smoothstep( 1.0, 1.0 - w, abs( l.y ) );
		k *= exp( - l.z * 0.075 );
		#ifdef DEBUT      // une poutre traverse le haut du rayon : il y est encore léger
			k *= 0.10 + 0.90 * smoothstep( 0.4, 3.0, l.z );
		#endif
		somme += k * ( 0.85 + 0.3 * n3( p ) );
	}
	float dense = somme / float( N ) * ( t1 - t0 );
	vec3 c = teinte * jour * genre.y * ( 1.0 - exp( - dense * 0.55 ) );
	vec3 v = photoC - o;
	float face = min( dot( r, photoN ), - 1e-4 );
	vec3 l = r * dot( v, photoN ) / face - v;
	c *= ( 1.0 - 0.78 * step( max( abs( dot( l, photoD.xyz ) ), abs( l.y * photoD.w ) ), 1.0 ) ) * ( 1.0 - 0.92 * attention );      // et il s'efface devant celle que l'on regarde
	c = miroir > 0.5 ? c : c * expo;
	if ( miroir < 0.5 ) c = c / ( 1.0 + max( c.r, max( c.g, c.b ) ) );
	gl_FragColor = vec4( c + ( h - 0.5 ) / 700.0, 0.0 );
}`;
const ADDITIF = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const POSE_SUR = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };

const LUNE = V3(0.017, 0.029, 0.060);
const ECHELLES = { chaux: 1.75, pierre: 1.25, chene: 0.72, toile: 0.30 };

// ---------- Chargement ----------
export class Musee {
  constructor(renderer) {
    this.renderer = renderer;
    this.scene = new THREE.Scene();
    this.scene.matrixWorldAutoUpdate = false;
    this.anisotropie = Math.min(renderer.capabilities.getMaxAnisotropy(), telephone ? 4 : 12);
    this.cibles = [];      // ce que l'on peut toucher
    this.sols = [];        // cachés quand on dessine leur reflet
    this.groupes = {};     // par salle
    this.cartes = {};      // la lumière de chaque salle
    this.faisceaux = [];
    this.salles = {};      // salle → promesse : bâtie
    this.nocturne = 0;
    this.surChangement = () => {};
    this.surSalle = () => {};
    this.calme = () => Promise.resolve();      // attend un moment sans mouvement (visite.js) : rien ne s'installe en pleine marche
  }

  // Le strict nécessaire pour ouvrir : la salle où l'on arrive et le cloître. Le reste vient ensuite, sans faire attendre.
  async charger(avance, depart) {
    const plan = this.plan = await (window.planGalerie ?? fetch('plan.json', { cache: 'no-cache' })).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    this.version = `?v=${plan.version}`;
    this.oeuvres = plan.oeuvres.map((o, index) => {
      const n = V3(...o.normale), c = V3(...o.centre);
      return { ...o, index, n, c, droite: HAUT.clone().cross(n), largeur: 0, mesh: null };
    });
    const d = plan.salles[depart] ? depart : 'porche', premieres = [...new Set([d, 'hall', ...(d === 'porche' ? ['porche'] : [])])];
    // les photos de la salle d'arrivée partent tout de suite, avec le reste
    for (const o of plan.oeuvres) if (premieres.includes(o.salle)) fetch(`${IMG}${o.photo}-${this.largeurDe(o, telephone ? 480 : 960)}.webp`).then(r => r.blob()).catch(() => {});
    const motifs = [...new Set(Object.values(plan.matieres).map(m => m.motif).filter(Boolean))];
    let fait = 0;
    const total = motifs.length + 3 + premieres.length * 3, pas = x => { avance.progres(++fait / total); return x; };
    this.pas = pas;
    this.motifs = {};
    this.polices = Promise.all(['600 40px "Cormorant Garamond"', '500 40px "Cormorant Garamond"', '500 40px Montserrat'].map(p => document.fonts.load(p))).catch(() => {});
    const communs = Promise.all([
      this.image(plan.apercus + this.version).then(t => { this.apercus = t; pas(); }),      // toutes les photos en petit : aucun cadre n'est jamais vide
      this.image(plan.ciel.fichier + this.version, { ciel: true }).then(t => { this.tCiel = t; pas(); }),
      this.image(plan.eau.masque + this.version, { motif: true }).then(t => { this.tEau = t; pas(); }),
      ...motifs.map(async m => { this.motifs[m] = pas(await this.image(`matieres/${m}.webp${this.version}`, { motif: true })); }),
    ]);
    this.communs = communs;
    await Promise.all(premieres.map(id => this.batir(id)));
    this.pas = null;
    this.toutes = new Promise(r => { this.finies = r; });      // quand chaque photo est arrivée
    this.luminer(0);
  }

  // Une image décodée hors du fil principal : la visite ne saccade pas pendant le chargement
  async image(url, { lumiere = false, motif = false, ciel = false } = {}) {
    const blob = await this.lire(url).then(r => r.blob());
    const options = { premultiplyAlpha: 'none' };
    if (lumiere || motif || ciel) options.colorSpaceConversion = 'none';
    let bitmap;
    try { bitmap = await createImageBitmap(blob, options); } catch { bitmap = await createImageBitmap(blob); }
    if (lumiere && telephone && bitmap.width > 1024) {
      const petit = await createImageBitmap(bitmap, { resizeWidth: 1024, resizeHeight: 1024, resizeQuality: 'high' }).catch(() => null);
      if (petit) { bitmap.close(); bitmap = petit; }
    }
    const t = new THREE.Texture(bitmap), plate = lumiere || ciel;
    t.flipY = false;
    t.colorSpace = motif ? THREE.NoColorSpace : THREE.SRGBColorSpace;
    t.minFilter = plate ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = !plate;
    if (motif || ciel) t.wrapS = THREE.RepeatWrapping;
    if (motif) t.wrapT = THREE.RepeatWrapping;
    if (!plate) t.anisotropy = this.anisotropie;
    t.onUpdate = () => { bitmap.close(); t.onUpdate = null; };      // une fois dans la carte graphique, plus besoin en mémoire
    t.needsUpdate = true;
    return t;
  }
  async lire(url) {      // le réseau d'un téléphone a des trous : on insiste un peu
    for (let essai = 0; ; essai++) {
      try {
        const reponse = await fetch(url);
        if (!reponse.ok) throw Object.assign(new Error(`${url} : ${reponse.status}`), { definitif: reponse.status < 500 });
        return reponse;
      } catch (e) {
        if (e.definitif || essai === 3) throw e;
        await new Promise(r => setTimeout(r, 500 * 2 ** essai));
      }
    }
  }

  // ---------- Bâtir une salle ----------
  batir(id) { return this.salles[id] ??= this.construire(id).catch(e => { delete this.salles[id]; throw e; }); }
  async construire(id) {
    const { plan, version } = this, l = plan.lumieres[id], pas = this.pas ?? (x => x);
    const [bin, jour, lampes] = await Promise.all([
      this.lire(plan.salles[id].geometrie + version).then(r => r.arrayBuffer()).then(pas),
      this.image(l.jour.legere + version, { lumiere: true }).then(pas), this.image(l.lampes.legere + version, { lumiere: true }).then(pas),
      this.communs, this.polices]);
    const s = plan.soleils[id];
    const c = this.cartes[id] = { tJour: { value: jour }, tLampes: { value: lampes }, K: { value: new THREE.Vector2(l.jour.K, l.lampes.K) }, cotes: { value: new THREE.Vector2(jour.image.width, lampes.image.width) },
      lampes: { value: 1 }, soleil: { value: s ? V4(...s.vers, l.jour.K * 0.22) : V4(0, 1, 0, 0) }, sources: { value: null } };
    const max = telephone ? 3 : 5;
    c.sources.value = Array.from({ length: max }, () => V4(0, 3, 0, 0));
    this.dosage(id);
    const g = new THREE.Group();
    g.name = id;
    const [x, y, z, grain] = plan.salles[id].boite, place = (mesh, k = 1) => { mesh.position.set(x, y, z); mesh.scale.setScalar(grain * k); return mesh; };
    this.murs(id, bin, g, place, max);
    this.ramure(id, bin, g, place);
    this.accrocher(id, g);
    this.details(id, g);
    this.textes(id, g);
    this.rais(id, g);
    if (id === 'hall') { this.dehors(g); this.vivants(g); }
    if (id === 'montagne') this.vue(g);
    g.traverse(o => { o.updateMatrix(); o.matrixAutoUpdate = false; });
    g.updateMatrixWorld(true);
    if (this.compiler) await this.compiler(g);
    await this.calme();
    this.groupes[id] = g;
    this.scene.add(g);
    this.surSalle(id);
    this.surChangement();
    return g;
  }

  // Murs, sols, voûtes ; puis les objets éclairés à leurs sommets
  murs(id, bin, g, place, max) {
    const { plan } = this, uniformes = this.cartes[id];
    for (const [liste, objet] of [[plan.maillages, false], [plan.objets, true]]) for (const m of liste) {
      if (m.salle !== id) continue;
      const geo = new THREE.BufferGeometry(), n = m.sommets, spec = plan.matieres[m.matiere];
      geo.setAttribute('position', new THREE.BufferAttribute(new Uint16Array(bin, m.position, n * 4), 4));      // des entiers : deux murs qui se touchent ont exactement le même bord
      geo.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(bin, m.normale, n * 4), 4, true));
      geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(bin, m.uv, n * 2), 2));
      if (objet) {
        geo.setAttribute('lumJour', new THREE.BufferAttribute(new Uint8Array(bin, m.jour, n * 4), 4, true));
        geo.setAttribute('lumLampes', new THREE.BufferAttribute(new Uint8Array(bin, m.lampes, n * 4), 4, true));
      } else geo.setAttribute('uv1', new THREE.BufferAttribute(new Uint16Array(bin, m.uv1, n * 2), 2, true));
      geo.setIndex(new THREE.BufferAttribute(new (m.grand ? Uint32Array : Uint16Array)(bin, m.index, m.indices), 1));
      const eau = m.matiere === 'eau';
      const defines = { SOURCES: max, TON: (spec.ton ?? 0.8).toFixed(2), VARIE: (spec.varie ?? 0.15).toFixed(2), RONDEUR: (spec.mortier ? 0.9 : 0.4).toFixed(2) };
      const uniforms = { ...commun, ...uniformes, albedo: { value: V3(...spec.albedo) } };
      if (objet) { defines.OBJET = ''; uniforms.K = { value: new THREE.Vector2(...m.K) }; }
      if (spec.motif) {
        defines.MOTIF = '';
        if (!telephone && !objet && spec.motif !== 'toile') defines.FIN = '';
        if (spec.motif === 'chene') defines.BOIS = '';
        else if (!spec.pose && spec.motif !== 'toile' && !objet) defines.DEUX = '';
        Object.assign(uniforms, { tMotif: { value: this.motifs[spec.motif] }, relief: { value: spec.relief }, echelle: { value: ECHELLES[spec.motif] } });
      }
      if (spec.pose) {
        Object.assign(defines, { POSE: '', LAMES: spec.motif === 'chene' ? 1 : 0 });
        if (spec.chevron) defines.CHEVRON = '';
        uniforms.pose = { value: V4(...spec.pose, spec.joint, spec.mortier ? 0.007 : 0.004) };
        if (spec.mortier) { defines.MORTIER = ''; uniforms.mortier = { value: V3(...spec.mortier) }; }
      }
      if (spec.poli && !objet) { defines.POLI = ''; Object.assign(uniforms, { poli: { value: spec.poli }, flou: { value: spec.flou } }); }
      if (spec.metal) defines.METAL = spec.metal.toFixed(2);
      if (id === 'hall' && !objet && ['chaux', 'chaux_voute', 'calcaire_arc'].includes(m.matiere)) { defines.CAUSTIQUE = ''; uniforms.tEau = { value: this.tEau }; }
      const mesh = place(new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: objet ? SOMMETS_OBJET : SOMMETS, fragmentShader: eau ? EAU : SURFACE, defines, uniforms })));
      mesh.name = `${id}__${m.matiere}`;
      mesh.userData = { salle: id, eau };
      if ((spec.poli || eau) && !objet) this.sols.push(mesh);
      if (!objet) this.cibles.push(mesh);
      g.add(mesh);
    }
  }

  ramure(id, bin, g, place) {
    for (const r of this.plan.ramures) {
      if (r.salle !== id) continue;
      const geo = new THREE.InstancedBufferGeometry(), n = r.nombre;
      geo.setAttribute('forme', new THREE.Float32BufferAttribute(telephone ? [0, 0, 0.45, 1, 1, 0, 0.45, -1] : [0, 0, 0.24, 0.80, 0.58, 0.88, 1, 0, 0.58, -0.88, 0.24, -0.80], 2));
      geo.setIndex(telephone ? [0, 3, 1, 1, 3, 2] : [0, 5, 1, 1, 5, 4, 1, 4, 2, 2, 4, 3]);
      geo.setAttribute('place', new THREE.InstancedBufferAttribute(new Uint16Array(bin, r.position, n * 4), 4, true));
      geo.setAttribute('axe', new THREE.InstancedBufferAttribute(new Int8Array(bin, r.axe, n * 4), 4, true));
      geo.setAttribute('cote', new THREE.InstancedBufferAttribute(new Int8Array(bin, r.cote, n * 4), 4, true));
      geo.setAttribute('lumJour', new THREE.InstancedBufferAttribute(new Uint8Array(bin, r.jour, n * 4), 4, true));
      geo.setAttribute('lumLampes', new THREE.InstancedBufferAttribute(new Uint8Array(bin, r.lampes, n * 4), 4, true));
      geo.instanceCount = telephone ? Math.round(n * 0.55) : n;
      const mesh = place(new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: FEUILLES_SOMMETS, fragmentShader: FEUILLES, side: THREE.DoubleSide,
        uniforms: { ...commun, ...this.cartes[id], K: { value: new THREE.Vector2(...r.K) }, ampleur: { value: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 1 } } })), 65535);
      mesh.frustumCulled = false;
      mesh.userData.feuilles = geo.instanceCount;
      if (id === 'hall') this.feuillage = mesh;
      g.add(mesh);
    }
  }

  // Photos : la vue légère d'abord, la nette quand on s'en approche (voir affiner)
  accrocher(id, g) {
    const { plan } = this, style = plan.cadres[id];
    if (!style) return;
    this.vide ??= Object.assign(new THREE.DataTexture(new Uint8Array([90, 88, 84, 255]), 1, 1), { needsUpdate: true });
    for (const o of this.oeuvres) {
      if (o.salle !== id) continue;
      const dx = o.w / 2 + o.marge, dy = o.h / 2 + o.marge, geo = this.rectangle(o.c, o.n, o.droite, dx, dy, style.epaisseur - 0.014);
      geo.setAttribute('uv1', new THREE.Float32BufferAttribute(o.uv1.flat(), 2));
      o.mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: SOMMETS, fragmentShader: OEUVRE, uniforms: {
        ...commun, ...this.cartes[id], tPhoto: { value: this.vide }, tApercu: { value: this.apercus }, part: { value: V4(...o.apercu) }, demi: { value: new THREE.Vector2(dx, dy) }, demiPhoto: { value: new THREE.Vector2(o.w / 2, o.h / 2) },
        passe: { value: V3(...plan.passe) }, voile: { value: 0 }, eclat: { value: 1 }, propre: { value: 0 } } }));
      o.mesh.userData = { oeuvre: o.index, salle: id };
      this.cibles.push(o.mesh);
      g.add(o.mesh);
    }
    // baguettes : un profil à arêtes adoucies, coupé en onglet, tous les cadres d'une salle en un seul objet
    const b = style.baguette, e = style.epaisseur, tas = new Tas();
    for (const o of this.oeuvres) if (o.salle === id) tas.cadre(o.c, o.n, o.droite, o.cadre[0] / 2, o.cadre[1] / 2, b, e, style.couleur, style.metal, o.jour, o.lampes);
    g.add(tas.mesh(this.cartes[id]));
  }
  rectangle(c, n, droite, dx, dy, recul) {
    const geo = new THREE.BufferGeometry(), pos = [], uv = [];
    for (const [a, b] of [[-dx, -dy], [dx, -dy], [dx, dy], [-dx, dy]]) { pos.push(...c.clone().addScaledVector(droite, a).addScaledVector(n, recul).add(V3(0, b, 0))); uv.push(a, b); }
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 1, 2, 3].flatMap(() => n.toArray()), 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.setIndex([0, 1, 2, 0, 2, 3]);
    return geo;
  }

  // Joint creux au pied des murs, vitres, lanternes
  details(id, g) {
    const { plan } = this, tas = new Tas();
    for (const j of plan.joints) if (j.salle === id) {
      const k = plan.matieres[j.fond].albedo;
      tas.quad(...j.quad.map(p => V3(...p)), j.jour.map(v => v * 0.17), j.lampes.map(v => v * 0.17), k, 0, null);
    }
    if (tas.pos.length) g.add(tas.mesh(this.cartes[id]));
    const vitres = plan.lueurs.filter(v => v.salle === id);
    if (vitres.length) {
      const pos = [], lum = [];
      for (const v of vitres) {
        const ys = v.points.map(p => p[1]), y0 = Math.min(...ys), dy = Math.max(...ys) - y0 || 1, c = p => v.bas.map((b, i) => melange(b, v.haut[i], (p[1] - y0) / dy));
        for (let i = 1; i < v.points.length - 1; i++) for (const p of [v.points[0], v.points[i], v.points[i + 1]]) { pos.push(...p); lum.push(...c(p)); }
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      geo.setAttribute('lueur', new THREE.Float32BufferAttribute(lum, 3));
      g.add(new THREE.Mesh(geo, new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...commun, tCiel: { value: this.tCiel }, cadre: { value: this.cadreCiel() } },
        vertexShader: 'attribute vec3 lueur; varying vec3 vL, vP; void main() { vL = lueur; vP = position; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }',
        fragmentShader: `${SORTIE} ${ETOILES} ${CIEL_DE_JOUR} varying vec3 vL, vP;
          void main() { vec3 d = normalize( vP - cameraPosition );      // derrière la vitre, un vrai morceau de ciel, ébloui comme on le voit d'une pièce sombre
            vec3 c = mix( vL, lire( normalize( vec3( d.x, abs( d.y ) * 0.92 + 0.08, d.z ) ) ) * 3.2 / expo, miroir > 0.5 ? 0.0 : 0.86 ) * jour * ( 1.0 - 0.97 * nuit ); if ( nuit > 0.001 ) c += nuit * ( cielDeNuit( d ) * 2.2 + vec3( 0.001, 0.004, 0.014 ) ); sortir( c, vP.y ); }` })));
    }
    const lanternes = plan.lanternes.filter(v => v.salle === id);
    if (lanternes.length) {
      const geo = new THREE.CylinderGeometry(lanternes[0].rayon, lanternes[0].rayon, lanternes[0].haut, 20, 1, true), mesh = new THREE.InstancedMesh(geo, new THREE.ShaderMaterial({ uniforms: { ...commun, ...this.cartes[id] },
        vertexShader: 'varying vec3 vP, vN; varying float vH; void main() { vH = position.y; vec4 p = modelMatrix * instanceMatrix * vec4( position, 1.0 ); vP = p.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * p; }',
        fragmentShader: `${SORTIE} uniform float lampes; varying vec3 vP, vN; varying float vH;
          void main() { float f = abs( dot( normalize( vN ), normalize( cameraPosition - vP ) ) ); float c = exp( - vH * vH * 70.0 ); sortir( vec3( 1.0, 0.60, 0.27 ) * ( 0.35 + 1.5 * f * f * c + 0.5 * c ) * ( 0.5 + 4.2 * lampes ), vP.y ); }` }), lanternes.length);
      const m = new THREE.Matrix4();
      lanternes.forEach((v, i) => mesh.setMatrixAt(i, m.makeTranslation(v.centre[0], v.centre[1] + v.haut / 2, v.centre[2])));
      mesh.frustumCulled = false;
      g.add(mesh);
    }
  }

  // Ce qui est écrit sur les murs : le nom des salles (un clic y mène), et le cartel sous chaque photo
  textes(id, g) {
    const sombre = this.plan.salles[id].sombre && id !== 'porche', serif = (p, g = 500) => `${g} ${p}px "Cormorant Garamond", Georgia, serif`;
    for (const t of this.plan.textes) if (t.salle === id) {
      const c = document.createElement('canvas'), x = c.getContext('2d'), lignes = t.texte.split('\n'), px = lignes.length > 1 ? 76 : 128;
      x.font = serif(px);
      c.width = Math.ceil(Math.max(...lignes.map(l => x.measureText(l).width))) + 24; c.height = Math.ceil(px * 1.4 * lignes.length);
      x.font = serif(px); x.textBaseline = 'middle'; x.textAlign = 'center'; x.fillStyle = '#fff';
      lignes.forEach((l, i) => x.fillText(l, c.width / 2, px * 1.4 * (i + 0.5)));
      const h = t.corps * 1.35 * c.height / px, mesh = this.ecriteau(c, V3(...t.centre), V3(...t.normale), h * c.width / c.height, h, id, sombre ? [0.72, 0.60, 0.44] : t.encre);
      mesh.userData = { vers: t.cible, salle: id };
      if (t.cible) this.cibles.push(mesh);
      g.add(mesh);
    }
    const oeuvres = this.oeuvres.filter(o => o.salle === id && (o.cartel.titre || o.cartel.lieu));
    if (!oeuvres.length) return;
    const L = 512, H = 128, cols = 2, c = document.createElement('canvas'), x = c.getContext('2d');
    c.width = L * cols; c.height = H * Math.ceil(oeuvres.length / cols);
    x.fillStyle = '#fff'; x.textBaseline = 'alphabetic';
    const pos = [], uv = [], idx = [];
    oeuvres.forEach((o, i) => {
      const X = i % cols * L, Y = Math.floor(i / cols) * H, sous = [o.cartel.lieu, o.cartel.date].filter(Boolean).join(', ');
      x.font = serif(54, 600); x.fillText(o.cartel.titre ?? '', X + 6, Y + 52, L - 12);
      if (sous) { x.font = '500 25px Montserrat, sans-serif'; x.fillText(sous, X + 7, Y + 94, L - 14); }
      const w = 0.40, h = w * H / L, b = pos.length / 3, gauche = o.c.clone().addScaledVector(o.droite, -o.cadre[0] / 2).addScaledVector(o.n, 0.004).setY(o.c.y - o.cadre[1] / 2 - 0.045 - h);
      for (const [a, k] of [[0, 0], [w, 0], [w, h], [0, h]]) { pos.push(...gauche.clone().addScaledVector(o.droite, a).add(V3(0, k, 0))); uv.push((X + a / w * L) / c.width, 1 - (Y + H - k / h * H) / c.height); }
      idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.setIndex(idx);
    g.add(new THREE.Mesh(geo, this.encrer(c, sombre ? [0.62, 0.52, 0.38] : [0.035, 0.032, 0.030], id)));
  }
  // à l'encre noire, le texte assombrit le mur, quelle que soit la lumière à cet endroit ; sur un mur sombre, il est clair
  encrer(canvas, encre, id) {
    const map = new THREE.CanvasTexture(canvas), noire = encre[0] < 0.2;
    map.anisotropy = this.anisotropie;
    return new THREE.ShaderMaterial({ ...POSE_SUR, ...(noire ? { blendSrc: THREE.ZeroFactor, blendDst: THREE.SrcColorFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor } : {}), uniforms: { ...commun, ...this.cartes[id], map: { value: map }, encre: { value: V3(...encre) }, niveau: { value: new THREE.Vector2(this.plan.lumieres[id].jour.mediane, this.plan.lumieres[id].lampes.mediane) } },
      vertexShader: SIMPLE, fragmentShader: `${SORTIE} uniform sampler2D map; uniform vec3 encre; uniform vec2 niveau; uniform float lampes; varying vec2 vU; varying vec3 vP;
        void main() { float a = texture2D( map, vU ).a; a *= 1.0 - attention * step( distance( vP, foyer.xyz ), foyer.w + 0.24 ); if ( a < 0.01 || miroir > 0.5 ) discard; ${noire ? 'gl_FragColor = vec4( mix( vec3( 1.0 ), vec3( 0.12, 0.11, 0.105 ), a ), 1.0 );' : 'sortir( encre * ( niveau.x * dot( jour, LUMA ) + niveau.y * lampes + 0.02 ) * 1.3 * autour( vP ), vP.y ); gl_FragColor.a = a;'} }` });
  }
  ecriteau(canvas, centre, n, w, h, id, encre) {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), this.encrer(canvas, encre, id));
    mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(HAUT.clone().cross(n), HAUT, n));
    mesh.position.copy(centre);
    return mesh;
  }

  // Le ciel, au-dessus de la cour
  cadreCiel() {
    const { ciel, soleils } = this.plan, v = soleils.hall.vers;
    return V4(ciel.K / Math.PI, ciel.hauteur, (0.5 - ciel.colonne) * 2 * Math.PI - Math.atan2(-v[2], v[0]), 0);
  }
  dehors(g) {
    const v = this.plan.soleils.hall.vers;
    const mesh = this.ciel = new THREE.Mesh(new THREE.SphereGeometry(70, 32, 20), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false,
      uniforms: { ...commun, tCiel: { value: this.tCiel }, cadre: { value: this.cadreCiel() }, versSoleil: { value: V3(...v) } }, vertexShader: SIMPLE, fragmentShader: CIEL }));
    mesh.renderOrder = 2;
    mesh.frustumCulled = false;
    g.add(mesh);
  }

  // Le jour, des martinets tournent au-dessus de la cour ; la nuit, des bougies flottent sur le bassin
  vivants(g) {
    const { eau } = this.plan, N = 7, oiseau = new THREE.InstancedBufferGeometry();
    oiseau.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0.09, 0, 0, -0.11, 0.24, 0, -0.10, -0.24, 0, -0.10, 0, 0, -0.03], 3));
    oiseau.setIndex([0, 2, 4, 0, 4, 3, 4, 1, 0]);
    oiseau.setAttribute('graine', new THREE.InstancedBufferAttribute(new Float32Array(Array.from({ length: N * 4 }, () => Math.random())), 4));
    oiseau.instanceCount = N;
    const vol = new THREE.Mesh(oiseau, new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...commun }, vertexShader: `attribute vec4 graine; uniform float temps, nuit; varying float vA;
      vec3 chemin( float t ) { float r = 9.0 + 9.0 * graine.y; return vec3( cos( t ) * r + sin( t * 2.3 + graine.z * 6.0 ) * 4.0, 13.0 + graine.w * 9.0 + sin( t * 1.7 + graine.x * 9.0 ) * 2.2, sin( t ) * r * 0.8 + cos( t * 1.9 ) * 3.0 ); }
      void main() {
        float t = temps * ( 0.30 + 0.14 * graine.x ) * ( graine.z > 0.5 ? 1.0 : - 1.0 ) + graine.y * 40.0;
        vec3 c = chemin( t ), f = normalize( chemin( t + ( graine.z > 0.5 ? 0.04 : - 0.04 ) ) - c ), d = normalize( cross( f, vec3( 0.0, 1.0, 0.0 ) ) + vec3( 0.0, 0.35 * sin( t * 3.0 ), 0.0 ) );
        float bat = sin( temps * ( 17.0 + graine.w * 5.0 ) + graine.x * 30.0 ) * smoothstep( - 0.2, 0.5, sin( temps * 0.9 + graine.y * 20.0 ) );
        vec3 p = c + ( d * position.x + f * position.z + vec3( 0.0, abs( position.x ) * bat * 0.8, 0.0 ) ) * 1.25 * ( 1.0 - step( 0.5, nuit ) );
        gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );
      }`, fragmentShader: `${SORTIE} void main() { sortir( vec3( 0.035, 0.032, 0.030 ), 5.0 ); }` }));
    vol.frustumCulled = false;
    vol.renderOrder = 3;
    const M = telephone ? 9 : 15, coupe = new THREE.InstancedBufferGeometry().copy(new THREE.CylinderGeometry(0.058, 0.046, 0.085, 14, 3, true)), place = [];
    for (let i = 0; place.length < M * 4 && i < 400; i++) {      // ni sur les dalles, ni sous l'arbre
      const x = (Math.random() * 2 - 1) * (eau.demi - 0.5), z = (Math.random() * 2 - 1) * (eau.demi - 0.5);
      if (Math.abs(x) < 0.85 || Math.hypot(x - eau.arbre[0], z - eau.arbre[1]) < 1.1) continue;
      if (place.some((v, k) => k % 4 === 0 && Math.hypot(v - x, place[k + 1] - z) < 0.7)) continue;
      place.push(x, z, Math.random(), 0.8 + Math.random() * 0.5);
    }
    coupe.setAttribute('ici', new THREE.InstancedBufferAttribute(new Float32Array(place), 4));
    coupe.instanceCount = place.length / 4;
    const bougies = new THREE.Mesh(coupe, new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...commun }, vertexShader: `attribute vec4 ici; uniform float temps, nuit; varying float vH, vF; varying vec3 vP;
      void main() {
        float w = ici.z * 60.0;
        vec3 p = position * ici.w * smoothstep( 0.15, 0.7, nuit );
        vec2 e = vec2( sin( temps * 0.09 + w ), cos( temps * 0.075 + w * 1.7 ) ) * 0.16;
        p += vec3( ici.x + e.x, ${(eau.y + 0.036).toFixed(3)} + 0.004 * sin( temps * 1.3 + w ), ici.y + e.y );
        vH = position.y / 0.085 + 0.5; vP = p;
        vF = 0.86 + 0.09 * sin( temps * 9.0 + w ) * sin( temps * 5.3 + w * 2.0 ) + 0.05 * sin( temps * 23.0 + w );
        gl_Position = projectionMatrix * viewMatrix * vec4( p, 1.0 );
      }`, fragmentShader: `${SORTIE} varying float vH, vF; varying vec3 vP; void main() { sortir( vec3( 1.0, 0.50, 0.17 ) * ( 0.35 + 2.6 * exp( - pow( vH - 0.32, 2.0 ) * 9.0 ) ) * vF * 1.5, max( vP.y, 0.0 ) ); }` }));
    bougies.frustumCulled = false;
    g.add(vol, bougies);
  }

  // Le paysage derrière la grande baie : une photo de la série Montagne, une brume qui passe
  vue(g) {
    const v = this.plan.matieres.vue;
    const mat = new THREE.ShaderMaterial({ uniforms: { ...commun, tPhoto: { value: this.apercus }, part: { value: V4(...v.apercu) }, arc: { value: V4(...v.centre, v.rayon, v.arc) }, bornes: { value: new THREE.Vector2(...v.y) } },
      vertexShader: SIMPLE, fragmentShader: `${SORTIE} ${ETOILES} uniform sampler2D tPhoto; uniform vec4 arc, part; uniform vec2 bornes; varying vec3 vP;
        float brume( vec2 p ) { float s = 0.0, a = 0.5; for ( int i = 0; i < 4; i ++ ) { s += a * ( 0.5 + 0.5 * sin( p.x + 1.7 * sin( p.y * 1.3 + float( i ) * 2.1 ) ) * cos( p.y * 1.1 + 1.3 * sin( p.x * 0.7 ) ) ); p = p * 1.95 + 4.1; a *= 0.5; } return s; }
        void main() {
          // où ce regard rencontre le paysage : un grand arc de cercle, pour que la vue glisse derrière la vitre
          vec3 d = vP - cameraPosition;
          vec2 o = cameraPosition.xz - arc.xy;
          float a = dot( d.xz, d.xz ), b = dot( o, d.xz ), t = ( - b + sqrt( max( b * b - a * ( dot( o, o ) - arc.z * arc.z ), 0.0 ) ) ) / a;
          vec3 p = cameraPosition + d * t;
          vec2 uv = vec2( atan( p.x - arc.x, arc.y - p.z ) / arc.w + 0.5, 1.0 - ( p.y - bornes.x ) / ( bornes.y - bornes.x ) );
          vec3 c = texture2D( tPhoto, part.xy + clamp( uv, 0.0, 1.0 ) * part.zw ).rgb;
          c = pow( c, vec3( 1.12 ) ) * 1.55;
          float ciel = smoothstep( 0.45, 0.85, dot( c, LUMA ) ) * smoothstep( 0.52, 0.34, uv.y );
          float h = smoothstep( 0.42, 0.62, uv.y ) * smoothstep( 1.0, 0.72, uv.y );      // elle dort au fond des vallées
          float m = brume( vec2( uv.x * 9.0 - temps * 0.012, uv.y * 13.0 + temps * 0.004 ) );
          c = mix( c, vec3( 0.88, 0.92, 0.97 ) * 1.15, h * smoothstep( 0.45, 0.85, m ) * 0.42 );
          vec3 n = mix( c * vec3( 0.009, 0.015, 0.031 ) + vec3( 0.0010, 0.0018, 0.0048 ), cielDeNuit( normalize( d ) ) * 1.6 + vec3( 0.003, 0.005, 0.013 ), ciel );
          sortir( mix( c * mix( vec3( 1.0 ), jour, 0.35 ), n, nuit ) * 1.25, vP.y );
        }` });
    const mesh = this.paysage = new THREE.Mesh(new THREE.PlaneGeometry(v.x[1] - v.x[0] + 2, v.fenetre[1] - v.fenetre[0] + 2), mat);      // plus grand que la baie : on n'en voit jamais le bord
    mesh.position.set((v.x[0] + v.x[1]) / 2, (v.fenetre[0] + v.fenetre[1]) / 2, v.z);
    mesh.renderOrder = 3;
    g.add(mesh);
    const largeur = v.tailles.find(t => t >= (telephone ? 1200 : 2400)) ?? v.tailles.at(-1);
    this.image(`${IMG}${v.photo}-${largeur}.webp`).then(t => { mat.uniforms.tPhoto.value = t; mat.uniforms.part.value.set(0, 0, 1, 1); this.surChangement(); }).catch(() => {});
  }

  // Les rais de soleil et leur poussière
  rais(id, g) {
    const { plan } = this;
    for (const f of plan.faisceaux) {
      if (f.salle !== id) continue;
      const d = V3(...plan.soleils[f.soleil].vers).negate(), u = V3(...f.u), v = V3(...f.v), c = V3(...f.centre), zones = plan.salles[id].zones.flat();
      const lo = V3(Math.min(...zones.map(p => p[0])), 0.004, Math.min(...zones.map(p => p[1]))), hi = V3(Math.max(...zones.map(p => p[0])), 30, Math.max(...zones.map(p => p[1])));
      const long = (c.y + 1) / -d.y, m = new THREE.Matrix3().set(u.x, v.x, d.x, u.y, v.y, d.y, u.z, v.z, d.z).invert();
      const coin = (a, b, s) => c.clone().addScaledVector(u, a).addScaledVector(v, b).addScaledVector(d, s), P = [];
      for (const s of [0, long]) for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) P.push(coin(a, b, s));
      const milieu = P.reduce((a, p) => a.addScaledVector(p, 1 / 8), V3(0, 0, 0)), geo = new THREE.BufferGeometry(), idx = [];
      for (const q of [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]) {
        const n = P[q[1]].clone().sub(P[q[0]]).cross(P[q[2]].clone().sub(P[q[0]]));
        if (n.dot(P[q[0]].clone().sub(milieu)) < 0) q.reverse();
        idx.push(q[0], q[1], q[2], q[0], q[2], q[3]);
      }
      geo.setAttribute('position', new THREE.Float32BufferAttribute(P.flatMap(p => p.toArray()), 3));
      geo.setIndex(idx);
      const grande = this.oeuvres.filter(o => o.salle === id).sort((a, b) => b.w * b.h - a.w * a.h)[0];
      const uniforms = { ...commun, vers: { value: m }, centre: { value: c }, lo: { value: lo }, hi: { value: hi }, teinte: { value: V3(...f.teinte) },
        photoC: { value: grande?.c ?? V3(0, -99, 0) }, photoN: { value: grande?.n ?? V3(0, 1, 0) }, photoD: { value: grande ? V4(...grande.droite.clone().multiplyScalar(2 / grande.w).toArray(), 2 / grande.h) : V4(1, 0, 0, 1) },
        genre: { value: V4({ rect: 0, arche: 1, rond: 2 }[f.forme], f.force, f.flou ?? 0.3, 0) } };
      const mat = side => new THREE.ShaderMaterial({ ...ADDITIF, uniforms, side, depthTest: side === THREE.FrontSide, defines: id === 'garde' ? { DEBUT: '' } : {}, vertexShader: 'varying vec3 vP; void main() { vP = position; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }', fragmentShader: FAISCEAU });
      const mesh = new THREE.Mesh(geo, mat(THREE.FrontSide));
      mesh.renderOrder = 5;
      mesh.frustumCulled = false;
      g.add(mesh);
      this.faisceaux.push({ mesh, dehors: mesh.material, dedans: mat(THREE.BackSide), m, c, salle: id });
      if (!f.poussiere) continue;
      const N = Math.round(f.poussiere * (telephone ? 0.5 : 1)), pos = new Float32Array(N * 3), graine = new Float32Array(N);
      for (let i = 0; i < N; i++) { const a = Math.random() * 2 - 1, b = Math.random() * 2 - 1, p = coin(a * 0.94, b * 0.94, Math.random() * long * 0.92); pos.set([p.x, Math.max(p.y, 0.05), p.z], i * 3); graine[i] = Math.random(); }
      const pg = new THREE.BufferGeometry();
      pg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      pg.setAttribute('graine', new THREE.BufferAttribute(graine, 1));
      const points = new THREE.Points(pg, new THREE.ShaderMaterial({ ...ADDITIF, uniforms,
        vertexShader: `attribute float graine; uniform float temps; uniform mat3 vers; uniform vec3 centre; uniform vec4 genre; varying float vA;
          void main() {
            vec3 p = position; float w = graine * 40.0;
            p += vec3( sin( temps * 0.11 + w ), sin( temps * 0.07 + w * 1.7 ), cos( temps * 0.09 + w * 0.6 ) ) * 0.22;
            vec3 l = vers * ( p - centre );
            float bord = genre.x > 1.5 ? smoothstep( 1.0, 0.85, length( l.xy ) ) : smoothstep( 1.0, 0.85, max( abs( l.x ), abs( l.y ) ) );
            vec4 q = viewMatrix * vec4( p, 1.0 );
            gl_Position = projectionMatrix * q;
            gl_PointSize = clamp( ( 5.0 + 9.0 * graine * graine ) / - q.z, 1.4, 7.0 );
            vA = ( 0.10 + 0.5 * graine * graine ) * ( 0.55 + 0.45 * sin( temps * 0.8 + w * 3.0 ) ) * smoothstep( 0.3, 1.2, - q.z ) * bord;
          }`,
        fragmentShader: 'uniform float miroir, expo, attention; uniform vec3 jour, teinte; varying float vA; void main() { if ( miroir > 0.5 ) discard; vec2 q = gl_PointCoord - 0.5; vec3 c = teinte * jour * vA * ( 1.0 - 0.8 * attention ) * smoothstep( 0.5, 0.05, length( q ) ) * expo; gl_FragColor = vec4( c / ( 1.0 + c.r ), 0.0 ); }' }));
      points.renderOrder = 6;
      points.frustumCulled = false;
      g.add(points);
    }
  }
  // quand on entre dans un rai, on n'en voit plus que le fond
  placerRais(oeil) {
    for (const f of this.faisceaux) {
      const p = oeil.clone().sub(f.c).applyMatrix3(f.m), dedans = Math.abs(p.x) < 1.08 && Math.abs(p.y) < 1.08 && p.z > -0.1;
      f.mesh.material = dedans ? f.dedans : f.dehors;
    }
  }

  // Le tirage « chez vous » : le papier choisi (largeur, hauteur en cm), à sa vraie taille et dans son cadre, au-dessus du
  // canapé (achat.js). Il est au mur tout de suite, avec l'aperçu de la photo ; la photo nette le remplace en arrivant
  async tirer(o, papier, finition) {
    await this.batir('salon');
    const meme = o.photo === this.tiree?.photo, image = meme ? this.tiree.image : { tPhoto: { value: this.vide }, voile: { value: 0 } };
    const { tirage } = this.plan, n = V3(...tirage.normale), droite = HAUT.clone().cross(n), style = { noir: [0.014, 0.012, 0.010], chene: [0.36, 0.215, 0.11], blanc: [3.4, 3.35, 3.22] }[finition];      // blanc : plus clair que le mur, même à l'ombre
    const [dx, dy] = papier.map(v => v / 200), [W, H] = this.imprimee(o, papier).map(v => v / 200), b = style ? 0.018 : 0, e = style ? 0.034 : 0.012;
    const c = V3(tirage.centre[0], Math.max(1.46, tirage.bas + dy + b), tirage.centre[2]);
    const g = new THREE.Group(), carte = this.cartes.salon, [u0, v0, ux, uy, vx, vy] = tirage.carte;
    const geo = this.rectangle(c, n, droite, dx, dy, style ? e - 0.012 : e), uv1 = [];
    for (const [a, k] of [[-dx, -dy], [dx, -dy], [dx, dy], [-dx, dy]]) { const y = c.y + k - tirage.centre[1]; uv1.push(u0 + ux * a + vx * y, v0 + uy * a + vy * y); }
    geo.setAttribute('uv1', new THREE.Float32BufferAttribute(uv1, 2));
    const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: SOMMETS, fragmentShader: OEUVRE, uniforms: { ...commun, ...carte, tPhoto: image.tPhoto, tApercu: { value: this.apercus }, part: { value: V4(...o.apercu) },
      demi: { value: new THREE.Vector2(dx + (style ? 0 : 1), dy + (style ? 0 : 1)) }, demiPhoto: { value: new THREE.Vector2(W, H) }, passe: { value: V3(0.875, 0.86, 0.825) }, voile: image.voile, eclat: { value: 1 }, propre: { value: 1 }, papier: { value: 1 }, nu: { value: style ? 0 : 1 } } }));
    mesh.userData = { tirage: true, salle: 'salon' };
    // son ombre sur le mur
    const marges = 0.16, X = dx + b, Y = dy + b, ombre = new THREE.Mesh(this.rectangle(c.clone().setY(c.y - 0.02), n, droite, X + marges, Y + marges, 0.003), new THREE.ShaderMaterial({ ...POSE_SUR, uniforms: { ...commun, demi: { value: new THREE.Vector2(X, Y) } }, vertexShader: SIMPLE,
      fragmentShader: `${SORTIE} uniform vec2 demi; varying vec2 vU; varying vec3 vP; void main() { if ( miroir > 0.5 ) discard; vec2 d = abs( vU ) - demi + 0.02; float r = length( max( d, 0.0 ) ); float a = 1.0 - smoothstep( 0.0, 0.13, r ); gl_FragColor = vec4( 0.0, 0.0, 0.0, a * a * 0.5 ); }` }));
    ombre.renderOrder = 3;
    g.add(ombre, mesh);
    const tas = new Tas(), blanc = [0.7, 0.69, 0.66];
    if (style) tas.cadre(c, n, droite, X, Y, b, e, style, 0, tirage.jour, tirage.lampes);
    else tas.cadre(c, n, droite, X, Y, 0.0005, e - 0.0002, blanc, 0, tirage.jour, tirage.lampes, 0.0002);      // le chant du tirage, à peine derrière sa face : au même endroit, ils se disputeraient le bord
    g.add(tas.mesh(carte));
    g.traverse(q => { q.updateMatrix(); q.matrixAutoUpdate = false; });
    g.updateMatrixWorld(true);
    if (this.tiree) { this.tiree.g.removeFromParent(); this.tiree.g.traverse(q => { q.geometry?.dispose(); q.material?.dispose(); }); this.cibles.splice(this.cibles.indexOf(this.tiree.mesh), 1); if (!meme && this.tiree.image.tPhoto.value !== this.vide) this.tiree.image.tPhoto.value.dispose(); }
    // les coins du papier (haut gauche, haut droit, bas droit), pour en écrire les cotes
    const coins = [[-1, 1], [1, 1], [1, -1]].map(([a, k]) => c.clone().addScaledVector(droite, a * dx).addScaledVector(HAUT, k * dy).addScaledVector(n, e));
    this.tiree = { g, mesh, image, photo: o.photo, papier, coins, cadre: b, epaisseur: e, c, n };      // cadre : la baguette, autour du papier ; coins et épaisseur : de sa face avant au mur ; c, n : son centre, et vers où il regarde
    this.cibles.push(mesh);
    this.groupes.salon.add(g);
    this.surChangement();
    if (!meme) image.nette = this.developper(o, image).catch(() => {});      // sans réseau, l'aperçu reste
  }
  // une première photo nette, vite ; puis une plus grande, pour quand on s'approche
  async developper(o, image) {
    const charger = async voulue => {
      const t = await this.image(`${IMG}${o.photo}-${this.largeurDe(o, voulue)}.webp`), avant = image.tPhoto.value;
      if (this.tiree.image !== image) return t.image.close?.();      // une autre photo est au mur
      this.renderer.initTexture(t);
      image.tPhoto.value = t;
      if (avant === this.vide) this.apparaitre(image.voile); else avant.dispose();
      this.surChangement();
    };
    await charger(telephone ? 480 : 960);
    charger(telephone ? 960 : 1600).catch(() => {});
  }

  // La photo sur son papier (largeur, hauteur en cm) : entière, avec des bords blancs. Les plus étroits font un dixième du
  // petit côté, 5 cm au plus. Un cadre fait la taille du papier, et son passe-partout recouvre les bords blancs.
  imprimee(o, [w, h]) {
    const bord = Math.min(5, Math.min(w, h) / 10), W = Math.min(w - 2 * bord, (h - 2 * bord) * o.w / o.h);
    return [W, W * o.h / o.w];
  }

  // ---------- Jour et nuit ----------
  // t : 0 le jour, 1 la nuit ; nuage : ce que laisse passer le ciel à cet instant
  luminer(t, nuage = 1) {
    this.nocturne = t;
    const k = t * t * (3 - 2 * t), a = commun.jour.value;
    a.set(1, 1, 1).multiplyScalar(nuage);
    a.set(melange(a.x, LUNE.x, k), melange(a.y, LUNE.y, k), melange(a.z, LUNE.z, k));
    if (t > 0 && t < 1) a.multiply(V3(1, 1 - 0.30 * Math.sin(k * Math.PI), 1 - 0.55 * Math.sin(k * Math.PI)));      // entre les deux, le couchant
    commun.nuit.value = k;
    for (const id in this.cartes) this.dosage(id);
  }
  dosage(id) {
    const c = this.cartes[id], k = commun.nuit.value, [j, n] = this.plan.salles[id].lampes ?? [1, 1.1];
    c.lampes.value = melange(j, n, k);
    const sources = this.plan.sources[id].map(([x, y, z, wj, wn]) => [x, y, z, wj * (1 - k) * 1 + wj * k * 0.05 + wn * c.lampes.value]).sort((a, b) => b[3] - a[3]);
    c.sources.value.forEach((v, i) => sources[i] ? v.set(...sources[i]) : v.set(0, 3, 0, 0));
  }

  // ---------- Netteté : on ne charge que ce que l'on regarde ----------
  // La lumière complète de la salle où l'on est ; les autres gardent la leur en petit
  async preciser(id) {
    if (telephone && id !== 'hall') return;
    await Promise.race([this.toutes, new Promise(r => setTimeout(r, 6000))]);      // les photos passent d'abord
    const c = this.cartes[id], l = this.plan.lumieres[id];
    if (!c || c.complete) return;
    c.complete = true;
    try {
      const fines = await Promise.all([['tJour', l.jour, 0], ['tLampes', l.lampes, 1]].filter(([, f]) => f.fichier !== f.legere).map(async ([nom, f, i]) => { const t = await this.image(f.fichier + this.version, { lumiere: true }); return [nom, t, i, t.image.width]; }));      // sa taille se lit avant l'envoi à la carte graphique : après, l'image est vide
      for (const [nom, t, i, cote] of fines) {
        await this.calme();
        this.renderer.initTexture(t);
        const avant = c[nom].value;
        c[nom].value = t;
        c.cotes.value.setComponent(i, cote);
        avant.dispose();
        this.surChangement();
      }
    } catch { c.complete = false; /* la carte légère reste en place */ }
  }
  largeurDe(o, voulue) { return o.tailles.find(t => t >= voulue) ?? o.tailles.at(-1); }
  async montrer(o, voulue, alleger = false) {
    const largeur = this.largeurDe(o, voulue);
    if (alleger ? largeur >= (o.demandee ?? 0) : largeur <= (o.demandee ?? 0)) return;
    o.demandee = largeur;
    try {
      const [t] = await Promise.all([this.image(`${IMG}${o.photo}-${largeur}.webp`), o.mesh ? null : this.batir(o.salle)]), u = o.mesh.material.uniforms;
      if (o.largeur) await this.calme();
      if (largeur !== o.demandee && o.largeur) return t.image.close?.();      // entre-temps, on a voulu autre chose
      this.renderer.initTexture(t);
      const avant = u.tPhoto.value, premiere = !o.largeur;
      u.tPhoto.value = t;
      if (premiere) this.apparaitre(u.voile); else { avant.image?.close?.(); avant.dispose(); }
      o.largeur = largeur;
      this.surChangement();
    } catch { if (o.demandee === largeur) o.demandee = o.largeur; }
  }
  apparaitre(voile) {
    const debut = performance.now(), pas = t => {
      voile.value = Math.min(1, Math.max(0, (t - debut) / 450));
      this.surChangement();
      if (voile.value < 1) requestAnimationFrame(pas);
    };
    requestAnimationFrame(pas);
  }
  // La salle où l'on est d'abord, puis les autres de la plus proche à la plus lointaine, plusieurs à la fois
  async affiner(salle) {
    const tour = this.tour = (this.tour ?? 0) + 1;
    const ici = this.oeuvres.filter(o => o.salle === salle), pres = salle === 'porche' ? this.oeuvres.filter(o => o.salle === 'hall') : ici;
    await Promise.all(pres.map(o => this.montrer(o, telephone ? 480 : 960)));
    const milieu = pres.length ? pres.reduce((m, o) => m.addScaledVector(o.c, 1 / pres.length), V3(0, 0, 0)) : V3(0, 0, 12);
    const suite = this.oeuvres.filter(o => !o.demandee).sort((a, b) => a.c.distanceTo(milieu) - b.c.distanceTo(milieu));
    await Promise.all([1, 2, 3, 4, 5].map(async () => { while (suite.length && tour === this.tour) await this.montrer(suite.shift(), 480); }));
    if (tour !== this.tour) return;
    this.finies();
    // les salles quittées rendent leur mémoire : une vue légère suffit pour les voir par une porte
    for (const o of this.oeuvres) { if (tour !== this.tour) return; if (!pres.includes(o) && o.demandee > this.largeurDe(o, 480)) await this.montrer(o, 480, true); }
  }
}

// Des quadrilatères accumulés, chacun avec sa lumière et sa couleur
export class Tas {
  pos = []; nor = []; lum = []; lam = []; col = []; met = [];
  quad(a, b, c, d, lum, lam, col, metal, centre) {
    const n = b.clone().sub(a).cross(c.clone().sub(a));
    if (n.lengthSq() < 1e-14) return;
    n.normalize();
    if (centre && n.dot(a.clone().add(b).add(c).add(d).multiplyScalar(0.25).sub(centre)) < 0) n.negate();
    for (const p of [a, b, c, a, c, d]) {
      this.pos.push(p.x, p.y, p.z); this.nor.push(n.x, n.y, n.z); this.lum.push(...lum); this.lam.push(...lam); this.col.push(...col); this.met.push(metal);
    }
  }
  // Une baguette tout autour d'une image : c, centre ; X, Y, demi-tailles dehors
  cadre(c, n, droite, X, Y, b, e, couleur, metal, jour, lampes, r = 0.0025) {
    const profil = [[0, 0.001], [0, e - r], [r, e], [b - r, e], [b, e - r], [b, e - 0.015]], sombre = v => v.map(x => x * 0.25);      // le chant intérieur, à l'ombre
    const P = (x, y, z) => c.clone().addScaledVector(droite, x).addScaledVector(n, z).add(V3(0, y, 0));
    for (let k = 0; k < profil.length - 1; k++) {
      const [s0, z0] = profil[k], [s1, z1] = profil[k + 1], cache = k >= profil.length - 3;
      for (const [ox, oy] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
        const coin = (s, z, t) => oy ? P(t * oy * (X - s), oy * (Y - s), z) : P(ox * (X - s), -t * ox * (Y - s), z);
        this.quad(coin(s0, z0, 1), coin(s0, z0, -1), coin(s1, z1, -1), coin(s1, z1, 1), cache ? sombre(jour) : jour, cache ? sombre(lampes) : lampes, couleur, metal, c.clone().addScaledVector(n, e * 0.4));
      }
    }
  }
  mesh(carte) {
    const g = new THREE.BufferGeometry();
    for (const [nom, v, k] of [['position', this.pos, 3], ['normal', this.nor, 3], ['lumJour', this.lum, 3], ['lumLampes', this.lam, 3], ['teinte', this.col, 3], ['metal', this.met, 1]]) g.setAttribute(nom, new THREE.Float32BufferAttribute(v, k));
    return new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: CADRE_SOMMETS, fragmentShader: CADRE, uniforms: { ...commun, lampes: carte.lampes }, side: THREE.DoubleSide }));
  }
}
