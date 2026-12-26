"""Fabrique la visite en 3D des projets personnels (regards/galerie/), du plan du bâtiment aux fichiers du site.

    python scripts/galerie.py                    tout refaire, en qualité finale (environ une heure de calcul)
    python scripts/galerie.py --essai            la même chose en brouillon (cinq minutes), pour juger d'un changement
    python scripts/galerie.py --salles messe     recalculer la lumière d'une seule salle, garder celle des autres
    python scripts/galerie.py --sans-lumiere     textures, textes et réglages seulement, sans recalcul
    python scripts/galerie.py --liste            les photos accrochées, mur par mur

Changer une photo : data/galerie-accrochage.json, puis relancer (la salle modifiée suffit : --salles).
Changer un cartel (titre, lieu, date) : data/galerie-cartels.json, puis --sans-lumiere.
Changer les tirages (tailles, prix, lien de paiement, photos en vente) : data/tirages.json, puis --sans-lumiere.
Changer le bâtiment, une matière, une lumière : scripts/galerie_3d/architecture.py.

Étapes : matieres.py (textures) → cuisson.py (lumière, dans Blender) → exporter.py (fichiers du site)
→ accueil.py (les images de l'écran de chargement).
Il faut Blender dans .tools/blender et Pillow dans .tools/python. La lumière calculée est gardée dans .tools/.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATELIER = ROOT / 'scripts' / 'galerie_3d'
CUISSON = ROOT / '.tools' / 'galerie-cuisson'
QUALITES = {'essai': (0.5, 32), 'finale': (1.0, 64)}      # finesse des cartes de lumière, rayons par point


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--essai', action='store_true')
    p.add_argument('--salles', metavar='salle,salle')
    p.add_argument('--sans-lumiere', action='store_true')
    p.add_argument('--liste', action='store_true')
    args = p.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    sys.path.insert(0, str(ATELIER))
    import architecture
    musee = architecture.Musee()          # une erreur d'accrochage s'arrête ici, avant tout calcul
    if args.liste:
        for o in musee.oeuvres:
            print(f"{o['id']:12s} {o['mur']:18s} {o['w']:.2f} × {o['h']:.2f} m   {o['photo'].removeprefix('projet_perso_')}")
        return
    blender = next(iter(sorted((ROOT / '.tools' / 'blender').glob('blender-*/blender.exe'), reverse=True)), None)
    if not blender:
        sys.exit('Blender introuvable dans .tools/blender')
    python = next(blender.parent.glob('*/python/bin/python.exe'))
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    qualite = 'essai' if args.essai else 'finale'
    finesse, rayons = QUALITES[qualite]
    dossier = CUISSON / qualite
    salles = args.salles.split(',') if args.salles else list(musee.salles)
    if inconnues := set(salles) - set(musee.salles):
        sys.exit(f'Salle inconnue : {", ".join(inconnues)} (possibles : {", ".join(musee.salles)})')
    debut = time.time()
    print('Textures')
    subprocess.run([str(python), str(ATELIER / 'matieres.py')], check=True, env=env)
    if not args.sans_lumiere:
        manque = [s for s in musee.salles if s not in salles and not (dossier / f'{s}_lampes.npy').is_file()]
        print(f'Lumière ({qualite}) : {", ".join(salles + manque)}')
        for salle in salles + manque:      # une salle à la fois : la mémoire est rendue entre deux
            suite = subprocess.Popen([str(blender), '-b', '--factory-startup', '-P', str(ATELIER / 'cuisson.py'), '--', str(dossier), str(finesse), str(rayons), salle],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env=env)
            journal = []
            for ligne in suite.stdout:
                journal.append(ligne)
                if ligne.startswith('LUMIERE'):
                    print(' ', ligne[8:].rstrip(), flush=True)
            if suite.wait() or any('Traceback' in l for l in journal):
                sys.exit(''.join(journal[-40:]))
    print('Fichiers du site')
    subprocess.run([str(python), str(ATELIER / 'exporter.py'), str(dossier), str(finesse)], check=True, env=env)
    print('Images d’accueil')
    if subprocess.run([sys.executable, str(ATELIER / 'accueil.py')], env=env).returncode:
        print('  (gardées telles quelles : Chrome ou playwright manque)')
    print(f'Fini en {(time.time() - debut) / 60:.1f} min. Aperçu : http://localhost:8765/regards/galerie/index.html')


if __name__ == '__main__':
    main()
