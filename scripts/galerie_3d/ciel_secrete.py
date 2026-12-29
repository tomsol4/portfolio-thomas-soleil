"""La salle secrète : le ciel de sa voûte, peint une fois dans regards/galerie/secrete/ciel.webp.

    python scripts/galerie_3d/ciel_secrete.py

À gauche, la Voie lactée et sa poussière ; à droite, ce que la poussière laisse passer des étoiles. Les étoiles, elles, sont posées
par regards/galerie/secrete/voute.js : ce dessin-ci demande plus de dix secondes à la carte graphique, on ne le fait donc pas chez
le visiteur. COEUR et AXE sont les mêmes que dans voute.js.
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

COTE = 1536
CIEL = r"""
varying vec2 vU;
uniform vec3 coeur, axe, long1;
uniform float cache;
float h( vec3 p ) { p = fract( p * vec3( 0.1031, 0.1030, 0.0973 ) ); p += dot( p, p.yxz + 33.33 ); return fract( ( p.x + p.y ) * p.z ); }
float n3( vec3 p ) {
	vec3 i = floor( p ), f = p - i; f = f * f * f * ( f * ( f * 6.0 - 15.0 ) + 10.0 );
	vec2 e = vec2( 0.0, 1.0 );
	return mix( mix( mix( h( i ), h( i + e.yxx ), f.x ), mix( h( i + e.xyx ), h( i + e.yyx ), f.x ), f.y ), mix( mix( h( i + e.xxy ), h( i + e.yxy ), f.x ), mix( h( i + e.xyy ), h( i + 1.0 ), f.x ), f.y ), f.z );
}
const mat3 TOUR = mat3( 0.00, 1.60, 1.20, - 1.60, 0.72, - 0.96, - 1.20, - 0.96, 1.28 );
float nuees( vec3 p, float dur ) { float s = 0.0, f = 0.5, t = 0.0; for ( int i = 0; i < 8; i ++ ) { s += f * n3( p ); t += f; p = TOUR * p + 11.3; f *= dur; } return s / t; }
float cretes( vec3 p ) { float s = 0.0, f = 0.5, t = 0.0; for ( int i = 0; i < 8; i ++ ) { float a = 1.0 - abs( 2.0 * n3( p ) - 1.0 ); s += f * a * a; t += f; p = TOUR * p + 5.7; f *= 0.56; } return s / t; }
void main() {
	vec2 p = vU * 1.10;
	float r2 = dot( p, p );
	vec3 d = vec3( 2.0 * p.x, 1.0 - r2, 2.0 * p.y ) / ( 1.0 + r2 );
	vec3 tord = vec3( nuees( d * 2.3 + 5.0, 0.5 ), nuees( d * 2.3 + 25.0, 0.5 ), nuees( d * 2.3 + 45.0, 0.5 ) ) - 0.5, q = d + 0.42 * tord;
	float s = asin( clamp( dot( d, axe ), - 1.0, 1.0 ) ) + 0.10 * tord.x, l = atan( dot( d, long1 ), dot( d, coeur ) );
	float bulbe = exp( - l * l / 0.30 ), loin = 0.45 + 0.55 * exp( - l * l / 2.4 );
	float large = 0.115 + 0.10 * bulbe, bande = exp( - s * s / ( large * large ) ), halo = exp( - s * s / 0.13 );
	// la lumière des étoiles trop serrées pour qu'on les sépare, en nuages
	float amas = smoothstep( 0.30, 0.74, nuees( q * 5.0 + 3.0, 0.56 ) ), fin = nuees( q * 19.0, 0.62 );
	float lait = loin * ( bande * ( 0.22 + 1.15 * amas ) * ( 0.70 + 0.6 * fin ) + halo * 0.16 * ( 0.4 + amas ) ) + bulbe * exp( - s * s / 0.022 ) * 0.75;
	// la poussière, devant : une grande faille au milieu, qui se déchire en filaments
	float faille = exp( - pow( abs( s - 0.030 * sin( l * 4.0 + 1.0 ) - 0.012 ) / ( 0.050 + 0.035 * tord.y + 0.02 * bulbe ), 2.0 ) ), voiles = exp( - s * s / 0.045 );
	float fil = cretes( q * 4.6 + 17.0 ), grain = nuees( q * 12.0 + 31.0, 0.60 );
	float poussiere = faille * smoothstep( 0.22, 0.62, 0.55 * fil + 0.55 * grain ) * 2.3 + voiles * smoothstep( 0.50, 0.86, fil * ( 0.62 + 0.75 * grain ) ) * 1.9;
	vec3 passe = exp( - poussiere * vec3( 0.98, 1.22, 1.48 ) );
	vec3 teinte = mix( vec3( 0.50, 0.69, 1.05 ), vec3( 0.98, 0.77, 0.60 ), clamp( bulbe * 1.15 * exp( - s * s / 0.06 ) + 0.22 * bande, 0.0, 1.0 ) );
	// les nébuleuses : quelques taches d'hydrogène, le long de la bande
	float rose = smoothstep( 0.60, 0.80, nuees( d * 7.5 + 71.0, 0.52 ) ) * exp( - s * s / 0.028 ) * ( 0.35 + 0.65 * fin );
	float bas = pow( 1.0 - max( d.y, 0.0 ), 2.5 ), vaste = nuees( d * 1.7 + 90.0, 0.5 );
	vec3 fond = mix( vec3( 0.0018, 0.0036, 0.0105 ), vec3( 0.0034, 0.0080, 0.0190 ), bas ) * ( 0.65 + 0.7 * vaste ) + vec3( 0.0050, 0.0018, 0.0060 ) * smoothstep( 0.45, 0.75, vaste ) * halo;
	vec3 c = fond * ( 0.45 + 0.55 * passe ) + teinte * lait * passe * 0.078 + vec3( 0.95, 0.20, 0.42 ) * rose * 0.042 * ( 0.35 + 0.65 * passe );
	gl_FragColor = vec4( cache > 0.5 ? vec3( mix( 1.0, passe.g, 0.85 ) ) : pow( c * 4.0, vec3( 1.0 / 2.2 ) ), 1.0 );      // à droite : ce que la poussière laisse passer des étoiles
}"""
PAGE = r"""async ({ ciel, cote }) => {
  const THREE = await import('/regards/galerie/lib/three.module.min.js'), renderer = new THREE.WebGLRenderer({ preserveDrawingBuffer: true });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.setPixelRatio(1); renderer.setSize(cote * 2, cote, false); renderer.autoClear = false;
  const vers = (s, z) => new THREE.Vector3(-Math.sin(s * Math.PI / 10) * Math.sin(z), Math.cos(z), -Math.cos(s * Math.PI / 10) * Math.sin(z));
  const coeur = vers(8.5, 1.17), axe = new THREE.Vector3().crossVectors(coeur, vers(4.6, 0.75)).normalize(), long1 = new THREE.Vector3().crossVectors(axe, coeur), cache = { value: 0 };
  const scene = new THREE.Scene(), m = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)),
    new THREE.ShaderMaterial({ depthTest: false, uniforms: { coeur: { value: coeur }, axe: { value: axe }, long1: { value: long1 }, cache }, vertexShader: 'varying vec2 vU; void main() { vU = position.xy; gl_Position = vec4( position.xy, 0.0, 1.0 ); }', fragmentShader: ciel }));
  m.frustumCulled = false; scene.add(m);
  for (const k of [0, 1]) { cache.value = k; renderer.setViewport(k * cote, 0, cote, cote); renderer.setScissor(k * cote, 0, cote, cote); renderer.setScissorTest(true); renderer.render(scene, new THREE.Camera()); }
  return renderer.domElement.toDataURL('image/png');
}"""

if __name__ == '__main__':
    with local_site() as base, sync_playwright() as p:
        nav = p.chromium.launch(executable_path=CHROME, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
        page = nav.new_page()
        page.goto(base + '/robots.txt')
        url = page.evaluate(PAGE, {'ciel': CIEL, 'cote': COTE})
        nav.close()
    image = Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))).convert('RGB')
    sortie = ROOT / 'regards/galerie/secrete/ciel.webp'
    image.save(sortie, quality=88, method=6)
    print(f'  ciel.webp : {image.width} × {image.height}, {sortie.stat().st_size / 1e3:.0f} ko')
