// Le musée : chargement et matières. La lumière est calculée d'avance dans Blender (scripts/galerie.py) : la page n'a
// aucune lampe à gérer, ce qui la rend rapide même sur une petite carte graphique. Elle ajoute ce qui dépend du
// regard : le relief des murs et le grain des matières, les dalles et les lames du sol, leurs reflets, le rai de soleil.
import * as THREE from 'three';

const IMG = '../../images/optimized/';
export const telephone = matchMedia('(max-width: 800px), (pointer: coarse) and (max-height: 500px)').matches;
const lineaire = c => new THREE.Color().setRGB(c[0], c[1], c[2], THREE.LinearSRGBColorSpace);

// ---------- Shaders ----------
// Réglages partagés par toutes les matières (les mêmes objets : une seule écriture par image)
export const commun = {
  expo: { value: 1 },          // l'œil s'habitue à chaque salle
  miroir: { value: 0 },        // 1 : on dessine l'image reflétée par le sol
  tReflet: { value: null },
  mReflet: { value: new THREE.Matrix4() },
  tailleReflet: { value: new THREE.Vector2(1, 1) },
  reflets: { value: 1 },
  temps: { value: 0 },
  foyer: { value: new THREE.Vector4(0, 0, 0, 1) },      // la photo que l'on regarde (centre, rayon)…
  attention: { value: 0 },                              // … et de combien tout le reste s'assombrit
};

const SOMMETS = `
attribute vec2 uv1;
varying vec3 vP, vN;
varying vec2 vU, vL;
void main() {
	vec4 p = modelMatrix * vec4( position, 1.0 );
	vP = p.xyz; vN = normal; vU = uv; vL = uv1;
	gl_Position = projectionMatrix * viewMatrix * p;
}`;

// Couleurs de l'écran : courbe AgX (douce dans les hautes lumières, comme un film), un peu plus contrastée
const TONS = `
uniform float expo, miroir, attention;
uniform vec4 foyer;
float autour( vec3 p ) { return 1.0 - attention * 0.42 * smoothstep( foyer.w - 0.1, foyer.w + 1.9, distance( p, foyer.xyz ) ); }
vec3 agx( vec3 c ) {
	const mat3 dedans = mat3( 0.8566271533, 0.1373189729, 0.1118982130, 0.0951212405, 0.7612419906, 0.0767994186, 0.0482516061, 0.1014390365, 0.8113023684 );
	const mat3 dehors = mat3( 1.1271005818, - 0.1413297635, - 0.1413297635, - 0.1106066431, 1.1578237022, - 0.1106066431, - 0.0164939387, - 0.0164939387, 1.2519364066 );
	const mat3 vers2020 = mat3( 0.6274, 0.0691, 0.0164, 0.3293, 0.9195, 0.0880, 0.0433, 0.0113, 0.8956 );
	const mat3 de2020 = mat3( 1.6605, - 0.1246, - 0.0182, - 0.5876, 1.1329, - 0.1006, - 0.0728, - 0.0083, 1.1187 );
	c = dedans * ( vers2020 * c );
	c = clamp( ( log2( max( c, 1e-10 ) ) + 12.47393 ) / 16.5, 0.0, 1.0 );
	vec3 x2 = c * c, x4 = x2 * x2;
	c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232;
	c = pow( max( c, 0.0 ), vec3( 1.22 ) ) * 1.05;
	c = mix( vec3( dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ) ), c, 1.06 );
	c = dehors * c;
	c = pow( max( c, 0.0 ), vec3( 2.2 ) );
	return clamp( de2020 * c, 0.0, 1.0 );
}
vec3 ecran( vec3 c ) { return mix( c * 12.92, 1.055 * pow( max( c, 1e-6 ), vec3( 1.0 / 2.4 ) ) - 0.055, step( 0.0031308, c ) ); }
float grain( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }
// dans le miroir : lumière brute et hauteur du point (un reflet est net au ras du sol, flou plus haut)
void sortir( vec3 c, float y ) {
	if ( miroir > 0.5 ) gl_FragColor = vec4( min( c, 24.0 ), clamp( y / 5.0, 0.0, 1.0 ) );
	else gl_FragColor = vec4( ecran( agx( c * expo ) ) + ( grain( gl_FragCoord.xy ) - 0.5 ) / 255.0, 1.0 );
}
`;

const LUMIERE = `
uniform sampler2D tLum;
uniform float K, cote;
// lecture bicubique : la lumière varie sans marches entre deux points de la carte
vec3 lumiere( vec2 uv ) {
	vec2 st = uv * cote - 0.5, i = floor( st ), f = st - i;
	vec2 w0 = f * ( - 0.5 + f * ( 1.0 - 0.5 * f ) ), w3 = f * f * ( - 0.5 + 0.5 * f );
	vec2 a = f * f * ( 3.0 - 2.0 * f );
	vec2 g0 = ( 1.0 - f ) * ( 1.0 - f ) * ( 1.0 - f ) / 6.0, g1 = ( 4.0 - 6.0 * f * f + 3.0 * f * f * f ) / 6.0;
	vec2 g3 = f * f * f / 6.0, g2 = 1.0 - g0 - g1 - g3;
	vec2 s0 = g0 + g1, s1 = g2 + g3;
	vec2 p0 = ( i - 0.5 + g1 / s0 ) / cote, p1 = ( i + 1.5 + g3 / s1 ) / cote;
	vec3 c = ( texture2D( tLum, p0 ).rgb * s0.x + texture2D( tLum, vec2( p1.x, p0.y ) ).rgb * s1.x ) * s0.y
		+ ( texture2D( tLum, vec2( p0.x, p1.y ) ).rgb * s0.x + texture2D( tLum, p1 ).rgb * s1.x ) * s1.y;
	return c * K;
}
`;

const SURFACE = `
${TONS}
${LUMIERE}
varying vec3 vP, vN;
varying vec2 vU, vL;
uniform vec3 albedo;
#ifdef MOTIF
uniform sampler2D tMotif;
uniform float relief, echelle;
uniform vec4 sources[ SOURCES ];
#endif
#ifdef POSE
uniform vec3 pose, mortier;   // hauteur, longueur, joint ; couleur du mortier
#endif
#ifdef POLI
uniform sampler2D tReflet;
uniform mat4 mReflet;
uniform vec2 tailleReflet;
uniform float poli, flou, reflets;
vec4 floue( vec2 uv, float lod ) {
	vec2 t = tailleReflet / exp2( floor( lod + 0.5 ) ), st = uv * t - 0.5, i = floor( st ), f = st - i;
	vec2 g0 = ( 1.0 - f ) * ( 1.0 - f ) * ( 1.0 - f ) / 6.0, g1 = ( 4.0 - 6.0 * f * f + 3.0 * f * f * f ) / 6.0;
	vec2 g3 = f * f * f / 6.0, g2 = 1.0 - g0 - g1 - g3, s0 = g0 + g1, s1 = g2 + g3;
	vec2 p0 = ( i - 0.5 + g1 / s0 ) / t, p1 = ( i + 1.5 + g3 / s1 ) / t;
	return ( textureLod( tReflet, p0, lod ) * s0.x + textureLod( tReflet, vec2( p1.x, p0.y ), lod ) * s1.x ) * s0.y
		+ ( textureLod( tReflet, vec2( p0.x, p1.y ), lod ) * s0.x + textureLod( tReflet, p1, lod ) * s1.x ) * s1.y;
}
#endif
float h1( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
vec2 h2( vec2 p ) { return vec2( h1( p + 3.1 ), h1( p.yx + 17.7 ) ); }
void main() {
	if ( miroir > 0.5 ) { sortir( albedo * texture2D( tLum, vL ).rgb * K, vP.y ); return; }      // un reflet flou se passe de détails
	vec3 n = normalize( vN ), c = albedo, nb = n;
	vec3 E = lumiere( vL );
	float ton = 0.5;
	#ifdef MOTIF
		vec2 u = vU, dx = dFdx( vU ) / echelle, dy = dFdy( vU ) / echelle, sens = vec2( 1.0 );
		float joint = 0.0, piece = 0.0;
		#ifdef POSE
			// chaque dalle, chaque lame : son propre morceau de matière, son ton, son sens
			float rang = floor( u.y / pose.x );
			float decale = LAMES > 0 ? h1( vec2( rang, 4.0 ) ) : fract( rang * 0.5 );
			float col = floor( u.x / pose.y + decale );
			vec2 cell = vec2( col, rang ), l = vec2( u.x + decale * pose.y - col * pose.y, u.y - rang * pose.x );
			vec2 bord = min( l, vec2( pose.y, pose.x ) - l ), fw = fwidth( vU ) * 0.75 + 1e-5;
			vec2 j = ( 1.0 - smoothstep( vec2( 0.0 ), fw, bord - pose.z * 0.5 ) ) * clamp( pose.z / fw, 0.0, 1.0 );
			joint = max( j.x, j.y );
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
			ton = mix( ton, t2.b, 0.5 ); t.xy = mix( t.xy, t2.xy, 0.35 );
		#endif
		vec2 pente = ( t.xy * 2.0 - 1.0 ) * relief * sens;
		vec3 px = dFdx( vP ), py = dFdy( vP );
		vec2 ux = dFdx( vU ), uy = dFdy( vU );
		vec3 a = cross( py, n ), b = cross( n, px );
		vec3 T = a * ux.x + b * uy.x, B = a * ux.y + b * uy.y;
		T *= inversesqrt( max( dot( T, T ), 1e-20 ) ); B *= inversesqrt( max( dot( B, B ), 1e-20 ) );
		nb = normalize( n + T * pente.x + B * pente.y );
		// d'où vient la lumière ici : la moyenne des sources de la salle, les plus proches et les plus de face
		vec3 L = n * 0.0004;
		for ( int i = 0; i < SOURCES; i ++ ) {
			vec3 d = sources[ i ].xyz - vP;
			float r = inversesqrt( dot( d, d ) + 0.05 );
			d *= r;
			L += d * ( sources[ i ].w * r * r * max( dot( n, d ), 0.0 ) );
		}
		L = normalize( L );
		E *= clamp( max( dot( nb, L ), 0.0 ) / max( dot( n, L ), 0.16 ), 0.45, 1.6 );
		#ifdef BOIS
			c = mix( albedo * vec3( 0.42, 0.36, 0.31 ), albedo * vec3( 1.42, 1.44, 1.46 ), clamp( ton + piece * 0.3, 0.0, 1.0 ) );
		#else
			c *= 1.0 + ( ton - 0.5 ) * TON + piece * VARIE;
			c *= vec3( 1.0 + piece * 0.03, 1.0, 1.0 - piece * 0.035 );
		#endif
		#ifdef MORTIER
			c = mix( c, mortier * ( 0.85 + 0.3 * ton ), joint );
		#else
			c *= 1.0 - joint * 0.62;
		#endif
	#endif
	#ifdef METAL
		vec3 v = normalize( cameraPosition - vP ), R = reflect( - v, n );
		c += vec3( 0.32, 0.27, 0.22 ) * ( 0.05 + 0.4 * pow( 1.0 - max( dot( n, v ), 0.0 ), 4.0 ) ) * ( 0.6 + 0.4 * R.y );
	#endif
	vec3 couleur = c * E;
	#ifdef POLI
	if ( miroir < 0.5 && reflets > 0.0 ) {
		vec3 v = normalize( cameraPosition - vP );
		float f = 0.035 + 0.965 * pow( 1.0 - clamp( v.y, 0.0, 1.0 ), 5.0 );
		vec4 q = mReflet * vec4( vP, 1.0 );
		vec2 uv = q.xy / q.w + ( nb.xz - n.xz ) * 0.045;
		float haut = floue( uv, 3.0 ).a * 5.0;
		float d = length( cameraPosition - vP );
		float lod = clamp( log2( 1.0 + flou * tailleReflet.y * 0.2 * haut / ( haut + d ) ), 0.0, 5.5 );
		vec3 r = mix( floue( uv, floor( lod ) ), floue( uv, floor( lod ) + 1.0 ), fract( lod ) ).rgb;
		couleur += r * min( f, 0.55 ) * poli * ( 1.0 - joint ) * ( 0.75 + 0.5 * ton );
	}
	#endif
	sortir( couleur * autour( vP ), vP.y );
}`;

// Une photo encadrée : la vue, son passe-partout biseauté et l'ombre du cadre, en un seul rectangle.
// Les couleurs de la photo ne passent par aucune courbe : ce sont exactement celles du fichier.
const OEUVRE = `
${TONS}
${LUMIERE}
varying vec3 vP;
varying vec2 vU, vL;
uniform sampler2D tPhoto, tApercu;
uniform vec4 part;              // la place de cette photo sur la planche des aperçus
uniform vec2 demi, demiPhoto;   // demi-tailles : intérieur du cadre, photo (m)
uniform vec3 passe, reference;
uniform float voile, eclat;
void main() {
	vec2 q = vU, d = abs( q ) - demiPhoto;
	float bord = max( d.x, d.y ), fw = max( fwidth( q.x ), fwidth( q.y ) );
	vec3 E = lumiere( vL );
	float biseau = 0.0035;
	vec3 carton = passe;
	// le biseau du carton : clair en bas, dans l'ombre en haut
	float dansBiseau = 1.0 - smoothstep( biseau - fw * 0.5, biseau + fw * 0.5, bord );
	carton = mix( carton, d.y > d.x && q.y > 0.0 ? passe * 0.62 : passe * 1.12, dansBiseau * clamp( biseau / fw, 0.0, 1.0 ) );
	// ombre de la baguette sur le carton
	vec2 r = demi - abs( q );
	float ombre = exp( - max( demi.y - q.y, 0.0 ) / 0.011 ) * 0.55 + exp( - min( r.x, r.y ) / 0.007 ) * 0.22;
	// un carton blanc reste blanc : il prend la force de la lumière, peu la couleur des murs
	vec3 c = carton * mix( E, vec3( dot( E, vec3( 0.2126, 0.7152, 0.0722 ) ) ), 0.6 ) * ( 1.0 - ombre );
	// l'aperçu est là dès l'entrée ; la vraie photo le remplace en fondu
	vec2 uv = clamp( vec2( q.x, - q.y ) / ( 2.0 * demiPhoto ) + 0.5, 0.0, 1.0 );
	vec3 photo = mix( texture2D( tApercu, part.xy + uv * part.zw ).rgb, texture2D( tPhoto, uv ).rgb, voile );
	float Y = dot( E, vec3( 0.2126, 0.7152, 0.0722 ) ) / dot( reference, vec3( 0.2126, 0.7152, 0.0722 ) );
	photo *= mix( 1.0, clamp( Y, 0.3, 1.0 ), 0.22 ) * eclat;      // à peine : aucun voile sur le tirage
	photo *= 1.0 - 0.35 * exp( - max( demiPhoto.y - q.y, 0.0 ) / 0.005 );
	float dedans = ( 1.0 - smoothstep( - fw * 0.5, fw * 0.5, bord ) );
	float calme = autour( vP );
	c *= calme; photo *= calme;
	if ( miroir > 0.5 ) { sortir( mix( c, photo * 0.8 / expo, dedans ), vP.y ); return; }
	vec3 a = agx( c * expo );
	gl_FragColor = vec4( ecran( mix( a, photo, dedans ) ) + ( grain( gl_FragCoord.xy ) - 0.5 ) / 255.0, 1.0 );
}`;

// Cadres, rails, projecteurs : la lumière de l'endroit (couleur des sommets), dessus éclairé, dessous sombre
const CADRE = `
${TONS}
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
attribute vec3 eclairement, teinte;
attribute float metal;
varying vec3 vP, vN, vE, vC;
varying float vM;
void main() { vP = position; vN = normal; vE = eclairement; vC = teinte; vM = metal; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }`;

// ---------- Chargement ----------
export class Musee {
  constructor(renderer) {
    this.renderer = renderer;
    this.scene = new THREE.Scene();
    this.scene.matrixWorldAutoUpdate = false;
    this.scene.background = null;
    this.anisotropie = Math.min(renderer.capabilities.getMaxAnisotropy(), telephone ? 4 : 12);
    this.cibles = [];      // ce que l'on peut toucher
    this.sols = [];        // cachés quand on dessine leur reflet
    this.groupes = {};     // par salle : ce qu'on ne voit pas n'est pas dessiné
    this.surChangement = () => {};
    this.calme = () => Promise.resolve();      // attend un moment sans mouvement (visite.js) : rien ne s'installe en pleine marche
  }

  async charger(avance, demande) {
    const plan = this.plan = await (window.planGalerie ?? fetch('plan.json', { cache: 'no-cache' })).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    const v = `?v=${plan.version}`;
    this.version = v;
    for (const id in plan.salles) {
      const g = this.groupes[id] = new THREE.Group();
      g.name = id;
      this.scene.add(g);
    }
    // les photos de la salle d'arrivée partent tout de suite, avec le reste : elles seront déjà là au moment de les accrocher
    const depart = plan.salles[demande] ? demande : 'hall';
    for (const o of plan.oeuvres) if (o.salle === depart) fetch(`${IMG}${o.photo}-${this.largeurDe(o, telephone ? 480 : 960)}.webp`).then(r => r.blob()).catch(() => {});
    const motifs = [...new Set(Object.values(plan.matieres).map(m => m.motif).filter(Boolean))];
    const total = motifs.length + Object.keys(plan.lumieres).length + 2;
    let fait = 0;
    const pas = x => { avance.progres(++fait / total); return x; };
    const [bin, apercus, cartes, textures] = await Promise.all([
      fetch('musee.bin' + v).then(r => r.arrayBuffer()).then(pas),
      this.image(plan.apercus + v).then(pas),      // toutes les photos en petit : aucun cadre n'est jamais vide
      Promise.all(Object.entries(plan.lumieres).map(async ([id, l]) => [id, pas(await this.image(l.legere + v, { lumiere: true }))])),
      Promise.all(motifs.map(async m => [m, pas(await this.image(`matieres/${m}.webp${v}`, { motif: true }))])),
    ]);
    this.cartes = Object.fromEntries(cartes.map(([id, t]) => [id, { tLum: { value: t }, K: { value: plan.lumieres[id].K }, cote: { value: t.image.width } }]));
    this.motifs = Object.fromEntries(textures);
    this.apercus = apercus;
    this.toutes = new Promise(r => { this.finies = r; });      // quand chaque photo est arrivée
    this.batir(bin);
    this.accrocher();
    this.poserObjets();
    this.poserLueurs();
    await Promise.all([document.fonts.load('500 40px "Cormorant Garamond"'), document.fonts.load('500 40px Montserrat')]).catch(() => {});
    this.poserTextes();
    this.poserSoleil();
    this.poserVue();
    this.scene.traverse(o => { o.updateMatrix(); o.matrixAutoUpdate = false; });
    this.scene.updateMatrixWorld(true);
  }

  // Une image décodée hors du fil principal : la visite ne saccade pas pendant le chargement
  async image(url, { lumiere = false, motif = false } = {}) {
    let blob;
    for (let essai = 0; !blob; essai++) {      // le réseau d'un téléphone a des trous : on insiste un peu
      try {
        const reponse = await fetch(url);
        if (!reponse.ok) throw Object.assign(new Error(`${url} : ${reponse.status}`), { definitif: reponse.status < 500 });
        blob = await reponse.blob();
      } catch (e) {
        if (e.definitif || essai === 3) throw e;
        await new Promise(r => setTimeout(r, 500 * 2 ** essai));
      }
    }
    const options = { premultiplyAlpha: 'none' };
    if (lumiere || motif) options.colorSpaceConversion = 'none';
    if (lumiere && telephone) Object.assign(options, { resizeWidth: 1024, resizeHeight: 1024, resizeQuality: 'high' });
    let bitmap;
    try { bitmap = await createImageBitmap(blob, options); } catch { bitmap = await createImageBitmap(blob); }
    const t = new THREE.Texture(bitmap);
    t.flipY = false;
    t.colorSpace = motif ? THREE.NoColorSpace : THREE.SRGBColorSpace;
    t.minFilter = lumiere ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = !lumiere;
    if (motif) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    if (!lumiere) t.anisotropy = this.anisotropie;
    t.onUpdate = () => { bitmap.close(); t.onUpdate = null; };      // une fois dans la carte graphique, plus besoin en mémoire
    t.needsUpdate = true;
    return t;
  }

  uniformesLumiere(salle) { return { ...commun, ...this.cartes[salle] }; }      // partagés par toute la salle

  // Une fois entré : la lumière complète, salle après salle, en commençant par celle où l'on est
  async preciser(depart) {
    await Promise.race([this.toutes, new Promise(r => setTimeout(r, 20000))]);      // les photos passent d'abord
    for (const id of [depart, ...Object.keys(this.cartes).filter(id => id !== depart)]) {
      try {
        const t = await this.image(this.plan.lumieres[id].fichier + this.version, { lumiere: true }), c = this.cartes[id], avant = c.tLum.value, cote = t.image.width;      // lue avant l'envoi : ensuite l'image est libérée
        await this.calme();
        this.renderer.initTexture(t);
        c.tLum.value = t; c.cote.value = cote;
        avant.dispose();
        this.surChangement();
      } catch { /* la carte légère reste en place */ }
    }
  }

  // Murs, sols, voûtes, bancs
  batir(bin) {
    const { plan } = this, max = telephone ? 4 : 7;
    const sources = Object.fromEntries(Object.entries(plan.sources).map(([id, liste]) => {
      const s = liste.slice(0, max).map(v => new THREE.Vector4(...v));
      while (s.length < max) s.push(new THREE.Vector4(0, 2, 0, 0));
      return [id, s];
    }));
    for (const m of plan.maillages) {
      const g = new THREE.BufferGeometry(), n = m.sommets, spec = plan.matieres[m.matiere];
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bin, m.position, n * 3), 3));
      g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(bin, m.normale, n * 4), 4, true));
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(bin, m.uv, n * 2), 2));
      g.setAttribute('uv1', new THREE.BufferAttribute(new Uint16Array(bin, m.uv1, n * 2), 2, true));
      g.setIndex(new THREE.BufferAttribute(new (m.grand ? Uint32Array : Uint16Array)(bin, m.index, m.indices), 1));
      const defines = { SOURCES: max, TON: (spec.ton ?? 0.8).toFixed(2), VARIE: (spec.varie ?? 0.15).toFixed(2) }, uniforms = { ...this.uniformesLumiere(m.salle), albedo: { value: lineaire(spec.albedo) } };
      if (spec.motif) {
        defines.MOTIF = '';
        if (spec.motif === 'chene') defines.BOIS = '';
        else if (!spec.pose && spec.motif !== 'damas') defines.DEUX = '';
        Object.assign(uniforms, { tMotif: { value: this.motifs[spec.motif] }, relief: { value: spec.relief }, sources: { value: sources[m.salle] },
                                  echelle: { value: { chaux: 2.1, pierre: 1.5, chene: 0.78, damas: 0.7 }[spec.motif] } });
      }
      if (spec.pose) {
        Object.assign(defines, { POSE: '', LAMES: spec.motif === 'chene' ? 1 : 0 });
        uniforms.pose = { value: new THREE.Vector3(...spec.pose, spec.joint) };
        if (spec.mortier) { defines.MORTIER = ''; uniforms.mortier = { value: lineaire(spec.mortier) }; }
      }
      if (spec.poli) {
        defines.POLI = '';
        Object.assign(uniforms, { poli: { value: spec.poli }, flou: { value: spec.flou } });
      }
      if (spec.metal) defines.METAL = '';
      const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: SOMMETS, fragmentShader: SURFACE, defines, uniforms }));
      mesh.name = `${m.salle}__${m.matiere}`;
      mesh.userData.salle = m.salle;
      if (spec.poli) this.sols.push(mesh);
      this.cibles.push(mesh);
      this.groupes[m.salle].add(mesh);
    }
  }

  // Photos : la vue légère d'abord, la nette quand on s'en approche (voir affiner)
  accrocher() {
    const { plan } = this, vide = new THREE.DataTexture(new Uint8Array([90, 88, 84, 255]), 1, 1);
    vide.needsUpdate = true;
    this.oeuvres = plan.oeuvres.map((o, index) => {
      const style = plan.cadres[o.salle], n = new THREE.Vector3(...o.normale), droite = new THREE.Vector3(0, 1, 0).cross(n), c = new THREE.Vector3(...o.centre);
      const dx = o.w / 2 + o.marge, dy = o.h / 2 + o.marge, recul = style.epaisseur - 0.014;
      const g = new THREE.BufferGeometry(), pos = [], uv = [];
      for (const [a, b] of [[-dx, -dy], [dx, -dy], [dx, dy], [-dx, dy]]) {
        pos.push(...c.clone().addScaledVector(droite, a).addScaledVector(n, recul).setY(o.centre[1] + b));
        uv.push(a, b);
      }
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('normal', new THREE.Float32BufferAttribute([0, 1, 2, 3].flatMap(() => o.normale), 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
      g.setAttribute('uv1', new THREE.Float32BufferAttribute(o.uv1.flat(), 2));
      g.setIndex([0, 1, 2, 0, 2, 3]);
      const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: SOMMETS, fragmentShader: OEUVRE, uniforms: {
        ...this.uniformesLumiere(o.salle), tPhoto: { value: vide }, tApercu: { value: this.apercus }, part: { value: new THREE.Vector4(...o.apercu) }, demi: { value: new THREE.Vector2(dx, dy) }, demiPhoto: { value: new THREE.Vector2(o.w / 2, o.h / 2) },
        passe: { value: lineaire(plan.passe) }, reference: { value: new THREE.Vector3(...o.lumiere) }, voile: { value: 0 }, eclat: { value: 1 } } }));
      mesh.userData = { oeuvre: index, salle: o.salle };
      this.cibles.push(mesh);
      this.groupes[o.salle].add(mesh);
      return { ...o, index, n, droite, c, mesh, largeur: 0 };
    });
    for (const id in plan.salles) this.cadres(id);
  }

  // Baguettes : un profil à arêtes adoucies, coupé en onglet, tous les cadres d'une salle en un seul objet
  cadres(salle) {
    const style = this.plan.cadres[salle], b = style.baguette, e = style.epaisseur, r = 0.0025;
    const profil = [[0, 0.001], [0, e - r], [r, e], [b - r, e], [b, e - r], [b, e - 0.015]];
    const tas = new Tas();
    for (const o of this.oeuvres.filter(o => o.salle === salle)) {
      const X = o.cadre[0] / 2, Y = o.cadre[1] / 2;
      const sombre = o.lumiere.map(v => v * 0.25);      // le chant intérieur, à l'ombre : pas de liseré clair contre le carton
      const P = (x, y, z) => o.c.clone().addScaledVector(o.droite, x).addScaledVector(o.n, z).add(new THREE.Vector3(0, y, 0));
      for (let k = 0; k < profil.length - 1; k++) {
        const [s0, z0] = profil[k], [s1, z1] = profil[k + 1];
        for (const [ox, oy] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
          const coin = (s, z, t) => oy ? P(t * oy * (X - s), oy * (Y - s), z) : P(ox * (X - s), -t * ox * (Y - s), z);
          tas.quad(coin(s0, z0, 1), coin(s0, z0, -1), coin(s1, z1, -1), coin(s1, z1, 1), k >= profil.length - 3 ? sombre : o.lumiere, style.couleur, style.metal, o.c.clone().addScaledVector(o.n, e * 0.4), [ox, oy, o]);
        }
      }
    }
    if (tas.pos.length) this.groupes[salle].add(this.tasMesh(tas));
  }

  tasMesh(tas) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(tas.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(tas.nor, 3));
    g.setAttribute('eclairement', new THREE.Float32BufferAttribute(tas.lum, 3));
    g.setAttribute('teinte', new THREE.Float32BufferAttribute(tas.col, 3));
    g.setAttribute('metal', new THREE.Float32BufferAttribute(tas.met, 1));
    return new THREE.Mesh(g, this.matiereCadre ??= new THREE.ShaderMaterial({ vertexShader: CADRE_SOMMETS, fragmentShader: CADRE, uniforms: commun, side: THREE.DoubleSide }));
  }

  // la couleur moyenne de la lumière d'une salle, à la force voulue
  teinte(salle, force) {
    const s = [0, 0, 0];
    for (const o of this.oeuvres) if (o.salle === salle) o.lumiere.forEach((v, i) => { s[i] += v; });
    const y = 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
    return s.map(v => v / y * force);
  }

  // Rails, projecteurs, montants des vitres, joint creux au pied des murs
  poserObjets() {
    const { plan } = this, V = (...a) => new THREE.Vector3(...a);
    for (const salle in plan.salles) {
      const tas = new Tas(), k = plan.salles[salle].mediane, lum = this.teinte(salle, k), noir = plan.matieres.noir.albedo;
      const boite = (x0, y0, z0, x1, y1, z1, couleur = noir) => {
        const p = (a, b, c) => V(a ? x1 : x0, b ? y1 : y0, c ? z1 : z0), m = V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
        for (const q of [[[0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0]], [[1, 0, 0], [1, 0, 1], [1, 1, 1], [1, 1, 0]], [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]],
          [[0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]], [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]]]) tas.quad(...q.map(a => p(...a)), lum, couleur, 0, m);
      };
      for (const o of plan.objets.filter(o => o.salle === salle)) {
        const couleur = plan.matieres[o.fond ?? o.matiere].albedo;
        if (o.quad) { const f = o.fond ? 0.4 : o.eclat ?? 0.05, q = o.quad.map(p => V(...p)); tas.quad(...q, lum.map(v => v * f), couleur, 0, null); }
        else if (o.boite) boite(...o.boite, couleur);
        else if (o.rail) {
          const [x0, y, z0, x1, , z1] = o.rail, e = 0.012;
          if (x0 === x1 || z0 === z1) boite(Math.min(x0, x1) - e, y - e, Math.min(z0, z1) - e, Math.max(x0, x1) + e, y + e, Math.max(z0, z1) + e, couleur);
          else {
            const a = V(x0, y, z0), b = V(x1, y, z1), t = b.clone().sub(a).normalize(), n = V(-t.z * e, 0, t.x * e), h = V(0, e, 0), m = a.clone().add(b).multiplyScalar(0.5);
            const c = [[1, 1], [-1, 1], [-1, -1], [1, -1]], p = (q, [i, j]) => q.clone().addScaledVector(n, i).addScaledVector(h, j);
            for (let i = 0; i < 4; i++) tas.quad(p(a, c[i]), p(b, c[i]), p(b, c[(i + 1) % 4]), p(a, c[(i + 1) % 4]), lum, couleur, 0, m);
          }
          if (o.plafond) for (const t of Math.hypot(x1 - x0, z1 - z0) < 3 ? [0] : [0.04, 0.36, 0.68, 0.96]) {
            const x = x0 + (x1 - x0) * t, z = z0 + (z1 - z0) * t;
            boite(x - 0.002, y, z - 0.002, x + 0.002, o.plafond, z + 0.002, couleur);
          }
        } else if (o.projecteur) {
          const p = V(...o.projecteur.slice(0, 3)), axe = V(...o.projecteur.slice(3)).sub(p).normalize();
          const a = V(0, 1, 0).cross(axe).normalize(), b = axe.clone().cross(a), r = 0.03, long = 0.12, N = 14;
          const at = (i, t, ray = r) => { const w = i / N * Math.PI * 2; return p.clone().addScaledVector(axe, t).addScaledVector(a, Math.cos(w) * ray).addScaledVector(b, Math.sin(w) * ray); };
          for (let i = 0; i < N; i++) {
            const m = p.clone().addScaledVector(axe, -long / 2 + 0.03);
            tas.quad(at(i, 0.03), at(i + 1, 0.03), at(i + 1, 0.03 - long), at(i, 0.03 - long), lum, couleur, 0, m);
            tas.quad(at(i, 0.03 - long), at(i + 1, 0.03 - long), p.clone().addScaledVector(axe, 0.03 - long), p.clone().addScaledVector(axe, 0.03 - long), lum, couleur, 0, m);
            // la bouche du projecteur, allumée
            tas.quad(at(i, 0.015, r * 0.8), at(i + 1, 0.015, r * 0.8), p.clone().addScaledVector(axe, 0.015), p.clone().addScaledVector(axe, 0.015), [9, 8.2, 6.8], [1, 1, 1], 0, null);
          }
          boite(p.x - 0.008, p.y, p.z - 0.008, p.x + 0.008, p.y + 0.1, p.z + 0.008, couleur);
        }
      }
      if (tas.pos.length) this.groupes[salle].add(this.tasMesh(tas));
    }
  }

  // Ciel derrière les vitres
  poserLueurs() {
    const mat = new THREE.ShaderMaterial({
      vertexShader: 'attribute vec3 lueur; varying vec3 vL, vP; void main() { vL = lueur; vP = position; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }',
      fragmentShader: `${TONS} varying vec3 vL, vP; void main() { sortir( vL * ( 0.92 + 0.08 * sin( vP.x * 0.9 + vP.z * 0.7 ) * sin( vP.y * 0.8 + vP.z * 0.5 ) ), vP.y ); }`,
      uniforms: commun, side: THREE.DoubleSide });
    for (const l of this.plan.lueurs) {
      const g = new THREE.BufferGeometry(), ys = l.points.map(p => p[1]), y0 = Math.min(...ys), dy = Math.max(...ys) - y0 || 1;
      g.setAttribute('position', new THREE.Float32BufferAttribute(l.points.flat(), 3));
      g.setAttribute('lueur', new THREE.Float32BufferAttribute(l.points.flatMap(p => l.bas.map((v, i) => v + (l.haut[i] - v) * (p[1] - y0) / dy)), 3));
      g.setIndex(l.points.slice(2).flatMap((_, i) => [0, i + 1, i + 2]));
      this.groupes[l.salle].add(new THREE.Mesh(g, mat));
    }
  }

  // Noms des salles, peints au-dessus des passages : un clic y mène
  poserTextes() {
    for (const t of this.plan.textes) {
      const c = document.createElement('canvas'), g = c.getContext('2d'), px = 120, police = `500 ${px}px "Cormorant Garamond", Georgia, serif`;
      g.font = police;
      const large = Math.ceil(g.measureText(t.texte).width) + 24;
      c.width = large; c.height = Math.ceil(px * 1.4);
      g.font = police; g.textBaseline = 'middle'; g.fillStyle = '#fff';
      g.fillText(t.texte, 12, c.height / 2);
      const map = new THREE.CanvasTexture(c);
      map.anisotropy = this.anisotropie;
      const h = t.corps * 1.4 * 1.35, w = h * c.width / c.height, k = 1 / this.plan.salles[t.salle].exposition;
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { ...commun, map: { value: map }, encre: { value: lineaire(t.encre).multiplyScalar(k) } },
        vertexShader: 'varying vec2 vU; varying vec3 vP; void main() { vU = uv; vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
        fragmentShader: `${TONS} uniform sampler2D map; uniform vec3 encre; varying vec2 vU; varying vec3 vP;
          void main() { float a = texture2D( map, vU ).a; if ( a < 0.01 ) discard; sortir( encre * autour( vP ), vP.y ); gl_FragColor.a = miroir > 0.5 ? clamp( vP.y / 5.0, 0.0, 1.0 ) : a; if ( miroir > 0.5 && a < 0.5 ) discard; }` }));
      const n = new THREE.Vector3(...t.normale), haut = new THREE.Vector3(0, 1, 0);
      mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(haut.clone().cross(n), haut, n));
      mesh.position.set(...t.centre);
      mesh.userData = { vers: t.cible, salle: t.salle };
      this.cibles.push(mesh);
      this.groupes[t.salle].add(mesh);
    }
  }

  // Le paysage derrière la grande baie : une photo de la série Montagne
  poserVue() {
    const v = this.plan.matieres.vue, g = new THREE.PlaneGeometry(v.x[1] - v.x[0] + 2, v.fenetre[1] - v.fenetre[0] + 2);      // plus grand que la baie : on n'en voit jamais le bord
    const mat = new THREE.ShaderMaterial({ uniforms: { ...commun, tPhoto: { value: this.apercus }, part: { value: new THREE.Vector4(...v.apercu) }, arc: { value: new THREE.Vector4(...v.centre, v.rayon, v.arc) }, bornes: { value: new THREE.Vector2(...v.y) } },
      vertexShader: 'varying vec2 vU; varying vec3 vP; void main() { vU = uv; vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
      fragmentShader: `${TONS} uniform sampler2D tPhoto; uniform vec4 arc, part; uniform vec2 bornes; varying vec3 vP;
        void main() {
          // où ce regard rencontre le paysage : un grand arc de cercle, pour que la vue glisse derrière la vitre
          vec3 d = vP - cameraPosition;
          vec2 o = cameraPosition.xz - arc.xy;
          float a = dot( d.xz, d.xz ), b = dot( o, d.xz ), t = ( - b + sqrt( max( b * b - a * ( dot( o, o ) - arc.z * arc.z ), 0.0 ) ) ) / a;
          vec3 p = cameraPosition + d * t;
          vec2 uv = vec2( atan( p.x - arc.x, arc.y - p.z ) / arc.w + 0.5, 1.0 - ( p.y - bornes.x ) / ( bornes.y - bornes.x ) );
          vec3 brume = vec3( 0.66, 0.72, 0.78 );
          vec3 c = mix( brume, texture2D( tPhoto, part.xy + clamp( uv, 0.0, 1.0 ) * part.zw ).rgb, smoothstep( - 0.02, 0.04, uv.y ) * smoothstep( 0.0, 0.03, uv.x ) * smoothstep( 1.0, 0.97, uv.x ) );
          c = mix( c, vec3( 0.85, 0.89, 0.93 ), 0.18 );   // l'air entre les crêtes et la vitre
          if ( miroir > 0.5 ) gl_FragColor = vec4( c * 1.6 / expo, 1.0 ); else gl_FragColor = vec4( ecran( c * autour( vP ) ), 1.0 );
        }` });
    const mesh = new THREE.Mesh(g, mat);
    mesh.position.set((v.x[0] + v.x[1]) / 2, (v.fenetre[0] + v.fenetre[1]) / 2, v.z);
    mesh.renderOrder = 3;
    this.scene.add(mesh);
    this.vue = mesh;
    const largeur = v.tailles.find(t => t >= (telephone ? 1200 : 2400)) ?? v.tailles.at(-1);
    this.image(`${IMG}${v.photo}-${largeur}.webp`).then(t => { mat.uniforms.tPhoto.value = t; mat.uniforms.part.value.set(0, 0, 1, 1); this.surChangement(); }).catch(() => {});
  }

  // Le rai de soleil de La Garde : la lumière traversée par chaque regard, de la fenêtre au sol, et sa poussière
  poserSoleil() {
    const s = this.plan.soleil, f = s.fenetre, d = new THREE.Vector3(...s.vers).negate(), salle = this.plan.salles[s.salle];
    const k = (f.z[1] - f.z[0]) / -d.z, dx = d.x * k, dy = d.y * k;   // l'épaisseur du mur rétrécit le faisceau
    const rect = new THREE.Vector4(Math.max(f.x[0], f.x[0] + dx), Math.min(f.x[1], f.x[1] + dx), Math.max(f.y[0], f.y[0] + dy), Math.min(f.y[1], f.y[1] + dy));
    const xs = salle.contour.map(p => p[0]), zs = salle.contour.map(p => p[1]), m = 0.07;
    const lo = new THREE.Vector3(Math.min(...xs) + m, 0.004, Math.min(...zs) + m), hi = new THREE.Vector3(Math.max(...xs) - m, salle.hauteur - 0.4, Math.max(...zs) - 0.001);
    const taille = hi.clone().sub(lo), g = new THREE.BoxGeometry(taille.x, taille.y, taille.z);
    const uniforms = { ...commun, d: { value: d }, rect: { value: rect }, z0: { value: f.z[0] }, lo: { value: lo }, hi: { value: hi }, teinte: { value: new THREE.Color(1.0, 0.85, 0.66) } };
    const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms, side: THREE.BackSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      vertexShader: 'varying vec3 vP; void main() { vec4 p = modelMatrix * vec4( position, 1.0 ); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
      fragmentShader: `uniform vec3 d, lo, hi, teinte; uniform vec4 rect; uniform float z0, miroir, temps; varying vec3 vP;
        float n3( vec3 p ) { return sin( p.x * 1.7 + sin( p.y * 2.1 + temps * 0.05 ) ) * sin( p.y * 1.3 + p.z * 1.9 - temps * 0.07 ) * sin( p.z * 1.1 + sin( p.x * 1.4 ) ); }
        void main() {
          if ( miroir > 0.5 ) discard;
          vec3 o = cameraPosition, r = vP - o;
          vec3 a = ( lo - o ) / r, b = ( hi - o ) / r, m0 = min( a, b );
          float t0 = max( max( m0.x, max( m0.y, m0.z ) ), 0.0 ), t1 = 1.0;
          // où ce regard entre dans le faisceau et en sort (tout est droit : quatre plans)
          vec3 k0 = o + d * ( ( z0 - o.z ) / d.z ), k1 = r - d * ( r.z / d.z );
          vec4 e = ( rect - k0.xxyy ) / vec4( k1.xx, k1.yy );
          t0 = max( t0, max( min( e.x, e.y ), min( e.z, e.w ) ) ); t1 = min( t1, min( max( e.x, e.y ), max( e.z, e.w ) ) );
          if ( t1 <= t0 ) discard;
          float somme = 0.0, h = fract( 52.98 * fract( dot( gl_FragCoord.xy, vec2( 0.0671, 0.00584 ) ) ) );
          for ( int i = 0; i < 10; i ++ ) {
            vec3 p = o + r * mix( t0, t1, ( float( i ) + h ) / 10.0 );
            vec2 q = ( p + d * ( ( z0 - p.z ) / d.z ) ).xy;
            float s = ( p.z - z0 ) / d.z, w = 0.03 + s * 0.02;
            vec2 u = smoothstep( vec2( 0.0 ), vec2( w ), min( q - rect.xz, rect.yw - q ) );
            somme += u.x * u.y * exp( - s * 0.09 ) * ( 0.85 + 0.3 * n3( p ) );
          }
          float vers = 0.75 + 0.5 * pow( max( dot( normalize( r ), - d ), 0.0 ), 3.0 );
          gl_FragColor = vec4( teinte * ( 1.0 - exp( - somme / 10.0 * ( t1 - t0 ) * length( r ) * 0.55 * vers ) ) + ( h - 0.5 ) / 255.0, 1.0 );
        }` }));
    mesh.position.copy(lo).add(hi).multiplyScalar(0.5);
    mesh.renderOrder = 5;
    this.groupes[s.salle].add(mesh);
    // poussière en suspension
    const N = telephone ? 40 : 90, pos = new Float32Array(N * 3), graine = new Float32Array(N), long = (salle.hauteur > 0 ? rect.w : 5) / -d.y;
    for (let i = 0; i < N; i++) {
      const t = Math.random() * long, x = rect.x + Math.random() * (rect.y - rect.x), y = rect.z + Math.random() * (rect.w - rect.z);
      pos.set([x + d.x * t, y + d.y * t, f.z[0] + d.z * t], i * 3);
      graine[i] = Math.random();
    }
    const pg = new THREE.BufferGeometry();
    pg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    pg.setAttribute('graine', new THREE.BufferAttribute(graine, 1));
    const points = new THREE.Points(pg, new THREE.ShaderMaterial({ uniforms: commun, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      vertexShader: `attribute float graine; uniform float temps; varying float vA;
        void main() {
          vec3 p = position; float w = graine * 40.0;
          p += vec3( sin( temps * 0.11 + w ), sin( temps * 0.07 + w * 1.7 ), cos( temps * 0.09 + w * 0.6 ) ) * 0.16;
          vec4 q = viewMatrix * vec4( p, 1.0 );
          gl_Position = projectionMatrix * q;
          gl_PointSize = clamp( ( 16.0 + 26.0 * graine ) / - q.z, 3.0, 16.0 );
          vA = ( 0.07 + 0.12 * graine ) * ( 0.6 + 0.4 * sin( temps * 0.5 + w * 3.0 ) ) * smoothstep( 0.4, 1.4, - q.z );
        }`,
      fragmentShader: 'uniform float miroir; varying float vA; void main() { if ( miroir > 0.5 ) discard; vec2 q = gl_PointCoord - 0.5; gl_FragColor = vec4( vec3( 1.0, 0.88, 0.68 ) * vA * smoothstep( 0.5, 0.0, length( q ) ), 1.0 ); }' }));
    points.renderOrder = 6;
    points.frustumCulled = false;
    this.groupes[s.salle].add(points);
  }

  // ---------- Netteté : on ne charge que ce que l'on regarde ----------
  largeurDe(o, voulue) { return o.tailles.find(t => t >= voulue) ?? o.tailles.at(-1); }
  async montrer(o, voulue, alleger = false) {
    const largeur = this.largeurDe(o, voulue);
    if (alleger ? largeur >= (o.demandee ?? 0) : largeur <= (o.demandee ?? 0)) return;
    o.demandee = largeur;
    try {
      const t = await this.image(`${IMG}${o.photo}-${largeur}.webp`), u = o.mesh.material.uniforms;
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
    const ici = this.oeuvres.filter(o => o.salle === salle);
    await Promise.all(ici.map(o => this.montrer(o, telephone ? 480 : 960)));
    const milieu = ici.reduce((m, o) => m.addScaledVector(o.c, 1 / ici.length), new THREE.Vector3());
    const suite = this.oeuvres.filter(o => !o.demandee).sort((a, b) => a.c.distanceTo(milieu) - b.c.distanceTo(milieu));
    await Promise.all([1, 2, 3, 4, 5].map(async () => { while (suite.length && tour === this.tour) await this.montrer(suite.shift(), 480); }));
    if (tour !== this.tour) return;
    this.finies();
    // les salles quittées rendent leur mémoire : une vue légère suffit pour les voir par une porte
    for (const o of this.oeuvres) { if (tour !== this.tour) return; if (o.salle !== salle && o.demandee > this.largeurDe(o, 480)) await this.montrer(o, 480, true); }
  }
}

// Des quadrilatères accumulés, chacun avec sa lumière et sa couleur
class Tas {
  pos = []; nor = []; lum = []; col = []; met = [];
  quad(a, b, c, d, lum, col, metal, centre) {
    const n = b.clone().sub(a).cross(c.clone().sub(a));
    if (n.lengthSq() < 1e-14) return;
    n.normalize();
    if (centre && n.dot(a.clone().add(b).add(c).add(d).multiplyScalar(0.25).sub(centre)) < 0) n.negate();
    for (const p of [a, b, c, a, c, d]) {
      this.pos.push(p.x, p.y, p.z); this.nor.push(n.x, n.y, n.z); this.lum.push(...lum); this.col.push(...col); this.met.push(metal);
    }
  }
}
