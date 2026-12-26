// La pellicule : la scène est d'abord dessinée avec toute sa lumière (bien au-delà du blanc de l'écran), bords lissés ;
// puis un léger halo autour de ce qui éblouit, et le développement (courbe AgX, douce dans les hautes lumières).
// Les photos (alpha = 1) ne passent pas par la courbe : leurs couleurs sont celles du fichier.
import * as THREE from 'three';

const PLEIN = 'varying vec2 vU; void main() { vU = position.xy * 0.5 + 0.5; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
const DEPLIER = 'vec3 deplier( vec3 c ) { return c / max( 1.0 - max( c.r, max( c.g, c.b ) ), 0.004 ); }';

const TIRAGE = `
varying vec2 vU;
uniform sampler2D tImage, tHalo;
uniform float halo, fondu;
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
	vec3 x = deplier( s.rgb ), b = halo > 0.0 ? texture2D( tHalo, vU ).rgb : vec3( 0.0 );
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
uniform float premier;
${DEPLIER}
vec3 lire( vec2 d ) { vec4 c = texture2D( tImage, vU + d * pas ); return premier > 0.5 ? min( deplier( c.rgb ), 14.0 ) * ( 1.0 - 0.7 * c.a ) : c.rgb; }
void main() {
	vec3 c = lire( vec2( 0.0 ) ) * 0.25;
	c += ( lire( vec2( - 1.0, - 1.0 ) ) + lire( vec2( 1.0, - 1.0 ) ) + lire( vec2( - 1.0, 1.0 ) ) + lire( vec2( 1.0, 1.0 ) ) ) * 0.125;
	c += ( lire( vec2( 0.0, - 2.0 ) ) + lire( vec2( 0.0, 2.0 ) ) + lire( vec2( - 2.0, 0.0 ) ) + lire( vec2( 2.0, 0.0 ) ) ) * 0.0625;
	gl_FragColor = vec4( c, 1.0 );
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
    this.niveaux = telephone ? 4 : 6;
    const large = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
    this.type = large ? THREE.HalfFloatType : THREE.UnsignedByteType;
    this.bords = telephone ? 2 : 4;
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.feuille = new THREE.Mesh(geo, null);
    this.feuille.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(this.feuille);
    const mat = (fragmentShader, uniforms) => new THREE.ShaderMaterial({ vertexShader: PLEIN, fragmentShader, uniforms, depthTest: false, depthWrite: false });
    this.tirage = mat(TIRAGE, { tImage: { value: null }, tHalo: { value: null }, halo: { value: 0.055 }, fondu: { value: 1 }, taille: { value: new THREE.Vector2(1, 1) } });
    this.reduire = mat(REDUIRE, { tImage: { value: null }, pas: { value: new THREE.Vector2() }, premier: { value: 1 } });
    this.etaler = mat(ETALER, { tImage: { value: null }, tSuite: { value: null }, pas: { value: new THREE.Vector2() }, part: { value: 0.6 } });
    this.halo = true;
  }
  dimensionner(w, h) {
    this.w = w; this.h = h;
    this.image?.dispose();
    this.image = new THREE.WebGLRenderTarget(w, h, { type: this.type, samples: this.bords, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    for (const r of [...(this.bas ?? []), ...(this.hauts ?? [])]) r.dispose();
    this.bas = []; this.hauts = [];
    for (let i = 0; i < this.niveaux; i++) {
      w = Math.max(2, w >> 1); h = Math.max(2, h >> 1);
      const cible = () => new THREE.WebGLRenderTarget(w, h, { type: this.type, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
      this.bas.push(cible());
      if (i < this.niveaux - 1) this.hauts.push(cible());
    }
    this.tirage.uniforms.taille.value.set(this.w, this.h);
  }
  poser(mat, cible) { this.feuille.material = mat; this.renderer.setRenderTarget(cible); this.renderer.render(this.scene, this.camera); }
  rendre(scene, camera) {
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
    this.poser(this.tirage, null);
  }
}
