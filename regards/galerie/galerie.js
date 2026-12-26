// Visite en 3D des projets personnels. La maison et sa lumière sont fabriquées par scripts/galerie.py ; ici, on l'ouvre.
//   musee.js      murs, matières, photos, ciel, eau      visite.js     marcher, regarder, dessiner
//   pellicule.js  halo et développement de l'image       interface.js  légende, plan, visite guidée, photo en grand, gestes
//   achat.js      choisir et demander un tirage          son.js        ce que l'on entend, si on le demande
import * as THREE from 'three';
import { Musee, telephone } from './musee.js?v=30';
import { Visite, calme } from './visite.js?v=30';
import { Interface } from './interface.js?v=30';

const $ = id => document.getElementById(id);
const attendre = ms => new Promise(r => setTimeout(r, ms));

async function ouvrir() {
  const canvas = $('scene');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' });
  } catch { return echec('Votre navigateur ne peut pas afficher la 3D.'); }
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // pellicule.js écrit déjà la couleur de l'écran
  renderer.debug.checkShaderErrors = location.hostname === 'localhost' || location.hostname === '127.0.0.1';

  const musee = new Musee(renderer), barre = $('progress'), hash = location.hash.slice(1), place = hash ? null : reprise();
  await musee.charger({ progres: t => { barre.style.width = `${Math.round(t * 90)}%`; } }, place?.salle ?? (/^tirage-([a-z]+)_/.exec(hash) ?? [0, hash.split('-')[0]])[1]);
  const visite = new Visite(renderer, musee, canvas), ui = new Interface(visite), demande = ui.lire(hash) ?? place;
  // l'image d'accueil et la 3D se superposent exactement, quelle que soit la fenêtre : même champ, même décalage
  const cadrer = () => {
    const large = innerWidth >= innerHeight, forme = large ? 16 / 9 : 390 / 844, H = Math.max(innerHeight, innerWidth / forme);
    visite.ouverture = 2 * Math.atan(Math.tan((large ? 28.511 : 37) * Math.PI / 180) * innerHeight / H) * 180 / Math.PI;
    visite.decaler(large ? -0.2 * forme * H : 0, large ? 0 : 0.13 * H);
  };
  if (!demande) { visite.entrer('porche'); cadrer(); addEventListener('resize', () => { if (!ui.pret) cadrer(); }); }
  else if (demande.photo !== null) visite.placer(visite.devantPhoto(demande.photo));
  else visite.entrer(demande.salle);
  if (place) { if (place.photo === null) visite.poser(place.x, place.z, place.cap, 0, musee.plan.oeil, true); if (place.nuit) ui.heure(1); }
  addEventListener('pagehide', () => {
    if (!ui.pret) return;
    const { salle, photo } = ui.etat, { pos, cap } = visite.pose, chezVous = visite.salle === 'salon';
    try { sessionStorage.setItem('galerie-place', JSON.stringify({ salle: chezVous ? salle : visite.salle, photo: chezVous ? photo : visite.face, x: pos.x, z: pos.z, cap, nuit: visite.nuitVoulue, quand: Date.now() })); } catch { /* navigation privée */ }
  });
  await renderer.compileAsync(musee.scene, visite.camera);
  musee.compiler = g => renderer.compileAsync(g, visite.camera, musee.scene);
  // on laisse aux photos le temps d'arriver nettes ; sinon leurs aperçus sont déjà au mur
  const salle = demande?.salle ?? 'hall';
  await Promise.race([Promise.all(musee.oeuvres.filter(o => o.salle === salle).map(o => musee.montrer(o, telephone ? 480 : 960))), attendre(2500)]);
  barre.style.width = '100%';
  visite.dessiner();
  renderer.setAnimationLoop(t => visite.pas(t));
  canvas.addEventListener('webglcontextlost', e => {      // carte graphique perdue (veille, mémoire) : on rouvre, une seule fois
    e.preventDefault();
    const deja = Date.now() - (sessionStorage.getItem('galerie-perdue') ?? 0) < 60000;
    sessionStorage.setItem('galerie-perdue', Date.now());
    if (deja) location.replace('../index.html'); else location.reload();
  });
  addEventListener('visibilitychange', () => { visite.avant = undefined; visite.salir(); });

  // les autres salles, derrière leurs portes ; un tirage est déjà au mur du salon
  const reste = (async () => {
    for (const id of ['montagne', 'garde', 'messe', 'couvent', 'toulouse', 'porche', 'salon', 'hall']) await musee.batir(id).catch(() => {});
    const i = ui.achat.parDefaut();
    if (!ui.achat.ouvert && i >= 0) { ui.achat.preparer(i); await ui.achat.accrocher(); }
  })();

  const loading = $('loading'), commencer = guide => {
    loading.classList.add('done');
    setTimeout(() => loading.remove(), 1500);
    $('ui').inert = false;
    ui.ecouterRetour();
    ui.pret = true;
    if (demande) { ui.pile = history.state?.pile ?? [0]; ui.noter({ salle: demande.salle, photo: demande.photo }); if (demande.achat) ui.achat.ouvrir(demande.photo); } else {
      ui.noter({ salle: 'hall', photo: null });
      visite.recentrer(guide ? 4.5 : 1.8);
      if (guide) {      // seule la visite guidée avance toute seule : on sort de l'ombre du porche, le cloître s'ouvre
        const a = visite.arrivee('hall');
        if (calme) visite.entrer('hall'); else visite.marcher(a.x, a.z, { ...a, seuil: true, lent: 2.2 });
      }
    }
    if (guide) ui.demarrerGuide();
    else ui.conseiller(demande ? (telephone ? 'Touchez une photo ou une porte' : 'Cliquez sur une photo ou une porte, glissez pour regarder autour')
      : telephone ? 'Touchez le sol pour avancer, glissez pour regarder' : 'Cliquez au sol pour avancer, glissez pour regarder autour', 14000);
    ui.reposer();
    canvas.focus({ preventScroll: true });
  };
  import('./son.js?v=30').then(({ Son }) => { ui.son = new Son(ui); }).catch(() => { $('son').hidden = true; });

  if (demande) commencer(false);
  else {
    visite.derive = { t0: 0, a: calme ? 0 : 0.05 };
    loading.classList.add('pret');
    $('barre').hidden = true; $('seuil').hidden = false; $('mode').hidden = false;
    $('mode').textContent = telephone ? 'Touchez pour avancer, glissez pour regarder.' : 'À la souris ou au clavier.';
    $('entrer').onclick = () => commencer(false);
    $('guider').onclick = () => commencer(true);
    addEventListener('keydown', function touche(e) {      // Entrée ouvre la porte, sans cadre de sélection à l'écran
      if (!$('seuil')?.isConnected || ui.pret) return removeEventListener('keydown', touche);
      if (e.key === 'Enter' && document.activeElement === document.body) { removeEventListener('keydown', touche); commencer(false); }
    });
  }

  // repères pour les tests (tests/test_galerie.py)
  window.__galerie = {
    visite, ui, musee, reste, pose: visite.pose, vel: visite.vel,
    oeuvres: () => musee.oeuvres.map(o => ({ id: o.id, salle: o.salle, cadre: o.cadre, largeur: o.largeur })),
    art: (i, grand) => { visite.placer(visite.devantPhoto(i)); if (grand) ui.ouvrir(i); },
  };
  performance.mark('galerie-prete');
}

// De retour d'une page du site : on reprend la visite là où on l'avait laissée
function reprise() {
  try {
    const p = JSON.parse(sessionStorage.getItem('galerie-place'));
    return p && Date.now() - p.quand < 3600e3 && document.referrer.startsWith(location.origin) ? p : null;
  } catch { return null; }
}

// Sans 3D, les séries restent à un clic
function echec(raison) {
  $('loading').classList.add('echec');
  $('loading-text').textContent = raison;
  $('secours').hidden = false;
}

ouvrir().catch(e => { console.error(e); echec('La galerie n’a pas pu s’ouvrir.'); });
