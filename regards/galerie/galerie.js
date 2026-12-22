// Visite en 3D des projets personnels. Le musée et sa lumière sont fabriqués par scripts/galerie.py ; ici, on l'ouvre.
//   musee.js      murs, matières, photos, soleil        visite.js     marcher, regarder, dessiner
//   interface.js  cartel, plan, visite guidée, photo en grand, gestes
import * as THREE from 'three';
import { Musee, telephone } from './musee.js?v=28';
import { Visite } from './visite.js?v=28';
import { Interface } from './interface.js?v=28';

const $ = id => document.getElementById(id);

async function ouvrir() {
  const canvas = $('scene');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', stencil: false });
  } catch { return echec('Votre navigateur ne peut pas afficher la 3D.'); }
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // nos matières écrivent déjà la couleur de l'écran
  renderer.debug.checkShaderErrors = location.hostname === 'localhost' || location.hostname === '127.0.0.1';

  const musee = new Musee(renderer), barre = $('progress');
  await musee.charger({ progres: t => { barre.style.width = `${Math.round(t * 88)}%`; $('pourcent').textContent = `${Math.round(t * 88)} %`; } }, location.hash.slice(1));
  const visite = new Visite(renderer, musee, canvas), ui = new Interface(visite);
  const demande = location.hash.slice(1), depart = musee.plan.salles[demande] ? demande : 'hall';
  visite.entrer(depart);
  await renderer.compileAsync(musee.scene, visite.camera);
  // on laisse aux photos de la salle le temps d'arriver nettes ; sinon leurs aperçus sont déjà au mur
  await Promise.race([Promise.all(musee.oeuvres.filter(o => o.salle === depart).map(o => musee.montrer(o, 480))), new Promise(r => setTimeout(r, 2500))]);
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

  $('ui').inert = false;
  $('loading').classList.add('done');
  setTimeout(() => $('loading').remove(), 1300);
  ui.pret = true;
  ui.titre(depart);
  $('hint').textContent = `Glissez pour regarder, ${telephone ? 'touchez' : 'cliquez sur'} le sol ou une photo pour avancer`;
  setTimeout(() => ui.aider(), 20000);
  canvas.focus({ preventScroll: true });
  musee.preciser(depart);

  // repères pour les tests (tests/test_galerie.py)
  window.__galerie = {
    visite, ui, musee, pose: visite.pose, vel: visite.vel,
    oeuvres: () => musee.oeuvres.map(o => ({ id: o.id, salle: o.salle, cadre: o.cadre, largeur: o.largeur })),
    art: (i, grand) => { visite.placer(visite.devantPhoto(i)); if (grand) ui.ouvrir(i); },
  };
  performance.mark('galerie-prete');
}

// Sans 3D, les séries restent à un clic
function echec(raison) {
  $('loading').classList.add('echec');
  $('loading-text').textContent = raison;
  $('secours').hidden = false;
}

ouvrir().catch(e => { console.error(e); echec('La galerie n’a pas pu s’ouvrir.'); });
