// Visite en 3D des projets personnels. La maison et sa lumière sont fabriquées par scripts/galerie.py ; ici, on l'ouvre.
//   musee.js      murs, matières, photos, ciel, eau      visite.js     marcher, regarder, dessiner
//   pellicule.js  halo et développement de l'image       interface.js  légende, plan, photo en grand, gestes
//   achat.js      choisir et demander un tirage          son.js        ce que l'on entend, si on le demande
import * as THREE from 'three';
import { Musee, doigt, telephone } from './musee.js?v=32';
import { Visite, calme } from './visite.js?v=32';
import { Interface } from './interface.js?v=32';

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

  // place : page actualisée, ou retour d'une autre page du site (index.html). On reprend la visite là où elle en était
  const musee = new Musee(renderer), barre = $('progress'), hash = location.hash.slice(1), place = window.placeGalerie ?? null, chezVous = place ? place.vue === 'achat' : hash.startsWith('tirage-');
  await musee.charger({ progres: t => { barre.style.width = `${Math.round(t * 90)}%`; } }, chezVous ? 'salon' : place?.lieu ?? hash.split('-')[0]);
  const visite = new Visite(renderer, musee, canvas), ui = new Interface(visite), demande = place ?? ui.lire(hash), lieu = demande?.vue === 'achat' ? 'salon' : place?.lieu ?? demande?.salle ?? 'hall';
  await musee.batir(lieu);
  // l'image d'accueil et la 3D se superposent exactement, quelle que soit la fenêtre : même champ, même décalage
  const cadrer = () => {
    const large = innerWidth >= innerHeight, forme = large ? 16 / 9 : 390 / 844, H = Math.max(innerHeight, innerWidth / forme);
    visite.ouverture = 2 * Math.atan(Math.tan((large ? 28.511 : 37) * Math.PI / 180) * innerHeight / H) * 180 / Math.PI;
    visite.decaler(large ? -0.2 * forme * H : 0, large ? 0 : 0.13 * H);
  };
  if (!demande) { visite.entrer('porche'); cadrer(); addEventListener('resize', () => { if (!ui.pret) cadrer(); }); }
  else {
    if (place?.nuit) { ui.heure(1); visite.heure = 1; musee.luminer(1); }
    const photo = place ? place.face : demande.photo;      // devant une photo, on se remet bien en face
    if (demande.vue === 'achat') visite.entrer('salon');
    else if (photo !== null) visite.placer(visite.devantPhoto(photo));
    else if (place && visite.sol.libre(place.x, place.z)) visite.poser(place.x, place.z, place.cap, place.tangage, place.y, place.seuil);
    else visite.entrer(lieu);
  }
  // où l'on est, à chaque départ : en marche, c'est déjà là où l'on va
  const retenir = () => {
    if (!ui.pret) return;
    const { pose: { pos }, vise, trajet: T, hauteur, seuil, posee, salle, sol } = visite, [x, z] = T ? T.pts.at(-1) : [pos.x, pos.z];
    const p = { ...ui.etat, adresse: location.hash, lieu: T ? sol.salleEn(x, z) ?? salle : salle, x, z, y: T?.y ?? hauteur, cap: T?.cap ?? vise.cap, tangage: T?.tangage ?? vise.tangage, seuil, face: posee, nuit: visite.nuitVoulue, achat: ui.achat.choisi, quand: Date.now() };
    try { sessionStorage.setItem('galerie-reprise', JSON.stringify(p)); } catch { /* navigation privée */ }
  };
  addEventListener('pagehide', retenir);
  await renderer.compileAsync(musee.scene, visite.camera);
  musee.compiler = g => renderer.compileAsync(g, visite.camera, musee.scene);
  // on laisse aux photos le temps d'arriver nettes ; sinon leurs aperçus sont déjà au mur
  await Promise.race([Promise.all(musee.oeuvres.filter(o => o.salle === lieu).map(o => musee.montrer(o, telephone ? 480 : 960))), attendre(2500)]);
  barre.style.width = '100%';
  visite.dessiner();
  renderer.setAnimationLoop(t => visite.pas(t));
  canvas.addEventListener('webglcontextlost', e => {      // carte graphique perdue (veille, mémoire) : on rouvre, une seule fois
    e.preventDefault();
    const deja = Date.now() - (sessionStorage.getItem('galerie-perdue') ?? 0) < 60000;
    sessionStorage.setItem('galerie-perdue', Date.now());
    if (deja) location.replace('../index.html'); else location.reload();
  });
  addEventListener('visibilitychange', () => { visite.avant = undefined; visite.durees = []; visite.salir(); if (document.hidden) retenir(); });      // un téléphone ferme souvent la page sans prévenir

  // les autres salles, derrière leurs portes ; un tirage est déjà au mur du salon
  const reste = (async () => {
    for (const id of ['montagne', 'garde', 'messe', 'couvent', 'toulouse', 'porche', 'salon', 'hall']) await musee.batir(id).catch(() => {});
    const i = ui.achat.parDefaut();
    if (!ui.achat.ouvert && !musee.tiree && i >= 0) { ui.achat.preparer(i); await ui.achat.accrocher(); }
  })();

  const loading = $('loading'), commencer = async () => {
    const { salle, photo, vue } = demande ?? { salle: 'hall', photo: null };
    $('ui').inert = false;
    canvas.focus({ preventScroll: true });
    ui.ecouterRetour();
    ui.partir({ salle, photo, vue });
    // l'image d'accueil attend que le tirage soit au mur, fenêtre des choix ouverte ou non
    if (vue === 'achat') await ui.achat.montrer(photo, place?.achat ?? {});
    else if (vue === 'piece') { ui.achat.reprendre(place.achat ?? {}); ui.achat.preparer(photo); await ui.achat.remettre(); }
    loading.classList.add('done');
    setTimeout(() => loading.remove(), 1500);
    if (!demande) visite.recentrer();
    ui.reposer();
    if (vue === 'achat') return;
    if (vue === 'grand') ui.montrerLoupe(photo);
    else if (!place) ui.conseiller(demande ? (doigt ? 'Touchez une photo ou une porte' : 'Cliquez sur une photo ou une porte, glissez pour regarder autour')
      : doigt ? 'Touchez le sol pour avancer, glissez pour regarder' : 'Cliquez au sol pour avancer, glissez pour regarder autour', 14000);
  };
  import('./son.js?v=32').then(({ Son }) => { ui.son = new Son(ui); }).catch(() => { $('son').hidden = true; });

  if (demande) await commencer();
  else {
    try { sessionStorage.removeItem('galerie-reprise'); } catch { /* navigation privée */ }
    visite.derive = { t0: 0, a: calme ? 0 : 0.05 };
    loading.classList.add('pret');
    $('barre').hidden = true; $('seuil').hidden = false; $('mode').hidden = false;
    $('mode').textContent = doigt ? 'Touchez pour avancer, glissez pour regarder.' : 'À la souris ou au clavier.';
    $('entrer').onclick = commencer;
    addEventListener('keydown', function touche(e) {      // Entrée ouvre la porte, sans cadre de sélection à l'écran
      if (!$('seuil')?.isConnected || ui.pret) return removeEventListener('keydown', touche);
      if (e.key === 'Enter' && document.activeElement === document.body) { removeEventListener('keydown', touche); commencer(); }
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

// Sans 3D, les séries restent à un clic
function echec(raison) {
  $('loading').classList.add('echec');
  $('loading-text').textContent = raison;
  $('secours').hidden = false;
}

ouvrir().catch(e => { console.error(e); echec('La galerie n’a pas pu s’ouvrir.'); });
