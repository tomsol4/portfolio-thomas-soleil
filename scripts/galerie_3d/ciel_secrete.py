"""La salle secrète : le ciel de sa voûte, peint une fois dans regards/galerie/secrete/ciel.webp.

    python scripts/galerie_3d/ciel_secrete.py

À gauche, la Voie lactée, ses poussières et ses nébuleuses ; à droite, ce que la poussière laisse passer des étoiles. Les étoiles,
elles, sont posées par regards/galerie/secrete/voute.js : ce dessin-ci demande une quinzaine de secondes à la carte graphique,
on ne le fait donc pas chez le visiteur. COEUR et AXE sont les mêmes que dans voute.js.
"""
import base64
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / '.tools' / 'python')]
from support import CHROME, local_site
from PIL import Image
from playwright.sync_api import sync_playwright

COTE = 2048
CIEL = r"""
varying vec2 vU;
uniform vec3 coeur, axe, long1, nebuleuse, galaxie;
uniform float cache;
vec3 g3( vec3 p ) { p = fract( p * vec3( 0.1031, 0.1030, 0.0973 ) ); p += dot( p, p.yxz + 33.33 ); return fract( ( p.xxy + p.yxx ) * p.zyx ) * 2.0 - 1.0; }
#define COIN( o ) dot( g3( i + o ), f - o )
float n3( vec3 p ) {
	vec3 i = floor( p ), f = p - i, u = f * f * f * ( f * ( f * 6.0 - 15.0 ) + 10.0 );
	vec2 e = vec2( 0.0, 1.0 );
	return 1.5 * mix( mix( mix( COIN( e.xxx ), COIN( e.yxx ), u.x ), mix( COIN( e.xyx ), COIN( e.yyx ), u.x ), u.y ), mix( mix( COIN( e.xxy ), COIN( e.yxy ), u.x ), mix( COIN( e.xyy ), COIN( e.yyy ), u.x ), u.y ), u.z );
}
const mat3 TOUR = mat3( 0.00, 1.60, 1.20, - 1.60, 0.72, - 0.96, - 1.20, - 0.96, 1.28 );
// des nuées (autour de zéro), des crêtes (de 0 à 1) : à chaque tour de boucle, deux fois plus fines
float nuees( vec3 p, int tours, float dur ) { float s = 0.0, f = 0.5; for ( int i = 0; i < tours; i ++ ) { s += f * n3( p ); p = TOUR * p + 11.3; f *= dur; } return s; }
float cretes( vec3 p, int tours, float dur ) { float s = 0.0, f = 0.5, t = 0.0, w = 1.0; for ( int i = 0; i < tours; i ++ ) { float a = 1.0 - abs( n3( p ) ); a *= a; s += f * a * w; t += f; w = clamp( a * 1.6, 0.0, 1.0 ); p = TOUR * p + 5.7; f *= dur; } return s / t; }
vec3 tordre( vec3 p, float k ) { return p + k * vec3( nuees( p + 5.0, 5, 0.5 ), nuees( p + 25.0, 5, 0.5 ), nuees( p + 45.0, 5, 0.5 ) ); }
float gauss( float x ) { return exp( - x * x ); }

void main() {
	vec2 p = vU * 1.10;
	float r2 = dot( p, p );
	vec3 d = vec3( 2.0 * p.x, 1.0 - r2, 2.0 * p.y ) / ( 1.0 + r2 );
	// le long de la bande (l), en travers (s) ; g : le même point, tourné comme la Galaxie
	vec3 g = vec3( dot( d, coeur ), dot( d, long1 ), dot( d, axe ) );
	float l = atan( g.y, g.x ), s0 = asin( clamp( g.z, - 1.0, 1.0 ) );
	vec3 w = tordre( g * 2.2 + 3.0, 0.45 );
	float ample = nuees( g * 1.9 + 60.0, 4, 0.5 ), s = s0 + 0.035 * sin( l * 3.1 + 0.6 ) + 0.09 * nuees( g * 2.6 + 80.0, 4, 0.5 );
	float bulbe = exp( - 1.9 * sqrt( l * l / 0.16 + s * s / 0.030 + 0.03 ) ) * 1.35, bras = 0.42 + 0.58 * exp( - l * l / 1.1 ) + 0.30 * gauss( ( l - 1.55 ) / 0.42 );

	// les étoiles trop serrées pour qu'on les sépare : un disque mince, une brume autour, et des nuages d'étoiles
	float amas = smoothstep( - 0.28, 0.42, nuees( w * vec3( 1.7, 1.7, 2.6 ), 9, 0.55 ) ), grain = nuees( w * 9.0 + 7.0, 7, 0.62 );
	float disque = exp( - abs( s ) / 0.090 ) * bras * ( 0.12 + 1.45 * amas * amas ) * ( 1.0 + 0.9 * grain ), brume = exp( - abs( s ) / 0.22 ) * bras * ( 0.05 + 0.10 * amas );
	float lait = max( disque + brume + 1.35 * bulbe * ( 0.75 + 0.5 * amas + 0.4 * grain ), 0.0 );

	// la poussière, devant : étirée le long de la bande, déchirée en filaments ; près du cœur, des coulées s'en échappent
	vec3 z = tordre( g * vec3( 3.0, 3.0, 5.6 ) + 17.0, 0.55 );
	float corps = nuees( z, 11, 0.56 ), fil = cretes( z * 1.35 + 9.0, 10, 0.60 ), finesse = cretes( z * 4.6 + 31.0, 8, 0.62 );
	float faille = gauss( ( s + 0.012 ) / ( 0.040 + 0.022 * exp( - l * l / 0.5 ) ) ), voisin = exp( - abs( s ) / 0.12 );
	float tau = faille * 2.3 * exp( 3.4 * corps ) * smoothstep( 0.22, 0.72, fil + 0.55 * corps ) + voisin * 2.4 * smoothstep( 0.42, 0.95, fil + 0.55 * corps ) * ( 0.55 + 0.9 * finesse );
	vec3 k = tordre( vec3( g.y * 4.4 - g.z * 2.0, g.z * 2.6, g.x * 2.0 ) + 70.0, 0.9 );
	float coulees = gauss( ( l - 0.10 ) / 0.34 ) * smoothstep( 0.02, 0.10, s0 ) * exp( - max( s0 - 0.08, 0.0 ) / 0.16 );
	tau += coulees * 2.0 * smoothstep( 0.62, 1.0, cretes( k, 9, 0.60 ) + 0.4 * corps ) * ( 0.3 + finesse );

	// les nébuleuses de la bande : de l'hydrogène rouge, là où la poussière est épaisse, et des reflets bleus tout contre
	float foyer = smoothstep( 0.20, 0.52, nuees( g * vec3( 7.5, 7.5, 9.0 ) + 71.0, 3, 0.5 ) ) * exp( - s * s / 0.012 );
	float voiles = cretes( tordre( g * 13.0 + 40.0, 0.6 ), 8, 0.60 );
	vec3 gaz = vec3( 1.00, 0.17, 0.30 ) * foyer * ( 0.25 + 1.5 * voiles * voiles ) * 0.60;
	gaz += vec3( 0.26, 0.48, 1.00 ) * smoothstep( 0.24, 0.55, nuees( g * 8.5 + 130.0, 3, 0.5 ) ) * exp( - s * s / 0.020 ) * ( 0.3 + voiles ) * 0.22;
	gaz += vec3( 0.80, 0.16, 0.24 ) * smoothstep( 0.30, 0.90, cretes( tordre( g * 2.4 + 200.0, 0.7 ), 8, 0.55 ) ) * exp( - s * s / 0.10 ) * 0.055;

	// la grande nébuleuse, à gauche de la colonne quand on entre : une coque rouge, un cœur bleu-vert, des piliers sombres
	vec3 ne = normalize( cross( vec3( 0.0, 1.0, 0.0 ), nebuleuse ) ), nh = cross( nebuleuse, ne );
	vec2 a = vec2( dot( d, ne ), dot( d, nh ) ) / 0.16;
	float devant = step( 0.0, dot( d, nebuleuse ) ), tauN = 0.0;
	if ( devant * dot( a, a ) > 0.0 && dot( a, a ) < 16.0 ) {
		vec3 q = tordre( vec3( a * 1.15, 4.0 ), 0.75 );
		vec2 b = a + vec2( 0.25, - 0.15 ) + 1.25 * vec2( nuees( vec3( a * 0.75, 9.0 ), 7, 0.55 ), nuees( vec3( a * 0.75, 19.0 ), 7, 0.55 ) );
		float r = length( vec2( b.x * 0.80 + b.y * 0.42, ( b.y - b.x * 0.36 ) * 1.25 ) ), f1 = cretes( q * 1.1, 10, 0.60 ), f2 = cretes( q * 2.9 + 8.0, 9, 0.62 ), n = nuees( q * 1.2 + 30.0, 9, 0.56 );
		float coque = gauss( ( r - 0.78 ) / 0.34 ) * ( 0.10 + 1.7 * f1 * f1 * ( 0.35 + f2 ) ), dedans = exp( - r * r * 2.4 ) * ( 0.50 + 0.9 * n + 0.8 * f2 ), dehors = exp( - r * 1.75 ) * ( 0.35 + 1.0 * f1 );
		gaz += vec3( 1.00, 0.20, 0.27 ) * ( coque * 0.95 + dehors * 0.42 ) + vec3( 0.24, 0.66, 0.86 ) * max( dedans, 0.0 ) * 1.05 + vec3( 1.0, 0.86, 0.70 ) * exp( - r * r * 16.0 ) * 0.9 + vec3( 1.0, 0.56, 0.24 ) * coque * f2 * f2 * 0.65;
		tauN = 3.4 * smoothstep( 0.02, 0.50, n + 0.30 * f1 - 0.12 ) * smoothstep( 0.12, 0.60, r ) * smoothstep( 2.3, 0.9, r ) * ( 0.4 + f2 );
	}
	// une petite galaxie spirale, loin de la bande
	vec3 ge = normalize( cross( vec3( 0.3, 1.0, 0.1 ), galaxie ) ), gh = cross( galaxie, ge );
	vec2 c2 = vec2( dot( d, ge ), dot( d, gh ) ) / 0.040; c2 = vec2( c2.x, c2.y * 2.6 );
	float rg = length( c2 ), spire = 0.5 + 0.5 * cos( 2.0 * atan( c2.y, c2.x ) - 5.2 * log( rg + 0.12 ) ), petite = step( 0.0, dot( d, galaxie ) ) * step( rg, 5.0 );
	vec3 spirale = petite * ( vec3( 1.0, 0.80, 0.56 ) * exp( - rg * rg * 9.0 ) * 1.5 + mix( vec3( 0.95, 0.78, 0.62 ), vec3( 0.46, 0.62, 1.0 ), smoothstep( 0.1, 0.9, rg ) ) * exp( - rg * 1.9 ) * ( 0.25 + 1.0 * spire * spire ) * ( 1.0 + 0.8 * nuees( vec3( c2 * 3.0, 2.0 ), 5, 0.6 ) ) );

	vec3 passe = exp( - tau * vec3( 0.62, 0.92, 1.30 ) ), passeN = exp( - tauN * vec3( 0.70, 0.95, 1.20 ) );
	vec3 teinte = mix( vec3( 0.60, 0.74, 1.06 ), vec3( 1.10, 0.80, 0.52 ), clamp( 1.7 * bulbe + 0.34 * exp( - abs( s ) / 0.10 ) * exp( - l * l / 1.4 ), 0.0, 1.0 ) );
	// le noir du ciel n'est jamais vide : des bleus profonds, un peu de violet, des voiles à peine visibles
	float cirrus = cretes( tordre( g * 1.5 + 150.0, 0.8 ), 9, 0.58 );
	vec3 fond = vec3( 0.0010, 0.0034, 0.0125 ) * ( 1.0 + 1.1 * ample ) + vec3( 0.0016, 0.0040, 0.0105 ) * smoothstep( 0.40, 1.0, cirrus ) + vec3( 0.0032, 0.0010, 0.0060 ) * smoothstep( - 0.05, 0.45, nuees( g * 1.3 + 111.0, 5, 0.5 ) );
	vec3 c = fond + ( teinte * lait * 0.31 * passe + gaz * 0.26 * ( 0.30 + 0.70 * passe ) ) * passeN + spirale * 0.22;
	c = c / ( 1.0 + 0.9 * max( c.r, max( c.g, c.b ) ) );
	gl_FragColor = vec4( cache > 0.5 ? vec3( mix( 1.0, passe.g * passeN.g, 0.94 ) ) : pow( max( c, 0.0 ) * 2.0, vec3( 1.0 / 2.4 ) ), 1.0 );
}"""
PAGE = r"""async ({ ciel, cote, k, n }) => {
  // un carreau à la fois : la carte graphique abandonne un dessin qui lui prend plus de deux secondes
  if (!window.peintre) {
    const THREE = await import('/regards/galerie/lib/three.module.min.js'), renderer = new THREE.WebGLRenderer({ preserveDrawingBuffer: true });
    renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.setPixelRatio(1); renderer.setSize(cote * 2, cote, false); renderer.autoClear = false;
    const vers = (s, z) => new THREE.Vector3(-Math.sin(s * Math.PI / 10) * Math.sin(z), Math.cos(z), -Math.cos(s * Math.PI / 10) * Math.sin(z));
    const coeur = vers(8.5, 1.17), axe = new THREE.Vector3().crossVectors(coeur, vers(4.6, 0.75)).normalize(), long1 = new THREE.Vector3().crossVectors(axe, coeur), cache = { value: 0 };
    const uniforms = { coeur: { value: coeur }, axe: { value: axe }, long1: { value: long1 }, nebuleuse: { value: vers(12.25, 1.17) }, galaxie: { value: vers(15.6, 0.80) }, cache };
    const scene = new THREE.Scene(), m = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)),
      new THREE.ShaderMaterial({ depthTest: false, uniforms, vertexShader: 'varying vec2 vU; void main() { vU = position.xy; gl_Position = vec4( position.xy, 0.0, 1.0 ); }', fragmentShader: ciel }));
    m.frustumCulled = false; scene.add(m);
    window.peintre = { renderer, scene, cache, camera: new THREE.Camera() };
  }
  const { renderer, scene, cache, camera } = window.peintre, gl = renderer.getContext(), t = cote / n, x = k % n, y = Math.floor(k / n);
  for (const c of [0, 1]) {
    cache.value = c; renderer.setViewport(c * cote, 0, cote, cote); renderer.setScissor(c * cote + x * t, y * t, t, t); renderer.setScissorTest(true); renderer.render(scene, camera);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
  }
  return k === n * n - 1 ? renderer.domElement.toDataURL('image/png') : gl.getError();
}"""

if __name__ == '__main__':
    n = COTE // 256
    with local_site() as base, sync_playwright() as p:
        # par OpenGL : l'autre voie (Direct3D) met près de deux minutes à préparer ce dessin
        nav = p.chromium.launch(executable_path=CHROME, args=['--use-angle=gl', '--enable-gpu', '--ignore-gpu-blocklist'])
        page = nav.new_page()
        page.on('console', lambda m: m.type == 'error' and 'Failed to load' not in m.text and print(m.text[:1500]))
        page.goto(base + '/robots.txt')
        for k in range(n * n): url = page.evaluate(PAGE, {'ciel': CIEL, 'cote': COTE, 'k': k, 'n': n})
        nav.close()
    image = Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))).convert('RGB')
    sortie = ROOT / 'regards/galerie/secrete/ciel.webp'
    image.save(sortie, quality=88, method=6)
    print(f'  ciel.webp : {image.width} × {image.height}, {sortie.stat().st_size / 1e3:.0f} ko')
