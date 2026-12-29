// La pellicule : la scène est d'abord dessinée avec toute sa lumière (bien au-delà du blanc de l'écran), bords lissés ;
// puis un léger halo autour de ce qui éblouit, et le développement (courbe AgX, douce dans les hautes lumières).
// Les photos (alpha = 1) ne passent pas par la courbe : leurs couleurs sont celles du fichier.
import * as THREE from 'three';
import { commun } from './musee.js?v=40';

const PLEIN = 'varying vec2 vU; void main() { vU = position.xy * 0.5 + 0.5; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
// l'inverse de « ranger » (musee.js)
const DEPLIER = `
uniform float racine;
vec3 deplier( vec4 s ) {
	if ( racine < 0.5 ) return s.rgb / max( 1.0 - max( s.r, max( s.g, s.b ) ), 0.004 );
	vec3 c = s.rgb * s.rgb;
	float m = max( c.r, max( c.g, c.b ) ), k = 1.0 - m;
	return c * 2.0 / max( k + sqrt( k * k + 4.0 * s.a * m ), 0.008 );
}`;

const TIRAGE = `
varying vec2 vU;
uniform sampler2D tImage, tHalo;
uniform float halo, fondu, photos;
uniform vec2 taille;
${DEPLIER}
vec3 agx( vec3 c ) {
	const mat3 dedans = mat3( 0.8566271533, 0.1373189729, 0.1118982130, 0.0951212405, 0.7612419906, 0.0767994186, 0.0482516061, 0.1014390365, 0.8113023684 );
	const mat3 dehors = mat3( 1.1271005818, - 0.1413297635, - 0.1413297635, - 0.1106066431, 1.1578237022, - 0.1106066431, - 0.0164939387, - 0.0164939387, 1.2519364066 );
	const mat3 vers2020 = mat3( 0.6274, 0.0691, 0.0164, 0.3293, 0.9195, 0.0880, 0.0433, 0.0113, 0.8956 );
	const mat3 de2020 = mat3( 1.6605, - 0.1246, - 0.0182, - 0.5876, 1.1329, - 0.1006, - 0.0728, - 0.0083, 1.1187 );
	c = dedans * ( vers2020 * c );
	c = clamp( ( log2( max( c, 1e-10 ) ) + 12.47393 ) / 16.5, 0.0, 1.0 );
	vec3 x2 = c * c, x4 = x2 * x2;
	c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232;
	c = pow( max( c, 0.0 ), vec3( 1.30 ) ) * 1.07;
	c = mix( vec3( dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ) ), c, 1.10 );
	c = dehors * c;
	c = pow( max( c, 0.0 ), vec3( 2.2 ) );
	return clamp( de2020 * c, 0.0, 1.0 );
}
vec3 ecran( vec3 c ) { return mix( c * 12.92, 1.055 * pow( max( c, 1e-6 ), vec3( 1.0 / 2.4 ) ) - 0.055, step( 0.0031308, c ) ); }
float grain( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }
void main() {
	vec4 s = texture2D( tImage, vU );
	s.a *= photos;
	vec3 x = deplier( s ), b = halo > 0.0 ? texture2D( tHalo, vU ).rgb : vec3( 0.0 );
	vec3 fond = agx( mix( x, b, halo ) ), photo = min( x, 1.0 );
	vec2 q = ( vU - 0.5 ) * vec2( min( taille.x / taille.y, 1.5 ), 1.0 );
	fond *= 1.0 - 0.34 * smoothstep( 0.35, 1.15, length( q ) );
	vec3 c = mix( fond, photo, s.a ) * fondu;
	gl_FragColor = vec4( ecran( c ) + ( grain( gl_FragCoord.xy ) - 0.5 ) / 200.0 * ( 1.0 - s.a * 0.6 ), 1.0 );
}`;
const REDUIRE = `
varying vec2 vU;
uniform sampler2D tImage;
uniform vec2 pas;
uniform float premier, photos;
${DEPLIER}
vec3 lire( vec2 d ) { vec4 c = texture2D( tImage, vU + d * pas ); return premier > 0.5 ? min( deplier( c ), 14.0 ) * ( 1.0 - 0.7 * c.a * photos ) : c.rgb; }
void main() {
	if ( premier > 0.5 ) {      // d'un coup au quart de la taille : quatre lectures, à cheval sur quatre points chacune, les couvrent tous
		gl_FragColor = vec4( ( lire( vec2( - 1.0, - 1.0 ) ) + lire( vec2( 1.0, - 1.0 ) ) + lire( vec2( - 1.0, 1.0 ) ) + lire( vec2( 1.0, 1.0 ) ) ) * 0.25, 1.0 );
		return;
	}
	vec3 c = lire( vec2( 0.0 ) ) * 0.25;
	c += ( lire( vec2( - 1.0, - 1.0 ) ) + lire( vec2( 1.0, - 1.0 ) ) + lire( vec2( - 1.0, 1.0 ) ) + lire( vec2( 1.0, 1.0 ) ) ) * 0.125;
	c += ( lire( vec2( 0.0, - 2.0 ) ) + lire( vec2( 0.0, 2.0 ) ) + lire( vec2( - 2.0, 0.0 ) ) + lire( vec2( 2.0, 0.0 ) ) ) * 0.0625;
	gl_FragColor = vec4( c, 1.0 );
}`;
// À l'arrêt, chaque image s'ajoute aux précédentes, à une fraction de point près
const AJOUTER = `
varying vec2 vU;
uniform sampler2D tImage;
uniform float part;
void main() { gl_FragColor = vec4( texelFetch( tImage, ivec2( gl_FragCoord.xy ), 0 ).rgb, part ); }`;
// Le reflet du sol de la salle secrète se pose sur celui de l'image d'avant, retrouvé là où il était (l'alpha dit à quelle hauteur est
// chaque point) : une lampe plus fine qu'un point du miroir ne s'y allume et ne s'y éteint plus à chaque pas
const SUIVRE = `
varying vec2 vU;
uniform sampler2D tImage, tAvant;
uniform mat4 versMonde, avant;
uniform vec3 oeil;
uniform float plancher, part;
void main() {
	vec4 c = texelFetch( tImage, ivec2( gl_FragCoord.xy ), 0 ), l = versMonde * vec4( vU, 1.0, 1.0 );
	vec3 d = normalize( l.xyz / l.w - oeil );
	if ( part < 1.0 && d.y > 0.004 ) {
		vec4 q = avant * vec4( oeil + d * min( ( plancher + c.a * 5.0 - oeil.y ) / d.y, 40.0 ), 1.0 );
		vec2 u = q.xy / q.w;
		if ( q.w > 0.0 && u == clamp( u, 0.0, 1.0 ) ) {
			vec4 h = textureLod( tAvant, u, 0.0 );
			c = mix( h, c, mix( part, max( part, 0.5 ), smoothstep( 0.06, 0.24, abs( h.a - c.a ) ) ) );      // autre chose est passé devant : on l'oublie plus vite
		}
	}
	gl_FragColor = c;
}`;
const ETALER = `
varying vec2 vU;
uniform sampler2D tImage, tSuite;
uniform vec2 pas;
uniform float part;
void main() {
	vec3 c = texture2D( tSuite, vU ).rgb * 0.25;
	c += ( texture2D( tSuite, vU + vec2( - 1.0, 0.0 ) * pas ).rgb + texture2D( tSuite, vU + vec2( 1.0, 0.0 ) * pas ).rgb + texture2D( tSuite, vU + vec2( 0.0, - 1.0 ) * pas ).rgb + texture2D( tSuite, vU + vec2( 0.0, 1.0 ) * pas ).rgb ) * 0.125;
	c += ( texture2D( tSuite, vU - pas ).rgb + texture2D( tSuite, vU + pas ).rgb + texture2D( tSuite, vU + vec2( - 1.0, 1.0 ) * pas ).rgb + texture2D( tSuite, vU + vec2( 1.0, - 1.0 ) * pas ).rgb ) * 0.0625;
	gl_FragColor = vec4( mix( texture2D( tImage, vU ).rgb, c, part ), 1.0 );
}`;

export class Pellicule {
  constructor(renderer, telephone) {
    this.renderer = renderer;
    this.niveaux = telephone ? 3 : 5;
    const large = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
    this.type = large ? THREE.HalfFloatType : THREE.UnsignedByteType;
    this.bords = telephone ? 2 : 4;
    const gl = renderer.getContext();
    this.finesse = large ? Math.min(8, ...[gl.RGBA16F, gl.R11F_G11F_B10F].map(f => gl.getInternalformatParameter(gl.RENDERBUFFER, f, gl.SAMPLES)?.[0] ?? 4)) : 4;      // le lissage le plus fin que cette carte graphique sache faire
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.feuille = new THREE.Mesh(geo, null);
    this.feuille.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(this.feuille);
    this.photos = { value: 1 };
    this.legere = !telephone && renderer.extensions.has('EXT_color_buffer_float');
    const mat = (fragmentShader, uniforms) => new THREE.ShaderMaterial({ vertexShader: PLEIN, fragmentShader, uniforms, depthTest: false, depthWrite: false });
    this.tirage = mat(TIRAGE, { racine: commun.racine, photos: this.photos, tImage: { value: null }, tHalo: { value: null }, halo: { value: 0.055 }, fondu: { value: 1 }, taille: { value: new THREE.Vector2(1, 1) } });
    this.reduire = mat(REDUIRE, { racine: commun.racine, photos: this.photos, tImage: { value: null }, pas: { value: new THREE.Vector2() }, premier: { value: 1 } });
    this.etaler = mat(ETALER, { tImage: { value: null }, tSuite: { value: null }, pas: { value: new THREE.Vector2() }, part: { value: 0.6 } });
    this.ajouter = mat(AJOUTER, { tImage: { value: null }, part: { value: 1 } });
    Object.assign(this.ajouter, { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
    this.suivi = mat(SUIVRE, { tImage: { value: null }, tAvant: { value: null }, versMonde: { value: new THREE.Matrix4() }, avant: { value: new THREE.Matrix4() }, oeil: { value: new THREE.Vector3() }, plancher: { value: 0 }, part: { value: 1 } });
    this.halo = true;
    this.compacte = large; commun.racine.value = +large;
  }
  // 32 bits par point partout : la racine de la lumière ; dans la salle secrète, où des lueurs s'ajoutent les unes aux autres, de petits
  // nombres à virgule (sans alpha : elle n'a pas de photo). Un téléphone garde là le format large
  ranger(compacte) {
    compacte &&= this.type === THREE.HalfFloatType;
    if (compacte === this.compacte) return;
    this.compacte = compacte; commun.racine.value = +compacte;
    this.dimensionner(this.w, this.h);
  }
  dimensionner(w, h) {
    this.w = w; this.h = h;
    this.image?.dispose(); this.neuve?.dispose(); this.somme?.dispose(); this.neuve = this.somme = null;
    this.photos.value = +(this.compacte || !this.legere);
    const bords = this.bords === 4 && !this.compacte && w * h < 1e6 ? this.finesse : this.bords; this.fine = bords > this.bords;      // la salle secrète dans une fenêtre étroite : ses traits fins y scintillent, et une petite image coûte peu à lisser
    this.image = new THREE.WebGLRenderTarget(w, h, { ...(this.compacte ? { type: 'UNSIGNED_INT_2_10_10_10_REV', internalFormat: 'RGB10_A2' } : this.legere ? { type: this.type, format: THREE.RGBFormat, internalFormat: 'R11F_G11F_B10F' } : { type: this.type }), samples: bords, resolveDepthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    for (const r of [...(this.bas ?? []), ...(this.hauts ?? [])]) r.dispose();
    this.bas = []; this.hauts = [];
    for (let i = 0; i < this.niveaux; i++) {
      w = Math.max(2, w >> (i ? 1 : 2)); h = Math.max(2, h >> (i ? 1 : 2));      // le halo est flou : il part du quart de l'image
      const cible = () => new THREE.WebGLRenderTarget(w, h, { type: this.type, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
      this.bas.push(cible());
      if (i < this.niveaux - 1) this.hauts.push(cible());
    }
    this.tirage.uniforms.taille.value.set(this.w, this.h);
  }
  // vue : du monde à cette image ; oeil : d'où elle est prise, sous le sol ; part : ce qu'elle pèse, moins à l'arrêt, où rien ne doit frémir
  suivre(image, vue, oeil, plancher, part) {
    const { width: w, height: h } = image, u = this.suivi.uniforms;
    if (this.reflets?.[0].width !== w || this.reflets[0].height !== h) {
      this.reflets?.forEach(r => r.dispose());
      this.reflets = [0, 1].map(() => new THREE.WebGLRenderTarget(w, h, { type: this.type, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }));
      this.suite = 0;
    } else if (plancher !== u.plancher.value || oeil.distanceTo(u.oeil.value) > 0.6) this.suite = 0;      // un autre étage, un saut : on repart de rien
    u.part.value = Math.max(part, 1 / ++this.suite);
    const [avant, neuf] = this.reflets.reverse();
    u.tImage.value = image.texture; u.tAvant.value = avant.texture; u.oeil.value.copy(oeil); u.plancher.value = plancher; u.versMonde.value.copy(vue).invert();
    this.poser(this.suivi, neuf);
    u.avant.value.copy(vue);
    return neuf.texture;
  }
  poser(mat, cible) { this.feuille.material = mat; this.renderer.setRenderTarget(cible); this.renderer.render(this.scene, this.camera); }
  // part : ce que cette image pèse dans la somme des précédentes ; 0, elle va droit à l'écran
  rendre(scene, camera, part = 0) {
    const { renderer, bas, hauts } = this;
    renderer.setRenderTarget(this.image);
    renderer.clear();
    renderer.render(scene, camera);
    const t = this.tirage.uniforms;
    if (this.halo && this.type === THREE.HalfFloatType) {
      const r = this.reduire.uniforms, e = this.etaler.uniforms;
      let source = this.image;
      bas.forEach((cible, i) => { r.tImage.value = source.texture; r.pas.value.set(1 / source.width, 1 / source.height); r.premier.value = i ? 0 : 1; this.poser(this.reduire, cible); source = cible; });
      for (let i = hauts.length - 1; i >= 0; i--) { e.tImage.value = bas[i].texture; e.tSuite.value = source.texture; e.pas.value.set(1 / source.width, 1 / source.height); this.poser(this.etaler, hauts[i]); source = hauts[i]; }
      t.tHalo.value = source.texture; t.halo.value = 0.055;
    } else t.halo.value = 0;
    t.tImage.value = this.image.texture;
    if (!part) return this.poser(this.tirage, null);
    const plate = type => new THREE.WebGLRenderTarget(this.w, this.h, { type, depthBuffer: false, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    this.neuve ??= plate(THREE.UnsignedByteType); this.somme ??= plate(this.type);
    const a = this.ajouter.uniforms;
    this.poser(this.tirage, this.neuve);
    a.tImage.value = this.neuve.texture; a.part.value = part; this.poser(this.ajouter, this.somme);
    a.tImage.value = this.somme.texture; a.part.value = 1; this.poser(this.ajouter, null);
  }
}
