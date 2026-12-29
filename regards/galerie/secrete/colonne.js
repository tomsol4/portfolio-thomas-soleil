// La salle secrète : la colonne. Ses tubes et leur plasma sont dans MATIERE (secrete.js) ; ici, ce qui vit autour, dans le grand verre :
// un halo derrière elle, des volutes de lumière qui montent en tournant, et des étincelles.
import * as THREE from 'three';
import { commun, telephone, SORTIE } from '../musee.js?v=41';

const ADDITIF = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor };
const BAS = 1.30, HAUT = 3.20;      // la partie du verre que l'on voit

export function creer({ uniforms: u }) {
  const objet = new THREE.Group(), uniforms = { ...commun, centre: u.centre, vol: u.vol, flux: u.flux, souffle: u.souffle };
  const poser = (Genre, forme, vertexShader, fragmentShader, ordre) => {
    const m = new Genre(forme, new THREE.ShaderMaterial({ ...ADDITIF, uniforms, vertexShader, fragmentShader }));
    m.renderOrder = ordre; m.frustumCulled = false; objet.add(m);
  };
  const COULEUR = 'uniform float vol, flux, souffle; vec3 chaude( vec3 c ) { return mix( c, vec3( 0.52, 0.80, 1.0 ) * c.r, 0.5 * vol ); }';

  // le halo : un voile toujours de face, au milieu de la colonne ; ses tubes passent devant
  poser(THREE.Mesh, new THREE.PlaneGeometry(2, 2), `uniform vec3 centre; varying vec3 vP; varying vec2 vU;
    void main() {
      vec2 d = normalize( cameraPosition.xz - centre.xz + 1e-4 );
      vU = position.xy;
      vP = centre + vec3( d.y * position.x * 1.05, ${((BAS + HAUT) / 2).toFixed(2)} + position.y * 1.45, - d.x * position.x * 1.05 );
      gl_Position = projectionMatrix * viewMatrix * vec4( vP, 1.0 );
    }`, `${SORTIE} ${COULEUR} varying vec3 vP; varying vec2 vU;
    void main() {
      if ( miroir > 0.5 ) discard;
      vec2 b = 1.0 - vU * vU;
      float a = b.x * b.x * b.x / ( 1.0 + 9.0 * vU.x * vU.x ) * b.y * b.y * ( 0.8 + 0.2 * souffle ) * ( 1.0 + 0.6 * vol );
      sortir( chaude( vec3( 0.075, 0.024, 0.004 ) ) * a, vP.y );
    }`, 3);

  // les volutes : une nappe ronde entre les tubes et le verre. Le tour de la colonne se compte en cercle (cos, sin) : elle n'a pas de couture
  const nappe = new THREE.CylinderGeometry(0.315, 0.315, HAUT - BAS, 32, 1, true);
  poser(THREE.Mesh, nappe, `uniform vec3 centre; varying vec3 vP, vQ;
    void main() { vQ = position; vP = position + centre + vec3( 0.0, ${((BAS + HAUT) / 2).toFixed(2)}, 0.0 ); gl_Position = projectionMatrix * viewMatrix * vec4( vP, 1.0 ); }`, `${SORTIE} ${COULEUR} varying vec3 vP, vQ;
    void main() {
      if ( miroir > 0.5 ) discard;
      vec2 c = normalize( vQ.xz ), v = normalize( cameraPosition.xz - vP.xz );
      float y = vQ.y * 3.2 - flux * 0.42, tour = vQ.y * 2.2 - flux * 0.16;
      c = mat2( cos( tour ), sin( tour ), - sin( tour ), cos( tour ) ) * c;
      float onde = sin( c.x * 2.6 + y + 1.4 * sin( c.y * 2.1 - y * 0.63 ) ) + 0.6 * sin( c.y * 4.3 - y * 1.7 + 1.9 * c.x );
      float fil = 1.0 / ( 1.0 + 22.0 * onde * onde ), face = abs( dot( normalize( vQ.xz ), v ) );
      float a = fil * smoothstep( 0.0, 0.5, face ) * smoothstep( 0.95, 0.60, abs( vQ.y ) );
      sortir( chaude( vec3( 0.17, 0.056, 0.008 ) ) * a * ( 1.0 + 0.8 * vol ), vP.y );
    }`, 3);

  // les étincelles : elles montent en tournant, naissent et s'éteignent en douceur
  const N = telephone ? 36 : 90, graines = new Float32Array(N * 3), points = new THREE.BufferGeometry();
  for (let i = 0; i < N * 3; i++) graines[i] = Math.random();
  points.setAttribute('position', new THREE.BufferAttribute(graines, 3));
  poser(THREE.Points, points, `uniform vec3 centre; uniform float flux, vol; varying float vA;
    void main() {
      float vie = fract( position.y + flux * ( 0.030 + 0.045 * position.z ) ), a = position.x * 6.2832 + flux * ( 0.10 + 0.25 * position.z ) + vie * 2.0, r = 0.285 + 0.085 * fract( position.z * 7.0 ) + 0.015 * sin( vie * 17.0 + position.x * 40.0 );
      vec4 q = viewMatrix * vec4( centre + vec3( r * cos( a ), mix( ${BAS.toFixed(2)}, ${HAUT.toFixed(2)}, vie ), r * sin( a ) ), 1.0 );
      gl_Position = projectionMatrix * q;
      float taille = ( 5.0 + 6.0 * position.z ) / max( - q.z, 0.3 ), vue = clamp( taille, 1.6, 7.0 );
      gl_PointSize = vue;
      vA = smoothstep( 0.0, 0.12, vie ) * smoothstep( 1.0, 0.70, vie ) * ( 0.75 + 0.25 * sin( vie * 40.0 + position.x * 60.0 ) ) * min( 1.0, taille * taille / ( vue * vue ) ) * ( 1.0 + 0.6 * vol );
    }`, `${SORTIE} ${COULEUR} varying float vA;
    void main() { if ( miroir > 0.5 ) discard; sortir( chaude( vec3( 1.7, 0.72, 0.20 ) ) * vA * smoothstep( 0.5, 0.05, length( gl_PointCoord - 0.5 ) ), 0.0 ); }`, 3);

  // le chemin parcouru, et non le temps multiplié par la vitesse : quand elle change, rien ne saute
  return { objet, animer(dt, vol) { u.flux.value += dt * (1 + 5 * vol); } };
}
