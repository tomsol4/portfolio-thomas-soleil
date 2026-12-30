// L'hiver. Toucher la console de la salle secrète fait voyager dans le temps (secrete.js) ; en ressortant, il neige sur le cloître.
// La toucher encore ramène l'été. Rien n'est chargé avant. Chaque matière concernée reçoit une seconde tenue : la même, où
// des bouts de shader prennent la place des repères « //@… » de musee.js. Couvent, La Garde et Messe ne changent pas.
import * as THREE from 'three';
import { commun, telephone, SORTIE } from './musee.js?v=43';
import { calme } from './visite.js?v=43';

const borne = (v, a, b) => Math.min(b, Math.max(a, v));
const PAS = telephone ? 70 : 140, FOULEE = 0.42;

// ---------- Ce qui se glisse dans les matières ----------
const OUTILS = `
const vec3 NEIGE = vec3( 0.90, 0.93, 0.97 );
// un ciel couvert, sans soleil franc, un peu bleu : dans la cour et l'entrée ; passé la porte des salles, rien n'a changé
vec3 hivernal( vec3 J, vec3 p ) {
	float l = dot( J, LUMA ) / max( dot( jour, LUMA ), 1e-4 ), dehors = ( 1.0 - smoothstep( 9.6, 11.2, abs( p.x ) ) ) * ( 1.0 - smoothstep( 11.2, 13.0, p.z ) );
	return J * mix( vec3( 1.0 ), vec3( 0.94, 0.99, 1.06 ) * 3.0 / ( 1.0 + 4.0 * l ), dehors );
}
float bruit( vec2 p ) { vec2 i = floor( p ), f = p - i; f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( h1( i ), h1( i + vec2( 1.0, 0.0 ) ), f.x ), mix( h1( i + vec2( 0.0, 1.0 ) ), h1( i + 1.0 ), f.x ), f.y ); }
float congeres( vec2 p ) { return bruit( p * 0.8 ) * 0.55 + bruit( p * 2.3 + 7.0 ) * 0.28 + bruit( p * 6.1 + 3.0 ) * 0.17; }
// où elle tient : à plat, sous le ciel ; le vent en pousse un peu sous les arches
float neige( vec3 p, vec3 n, float b ) {
	float d = max( abs( p.x ), abs( p.z ) ), ici = p.y > 5.0 ? step( d, 7.4 ) : smoothstep( 0.0, 0.40, 6.25 + ( b - 0.5 ) * 1.9 - d );
	if ( d < 3.56 && p.y < 0.005 ) return 1.0;      // le bord du bassin
	return ici * smoothstep( 0.20, 0.60, n.y + ( b - 0.5 ) * 0.3 );
}
`;
const JOUR = 'J = hivernal( J, vP );';
const COUR = {
  jour: JOUR,
  reflet: 'if ( miroir > 0.5 ) { sortir( mix( albedo, NEIGE, neige( vP, normalize( vN ), 0.5 ) ) * ( J + A ), vP.y ); return; }',
  neige: `{
		float b = congeres( vP.xz ), m = neige( vP, n, b );
		if ( m > 0.0 ) {
			const float e = 0.05;
			vec2 g = vec2( congeres( vP.xz + vec2( e, 0.0 ) ) - b, congeres( vP.xz + vec2( 0.0, e ) ) - b ) / e;
			float grain = h1( floor( vP.xz * 260.0 ) ), pres = 1.0 - smoothstep( 1.5, 6.0, length( cameraPosition - vP ) );
			vec3 blanc = NEIGE * ( J + A ) * ( 0.92 + 0.16 * b ) * clamp( 1.0 - dot( g, vec2( 0.13, 0.09 ) ), 0.82, 1.14 ) * ( 1.0 + ( grain - 0.5 ) * 0.10 * pres );
			blanc += ( J + A ) * step( 0.9965, grain ) * pres * 1.3;      // quelques cristaux brillent
			couleur = mix( couleur, blanc, smoothstep( 0.25, 0.75, m ) );
		}
	}`,
  // le bassin a gelé : une glace sombre, des fêlures, de la neige soufflée dessus
  glace: `{
		vec3 v = normalize( cameraPosition - vP );
		vec2 p = vP.xz, w = p + 0.35 * vec2( bruit( p * 1.3 ), bruit( p * 1.3 + 9.0 ) );
		float b = congeres( p * 0.9 + 20.0 ), fel = 0.0;
		for ( int k = 0; k < 2; k ++ ) {
			vec2 s = w * ( k == 0 ? 0.75 : 1.9 ), i0 = floor( s ), f0 = s - i0;
			float a0 = 9.0, b0 = 9.0;
			for ( int y = - 1; y <= 1; y ++ ) for ( int x = - 1; x <= 1; x ++ ) { vec2 q0 = vec2( float( x ), float( y ) ), r0 = q0 + h2( i0 + q0 + float( k ) * 31.0 ) - f0; float d0 = dot( r0, r0 ); if ( d0 < a0 ) { b0 = a0; a0 = d0; } else b0 = min( b0, d0 ); }
			fel += ( k == 0 ? 1.0 : 0.45 ) * exp( - ( sqrt( b0 ) - sqrt( a0 ) ) * ( k == 0 ? 70.0 : 60.0 ) );
		}
		vec4 q = mReflet * vec4( vP, 1.0 );
		vec3 r = reflets > 0.0 ? textureLod( tReflet, q.xy / q.w + ( vec2( bruit( p * 5.0 ), bruit( p * 5.0 + 4.0 ) ) - 0.5 ) * 0.012, 2.4 ).rgb : jour * vec3( 0.5, 0.56, 0.64 );
		float f = 0.05 + 0.95 * pow( 1.0 - clamp( v.y, 0.0, 1.0 ), 5.0 ), bord = 3.5 - max( abs( p.x ), abs( p.y ) );
		vec3 glace = vec3( 0.20, 0.29, 0.34 ) * ( J + A ) * ( 0.75 + 0.6 * bruit( p * 1.7 ) ) + r * min( f * 1.6 + 0.05, 0.75 ) + ( J + A ) * fel * 0.30, blanc = NEIGE * ( J + A ) * ( 0.92 + 0.16 * b );
		sortir( mix( glace, blanc, smoothstep( 0.50, 0.64, b + 0.30 * exp( - bord * 2.6 ) + 0.10 * exp( - max( abs( p.x ) - 0.48, 0.0 ) * 5.0 ) ) ) * autour( vP ), vP.y );
		return;
	}`,
  // les arbres : les fleurs sont tombées, la neige tient sur les feuilles
  branches: `{
		float sorte = floor( ( 1.0 - lumJour.a ) * 6.375 + 0.5 ), reste = sorte > 1.5 && sorte < 2.5 ? 0.0 : sorte > 0.5 && sorte < 1.5 ? step( 0.62, h ) : 1.0;
		longueur *= reste; large *= reste;
	}`,
  feuille: `sortir( mix( c * ( 0.75 + 0.5 * vH ) * mix( 1.35, 0.46, nuit ), NEIGE * mix( 1.0, 2.1, nuit ), smoothstep( 0.72, 0.55, vH ) * ( gl_FrontFacing ? 1.0 : 0.55 ) ) * hivernal( vE, vP ) * autour( vP ), vP.y );
	return;`,
  // une couche de nuages, basse et claire ; la nuit, presque plus d'étoiles
  nuages: 'c = vec3( 0.88, 0.94, 1.02 ) * ( 0.74 + 0.30 * ( bruit( d.xz / ( d.y + 0.3 ) * 1.6 + temps * 0.01 ) * 0.6 + bruit( d.xz / ( d.y + 0.3 ) * 4.3 - temps * 0.014 ) * 0.4 ) ) * ( 1.0 - nuit );',
  etoiles: 's = mix( s, vec3( 0.0075, 0.0105, 0.018 ) * ( 0.7 + 0.6 * bruit( d.xz / ( d.y + 0.3 ) * 2.0 ) ), 0.85 );',
  // les canards ont pris la neige sur le dos et sur la tête
  bonnet: 'c = mix( c, NEIGE * ( J + A ) * ( 0.80 + 0.20 * n.y ), smoothstep( 0.72, 0.90, n.y ) );',
};
const AILLEURS = {
  jour: JOUR,
  paysage: '{ float l = dot( c, LUMA ); c = mix( vec3( 0.80, 0.87, 0.95 ) * ( 0.35 + 0.75 * l ), vec3( 0.72, 0.78, 0.86 ), 0.35 ); }',
};
const TENUES = { hall: COUR, porche: AILLEURS, montagne: AILLEURS };
const rhabiller = (glsl, tenue) => {
  let fois = 0;
  const neuf = glsl.replace(/\/\/@(\w+)/g, (repere, nom) => { if (!tenue[nom]) return repere; fois++; return tenue[nom]; });
  return fois ? neuf.replace('//@outils', OUTILS) : glsl;
};

export class Hiver {
  constructor(ui) {
    Object.assign(this, { ui, v: ui.v, musee: ui.v.musee, la: false, tenues: new Map(), neuves: new Map(), estivants: new Set(), pied: 1, n: 0 });
    for (const [id, g] of Object.entries(this.musee.groupes)) this.habiller(id, g);
    this.musee.habiller = (id, objet) => this.habiller(id, objet);      // les salles qui se bâtiront ensuite
  }

  // La tenue d'été et celle d'hiver de tout ce qui change. Les réglages sont les mêmes objets : une photo ou une lumière plus
  // fine qui arrive sert aux deux
  habiller(id, objet) {
    const tenue = TENUES[id];
    if (!tenue) return;
    objet.traverse(m => {
      const ete = m.material;
      if (!ete?.isShaderMaterial || this.tenues.has(m)) return;
      if (m.name === 'martinets' || m.isPoints) return this.estivants.add(m);      // les martinets sont partis au chaud ; la poussière ne se voit que dans le soleil
      const vertexShader = rhabiller(ete.vertexShader, tenue), fragmentShader = rhabiller(ete.fragmentShader, tenue);
      if (vertexShader === ete.vertexShader && fragmentShader === ete.fragmentShader) return;
      const deja = this.neuves.get(ete);      // les touffes de feuilles partagent la leur
      if (deja) return void this.tenues.set(m, [ete, deja]);
      const { CAUSTIQUE, ...defines } = ete.defines ?? {}, { side, transparent, depthWrite, depthTest, uniforms } = ete;      // l'eau gelée ne renvoie plus de soleil
      const hivernale = new THREE.ShaderMaterial({ vertexShader, fragmentShader, defines, side, transparent, depthWrite, depthTest, uniforms });
      this.neuves.set(ete, hivernale);
      this.tenues.set(m, [ete, hivernale]);
    });
    if (this.la) this.mettre(true);
  }
  // Tout se prépare pendant le voyage ; la saison change d'un coup, quand c'est prêt
  async changer(oui = !this.la) {
    const { musee } = this;
    await musee.batir('hall');
    if (oui && !this.gel) this.fabriquer();
    if (musee.compiler) await this.repeter(oui);
    this.mettre(oui);
    return oui;
  }
  // La carte graphique ne finit une matière qu'à son premier dessin : on les dessine une fois, une par image, pour que rien ne se
  // fige en ressortant
  async repeter(oui) {
    const { musee: { renderer, compiler }, v } = this, essai = new THREE.Group(), scene = new THREE.Scene(), cible = new THREE.WebGLRenderTarget(4, 4, { type: v.pellicule.type });
    const doubler = (m, matiere) => { const double = m.clone(false); double.material = matiere; double.frustumCulled = false; double.visible = true; essai.add(double); };
    for (const [m, tenues] of this.tenues) doubler(m, tenues[+oui]);
    if (oui) for (const m of this.gel.children) doubler(m, m.material);
    await compiler(essai);
    for (const double of [...essai.children]) {
      scene.add(double);
      renderer.setRenderTarget(cible); renderer.render(scene, v.camera); renderer.setRenderTarget(null);
      scene.clear();
      await Promise.race([new Promise(requestAnimationFrame), new Promise(r => setTimeout(r, 100))]);
    }
    cible.dispose();
  }
  mettre(oui) {
    this.la = oui;
    for (const [m, tenues] of this.tenues) m.material = tenues[+oui];
    for (const m of this.estivants) m.visible = !oui;
    for (const f of this.musee.faisceaux) if (TENUES[f.salle]) { const { genre } = f.mesh.material.uniforms; f.force ??= genre.value.y; genre.value.y = f.force * (oui ? 0.06 : 1); }
    if (this.gel) this.gel.visible = oui;
    this.v.salir(9);
  }

  // ---------- Ce que l'hiver ajoute à la cour ----------
  fabriquer() {
    this.gel = new THREE.Group();
    this.gel.name = 'gel';
    this.gel.visible = false;
    this.gel.add(this.corniche(), this.empreintes());
    if (!calme) this.gel.add(this.flocons());
    this.musee.groupes.hall.add(this.gel);
  }
  // au bord du toit : un bourrelet de neige, et des glaçons
  corniche() {
    const pos = [], idx = [], glace = [], h = x => { const s = Math.sin(x * 127.1) * 43758.5; return s - Math.floor(s); }, lisse = x => { const i = Math.floor(x), f = x - i, k = f * f * (3 - 2 * f); return h(i) * (1 - k) + h(i + 1) * k; };
    const cote = (k, a, y, d) => [[a, y, -d], [d, y, a], [-a, y, d], [-d, y, -a]][k], N = telephone ? 110 : 220;
    const profil = [[5.74, 5.87, 0], [5.63, 5.86, 0.25], [5.565, 5.91, 0.7], [5.575, 5.99, 1], [5.66, 6.055, 1], [5.86, 6.12, 0.9], [6.3, 6.24, 0.7], [7.2, 6.50, 0.4]];      // du bord, vers le toit ; hauteur ; irrégularité
    for (let k = 0; k < 4; k++) {
      const b = pos.length / 3, L = profil.length;
      for (let i = 0; i <= N; i++) for (const [d, y, e] of profil) { const t = i / N * 2 - 1, u = k * 50 + t * 6, q = (lisse(u * 1.3) * 0.6 + lisse(u * 4.1 + 9) * 0.4 - 0.45) * 0.17 * e; pos.push(...cote(k, t * d, y + q, d - (y < 6.06 ? q * 0.7 : 0))); glace.push(0); }
      for (let i = 0; i < N; i++) for (let j = 0; j < L - 1; j++) { const a = b + i * L + j; idx.push(a, a + L, a + 1, a + 1, a + L, a + L + 1); }
      for (let i = 0; i < 70; i++) {
        const a = (h(i + k * 97) * 2 - 1) * 5.5, long = 0.05 + 0.59 * h(i * 3.7 + k) ** 2 * lisse(a * 1.1 + k * 31), r = 0.009 + long * 0.035, c = pos.length / 3;
        for (let s = 0; s < 6; s++) for (const [y, m] of [[5.875, 1], [5.87 - long * 0.55, 0.5]]) { const w = s / 6 * 6.2832; pos.push(...cote(k, a + Math.cos(w) * r * m, y, 5.625 + Math.sin(w) * r * m)); glace.push(1); }
        pos.push(...cote(k, a, 5.87 - long, 5.625)); glace.push(1);
        for (let s = 0; s < 6; s++) { const p = c + s * 2, q = c + (s + 1) % 6 * 2; idx.push(p, q, p + 1, p + 1, q, q + 1, p + 1, q + 1, c + 12); }
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('glace', new THREE.Float32BufferAttribute(glace, 1)); geo.setIndex(idx); geo.computeVertexNormals();
    const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...commun },
      vertexShader: 'attribute float glace; varying vec3 vP, vN; varying float vG; void main() { vP = position; vN = normal; vG = glace; gl_Position = projectionMatrix * viewMatrix * vec4( position, 1.0 ); }',
      fragmentShader: `${SORTIE} ${OUTILS} varying vec3 vP, vN; varying float vG;
        void main() {
          vec3 n = normalize( vN ), v = normalize( cameraPosition - vP );
          if ( dot( n, v ) < 0.0 ) n = - n;
          vec3 E = jour * vec3( 0.94, 0.99, 1.06 ) * mix( 0.42, 1.02, smoothstep( - 0.6, 0.9, n.y ) ) + vec3( 0.020, 0.013, 0.007 ) * nuit, c = NEIGE * E * ( 0.95 + 0.1 * bruit( vec2( vP.x + vP.z, vP.y ) * 9.0 ) );
          sortir( mix( c, jour * ( vec3( 0.34, 0.43, 0.50 ) + vec3( 0.75, 0.82, 0.90 ) * pow( 1.0 - abs( dot( n, v ) ), 2.5 ) ), vG ) * autour( vP ), vP.y );
        }` }));
    mesh.frustumCulled = false;
    return mesh;
  }
  // les flocons tombent dans la cour, le vent les pousse en rond
  flocons() {
    const N = telephone ? 1800 : 6500, pos = new Float32Array(N * 3), graine = new Float32Array(N), geo = new THREE.BufferGeometry();
    for (let i = 0; i < N; i++) { pos.set([(Math.random() * 2 - 1) * 6, Math.random() * 9, (Math.random() * 2 - 1) * 6], i * 3); graine[i] = Math.random(); }
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('graine', new THREE.BufferAttribute(graine, 1));
    const haut = { value: 1 }, taille = new THREE.Vector2();
    const mesh = new THREE.Points(geo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, uniforms: { ...commun, haut },
      vertexShader: `attribute float graine; uniform float temps, haut; varying vec3 vP; varying float vA;
        void main() {
          float w = graine * 40.0;
          vec3 p = position;
          p.y = mod( p.y - temps * ( 0.55 + 0.55 * graine ), 9.0 );
          p.x += 0.35 * sin( temps * 0.6 + w ) + 0.10 * sin( temps * 1.9 + w * 2.0 );
          p.z += 0.35 * cos( temps * 0.5 + w * 1.3 );
          vP = p;
          vec4 q = viewMatrix * vec4( p, 1.0 );
          gl_Position = projectionMatrix * q;
          float t = ( 0.016 + 0.022 * graine * graine ) * haut / max( - q.z, 0.01 );
          gl_PointSize = clamp( t, 2.0, 30.0 );
          vA = clamp( t / 2.0, 0.35, 1.0 ) * smoothstep( 0.25, 0.9, - q.z ) * smoothstep( 0.0, 0.3, p.y );
        }`,
      fragmentShader: `${SORTIE} varying vec3 vP; varying float vA; void main() { if ( miroir > 0.5 ) discard; float a = vA * smoothstep( 0.5, 0.12, length( gl_PointCoord - 0.5 ) ); sortir( vec3( 0.93, 0.97, 1.0 ) * ( jour * 0.95 + vec3( 0.16, 0.10, 0.055 ) * nuit ) * autour( vP ), vP.y ); gl_FragColor.a = a * 0.92; }` }));
    mesh.frustumCulled = false;
    mesh.renderOrder = 6;
    mesh.onBeforeRender = r => { haut.value = r.getDrawingBufferSize(taille).y * 0.9; };
    return mesh;
  }
  // les pas du visiteur restent dans la neige ; elle finit par les recouvrir
  empreintes() {
    const geo = new THREE.InstancedBufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); geo.setIndex([0, 2, 1, 0, 3, 2]);
    geo.setAttribute('ici', this.ici = new THREE.InstancedBufferAttribute(new Float32Array(PAS * 4), 4).setUsage(THREE.DynamicDrawUsage));
    geo.instanceCount = 0;
    this.traces = geo;
    const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.ZeroFactor, blendDst: THREE.SrcColorFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, uniforms: { ...commun },
      vertexShader: `attribute vec4 ici; uniform float temps; varying vec2 vO; varying vec3 vP; varying float vF;
        void main() {
          float c = cos( ici.z ), s = sin( ici.z );
          vO = position.xy * vec2( 0.09, 0.19 );
          vP = vec3( ici.x + c * vO.x + s * vO.y, 0.006, ici.y - s * vO.x + c * vO.y );
          vF = 1.0 - smoothstep( 70.0, 130.0, temps - ici.w );
          gl_Position = projectionMatrix * viewMatrix * vec4( vP, 1.0 );
        }`,
      fragmentShader: `${SORTIE} varying vec2 vO; varying vec3 vP; varying float vF;
        void main() {
          if ( miroir > 0.5 || max( abs( vP.x ), abs( vP.z ) ) < 3.5 && ( abs( vP.x ) > 0.48 || abs( mod( vP.z, 1.16667 ) - 0.58333 ) > 0.48 ) ) discard;      // entre deux dalles, rien (architecture.py)
          float avant = length( ( vO - vec2( 0.0, - 0.055 ) ) / vec2( 0.052, 0.088 ) ), talon = length( ( vO - vec2( 0.0, 0.085 ) ) / vec2( 0.041, 0.052 ) ), milieu = length( ( vO - vec2( 0.006, 0.035 ) ) / vec2( 0.031, 0.060 ) ), k = min( min( avant, talon ), milieu ) + ( h1( floor( vP.xz * 260.0 ) ) - 0.5 ) * 0.12;
          vec3 c = mix( vec3( 1.0 ), vec3( 0.72, 0.75, 0.80 ) * ( 0.94 + 0.14 * clamp( vO.x * 12.0 + 0.5, 0.0, 1.0 ) ), smoothstep( 1.08, 0.86, k ) ) * ( 1.0 + 0.05 * exp( - pow( ( k - 1.22 ) * 6.0, 2.0 ) ) );
          c = mix( vec3( 1.0 ), c, vF ); gl_FragColor = vec4( racine > 0.5 ? sqrt( c ) : c, 1.0 );
        }` }));
    mesh.frustumCulled = false;
    mesh.renderOrder = 1;
    return mesh;
  }

  // ---------- Ce qui se passe ----------
  // sous le ciel, à hauteur de la cour
  get surNeige() { const { x, z } = this.v.pose.pos; return this.la && this.v.salle === 'hall' && Math.max(Math.abs(x), Math.abs(z)) < 5.9; }
  vivre() {
    if (!this.la) return;
    const { pos, cap } = this.v.pose, d = this.dernier ? Math.hypot(pos.x - this.dernier.x, pos.z - this.dernier.z) : 9;
    if (d < FOULEE) return;
    this.dernier = { x: pos.x, z: pos.z };
    if (d > 1.2 || !this.surNeige) return;      // on n'a pas marché jusqu'ici
    this.pied *= -1;
    const i = this.n++ % PAS, ecart = this.pied * 0.095;
    this.ici.setXYZW(i, pos.x + Math.cos(cap) * ecart, pos.z - Math.sin(cap) * ecart, cap - this.pied * 0.09, commun.temps.value);
    this.ici.needsUpdate = true;
    this.traces.instanceCount = Math.min(this.n, PAS);
  }
  // un doigt sur la glace : rien ne bouge, sauf les canards
  toucherGlace(x, z) {
    this.ui.surprises?.pousser(x, z);
    this.ui.conseiller('C’est gelé.', 3500);
  }
}

// à la manette (secrete.js), ou une page actualisée en plein hiver (galerie.js)
export const saison = (ui, oui) => (ui.hiver ??= new Hiver(ui)).changer(oui);
